"""Data access for the map app.

All SQL lives in Artifact/sql/*.sql. Those files use named placeholders such as
:pickup_borough or :start_date. When a query runs, this module swaps each
placeholder for the driver's own parameter style and passes the values
separately, so values are never pasted into the SQL text:

    :name  ->  $name       (DuckDB, test data)
    :name  ->  %(name)s    (psycopg, real database)

Two backends run the *same* SQL files:
  * TestBackend     - local DuckDB file data/sample_data/taxi_test.duckdb,
                      built by make_test_db.py (default)
  * PostgresBackend - the real database from DATABASE_URL in the repo's .env

zone_stats.sql returns, for each (zone, service), the trip count plus
SUM/COUNT of every metric. The browser combines services and rolls zones up
into boroughs itself, so toggling those settings needs no new query.
"""
import datetime as dt
import os
import re
import threading
import time
from collections import OrderedDict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent  # Artifact/ -> repo root
SQL_DIR = ROOT / 'sql'

# :name, but not the ::type cast syntax and not times like 10:30.
_PLACEHOLDER = re.compile(r'(?<![:\w]):([A-Za-z_]\w*)')

SERVICES = ('yellow', 'green', 'fhv', 'hvfhv')
# Measures top_trips.sql can rank individual trips by.
TOP_METRICS = ('total', 'fare', 'tip', 'tip_pct', 'tolls', 'congestion', 'airport_fee',
               'taxes', 'other_fees', 'minutes', 'miles', 'mph', 'cost_per_mile',
               'cost_per_min', 'passengers', 'wait', 'driver_pay', 'driver_share')

# Measures zone_percentiles.sql can rank zones by (zone average of each).
PCT_METRICS = ('total', 'fare', 'tip', 'miles', 'minutes')

DEFAULT_FILTERS = {
    'point': 'pickup',
    'start_date': dt.date(1900, 1, 1),
    'end_date': dt.date(2100, 12, 31),
    'hour_from': 0,
    'hour_to': 23,
    'days': 'all',
    'pickup_borough': 'All',
    'dropoff_borough': 'All',
}


def load_sql(name):
    """Read sql/<name>.sql without its full-line comments."""
    text = (SQL_DIR / f'{name}.sql').read_text(encoding='utf-8-sig')
    return '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('--'))


def placeholders(sql):
    """Names of the :placeholders used in a query."""
    return set(_PLACEHOLDER.findall(sql))


def bind(sql, style):
    """Convert :name placeholders to 'duckdb' ($name) or 'psycopg' (%(name)s) style."""
    replacement = r'$\1' if style == 'duckdb' else r'%(\1)s'
    return _PLACEHOLDER.sub(replacement, sql)


def _plain(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    return value


class Backend:
    name = 'base'
    style = 'duckdb'

    def __init__(self):
        self._lock = threading.Lock()
        self._cache = OrderedDict()

    def _execute(self, sql, params):
        raise NotImplementedError

    def query(self, name, **values):
        """Run sql/<name>.sql with the given placeholder values."""
        sql = load_sql(name)
        needed = placeholders(sql)
        missing = needed - values.keys()
        if missing:
            raise ValueError(f'{name}.sql needs values for: {", ".join(sorted(missing))}')
        params = {k: values[k] for k in needed}
        return self._execute(bind(sql, self.style), params)

    def meta(self):
        zones = self.query('zones')
        span = self.query('date_range')[0]
        boroughs = sorted({z['borough'] for z in zones if z['borough']})
        return {'source': self.name, 'label': self.label, 'zones': zones, 'boroughs': boroughs,
                'date_min': span['first_date'], 'date_max': span['last_date']}

    def _cached(self, kind, filters, build):
        """Run build(values) once per distinct filter set; keep recent results."""
        values = {**DEFAULT_FILTERS, **{k: v for k, v in filters.items() if v is not None}}
        key = (kind,) + tuple(sorted((k, str(v)) for k, v in values.items()))
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return {**self._cache[key], 'cached': True}
        started = time.perf_counter()
        result = build(values)
        result['elapsed_ms'] = round((time.perf_counter() - started) * 1000)
        with self._lock:
            self._cache[key] = result
            while len(self._cache) > 24:
                self._cache.popitem(last=False)
        return {**result, 'cached': False}

    def stats(self, **filters):
        """Area-mode data: per (zone, service) metric sums and hourly counts."""
        return self._cached('stats', filters, lambda v: {
            'rows': self.query('zone_stats', **v),
            'hourly': self.query('hourly_counts', **v),
        })

    def top_trips(self, metric, sort_order, row_limit, services, **filters):
        """Top-trips mode: the N trips with the highest/lowest value of one measure."""
        if metric not in TOP_METRICS:
            raise ValueError(f'metric must be one of: {", ".join(TOP_METRICS)}')
        if sort_order not in ('top', 'bottom'):
            raise ValueError('sort_order must be top or bottom')
        filters = {k: v for k, v in filters.items() if k != 'point'}
        filters.update(metric=metric, sort_order=sort_order, row_limit=int(row_limit),
                       services=','.join(s for s in SERVICES if s in services))
        columns = ['trip_id', 'service', 'from_zone', 'to_zone', 'pickup_time', 'value']

        def build(v):
            result = self.query('top_trips', **v)
            return {
                'columns': columns,
                'rows': [[round(r[c], 4) if isinstance(r[c], float) else r[c] for c in columns]
                         for r in result],
                # Trips that matched the filters and had a value to rank by.
                'ranked_trips': int(result[0]['ranked_trips']) if result else 0,
            }
        return self._cached('top', filters, build)

    def percentiles(self, metric, within, min_trips, services, **filters):
        """Zone-percentile mode: each zone's average of one measure, ranked
        against the other zones with PERCENT_RANK / CUME_DIST / RANK / NTILE."""
        if metric not in PCT_METRICS:
            raise ValueError(f'metric must be one of: {", ".join(PCT_METRICS)}')
        if within not in ('city', 'borough'):
            raise ValueError('within must be city or borough')
        filters = dict(filters, metric=metric, within=within, min_trips=max(1, int(min_trips)),
                       services=','.join(s for s in SERVICES if s in services))
        columns = ['taxi_zone', 'zone_name', 'borough', 'trips', 'zone_average',
                   'percentile', 'cume_dist', 'rank_from_top', 'quartile', 'peers']

        def build(v):
            rows = self.query('zone_percentiles', **v)
            return {'columns': columns,
                    'rows': [{c: round(r[c], 4) if isinstance(r[c], float) else r[c] for c in columns}
                             for r in rows]}
        return self._cached('pct', filters, build)

    def flows(self, **filters):
        """Flow-mode data: per (from zone, to zone, service) trip counts.

        Rows are sent as compact arrays because there can be tens of
        thousands of zone pairs: [from, to, service, trips, s_total,
        n_total, s_minutes, n_minutes].
        """
        filters = {k: v for k, v in filters.items() if k != 'point'}
        columns = ['from_zone', 'to_zone', 'service', 'trips',
                   's_total', 'n_total', 's_minutes', 'n_minutes']
        return self._cached('flows', filters, lambda v: {
            'columns': columns,
            'rows': [[round(r[c], 2) if isinstance(r[c], float) else r[c] for c in columns]
                     for r in self.query('flows', **v)],
        })


class TestBackend(Backend):
    name = 'test'
    style = 'duckdb'

    def __init__(self, path):
        super().__init__()
        import duckdb
        self.path = Path(path)
        self.label = f'Test data ({self.path.name})'
        self._con = duckdb.connect(str(self.path), read_only=True)
        self._db_lock = threading.Lock()

    def _execute(self, sql, params):
        with self._db_lock:
            cur = self._con.cursor()
            try:
                cur.execute("SET TimeZone = 'America/New_York'")
                cur.execute(sql, params)
                names = [d[0] for d in cur.description]
                return [{n: _plain(v) for n, v in zip(names, row)} for row in cur.fetchall()]
            finally:
                cur.close()


class PostgresBackend(Backend):
    name = 'db'
    style = 'psycopg'

    def __init__(self):
        super().__init__()
        import psycopg
        from dotenv import load_dotenv
        load_dotenv(REPO / '.env')
        self.url = os.environ.get('DATABASE_URL')
        if not self.url:
            raise SystemExit('Set DATABASE_URL in .env or your environment.')
        self._psycopg = psycopg
        self.label = 'Live database (DATABASE_URL)'
        # Fail fast with a helpful message if the SSH tunnel is not up.
        try:
            self._execute('SELECT 1 AS ok', {})
        except psycopg.OperationalError as exc:
            raise SystemExit(f'Could not connect to DATABASE_URL: {exc}\n'
                             'Is your SSH tunnel running?') from None

    def _execute(self, sql, params):
        with self._psycopg.connect(self.url, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                # Read-only, like Projects/Project1/queries/run_queries.py: the app never writes.
                cur.execute('SET TRANSACTION READ ONLY')
                cur.execute("SET TIME ZONE 'America/New_York'")
                cur.execute(sql, params or None)
                names = [c.name for c in cur.description]
                return [{n: _plain(v) for n, v in zip(names, row)} for row in cur.fetchall()]

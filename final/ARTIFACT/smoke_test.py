"""Smoke test: checks that the app starts and every data route answers sensibly.

It runs the app in-process with Flask's test client, so it needs no free port
and opens no browser. Every SQL file in sql/ is run at least once.

From the repo root:
    uv run final/ARTIFACT/smoke_test.py                 # test data (builds it if missing)
    uv run --env-file .env final/ARTIFACT/smoke_test.py --source db   # real DB (SSH tunnel up)

Exit code 0 = all checks passed, 1 = at least one failed.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import app  # noqa: E402  (the Dash/Flask app; importing it does not start a server)
from data import PostgresBackend, TestBackend  # noqa: E402
from make_test_db import DEFAULT_PATH, build as build_test_db  # noqa: E402

failures = []


def check(name, ok, detail=''):
    print(f'  {"PASS" if ok else "FAIL"}  {name}' + (f'  ({detail})' if detail else ''))
    if not ok:
        failures.append(name)


def get_json(client, url):
    started = time.perf_counter()
    resp = client.get(url)
    ms = (time.perf_counter() - started) * 1000
    body = json.loads(resp.data) if resp.content_type.startswith('application/') else None
    return resp.status_code, body, ms


def main():
    parser = argparse.ArgumentParser(description='Smoke test for the NYC Trip Map app.')
    parser.add_argument('--source', choices=('test', 'db'), default='test')
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)  # keep our lines in order with the server's request log

    if args.source == 'test':
        if not DEFAULT_PATH.exists():
            print('Building test database (60,000 trips)...')
            for _ in build_test_db(DEFAULT_PATH, 60000):
                pass
        app.BACKEND = TestBackend(DEFAULT_PATH)
    else:
        app.BACKEND = PostgresBackend()
    print(f'Smoke test against: {app.BACKEND.label}\n')
    client = app.server.test_client()

    print('Page and Dash')
    for path in ('/', '/app.js', '/style.css'):
        resp = client.get(path)
        check(f'GET {path}', resp.status_code == 200, f'HTTP {resp.status_code}')
    page = client.get('/').get_data(as_text=True)
    check('page has the Dash entry point and the map', 'react-entry-point' in page and 'id="map"' in page)
    layout = client.get('/_dash-layout').get_data(as_text=True)
    check('Dash layout has every trip filter',
          all(f'"{i}"' in layout for i in ('services', 'pickupBorough', 'dropoffBorough',
                                           'dateStart', 'dateEnd', 'hourFrom', 'hourTo', 'days')))

    print('\nLookups (zones.sql, date_range.sql, shapefile)')
    status, meta, ms = get_json(client, '/api/meta')
    check('GET /api/meta', status == 200 and len(meta['zones']) >= 263 and meta['date_min'] <= meta['date_max'],
          f'{len(meta["zones"])} zones, {meta["date_min"]} to {meta["date_max"]}, {ms:.0f} ms' if status == 200 else f'HTTP {status}')
    status, geo, _ = get_json(client, '/api/zones.geojson')
    check('GET /api/zones.geojson', status == 200 and len(geo['features']) >= 260,
          f'{len(geo["features"])} zone shapes' if status == 200 else f'HTTP {status}')

    dates = f'start_date={meta["date_min"]}&end_date={meta["date_max"]}'
    services = 'services=yellow,green,fhv,hvfhv'

    print('\nArea stats (zone_stats.sql, hourly_counts.sql)')
    status, stats, ms = get_json(client, f'/api/stats?{dates}')
    trips = sum(r['trips'] for r in stats['rows']) if status == 200 else 0
    check('all trips', status == 200 and trips > 0 and len(stats['hourly']) > 0, f'{trips:,} trips, {ms:.0f} ms')
    status, sub, _ = get_json(client, f'/api/stats?{dates}&days=weekdays&pickup_borough=Manhattan&hour_from=7&hour_to=9')
    sub_trips = sum(r['trips'] for r in sub['rows']) if status == 200 else -1
    check('filters narrow the result', status == 200 and 0 <= sub_trips < trips, f'{sub_trips:,} weekday 7-9am Manhattan trips')

    print('\nTrip flows (flows.sql)')
    status, flows, ms = get_json(client, f'/api/flows?{dates}')
    check('zone-to-zone flows', status == 200 and len(flows['rows']) > 0, f'{len(flows["rows"]):,} rows, {ms:.0f} ms' if status == 200 else f'HTTP {status}')

    print('\nTop / bottom trips (top_trips.sql)')
    status, top, ms = get_json(client, f'/api/top?{dates}&{services}&metric=total&sort_order=top&row_limit=25')
    values = [r[5] for r in top['rows']] if status == 200 else []
    check('25 most expensive trips, highest first', status == 200 and len(values) == 25 and values == sorted(values, reverse=True),
          f'top value {values[0]:.2f}, {ms:.0f} ms' if values else f'HTTP {status}')

    print('\nZone percentiles (zone_percentiles.sql, window functions)')
    status, pct, ms = get_json(client, f'/api/percentiles?{dates}&{services}&metric=total&within=city&min_trips=10')
    rows = pct['rows'] if status == 200 else []
    ordered = sorted(rows, key=lambda r: r['zone_average'])
    check('PERCENT_RANK / CUME_DIST over all zones', bool(rows)
          and all(0 <= r['percentile'] <= 1 and 0 < r['cume_dist'] <= 1 for r in rows)
          and [r['percentile'] for r in ordered] == sorted(r['percentile'] for r in rows)
          and max(r['cume_dist'] for r in rows) == 1,
          f'{len(rows)} zones ranked, {ms:.0f} ms')
    check('RANK 1 is the highest average', bool(rows)
          and min(rows, key=lambda r: r['rank_from_top'])['zone_average'] == ordered[-1]['zone_average'])
    status, pctb, _ = get_json(client, f'/api/percentiles?{dates}&{services}&metric=miles&within=borough&min_trips=5&point=dropoff')
    boroughs = {r['borough'] for r in pctb['rows']} if status == 200 else set()
    firsts = {r['borough'] for r in pctb['rows'] if r['rank_from_top'] == 1} if status == 200 else set()
    check('PARTITION BY borough: each borough has its own #1', bool(boroughs) and boroughs == firsts,
          f'{len(boroughs)} boroughs')

    print('\nBad input is rejected')
    status, _, _ = get_json(client, '/api/stats?days=sometimes')
    check('invalid filter -> HTTP 400', status == 400, f'HTTP {status}')
    status, _, _ = get_json(client, '/api/percentiles?metric=nonsense')
    check('invalid measure -> HTTP 400', status == 400, f'HTTP {status}')

    print()
    if failures:
        print(f'{len(failures)} check(s) FAILED: {", ".join(failures)}')
        sys.exit(1)
    print('All checks passed.')


if __name__ == '__main__':
    main()

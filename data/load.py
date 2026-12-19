"""Load NYC TLC trip records into your own PostgreSQL database.

The trip files are read straight from their URLs, so nothing has to be
downloaded by hand. The list of files is in taxi_data/sources.txt
(April 2024 yellow, green, FHV and high-volume FHV by default); edit it, or
pass --month / --url, to load other data.

Run from the repo root (where .env holds DATABASE_URL):

    uv run --env-file .env data/load.py --reset                # files in sources.txt
    uv run --env-file .env data/load.py --reset --month 2024-05
    uv run --env-file .env data/load.py --reset --sample       # small local test files
    uv run --env-file .env data/load.py --reset --row-cap 50000

WARNING: --reset drops and rebuilds the project's tables (schema.sql).

How a file is read:
  * URL, --fetch stream (default): DuckDB reads the parquet file over HTTP in
    batches, so it is never saved to disk. With --row-cap only the rows needed
    are fetched.
  * URL, --fetch download: the file is downloaded to a temporary folder (3
    tries, waiting longer after each failure), loaded, then deleted. This is
    also the fallback when streaming cannot start.
  * Local .parquet or .csv path: read from disk.

Requires: psycopg, pandas, pyarrow, duckdb, python-dotenv (all in pyproject.toml).
"""
import argparse
import os
import re
import shutil
import tempfile
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent          # data/
REPO = ROOT.parent                              # repo root
SCHEMA = ROOT / 'schema.sql'                    # the tables --reset creates
TAXI_DATA = ROOT / 'taxi_data'
SOURCE = TAXI_DATA / 'source'                   # lookup tables and zone shapefile
SOURCES_FILE = TAXI_DATA / 'sources.txt'        # trip-file URLs to load
SAMPLE_DIR = ROOT / 'sample_data'

TLC_BASE = 'https://d37ci6vzurychx.cloudfront.net'
TRIP_URL = TLC_BASE + '/trip-data/{service}_tripdata_{month}.parquet'
ZONE_LOOKUP_URL = TLC_BASE + '/misc/taxi_zone_lookup.csv'
SERVICES = ('yellow', 'green', 'fhv', 'fhvhv')
# Internal names used by the loader (the high-volume file is 'hv').
KIND = {'yellow': 'yellow', 'green': 'green', 'fhv': 'fhv', 'fhvhv': 'hv'}

# Load every Nth row of the high-volume (fhvhv) data. Set to 1 for all rows.
HV_ROW_STEP = 10
VENDORS = {1:'Creative Mobile Technologies, LLC',2:'Curb Mobility, LLC',
           6:'Myle Technologies Inc',7:'Helix'}
PAYMENTS = {0:'Flex Fare trip',1:'Credit card',2:'Cash',3:'No charge',
            4:'Dispute',5:'Unknown',6:'Voided trip'}
RATES = {1:'Standard rate',2:'JFK',3:'Newark',4:'Nassau or Westchester',
         5:'Negotiated fare',6:'Group ride',99:'Null/unknown'}
FLAGS = ['store_and_fwd_flag','shared_request_flag','shared_match_flag',
         'access_a_ride_flag','wav_request_flag','wav_match_flag']
# Column names that differ between TLC files or years, mapped to one spelling.
ALIASES = {
    'pulocation': 'PULocationID', 'pulocationid': 'PULocationID',
    'dolocation': 'DOLocationID', 'dolocationid': 'DOLocationID',
    'dropoff_datetime': 'dropoff_datetime',
    'affiliated_base_number': 'Affiliated_base_num',
    'airport_fee': 'airport_fee',
}


# ---- Which files to load ----------------------------------------------------
def service_of(location):
    """yellow / green / fhv / fhvhv from a TLC file name such as
    yellow_tripdata_2024-04.parquet (fhvhv is checked before fhv)."""
    name = re.split(r'[/\\]', location.split('?')[0])[-1].lower()
    for service in ('fhvhv', 'fhv', 'yellow', 'green'):
        if name.startswith(service) or f'_{service}' in name:
            return service
    raise ValueError(f'Cannot tell the service from {location!r}; '
                     f'start its line in sources.txt with one of: {", ".join(SERVICES)}')


def read_sources(path):
    """(service, location) pairs from a sources file: one URL or path per line,
    optionally preceded by the service name. Blank lines and # comments are skipped."""
    pairs = []
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) == 2 and parts[0].lower() in SERVICES:
            pairs.append((parts[0].lower(), parts[1]))
        else:
            pairs.append((service_of(parts[-1]), parts[-1]))
    return pairs


def choose_sources(args):
    if args.sample:
        files = sorted(SAMPLE_DIR.glob('*_sample.csv'))
        if not files:
            raise SystemExit(f'No *_sample.csv files in {SAMPLE_DIR}')
        pairs = [(service_of(f.name), str(f)) for f in files]
    elif args.url or args.month:
        pairs = [(service_of(u), u) for u in args.url]
        pairs += [(s, TRIP_URL.format(service=s, month=m)) for m in args.month for s in SERVICES]
    else:
        pairs = read_sources(args.sources)
        pairs = [(s, loc if is_url(loc) else str(local_path(loc, Path(args.sources).resolve().parent)))
                 for s, loc in pairs]
    if args.services:
        wanted = {s.strip().lower() for s in args.services.split(',')}
        pairs = [(s, loc) for s, loc in pairs if s in wanted]
    if not pairs:
        raise SystemExit('Nothing to load: the source list is empty.')
    return pairs


def is_url(location):
    return location.lower().startswith(('http://', 'https://', 's3://'))


def local_path(location, sources_dir=TAXI_DATA):
    path = Path(location)
    if not path.is_absolute():
        # Relative paths are read from the folder of the sources file, then the repo root.
        for base in (sources_dir, REPO, Path.cwd()):
            if (base / path).exists():
                return base / path
    if not path.exists():
        raise FileNotFoundError(f'{location} not found')
    return path


# ---- Reading trip files in batches -------------------------------------------
def download(url, folder, tries=3):
    """Download url into folder, retrying with a growing wait. Returns the path."""
    target = Path(folder) / url.split('?')[0].rsplit('/', 1)[-1]
    for attempt in range(1, tries + 1):
        try:
            print(f'  Downloading {url} (try {attempt}/{tries})', flush=True)
            request = urllib.request.Request(url, headers={'User-Agent': 'cop5725-taxi-loader'})
            with urllib.request.urlopen(request, timeout=60) as response, open(target, 'wb') as out:
                shutil.copyfileobj(response, out, length=1 << 20)
            return target
        except OSError as exc:
            if attempt == tries:
                raise
            wait = 5 * 2 ** (attempt - 1)
            print(f'  Download failed ({exc}); retrying in {wait}s', flush=True)
            time.sleep(wait)


def file_batches(path, batch_size, limit):
    """Record batches from a local .parquet or .csv file, at most `limit` rows."""
    if path.suffix.lower() == '.csv':
        reader = pacsv.open_csv(path, read_options=pacsv.ReadOptions(block_size=1 << 24))
    else:
        reader = pq.ParquetFile(path).iter_batches(batch_size=batch_size)
    taken = 0
    for batch in reader:
        if limit is not None and taken + batch.num_rows > limit:
            batch = batch.slice(0, limit - taken)
        if batch.num_rows:
            yield batch
        taken += batch.num_rows
        if limit is not None and taken >= limit:
            return


def stream_batches(url, batch_size, limit):
    """Record batches read over HTTP by DuckDB's httpfs extension (no file saved)."""
    import duckdb
    con = duckdb.connect()
    try:
        con.execute('INSTALL httpfs; LOAD httpfs;')
        quoted = url.replace("'", "''")
        sql = f"SELECT * FROM read_parquet('{quoted}')" + (f' LIMIT {int(limit)}' if limit is not None else '')
        relation = con.sql(sql)
        # The method's name changed between DuckDB versions.
        reader = (relation.to_arrow_reader(batch_size) if hasattr(relation, 'to_arrow_reader')
                  else relation.fetch_record_batch(batch_size))
        for batch in reader:
            yield batch
    finally:
        con.close()


def open_batches(location, batch_size, limit, fetch, tmpdir):
    """Batches from a URL or a local file. Streaming URLs falls back to downloading
    when it cannot start (e.g. the DuckDB httpfs extension is unavailable)."""
    if not is_url(location):
        yield from file_batches(local_path(location), batch_size, limit)
        return
    if fetch == 'stream':
        stream = stream_batches(location, batch_size, limit)
        try:
            first = next(stream, None)
        except Exception as exc:  # could not start streaming: download instead
            print(f'  Streaming unavailable ({type(exc).__name__}: {exc}); downloading instead', flush=True)
        else:
            if first is not None:
                yield first
            yield from stream
            return
    path = download(location, tmpdir)
    try:
        yield from file_batches(path, batch_size, limit)
    finally:
        path.unlink(missing_ok=True)


# ---- Writing to PostgreSQL ---------------------------------------------------
def clean(value):
    if value is None or pd.isna(value):
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and not value.strip():
        return None  # empty text in CSV files means missing
    return value


def copy_rows(cur, table, columns, rows):
    statement = psycopg.sql.SQL('COPY {} ({}) FROM STDIN').format(
        psycopg.sql.Identifier(table.lower()),
        psycopg.sql.SQL(',').join(psycopg.sql.Identifier(c) for c in columns))
    with cur.copy(statement) as writer:
        for row in rows:
            writer.write_row(tuple(clean(v) for v in row))


def read_lookup_csv(name, url=None):
    """A lookup CSV from data/taxi_data/source/, or from url when it is missing."""
    path = SOURCE / name
    if path.exists():
        return pd.read_csv(path, dtype=str if 'license' in name else None)
    if url:
        print(f'  {path} missing; reading {url}', flush=True)
        return pd.read_csv(url)
    raise FileNotFoundError(f'Missing {path}')


def load_lookups(cur):
    zones = read_lookup_csv('taxi_zone_lookup.csv', ZONE_LOOKUP_URL)
    copy_rows(cur,'Taxi_Zone',['taxi_zone','zone_name','area_name','borough'],
              zones[['LocationID','Zone','service_zone','Borough']].itertuples(index=False,name=None))
    licenses = read_lookup_csv('license_lookup.csv')
    licenses.columns = [c.strip().replace('Licence','License') for c in licenses.columns]
    cols = ['License Number','High Volume License Number','Base Name','App Company Affiliation']
    licenses = licenses[cols].apply(lambda s: s.str.strip()).drop_duplicates()
    # A base can appear more than once; keep its first row instead of stopping.
    bases = licenses.dropna(subset=['License Number']).drop_duplicates('License Number')
    copy_rows(cur,'Licence_Number',['licence_number','business'],
              bases[['License Number','Base Name']].itertuples(index=False,name=None))
    hv = licenses[['High Volume License Number','App Company Affiliation']].dropna()
    hv = hv.drop_duplicates('High Volume License Number')
    copy_rows(cur,'Hv_Licence',['hv_licence_number','app_business'],
              hv.itertuples(index=False,name=None))
    for table, columns, data in (
        ('Vendor',['vendor_id','vendor_name'],VENDORS),
        ('Payment_Type',['payment_code','payment_type'],PAYMENTS),
        ('Rate_Code',['rate_code_id','rate_code_type'],RATES),
        ('Trip_Type',['trip_type_id','trip_type'],{1:'Street Hail',2:'Dispatch'})):
        copy_rows(cur,table,columns,data.items())
    copy_rows(cur,'Flag',['flag_type','flag','description'],
              ((kind,flag,label) for kind in FLAGS for flag,label in [('Y','Yes'),('N','No')]))
    return {
        'zones': set(zones.LocationID),
        'licenses': set(bases['License Number']),
        'hv': set(hv['High Volume License Number']),
        'Vendor': set(VENDORS), 'Payment_Type': set(PAYMENTS), 'Rate_Code': set(RATES),
    }


def add_unknown_codes(cur, frame, kind, known):
    """Other months can use codes this script does not list (a new vendor, say).
    Add them to their lookup table as 'Unknown (code N)' instead of failing."""
    if kind not in ('yellow','green'):
        return
    for col, table, columns in [('VendorID','Vendor',['vendor_id','vendor_name']),
                                ('payment_type','Payment_Type',['payment_code','payment_type']),
                                ('RatecodeID','Rate_Code',['rate_code_id','rate_code_type'])]:
        new = {int(v) for v in frame[col].dropna()} - known[table]
        if new:
            print(f'  Adding unknown {col} codes to {table}: {sorted(new)}', flush=True)
            copy_rows(cur, table, columns, ((code, f'Unknown (code {code})') for code in sorted(new)))
            known[table].update(new)


def validate(frame, kind, zones):
    pickup = 'tpep_pickup_datetime' if kind=='yellow' else 'lpep_pickup_datetime' if kind=='green' else 'pickup_datetime'
    dropoff = 'tpep_dropoff_datetime' if kind=='yellow' else 'lpep_dropoff_datetime' if kind=='green' else 'dropoff_datetime'
    required = ['PULocationID','DOLocationID',pickup,dropoff]
    if kind in ('yellow','green'):
        required += ['VendorID','payment_type','RatecodeID','passenger_count','trip_distance','store_and_fwd_flag']
    else:
        required += ['dispatching_base_num']
    if kind=='hv':
        required += ['hvfhs_license_num','base_passenger_fare','bcf','driver_pay','tolls','tips']
    missing = set(required)-set(frame.columns)
    if missing:
        raise ValueError(f'{kind}: missing columns {sorted(missing)}; columns are {list(frame.columns)}')
    for col in ('PULocationID','DOLocationID'):
        bad = set(frame[col].dropna())-zones
        if bad:
            raise ValueError(f'{kind}: unknown zone IDs in {col}: {sorted(bad)}')
    if kind=='green' and 'trip_type' in frame and not set(frame['trip_type'].dropna()).issubset({1,2}):
        raise ValueError('Invalid green trip_type')
    return pickup, dropoff


def load_batch(cur, frame, kind, offset, known):
    pickup, dropoff = validate(frame,kind,known['zones'])
    add_unknown_codes(cur, frame, kind, known)
    records = frame.to_dict('records')
    rows = list(enumerate(records,start=offset))
    def val(r,key): return clean(r.get(key))
    def flag(r,key):
        value = val(r,key)
        if value is None: return None
        if key=='SR_Flag' and value in (0,1): return 'Y' if value==1 else 'N'
        value = str(value).strip().upper()
        if value not in ('Y','N'): raise ValueError(f'Invalid {key}: {value!r}')
        return value
    copy_rows(cur,'Trip',['trip_id','is_for_hire'],
              ((i, kind in ('hv','fhv')) for i,_ in rows))
    if kind in ('yellow','green'):
        copy_rows(cur,'Taxi_Trip',['trip_id','trip_type','passenger_cnt','distance','flag','vendor_id','service'],
                  ((i,val(r,'trip_type') if kind=='green' else None,val(r,'passenger_count'),
                    val(r,'trip_distance'),flag(r,'store_and_fwd_flag'),val(r,'VendorID'),kind) for i,r in rows))
        copy_rows(cur,'Payment',['trip_id','payment_type','rate_code_id'],
                  ((i,val(r,'payment_type'),val(r,'RatecodeID')) for i,r in rows))
        fields = ['total_amount','mta_tax','tip_amount','fare_amount','tolls_amount',
                  'congestion_surcharge','improvement_surcharge','airport_fee','extra','ehail_fee','cbd_congestion_fee']
        copy_rows(cur,'Price',['trip_id']+fields,((i,*(val(r,k) for k in fields)) for i,r in rows))
    else:
        hv_ids = {val(r,'hvfhs_license_num') for _,r in rows if kind=='hv'}-{None}
        new_hv = hv_ids - known['hv']
        if new_hv:
            copy_rows(cur,'Hv_Licence',['hv_licence_number'],((hv_id,) for hv_id in sorted(new_hv)))
            known['hv'].update(new_hv)
        bases = {val(r,'dispatching_base_num') for _,r in rows}-{None}
        unknown = bases-known['licenses']
        if unknown:
            copy_rows(cur,'Licence_Number',['licence_number'],((b,) for b in sorted(unknown)))
            known['licenses'].update(unknown)
        fields = ['trip_id','high_volume','hv_licence_number','dispatching_base_num',
                  'originating_base_num','affiliated_base_num','request_time','on_scene_time','trip_miles','trip_time']+FLAGS[1:]
        def hire_rows():
            for i,r in rows:
                yield (i,kind=='hv',val(r,'hvfhs_license_num'),val(r,'dispatching_base_num'),
                       val(r,'originating_base_num'),val(r,'Affiliated_base_num'),
                       val(r,'request_datetime'),val(r,'on_scene_datetime'),val(r,'trip_miles'),val(r,'trip_time'),
                       flag(r,'shared_request_flag'),flag(r,'shared_match_flag') if kind=='hv' else flag(r,'SR_Flag'),
                       flag(r,'access_a_ride_flag'),flag(r,'wav_request_flag'),flag(r,'wav_match_flag'))
        copy_rows(cur,'For_Hire_Trip',fields,hire_rows())
        if kind=='hv':
            fields = ['base_passenger_fare','black_car_fund','driver_pay','tolls_amount','tip_amount',
                      'sales_tax','congestion_surcharge','airport_fee','cbd_congestion_fee']
            keys = ['base_passenger_fare','bcf','driver_pay','tolls','tips','sales_tax',
                    'congestion_surcharge','airport_fee','cbd_congestion_fee']
            copy_rows(cur,'Price',['trip_id']+fields,((i,*(val(r,k) for k in keys)) for i,r in rows))
    def points():
        for i,r in rows:
            for label,zone,time_col in [('Pickup','PULocationID',pickup),('Dropoff','DOLocationID',dropoff)]:
                yield i,label,val(r,zone),val(r,time_col)
    copy_rows(cur,'Trip_Point',['trip_id','trip_type','taxi_zone','trip_time'],points())


def normalise_columns(frame):
    """One spelling for columns that vary between files (PUlocationID, Airport_fee, ...)."""
    return frame.rename(columns={name: ALIASES.get(str(name).strip().lower(), str(name).strip())
                                 for name in frame.columns})


def env_int(name):
    value = os.environ.get(name, '').strip()
    return int(value) if value else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--reset',action='store_true',help='Explicitly allow DROP TABLE and rebuild')
    src = parser.add_argument_group('what to load (default: every line of sources.txt)')
    src.add_argument('--sources',type=Path,default=SOURCES_FILE,help='file listing URLs or paths, one per line')
    src.add_argument('--month',action='append',default=[],metavar='YYYY-MM',
                     help='load the four TLC files for this month from their URLs (repeatable)')
    src.add_argument('--url',action='append',default=[],help='load this URL or local file (repeatable)')
    src.add_argument('--sample',action='store_true',help='load the small CSV samples in data/sample_data/')
    src.add_argument('--services',help='only these services, e.g. yellow,green (from yellow, green, fhv, fhvhv)')
    parser.add_argument('--row-cap',type=int,default=env_int('ROW_CAP'),
                        help='load at most this many trips per file (default: ROW_CAP from .env, else no cap)')
    parser.add_argument('--hv-step',type=int,default=HV_ROW_STEP,
                        help=f'keep every Nth high-volume FHV trip (default {HV_ROW_STEP}; 1 = all)')
    parser.add_argument('--fetch',choices=('stream','download'),default='stream',
                        help='stream URLs with DuckDB (default) or download each to a temporary file first')
    parser.add_argument('--batch-size',type=int,default=25000)
    args = parser.parse_args()
    if not args.reset:
        parser.error('This rebuild loader requires --reset; it deletes existing project tables.')
    if args.batch_size<1 or args.hv_step<1: parser.error('--batch-size and --hv-step must be positive')
    if args.row_cap is not None and args.row_cap<1: parser.error('--row-cap must be positive')
    load_dotenv(REPO / '.env')
    url = os.environ.get('DATABASE_URL')
    if not url: parser.error('Set DATABASE_URL in .env (repo root) or your environment')
    sources = choose_sources(args)
    print('Files to load:', *(f'  {s:<6} {loc}' for s, loc in sources), sep='\n', flush=True)
    if args.row_cap:
        print(f'Row cap: {args.row_cap:,} trips per file', flush=True)

    started = time.perf_counter()
    try:
        with psycopg.connect(url,connect_timeout=10) as conn, tempfile.TemporaryDirectory() as tmpdir:
            with conn.cursor() as cur:
                # TLC times are New York local times without a zone.
                cur.execute("SET TIME ZONE 'America/New_York'")
                cur.execute(SCHEMA.read_text(encoding='utf-8'))
                known = load_lookups(cur)
                offset = 0
                for service, location in sources:
                    kind = KIND[service]
                    step = args.hv_step if kind == 'hv' else 1
                    limit = args.row_cap * step if args.row_cap else None
                    print(f'Loading {service}: {location}', flush=True)
                    loaded = 0
                    for batch in open_batches(location, args.batch_size * step, limit, args.fetch, tmpdir):
                        frame = normalise_columns(batch.to_pandas())
                        if step > 1:
                            frame = frame.iloc[::step].reset_index(drop=True)
                        load_batch(cur,frame,kind,offset,known)
                        offset += len(frame)
                        loaded += len(frame)
                        print(f'  {loaded:,} trips from this file, {offset:,} in total',flush=True)
                print('All rows written:',flush=True)
                for table in ('Trip','Taxi_Trip','For_Hire_Trip','Trip_Point','Price','Payment'):
                    count = cur.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                    print(f'  {table:<14} {count:>12,} rows')
                print('Committing transaction...',flush=True)
        print(f'Committed successfully in {time.perf_counter()-started:,.0f}s.')
    except psycopg.OperationalError as exc:
        raise SystemExit(f'Database connection/server failure: {exc}\n'
                         'Check DATABASE_URL in .env and that the server (or SSH tunnel) is running.') from None


if __name__=='__main__':
    main()

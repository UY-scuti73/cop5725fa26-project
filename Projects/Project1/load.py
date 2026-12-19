"""TLC loader. Requires psycopg, pandas, pyarrow, python-dotenv.
Run (from the repo root): uv run --env-file .env Projects/Project1/load.py --reset

This is the Project 1-3 loader, kept as submitted apart from its paths: it reads
parquet files you downloaded into data/taxi_data/source/. The current loader,
which fetches the files from their URLs, is data/load.py.
WARNING: --reset drops and rebuilds the project's tables.
The corrected schema is embedded here; the old schema.sql is not executed.
"""
import argparse
import os
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]  # Projects/Project1/ -> repo root
# Load every Nth row of the high-volume (fhvhv) data. Set to 1 for all rows.
HV_ROW_STEP = 10
FILES = {
 'fhv': ('fhv_tripdata_2024-04.parquet',),
 'hv': ('fhvhv_tripdata_2024-04.parquet',),
 'yellow': ('taxi_yellow-04.parquet', 'yellow_tripdata_2024-04.parquet'),
 'green': ('green_tripdata_2024-04.parquet',),
}
VENDORS = {1:'Creative Mobile Technologies, LLC',2:'Curb Mobility, LLC',
           6:'Myle Technologies Inc',7:'Helix'}
PAYMENTS = {0:'Flex Fare trip',1:'Credit card',2:'Cash',3:'No charge',
            4:'Dispute',5:'Unknown',6:'Voided trip'}
RATES = {1:'Standard rate',2:'JFK',3:'Newark',4:'Nassau or Westchester',
         5:'Negotiated fare',6:'Group ride',99:'Null/unknown'}
FLAGS = ['store_and_fwd_flag','shared_request_flag','shared_match_flag',
         'access_a_ride_flag','wav_request_flag','wav_match_flag']

def clean(value):
    if value is None or pd.isna(value):
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value

def copy_rows(cur, table, columns, rows):
    statement = psycopg.sql.SQL('COPY {} ({}) FROM STDIN').format(
        psycopg.sql.Identifier(table.lower()),
        psycopg.sql.SQL(',').join(psycopg.sql.Identifier(c) for c in columns))
    single = len(columns) == 1
    with cur.copy(statement) as writer:
        for row in rows:
            values = tuple(clean(v) for v in row)
            if single and len(values) == 1 and not isinstance(row, tuple):
                # Guard against a bare string being iterated as characters.
                values = (row[0],) if hasattr(row, '__getitem__') and not isinstance(row, str) else (row,)
            writer.write_row(values)

def locate(names):
    for folder in ('data/taxi_data/source','data/raw'):
        for name in names:
            path = REPO / folder / name
            if path.exists():
                return path
    raise FileNotFoundError(f'Missing {names}; searched data/taxi_data/source and data/raw')

def load_lookups(cur):
    zones = pd.read_csv(locate(('taxi_zone_lookup.csv',)))
    copy_rows(cur,'Taxi_Zone',['taxi_zone','zone_name','area_name','borough'],
              zones[['LocationID','Zone','service_zone','Borough']].itertuples(index=False,name=None))
    licenses = pd.read_csv(locate(('license_lookup.csv','licence_lookup.csv','high_volume_licenses.csv')),dtype=str)
    licenses.columns = [c.strip().replace('Licence','License') for c in licenses.columns]
    cols = ['License Number','High Volume License Number','Base Name','App Company Affiliation']
    licenses = licenses[cols].drop_duplicates()
    if licenses['License Number'].duplicated().any():
        raise ValueError('Conflicting duplicate base licenses in lookup CSV')
    copy_rows(cur,'Licence_Number',['licence_number','business'],
              licenses[['License Number','Base Name']].itertuples(index=False,name=None))
    hv = licenses[['High Volume License Number','App Company Affiliation']].drop_duplicates()
    if hv['High Volume License Number'].duplicated().any():
        raise ValueError('Conflicting HV licence app affiliations in lookup CSV')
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
    return (set(zones.LocationID), set(licenses['License Number']),
            set(licenses['High Volume License Number']))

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
        raise ValueError(f'{kind}: missing columns {sorted(missing)}')
    for col in ('PULocationID','DOLocationID'):
        bad = set(frame[col].dropna())-zones
        if bad:
            raise ValueError(f'{kind}: unknown zone IDs in {col}: {sorted(bad)}')
    if kind in ('yellow','green'):
        for col, allowed in [('VendorID',VENDORS),('payment_type',PAYMENTS),('RatecodeID',RATES)]:
            bad = set(frame[col].dropna())-set(allowed)
            if bad:
                raise ValueError(f'{kind}: unknown {col} values: {sorted(bad)}')
        if kind=='green' and not set(frame['trip_type'].dropna()).issubset({1,2}):
            raise ValueError('Invalid green trip_type')
    return pickup, dropoff

def load_batch(cur, frame, kind, offset, zones, known_licenses, known_hv):
    pickup, dropoff = validate(frame,kind,zones)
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
        keys = [ 'Airport_fee' if k=='airport_fee' and kind=='yellow' and 'Airport_fee' in frame.columns else k for k in fields]
        copy_rows(cur,'Price',['trip_id']+fields,((i,*(val(r,k) for k in keys)) for i,r in rows))
    else:
        hv_ids = {val(r,'hvfhs_license_num') for _,r in rows if kind=='hv'}-{None}
        new_hv = hv_ids - known_hv
        if new_hv:
            copy_rows(cur,'Hv_Licence',['hv_licence_number'],((hv_id,) for hv_id in sorted(new_hv)))
            known_hv.update(new_hv)
        bases = {val(r,'dispatching_base_num') for _,r in rows}-{None}
        unknown = bases-known_licenses
        if unknown:
            copy_rows(cur,'Licence_Number',['licence_number'],((b,) for b in sorted(unknown)))
            known_licenses.update(unknown)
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
            for label,zone,time in [('Pickup','PULocationID',pickup),('Dropoff','DOLocationID',dropoff)]:
                yield i,label,val(r,zone),val(r,time)
    copy_rows(cur,'Trip_Point',['trip_id','trip_type','taxi_zone','trip_time'],points())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reset',action='store_true',help='Explicitly allow DROP TABLE and rebuild')
    parser.add_argument('--batch-size',type=int,default=25000)
    args = parser.parse_args()
    if not args.reset:
        parser.error('This rebuild loader requires --reset; it deletes existing project tables.')
    if args.batch_size<1: parser.error('--batch-size must be positive')
    load_dotenv(REPO / '.env')
    url = os.environ.get('DATABASE_URL')
    if not url: parser.error('Set DATABASE_URL in .env or your environment')
    paths = {kind:locate(names) for kind,names in FILES.items()}
    try:
        with psycopg.connect(url,connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute("SET TIME ZONE 'America/New_York'")
                cur.execute((ROOT / "schema.sql").read_text())
                zones, licenses, known_hv = load_lookups(cur)
                offset = 0
                for kind,path in paths.items():
                    print(f'Loading {kind}: {path.name}',flush=True)
                    if not isinstance(HV_ROW_STEP, int) or HV_ROW_STEP < 1:
                        raise ValueError('HV_ROW_STEP must be a positive integer')
                    read_size = args.batch_size * HV_ROW_STEP if kind == 'hv' else args.batch_size
                    for batch in pq.ParquetFile(path).iter_batches(batch_size=read_size):
                        frame = batch.to_pandas()
                        if kind == 'fhv':
                            aliases = {
                                'pulocation': 'PULocationID',
                                'pulocationid': 'PULocationID',
                                'dolocation': 'DOLocationID',
                                'dolocationid': 'DOLocationID',
                                'dropoff_datetime': 'dropoff_datetime',
                            }
                            frame = frame.rename(columns={
                                name: aliases.get(str(name).strip().lower(), str(name).strip())
                                for name in frame.columns
                            })
                            missing_locations = {'PULocationID', 'DOLocationID'} - set(frame.columns)
                            if missing_locations:
                                raise ValueError(
                                    f'FHV file {path}: missing {sorted(missing_locations)}; '
                                    f'actual columns: {list(frame.columns)}'
                                )
                        if kind == 'hv' and HV_ROW_STEP > 1:
                            frame = frame.iloc[::HV_ROW_STEP].reset_index(drop=True)
                        load_batch(cur,frame,kind,offset,zones,licenses,known_hv)
                        offset += len(frame)
                        print(f'  Total trips written: {offset:,}',flush=True)
                print('All rows written; committing transaction...',flush=True)
        print('Committed successfully.')
    except psycopg.OperationalError as exc:
        raise SystemExit(f'Database connection/server failure: {exc}\nCheck port 15432, your Docker mapping or SSH tunnel, and server logs.') from None

if __name__=='__main__':
    main()

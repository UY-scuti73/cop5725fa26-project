"""Build the local DuckDB test database that follows data/sample_data/schema.sql.

The tables are created by running the project's schema.sql (minus its
Postgres-only multi-table DROP), then filled with synthetic April 2024 trips
for all four services. Columns are populated the same way load.py fills the
real database, so the map app can run identical queries against both:

  * yellow / green -> Taxi_Trip, Payment, Price (total_amount, fare_amount, ...)
  * hvfhv          -> For_Hire_Trip (high_volume = true), Price (base_passenger_fare, ...)
  * fhv            -> For_Hire_Trip (high_volume = false), no Price row
  * Taxi_Zone latitude/longitude and Taxi_Trip.duration stay NULL (as in
    the real data); durations come from the Trip_Point timestamps.

Run (from the repo root): uv run Artifact/make_test_db.py [--trips 60000] [--seed 42]
"""
import argparse
import math
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from geo import zone_centroids

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent  # Artifact/ -> repo root
SAMPLE_DATA = REPO / 'data' / 'sample_data'
SCHEMA = SAMPLE_DATA / 'schema.sql'
ZONE_LOOKUP = REPO / 'data' / 'taxi_data' / 'source' / 'taxi_zone_lookup.csv'
DEFAULT_PATH = SAMPLE_DATA / 'taxi_test.duckdb'

VENDORS = {1: 'Creative Mobile Technologies, LLC', 2: 'Curb Mobility, LLC',
           6: 'Myle Technologies Inc', 7: 'Helix'}
PAYMENTS = {0: 'Flex Fare trip', 1: 'Credit card', 2: 'Cash', 3: 'No charge',
            4: 'Dispute', 5: 'Unknown', 6: 'Voided trip'}
RATES = {1: 'Standard rate', 2: 'JFK', 3: 'Newark', 4: 'Nassau or Westchester',
         5: 'Negotiated fare', 6: 'Group ride', 99: 'Null/unknown'}
TRIP_TYPES = {1: 'Street Hail', 2: 'Dispatch'}
FLAGS = ['store_and_fwd_flag', 'shared_request_flag', 'shared_match_flag',
         'access_a_ride_flag', 'wav_request_flag', 'wav_match_flag']
HV_LICENCES = {'HV0003': 'Uber', 'HV0005': 'Lyft'}
BASES = {'B03404': 'UBER USA, LLC', 'B03406': 'LYFT, INC.',
         'B00111': 'TEST CAR SERVICE ONE', 'B00222': 'TEST CAR SERVICE TWO',
         'B00333': 'TEST LIVERY BASE', 'B00444': 'TEST BLACK CAR BASE'}

SERVICE_MIX = {'hvfhv': 0.55, 'yellow': 0.28, 'fhv': 0.11, 'green': 0.06}
AIRPORTS = {1: 'EWR', 132: 'JFK', 138: 'LGA'}
UPPER_MANHATTAN = {24, 41, 42, 74, 75, 116, 120, 127, 128, 152, 153, 166, 243, 244}
# Relative pickup demand by hour of day (0-23).
HOUR_WEIGHTS = np.array([3, 2, 1.4, 1, 1, 1.4, 2.8, 4.5, 5.5, 5.2, 5, 5.2,
                         5.5, 5.6, 6, 6.6, 6.8, 7.2, 7.5, 7, 6.5, 6.2, 5.6, 4.4])


def load_schema(con):
    """Run schema.sql, dropping its Postgres-only multi-table DROP statement."""
    sql = SCHEMA.read_text(encoding='utf-8')
    sql = re.sub(r'DROP\s+TABLE.*?;', '', sql, flags=re.S | re.I)
    con.execute(sql)


def zone_table():
    zones = pd.read_csv(ZONE_LOOKUP)
    return pd.DataFrame({
        'taxi_zone': zones['LocationID'],
        'zone_name': zones['Zone'],
        'area_name': zones['service_zone'],
        'borough': zones['Borough'],
        'latitude': None,
        'longitude': None,
    })


def pickup_weights(zones, service):
    """Relative pickup demand per zone for one service type."""
    weights = []
    for zone, borough in zip(zones['taxi_zone'], zones['borough']):
        if zone in (264, 265):
            w = 0.05
        elif zone == 1:
            w = 0.05 if service != 'hvfhv' else 0.4
        elif zone in AIRPORTS:
            w = {'yellow': 22, 'green': 0.5, 'hvfhv': 12, 'fhv': 3}[service]
        elif service == 'yellow':
            w = {'Manhattan': 9}.get(borough, 0.35) if zone not in UPPER_MANHATTAN else 1.2
        elif service == 'green':
            w = 3.0 if zone in UPPER_MANHATTAN or borough in ('Bronx', 'Brooklyn', 'Queens') else 0.15
        elif service == 'hvfhv':
            w = {'Manhattan': 4, 'Brooklyn': 3, 'Queens': 2.4, 'Bronx': 2.4,
                 'Staten Island': 0.8}.get(borough, 0.2)
        else:  # fhv
            w = {'Bronx': 2.5, 'Brooklyn': 2.5, 'Queens': 2.2, 'Manhattan': 0.8,
                 'Staten Island': 1.2}.get(borough, 0.2)
        weights.append(w)
    weights = np.array(weights, dtype=float)
    return weights / weights.sum()


def build_trips(n, rng):
    zones = zone_table()
    zone_ids = zones['taxi_zone'].to_numpy()
    borough = dict(zip(zones['taxi_zone'], zones['borough']))
    centroids = zone_centroids()
    xy = np.array([centroids.get(z, (np.nan, np.nan)) for z in zone_ids])
    # Straight-line distance between zone centroids in miles.
    dist = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1]) / 5280

    services = rng.choice(list(SERVICE_MIX), size=n, p=list(SERVICE_MIX.values()))
    pu = np.empty(n, dtype=int)
    do = np.empty(n, dtype=int)
    for service in SERVICE_MIX:
        idx = np.flatnonzero(services == service)
        p = pickup_weights(zones, service)
        pu_idx = rng.choice(len(zone_ids), size=len(idx), p=p)
        pu[idx] = pu_idx
        # Dropoffs: popular zones are attractive, far zones less likely.
        for origin in np.unique(pu_idx):
            rows = idx[pu_idx == origin]
            d = np.nan_to_num(dist[origin], nan=15.0)
            attract = p * np.exp(-d / (6.0 if zone_ids[origin] in AIRPORTS else 1.8))
            attract[origin] *= 0.02 if zone_ids[origin] in AIRPORTS else 6
            attract /= attract.sum()
            do[rows] = rng.choice(len(zone_ids), size=len(rows), p=attract)

    pu_zone = zone_ids[pu]
    do_zone = zone_ids[do]
    pu_boro = np.array([borough[z] for z in pu_zone])
    do_boro = np.array([borough[z] for z in do_zone])

    straight = dist[pu, do]
    same = pu == do
    miles = np.where(np.isnan(straight), rng.uniform(3, 25, n), straight * rng.uniform(1.2, 1.5, n))
    miles = np.where(same, rng.uniform(0.3, 2.2, n), miles)
    miles = np.round(np.maximum(miles, 0.1), 2)

    day = rng.integers(0, 30, n)
    hour = rng.choice(24, size=n, p=HOUR_WEIGHTS / HOUR_WEIGHTS.sum())
    weekday = pd.to_datetime('2024-04-01') + pd.to_timedelta(day, unit='D')
    weekend = weekday.day_of_week.to_numpy() >= 5
    # Fewer trips on weekend mornings, more late at night: resample some hours.
    late = weekend & (rng.random(n) < 0.08)
    hour = np.where(late, rng.choice([0, 1, 2, 22, 23], size=n), hour)
    seconds = rng.integers(0, 3600, n)
    pickup = (pd.Timestamp('2024-04-01', tz='America/New_York')
              + pd.to_timedelta(day, unit='D') + pd.to_timedelta(hour, unit='h')
              + pd.to_timedelta(seconds, unit='s'))

    rush = (~weekend) & (((hour >= 7) & (hour <= 9)) | ((hour >= 16) & (hour <= 19)))
    in_manhattan = (pu_boro == 'Manhattan') | (do_boro == 'Manhattan')
    speed = np.where(in_manhattan, rng.uniform(7, 13, n), rng.uniform(13, 24, n))
    speed = np.where(rush, speed * 0.75, speed)
    speed = np.where((hour <= 5) | (hour >= 22), speed * 1.3, speed)
    minutes = miles / speed * 60 + rng.uniform(1, 4, n)
    dropoff = pickup + pd.to_timedelta(np.round(minutes * 60).astype(int), unit='s')

    return pd.DataFrame({
        'trip_id': np.arange(1, n + 1, dtype=np.int64),
        'service': services, 'pu_zone': pu_zone, 'do_zone': do_zone,
        'pu_boro': pu_boro, 'do_boro': do_boro, 'miles': miles,
        'minutes': minutes, 'pickup': pickup, 'dropoff': dropoff,
        'hour': hour, 'weekend': weekend, 'rush': rush, 'in_manhattan': in_manhattan,
    })


def taxi_tables(trips, rng):
    t = trips[trips['service'].isin(['yellow', 'green'])].copy()
    n = len(t)
    yellow = (t['service'] == 'yellow').to_numpy()
    jfk_manhattan = (((t['pu_zone'] == 132) & (t['do_boro'] == 'Manhattan'))
                     | ((t['do_zone'] == 132) & (t['pu_boro'] == 'Manhattan'))).to_numpy()
    newark = ((t['pu_zone'] == 1) | (t['do_zone'] == 1)).to_numpy()
    rate = np.where(jfk_manhattan & yellow, 2, np.where(newark, 3, 1))
    rate = np.where(rng.random(n) < 0.01, 5, rate)

    per_mile = np.where(yellow, 3.5, 2.8)
    per_min = np.where(yellow, 0.7, 0.6)
    fare = 3 + per_mile * t['miles'].to_numpy() + per_min * t['minutes'].to_numpy()
    fare = np.where(rate == 2, 70.0, fare)
    fare = np.where(rate == 3, fare + 20, fare)
    fare = np.round(fare, 2)

    hour = t['hour'].to_numpy()
    extra = np.where(t['rush'].to_numpy(), 2.5, 0.0) + np.where((hour >= 20) | (hour < 6), 1.0, 0.0)
    mta = np.full(n, 0.5)
    improvement = np.full(n, 1.0)
    congestion = np.where(t['in_manhattan'].to_numpy(), 2.5, 0.0)
    airport = np.where(yellow & t['pu_zone'].isin([132, 138]).to_numpy(), 1.75, 0.0)
    crosses = (t['pu_boro'] != t['do_boro']).to_numpy()
    tolls = np.where(crosses & (rng.random(n) < 0.45), 6.94, 0.0)

    payment = rng.choice([1, 2, 3, 4], size=n, p=[0.74, 0.22, 0.02, 0.02])
    payment = np.where(~yellow & (rng.random(n) < 0.25), 2, payment)
    tip = np.where((payment == 1) & (rng.random(n) < 0.88),
                   np.round(fare * rng.uniform(0.12, 0.3, n), 2), 0.0)
    total = np.round(fare + extra + mta + improvement + congestion + airport + tolls + tip, 2)

    passengers = rng.choice([1, 2, 3, 4, 5, 6], size=n, p=[0.72, 0.15, 0.05, 0.03, 0.03, 0.02]).astype(float)
    passengers[rng.random(n) < 0.03] = np.nan
    vendor = np.where(yellow, rng.choice([1, 2, 7], size=n, p=[0.3, 0.68, 0.02]),
                      rng.choice([1, 2], size=n, p=[0.15, 0.85]))
    trip_type = np.where(yellow, np.nan, rng.choice([1, 2], size=n, p=[0.92, 0.08]))

    taxi = pd.DataFrame({
        'trip_id': t['trip_id'].to_numpy(),
        'trip_type': pd.array(trip_type, dtype='Int64'),
        'passenger_cnt': pd.array(passengers, dtype='Int64'),
        'duration': None,
        'distance': t['miles'].to_numpy(),
        'flag': np.where(rng.random(n) < 0.005, 'Y', 'N'),
        'vendor_id': vendor,
        'service': t['service'].to_numpy(),
    })
    pay = pd.DataFrame({'trip_id': t['trip_id'].to_numpy(), 'payment_type': payment, 'rate_code_id': rate})
    price = pd.DataFrame({
        'trip_id': t['trip_id'].to_numpy(), 'total_amount': total, 'mta_tax': mta,
        'tip_amount': tip, 'fare_amount': fare, 'tolls_amount': tolls,
        'congestion_surcharge': congestion, 'improvement_surcharge': improvement,
        'airport_fee': airport, 'extra': extra, 'ehail_fee': 0.0, 'cbd_congestion_fee': 0.0,
    })
    return taxi, pay, price


def hire_tables(trips, rng):
    t = trips[trips['service'].isin(['hvfhv', 'fhv'])].copy()
    n = len(t)
    hv = (t['service'] == 'hvfhv').to_numpy()
    licence = np.where(hv, rng.choice(list(HV_LICENCES), size=n, p=[0.73, 0.27]), None)
    base = np.where(licence == 'HV0003', 'B03404', np.where(licence == 'HV0005', 'B03406',
                    rng.choice(['B00111', 'B00222', 'B00333', 'B00444'], size=n)))
    airport_trip = (t['pu_zone'].isin(AIRPORTS) | t['do_zone'].isin(AIRPORTS)).to_numpy()
    wait = rng.gamma(2.0, 2.4, n) + np.where(airport_trip, 4, 0) + np.where(t['rush'].to_numpy(), 1.5, 0)
    pickup = t['pickup']
    request = pickup - pd.to_timedelta(np.round(wait * 60).astype(int), unit='s')
    on_scene = pickup - pd.to_timedelta(rng.integers(20, 240, n), unit='s')

    shared_req = np.where(rng.random(n) < 0.05, 'Y', 'N')
    shared_match = np.where((shared_req == 'Y') & (rng.random(n) < 0.5), 'Y', 'N')
    wav_req = np.where(rng.random(n) < 0.012, 'Y', 'N')
    wav_match = np.where((wav_req == 'Y') & (rng.random(n) < 0.7), 'Y', 'N')

    hire = pd.DataFrame({
        'trip_id': t['trip_id'].to_numpy(),
        'high_volume': hv,
        'hv_licence_number': licence,
        'dispatching_base_num': base,
        'originating_base_num': np.where(hv, base, None),
        'affiliated_base_num': np.where(hv, None, base),
        'request_time': request.where(hv),
        'on_scene_time': on_scene.where(hv),
        'trip_miles': np.where(hv, t['miles'].to_numpy(), np.nan),
        'trip_time': np.where(hv, np.round(t['minutes'].to_numpy() * 60), np.nan),
        'shared_request_flag': np.where(hv, shared_req, None),
        # load.py stores the FHV SR_Flag in shared_match_flag.
        'shared_match_flag': np.where(hv, shared_match, np.where(rng.random(n) < 0.03, 'Y', 'N')),
        'access_a_ride_flag': np.where(hv, 'N', None),
        'wav_request_flag': np.where(hv, wav_req, None),
        'wav_match_flag': np.where(hv, wav_match, None),
    })

    h = t[hv]
    m = len(h)
    surge = np.where(rng.random(m) < 0.15, rng.uniform(1.2, 1.9, m), rng.uniform(0.9, 1.1, m))
    base_fare = np.round((2.5 + 1.9 * h['miles'].to_numpy() + 0.85 * h['minutes'].to_numpy()) * surge, 2)
    tolls = np.where((h['pu_boro'] != h['do_boro']).to_numpy() & (rng.random(m) < 0.45), 6.94, 0.0)
    bcf = np.round(base_fare * 0.025, 2)
    sales = np.round(base_fare * 0.08875, 2)
    congestion = np.where(h['in_manhattan'].to_numpy(), 2.75, 0.0)
    airport = np.where((h['pu_zone'].isin(AIRPORTS) | h['do_zone'].isin(AIRPORTS)).to_numpy(), 2.5, 0.0)
    tip = np.where(rng.random(m) < 0.22, np.round(rng.uniform(1, 9, m), 2), 0.0)
    driver = np.round(base_fare * rng.uniform(0.62, 0.82, m) + tip, 2)
    price = pd.DataFrame({
        'trip_id': h['trip_id'].to_numpy(), 'base_passenger_fare': base_fare,
        'black_car_fund': bcf, 'driver_pay': driver, 'tolls_amount': tolls,
        'tip_amount': tip, 'sales_tax': sales, 'congestion_surcharge': congestion,
        'airport_fee': airport, 'cbd_congestion_fee': 0.0,
    })
    return hire, price


def insert(con, table, frame):
    con.register('frame_view', frame)
    cols = ', '.join(frame.columns)
    con.execute(f'INSERT INTO {table} ({cols}) SELECT {cols} FROM frame_view')
    con.unregister('frame_view')


def build(path=DEFAULT_PATH, trips=60000, seed=42):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    for stale in (path, path.with_suffix(path.suffix + '.wal')):
        if stale.exists():
            stale.unlink()
    rng = np.random.default_rng(seed)
    con = duckdb.connect(str(path))
    try:
        con.execute("SET TimeZone = 'America/New_York'")
        load_schema(con)

        insert(con, 'Vendor', pd.DataFrame(list(VENDORS.items()), columns=['vendor_id', 'vendor_name']))
        insert(con, 'Payment_Type', pd.DataFrame(list(PAYMENTS.items()), columns=['payment_code', 'payment_type']))
        insert(con, 'Rate_Code', pd.DataFrame(list(RATES.items()), columns=['rate_code_id', 'rate_code_type']))
        insert(con, 'Trip_Type', pd.DataFrame(list(TRIP_TYPES.items()), columns=['trip_type_id', 'trip_type']))
        insert(con, 'Flag', pd.DataFrame([(k, f, d) for k in FLAGS for f, d in (('Y', 'Yes'), ('N', 'No'))],
                                         columns=['flag_type', 'flag', 'description']))
        insert(con, 'Hv_Licence', pd.DataFrame(list(HV_LICENCES.items()), columns=['hv_licence_number', 'app_business']))
        insert(con, 'Licence_Number', pd.DataFrame(list(BASES.items()), columns=['licence_number', 'business']))
        insert(con, 'Taxi_Zone', zone_table())

        all_trips = build_trips(trips, rng)
        insert(con, 'Trip', pd.DataFrame({'trip_id': all_trips['trip_id'],
                                          'is_for_hire': all_trips['service'].isin(['hvfhv', 'fhv'])}))
        taxi, pay, taxi_price = taxi_tables(all_trips, rng)
        hire, hire_price = hire_tables(all_trips, rng)
        insert(con, 'Taxi_Trip', taxi)
        insert(con, 'For_Hire_Trip', hire)
        insert(con, 'Payment', pay)
        insert(con, 'Price', taxi_price)
        insert(con, 'Price', hire_price)
        points = pd.concat([
            pd.DataFrame({'trip_id': all_trips['trip_id'], 'trip_type': 'Pickup',
                          'taxi_zone': all_trips['pu_zone'], 'trip_time': all_trips['pickup']}),
            pd.DataFrame({'trip_id': all_trips['trip_id'], 'trip_type': 'Dropoff',
                          'taxi_zone': all_trips['do_zone'], 'trip_time': all_trips['dropoff']}),
        ])
        insert(con, 'Trip_Point', points)
        counts = con.execute("""
            SELECT CASE WHEN t.is_for_hire THEN CASE WHEN f.high_volume THEN 'hvfhv' ELSE 'fhv' END
                        ELSE x.service END AS service, COUNT(*)
            FROM Trip t LEFT JOIN Taxi_Trip x USING (trip_id) LEFT JOIN For_Hire_Trip f USING (trip_id)
            GROUP BY 1 ORDER BY 2 DESC""").fetchall()
        con.execute('CHECKPOINT')
    finally:
        con.close()
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--trips', type=int, default=60000, help='number of trips to generate')
    parser.add_argument('--seed', type=int, default=42, help='random seed (same seed = same data)')
    parser.add_argument('--out', type=Path, default=DEFAULT_PATH, help='DuckDB file to write')
    args = parser.parse_args()
    if args.trips < 100:
        parser.error('--trips must be at least 100')
    counts = build(args.out, args.trips, args.seed)
    print(f'Wrote {args.out}')
    for service, count in counts:
        print(f'  {service:<6} {count:>8,} trips')


if __name__ == '__main__':
    main()

import psycopg
import json

# Load All

def load_all(path):
    def apostrophe(entry):
        if type(entry) == str:
            return entry.replace("'", "")
        return entry

    def numeric(entry):
        if not (type(entry) == float or type(entry) == int):
            return 0
        else:
            return float(entry)

    def code(entry):
        if not entry == "Y":
            return "N"
        else:
            return "Y"

    import pandas as pd

    df = pd.read_parquet('data/taxi_yellow-04.parquet')
    df_zones = pd.read_csv('data/taxi_zone_lookup.csv')

    vendors = {
        1: "Creative Mobile Technologies, LLC",
        2: "Curb Mobility, LLC",
        6: "Myle Technologies Inc",
        7: "Helix"
    }

    flags = {
        "Y": "Store and forward trip",
        "N": "Not a store and forward trip"
    }

    payment_types = {
        0: "Flex Fare trip",
        1: "Credit card",
        2: "Cash",
        3: "No charge",
        4: "Dispute",
        5: "Unknown",
        6: "Voided trip"
    }

    rate_codes = {
        1: "Standard rate",
        2: "JFK",
        3: "Newark",
        4: "Nassau or Westchester",
        5: "Negotiated fare",
        6: "Group ride",
        99: "Null/unknown"
    }

    sql_trip = []
    sql_payment = []
    sql_price = []
    sql_point = []
    sql_zones = []
    sql_vendor = []
    sql_flag = []
    sql_payment_type = []
    sql_ratecode = []

    for i, (_, row) in enumerate(df.iterrows()):
        sql_trip.append((i, numeric(row['passenger_count']), numeric(row['trip_distance']), code(row['store_and_fwd_flag']), row['VendorID']))
        sql_payment.append((i, row['payment_type'], row['RatecodeID']))
        sql_price.append((i, numeric(row['total_amount']), numeric(row['mta_tax']), numeric(row['tip_amount']), numeric(row['fare_amount']), numeric(row['tolls_amount']), numeric(row['congestion_surcharge']), numeric(row['improvement_surcharge']), numeric(row['Airport_fee']), numeric(row['extra'])))

        sql_point.append((i, "Pickup", row['PULocationID'], str(row['tpep_pickup_datetime'])))
        sql_point.append((i, "Dropoff", row['DOLocationID'], str(row['tpep_dropoff_datetime'])))

    for _, row in df_zones.iterrows():
        sql_zones.append((row['LocationID'], apostrophe(row['service_zone']), apostrophe(row['Zone']), apostrophe(row['Borough'])))

    for k, v in vendors.items():
        sql_vendor.append((k, v))

    for k, v in flags.items():
        sql_flag.append((k, v))

    for k, v in payment_types.items():
        sql_payment_type.append((k, v))

    for k, v in rate_codes.items():
        sql_ratecode.append((k, v))

    sql_entries = []
    sql_entries.append(sql_vendor)
    sql_entries.append(sql_flag)
    sql_entries.append(sql_payment_type)
    sql_entries.append(sql_ratecode)
    sql_entries.append(sql_trip)
    sql_entries.append(sql_zones)
    sql_entries.append(sql_point)
    sql_entries.append(sql_payment)
    sql_entries.append(sql_price)

    # Final SQL

    sql_queries = []

    sql_queries.append(f"INSERT INTO Vendor (vendor_id, vendor_name) VALUES (%s, %s);")

    sql_queries.append(f"INSERT INTO Flag (store_and_fwd_flag, description) VALUES (%s, %s);")

    sql_queries.append(f"INSERT INTO Payment_Type (payment_code, payment_type) VALUES (%s, %s);")

    sql_queries.append(f"INSERT INTO Rate_Code (rate_code_id, rate_code_type) VALUES (%s, %s);")

    sql_queries.append(f"INSERT INTO Trip (trip_id, passenger_cnt, distance, flag, vendor_id) VALUES (%s, %s, %s, %s, %s);")

    sql_queries.append(f"INSERT INTO Taxi_Zone (taxi_zone, zone_name, area_name, borough) VALUES (%s, %s, %s, %s);")

    sql_queries.append(f"INSERT INTO Trip_Point (trip_id, trip_type, taxi_zone, trip_time) VALUES (%s, %s, %s, %s);")

    sql_queries.append(f"INSERT INTO Payment (trip_id, payment_type, rate_code_id) VALUES (%s, %s, %s);")

    sql_queries.append(f"INSERT INTO Price (trip_id, total_amount, mta_tax, tip_amount, fare_amount, tolls_amount, congestion_surcharge, improvement_surcharge, airport_fee, extra) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);")

    jsonfile = {"queries": sql_queries, "entries": sql_entries}

    with open(path, "w") as file:
        json.dump(jsonfile, file, indent=4)

def load_sql(cur, path):
    with open(path, "r") as file:
        sql = json.load(file)

        # Truncate all
        cur.execute("""
            TRUNCATE TABLE Price CASCADE;
            TRUNCATE TABLE Payment CASCADE;
            TRUNCATE TABLE Trip_Point CASCADE;
            TRUNCATE TABLE Taxi_Zone CASCADE;
            TRUNCATE TABLE Trip CASCADE;
            TRUNCATE TABLE Vendor CASCADE;
            TRUNCATE TABLE Flag CASCADE;
            TRUNCATE TABLE Payment_Type CASCADE;
            TRUNCATE TABLE Rate_Code CASCADE;
        """)

        for entry, query in zip(sql["entries"], sql["queries"]):
            cur.executemany(query, entry)


# Connections

def get_connection():
    from dotenv import load_dotenv
    import os
    load_dotenv()
    return psycopg.connect(os.getenv("DATABASE_URL"))

# Run Queries

def run_query(cur, i):
    return
    file_name = f"sql{i}"
    with open(f"queries/{file_name}.sql", "r") as f:
        query = f.read()
    df = cur.execute(query)
    df.to_csv(f"data/samples/{file_name}.csv", index=False)

conn = get_connection()

with conn:
    with conn.cursor() as cur:
        # Schema
        #sql = Path("schema.sql").read_text()
        #cur.execute(sql)

        path = "data/raw/queries.json"

        # Get Data
        #load_all(path)

        # Load Data
        load_sql(cur, path)

        # Run Queries
        for i in range(8):
            run_query(cur, i)
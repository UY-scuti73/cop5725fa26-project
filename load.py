import psycopg
import json
import pandas as pd
import numpy as np
import math
from pathlib import Path

# Load All

def load_all(path):
    def apostrophe(entry):
        if type(entry) == str:
            return entry.replace("'", "")
        elif entry is None:
            return "N/A"
        elif isinstance(entry, float) and math.isnan(entry):
            return "N/A"
        return entry

    def numeric(entry, replace=0):
        if not (type(entry) == float or type(entry) == int):
            return replace
        elif type(entry) == np.nan:
            return replace
        elif entry is None:
            return replace
        elif isinstance(entry, float) and math.isnan(entry):
            return replace
        else:
            return float(entry)

    def code(entry):
        if not entry == "Y":
            return "N"
        else:
            return "Y"

    def combine(entries):
        ret = []
        for i in entries:
            temp = []
            for j in i:
                for k in j:
                    temp.append(k)
            ret.append(temp)
        return ret

    def separate_queries(entries, query, suffix):
        n = 10000
        queries = []
        ent = []
        i = 0
        while i < len(entries):
            old = i
            i = i + n

            if i > len(entries):
                i = len(entries)

            temp = query.replace("replace", str(entries[old:i])[1:-1])
            temp = temp.replace("nan", "0")

            queries.append(temp)

        return queries

    def get_suffix(length):
        s_str = "%s,"*length
        s_str = f"({s_str[:-1]})"
        return s_str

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
        sql_payment.append((i, numeric(row['payment_type']), numeric(row['RatecodeID'], replace=99)))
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

    suffixes = [get_suffix(i) for i in [2, 2, 2, 2, 5, 4, 4, 3, 10]]

    sql_queries = []
    sql_queries.append(f"INSERT INTO Vendor (vendor_id, vendor_name) VALUES replace;")
    sql_queries.append(f"INSERT INTO Flag (store_and_fwd_flag, description) VALUES replace;")
    sql_queries.append(f"INSERT INTO Payment_Type (payment_code, payment_type) VALUES replace;")
    sql_queries.append(f"INSERT INTO Rate_Code (rate_code_id, rate_code_type) VALUES replace;")
    sql_queries.append(f"INSERT INTO Trip (trip_id, passenger_cnt, distance, flag, vendor_id) VALUES replace;")
    sql_queries.append(f"INSERT INTO Taxi_Zone (taxi_zone, zone_name, area_name, borough) VALUES replace;")
    sql_queries.append(f"INSERT INTO Trip_Point (trip_id, trip_type, taxi_zone, trip_time) VALUES replace;")
    sql_queries.append(f"INSERT INTO Payment (trip_id, payment_type, rate_code_id) VALUES replace;")
    sql_queries.append(f"INSERT INTO Price (trip_id, total_amount, mta_tax, tip_amount, fare_amount, tolls_amount, congestion_surcharge, improvement_surcharge, airport_fee, extra) VALUES replace;")

    final_queries = []
    for i in range(len(sql_queries)):
        a = separate_queries(sql_entries[i], sql_queries[i], suffixes[i])
        final_queries += a

    jsonfile = {"queries": final_queries}

    with open(path, "w") as file:
        json.dump(jsonfile, file, indent=4)

def load_sql(cur, path):
    with open(path, "r") as file:
        sql = json.load(file)

        # Truncate all
        if True:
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

        queries = sql["queries"]

        for query in queries:
            cur.execute(query)


# Connections

def get_connection():
    from dotenv import load_dotenv
    import os
    load_dotenv()
    return psycopg.connect(os.getenv("DATABASE_URL"))

# Run Queries

def run_query(conn, i):
    file_name = f"q0{i+1}"
    with open(f"queries/{file_name}.sql", "r") as f:
        query = f.read()
    df = pd.read_sql(query, conn)
    if len(df) >= 100:
        df = df[:100]
    df.to_csv(f"queries/results/{file_name}.csv", index=False)

conn = get_connection()

with conn:
    with conn.cursor() as cur:
        # Schema
        sql = Path("schema.sql").read_text()
        cur.execute(sql)

        path = "data/raw/queries.json"

        # Get Data
        load_all(path)

        # Load Data
        load_sql(cur, path)

        # Run Queries
        for i in range(8):
            run_query(conn, i)
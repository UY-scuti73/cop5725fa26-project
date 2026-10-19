# Project 1 notes for Jacob Busekrus

These notes list what worked, what cost points, tips that did not cost points, and what to do before Project 2 and 3.
Your loader is repeatable: the counts are identical after loading twice from an empty database (trip 3,514,289; trip_point 7,028,578; payment 3,514,289; price 3,514,289; taxi_zone 265).

## Score

| Area | Points | Out of | How the points were assigned |
|---|---|---|---|
| Schema design | 22 | 25 | Tables and normalization, including table comments 6/8; primary keys 4/4; foreign keys 5/5; constraints 4/4; data types 3/4 |
| ETL | 11 | 15 |  |
| Queries | 26 | 30 | q01 2, q02 3, q03 3, q04 3, q05 2, q06 2, q07 3, q08 2 (3 each); required query features 6/6 |
| Documentation | 8 | 10 | README 6/7; ER diagram 2/3 |
| Schema reviews | 6 | 10 | Diagram on main 3/3; reconstruction 1 2/3; reconstruction 2 1/3; assumption comments 0/1 |
| Review response | 3 | 5 | Discussion of the differences 1/2; categories 2/2; closing paragraph 0/1 |
| Repo hygiene | 5 | 5 |  |
| Total | 81 | 100 | |

## What worked well

- Your schema separates trips from their payments, prices, vendors and zones, and every table has a primary key. Trip_Point with the key (trip_id, trip_type) in schema.sql (lines 71 to 81) records pickup and dropoff as two rows per trip, which fits the many-to-many "At" relationship in your diagram, and the loaded Trip_Point table has exactly twice as many rows as Trip.
- trip_id is bigint (line 46) and the money columns are numeric(8, 2) (lines 99 to 107). Foreign keys point from the detail tables to the lookup tables (Trip to Vendor and Flag, Payment to Payment_Type and Rate_Code).
- You loaded the whole month and the full zone lookup, and load.py batches its INSERTs in groups of 10,000 (line 49) after you found that one row at a time was too slow and one statement crashed (README, "Fetch & Run Data"). The loaded row count matches the 3,514,289 rows of the source file. Loading a second time gives the same counts because schema.sql runs first and drops and recreates every table (load.py lines 224 and 225).
- q06.sql is a working LEFT JOIN with `WHERE p.taxi_zone IS NULL`. It returns zones 103, 104 and 110, which are the zones that never occur in the April file as a pickup or dropoff. q05 and q07 use GROUP BY with aliased count columns.
- The diagram you exchanged contains no name or handle. It draws Price and Payment as weak entities, and Trip_Point is the "At" relationship with its attributes.
- The reconstruction in 38.sql follows its diagram's tables (Trip, Vendor, Flag, Payment_Type, Rate_Code, Trip_Information and Trip_Charge) and keys both weak entities on trip_id.

## What cost points

### Schema design (schema.sql)

The second trip file is missing. For a NYC Taxi slice the project page lists the yellow or green trip file, the zone lookup and the other trip file (green, yellow or for-hire) for the same month. schema.sql and load.py use only the yellow file, so the second trip relation is absent and that costs a point. The green file for April has the yellow columns except that it calls its timestamps `lpep_pickup_datetime` and `lpep_dropoff_datetime`, and it adds `ehail_fee` and `trip_type` in place of `Airport_fee`. A small change adds one column to Trip and one table:

```sql
-- in CREATE TABLE Trip
service  text NOT NULL DEFAULT 'yellow' CHECK (service IN ('yellow', 'green')),

CREATE TABLE Green_Trip (
    trip_id    bigint PRIMARY KEY REFERENCES Trip (trip_id),
    ehail_fee  numeric(8, 2),
    trip_type  int
);
```

Then read `data/raw/green_tripdata_2024-04.parquet` the same way as the yellow file (with the `lpep_` column names), start its trip ids after the last yellow id, and insert into Trip, Trip_Point, Payment, Price and Green_Trip. Price.airport_fee stays NULL for green trips.

Trip_Point.trip_time is `timestamp` (schema.sql line 75), and the project page asks for `timestamptz` for instants. The TLC files record New York local times without a time zone, so tell the session how to read them and declare the column as `timestamptz`:

```sql
trip_time  timestamptz,
```

```python
cur.execute("SET TIME ZONE 'America/New_York'")   # before the INSERTs in load_sql
```

schema.sql has no comment that says what a table is for. The project page asks for a `COMMENT ON TABLE` or a SQL comment naming each table's role, and the 4 section banners (`-- Codes`, `-- Trip`, `-- Locations` and `-- Payment`, on lines 13, 43, 58 and 83) group the 9 tables without describing any of them, so this costs a point. One line per table fixes it, and `\dt+` in psql then lists each comment in its Description column:

```sql
COMMENT ON TABLE Vendor IS 'Taxi technology providers that report trips, one row per vendor id.';
COMMENT ON TABLE Flag IS 'The store-and-forward flag values, Y and N, with a description of each.';
COMMENT ON TABLE Payment_Type IS 'Payment method codes such as credit card and cash, with a description of each.';
COMMENT ON TABLE Rate_Code IS 'Fare rate codes such as standard rate and JFK, with a description of each.';
COMMENT ON TABLE Trip IS 'One row per yellow taxi trip, with its passenger count, distance, vendor and store-and-forward flag.';
COMMENT ON TABLE Taxi_Zone IS 'One row per TLC taxi zone from the zone lookup file, with its zone name, service zone and borough.';
COMMENT ON TABLE Trip_Point IS 'Two rows per trip, one for the pickup and one for the dropoff, each with its zone and time.';
COMMENT ON TABLE Payment IS 'How a trip was paid, one row per trip, with its payment type and rate code.';
COMMENT ON TABLE Price IS 'The amounts charged for a trip, one row per trip, with the fare, tip, tolls, taxes and surcharges.';
```

The Taxi_Zone line describes the columns after the zone fix in the ETL section.

### ETL (load.py)

The loader works end to end and repeats. 4 items cost a point each.

1. There is no fetch step. Lines 72 and 73 open data/taxi_yellow-04.parquet and data/taxi_zone_lookup.csv, but neither file is in the repository and nothing downloads them. The project page asks load.py to fetch every relation described in data/source.md into data/raw/ when it is missing. Your data/source.md gives the yellow URL and the README says the zone lookup is on the NYC taxi website, so a reader knows where the files come from, and the loader still has to get them. The README sentence "All data can be obtained by running the load.py script" then becomes accurate. Add a download step that skips files that exist and creates the folder:

```python
import urllib.request
from pathlib import Path

BASE = "https://d37ci6vzurychx.cloudfront.net"
FILES = {
    "data/raw/yellow_tripdata_2024-04.parquet": f"{BASE}/trip-data/yellow_tripdata_2024-04.parquet",
    "data/raw/taxi_zone_lookup.csv": f"{BASE}/misc/taxi_zone_lookup.csv",
}


def fetch_raw() -> None:
    Path("data/raw").mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        if not Path(name).exists():
            urllib.request.urlretrieve(url, name)
```

   Call `fetch_raw()` before `load_all(path)` (line 230) and read the two files from data/raw in lines 72 and 73. The same folder then exists for line 173, which opens data/raw/queries.json for writing.
2. The loader prints no progress and no final row counts, and it has no error handling. The project page asks for progress lines and the final row count per table. loguru does this in a few lines (`uv add loguru`). The first loop goes in `load_sql` (lines 196 and 197), and the second loop goes after `load_sql(cur, path)` (line 233):

```python
from loguru import logger

for n, query in enumerate(queries, start=1):
    try:
        cur.execute(query)
    except psycopg.Error:
        logger.error("batch {} of {} failed: {}...", n, len(queries), query[:200])
        raise
    logger.info("batch {} of {} inserted", n, len(queries))

for table in ["Vendor", "Flag", "Payment_Type", "Rate_Code", "Taxi_Zone", "Trip", "Trip_Point", "Payment", "Price"]:
    cur.execute(f"SELECT count(*) FROM {table}")
    logger.info("{}: {} rows", table, cur.fetchone()[0])
```

3. Three steps change the data. Each is a logic error in the loader.
   - Line 126 builds each zone as `(LocationID, service_zone, Zone, Borough)`, but the INSERT on line 161 names the columns `(taxi_zone, zone_name, area_name, borough)`. zone_name therefore contains the service zone ("Yellow Zone", "Boro Zone"), and area_name contains the zone name. Reorder the tuple, `(LocationID, Zone, service_zone, Borough)`, and rename `area_name` to `service_zone` in schema.sql (line 63) and line 161. q06 and q08 then read the zone name from `zone_name`, and q08 (line 5) selects `z.service_zone` in place of `z.area_name`.
   - Line 61, `temp.replace("nan", "0")`, edits the whole SQL string. Zones 87 and 88 load with the area names "Fi0cial District North" and "Fi0cial District South".
   - `apostrophe()` (lines 11 to 18) deletes apostrophes, so "Governor's Island/Ellis Island/Liberty Island" loads as "Governors Island/..." (zones 103 to 105) and "Eltingville/Annadale/Prince's Bay" as "Princes Bay", and it turns missing zone text into the string 'N/A' (zone 264 in zone_name and area_name, zone 265 in zone_name and borough).

   One change removes all three. Replace NaN with `None` before building each row, and send the rows with `cur.copy` so psycopg quotes the values and writes NULL for `None`:

```python
def clean(value):
    """Returns None for missing values so that PostgreSQL stores NULL."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return value


with cur.copy("COPY Taxi_Zone (taxi_zone, zone_name, service_zone, borough) FROM STDIN") as copy:
    for _, row in df_zones.iterrows():
        copy.write_row((clean(row['LocationID']), clean(row['Zone']), clean(row['service_zone']), clean(row['Borough'])))
```

   The same loop works for each other table. It replaces `separate_queries`, the JSON file, `apostrophe()` and the "nan" replacement.
4. pyproject.toml declares only duckdb and pandas (lines 5 to 8), and load.py needs 2 more packages. `get_connection` imports python-dotenv (line 203), and `pd.read_parquet` (line 72) needs pyarrow. `uv run` installs only the packages that pyproject.toml declares, so a clean clone stops at the dotenv import and then at the parquet read. `uv run --env-file .env load.py` already puts the .env values in the environment, so python-dotenv can go. Delete lines 203 and 205 (the import and `load_dotenv()`), read `os.environ["DATABASE_URL"]` in place of `os.getenv("DATABASE_URL")`, and declare pyarrow:

```bash
uv add pyarrow
```

   If you keep `load_dotenv()`, run `uv add python-dotenv` as well.

### Queries

All eight queries run and answer their questions. Four of them lose a point each. The snippets below read the zone name from `area_name`, which is where today's loader puts it. Read it from `zone_name` once the column fix in the ETL section is in place.

- q01 returns only taxi_zone ids (line 5). Add the zone name so a reader sees which zones are listed. The name is in `area_name` today and in `zone_name` once the loader's column order is fixed:

```sql
SELECT taxi_zone, area_name AS zone_name
FROM Taxi_Zone
WHERE borough = 'Manhattan'
ORDER BY taxi_zone;
```

- q05 returns payment codes without the description that is one column away, and it aliases a count of trips as `payment_types`. Join in the description and call the count `trips`:

```sql
SELECT pt.payment_code, pt.payment_type AS payment_name, count(*) AS trips
FROM Payment_Type pt
JOIN Payment p ON p.payment_type = pt.payment_code
GROUP BY pt.payment_code, pt.payment_type
ORDER BY trips DESC;
```

- q06 selects `t.area_name` twice (line 5). Select the zone name and the borough:

```sql
SELECT t.taxi_zone, t.area_name AS zone_name, t.borough
FROM Taxi_Zone t
LEFT JOIN Trip_Point p ON p.taxi_zone = t.taxi_zone
WHERE p.taxi_zone IS NULL
ORDER BY t.taxi_zone;
```

- q08 mixes pickup and dropoff rows, so the answer depends on which end the highest fare touched. On the April data it returns two rows for the single 1,737.18 trip, zones 226 and 234, with no label for which is which. State "pickup zone" in the question and filter on `trip_type = 'Pickup'`, or return both ends and the `trip_type` column. The final `WHERE tp.taxi_zone = z.taxi_zone` repeats the join condition and can go:

```sql
SELECT z.taxi_zone, z.area_name AS zone_name, z.borough, p.total_amount
FROM Price p
JOIN Trip_Point tp ON tp.trip_id = p.trip_id AND tp.trip_type = 'Pickup'
JOIN Taxi_Zone z ON z.taxi_zone = tp.taxi_zone
WHERE p.total_amount = (SELECT MAX(total_amount) FROM Price);
```

### Documentation

- The README says only "Creating a database that holds the taxi zones, trips, and payments." The scenario has to name a stakeholder and the decisions they make with the data, and your eight questions are easier to judge once it does. For example: "You are an analyst at the Taxi and Limousine Commission (TLC). The commissioners want monthly reporting on trip volume, fare revenue, and tipping behavior broken down by pickup zone and payment type."
- Flagged, Typed and Coded in er-diagram.png show no cardinality. The project page asks for cardinality on both ends of every relationship. Each flag appears on many trips, so Flagged reads N on the Trip side and 1 on the Flag side. Typed reads N on the Payment side and 1 on the Payment Type side, and Coded reads N on the Payment side and 1 on the Rate Code side.

### Schema reviews

Your two reconstruction files (reconstruction-review/38.sql and 54.sql) use `CREATE TABLE Trip { ... }`, no commas between columns, no DROP TABLE, `DATETIME`, `IN [1, 2, 6, 7]` with brackets, and a CHECK in Payment_Type that names `rate_code_id`, a column that table does not have. PostgreSQL rejects them. Running each file with `psql -f` against an empty database before committing catches this. A valid start of 38.sql creates the tables that Trip references first:

```sql
DROP TABLE IF EXISTS Trip_Information CASCADE;
DROP TABLE IF EXISTS Trip_Charge CASCADE;
DROP TABLE IF EXISTS Trip CASCADE;
DROP TABLE IF EXISTS Rate_Code CASCADE;
DROP TABLE IF EXISTS Payment_Type CASCADE;
DROP TABLE IF EXISTS Flag CASCADE;
DROP TABLE IF EXISTS Vendor CASCADE;

CREATE TABLE Vendor (
    vendor_id  int PRIMARY KEY CHECK (vendor_id IN (1, 2, 6, 7))
);

CREATE TABLE Payment_Type (
    payment_type  int PRIMARY KEY CHECK (payment_type IN (0, 1, 2, 3, 4, 5, 6))
);

CREATE TABLE Trip (
    trip_id       bigint PRIMARY KEY,
    vendor_id     int REFERENCES Vendor (vendor_id),
    payment_type  int REFERENCES Payment_Type (payment_type)
);
```

54.sql has related gaps. Company has no primary key but Vehicle references Company(cname), and PostgreSQL requires a key on the referenced column. The many-to-many "Staged in" between Vehicle and Zone needs its own table, and Trip is a weak entity in the diagram (double border, with Drives as an identifying relationship), so its key is `(vehicle, start_time)` and not `start_time` alone:

```sql
CREATE TABLE Company (
    cname  text PRIMARY KEY
);

CREATE TABLE Staged_In (
    vehicle  int REFERENCES Vehicle (vehicle_id),
    zone     int REFERENCES Zone (zone_id),
    PRIMARY KEY (vehicle, zone)
);
```

The header comments in both files describe numeric sizes and type choices. The assignment asks for the decisions where the diagram left something open. For 54.sql, a line such as `-- Trip is a weak entity identified through Drives, so its key is (vehicle, start_time)` records a choice a reviewer would otherwise have to guess.

### Review response

schema.md says "The schemas were consistent throughout my final schema, 'a', and 'b'" for Payment. They differ. A.sql has `price` referencing `payment` (line 88), B.sql has `payment` referencing `price` (lines 173 and 174), and your final schema has both referencing Trip (schema.sql lines 92 and 111). B.sql's header flags the Has connector as hard to trace, which makes this a diagram ambiguity for your write-up. The two reviewers also key the At relationship differently, (trip_id, zone_id, time) in A.sql line 59 and (trip_id, zone_id, is_pickup) in B.sql line 131, and your schema uses (trip_id, trip_type). Each of these needs a sentence with its category.

The project page asks schema.md to close with a short paragraph on what you changed in your diagram and schema as a result. Your Disclaimer at the top says that some elements changed, and the file ends after the Payment section. A closing paragraph can list the changes the file already implies (you added the Flag table and four code tables, merged Location into Taxi Zone, and made Price and Payment reference Trip) and say whether er-diagram.png was updated to match.

## Tips that did not cost points

### Constraints

schema.sql declares CHECKs on `Taxi_Zone.latitude` and `longitude` and on `Trip_Point.trip_type`, so this area lost nothing. No column has NOT NULL, and your diagram draws a vendor, a payment and a price for each trip. Check the data before adding a rule:

```sql
SELECT count(*) FILTER (WHERE vendor_id IS NULL)   AS null_vendors,
       count(*) FILTER (WHERE passenger_cnt < 0)   AS negative_passengers,
       count(*) FILTER (WHERE distance < 0)        AS negative_distances
FROM Trip;
```

A count of 0 means the matching rule is safe to add, for example `vendor_id int NOT NULL REFERENCES Vendor(vendor_id)`. Money columns are different. The minimum total_amount is -1,018.97 in the April file, so `CHECK (total_amount >= 0)` would reject refunds. Latitude and longitude are never loaded, so either fill them from a source or drop the two columns.

### ETL

#### psycopg and data/raw

The project page asks for `psycopg[binary]` as a base dependency, and pyproject.toml lists it only in the optional `postgres` extra (lines 10 and 11). That cost nothing. `uv add "psycopg[binary]"` moves it into the base list, so a clean clone installs it with the other packages. The missing data/raw folder cost nothing either, and `fetch_raw()` in the ETL section creates it.

#### Sentinels

Missing numbers become 0 and missing rate codes become 99. The README lists these, which helps, but 448,167 trips now show passenger_cnt 0 and a query that averages passengers is affected. The 448,167 zero passenger counts are 39,591 recorded zeros plus 408,576 rows where the source value is missing, and the 448,847 rows with rate code 99 mix 40,271 recorded 99 values with the same 408,576 missing rows, so the sentinels cannot be told apart afterward. Pass `replace=None` to `numeric()` when the rows go through `cur.copy`, so that NULL stays NULL.

#### Speed

The load takes about 10 minutes (615 and 606 seconds for two loads), and that cost nothing. `cur.copy` from the example above streams the rows to the server in bulk and avoids building SQL strings, which should shorten the load, and Project 3 repeats the load many times. The Python and psycopg lecture covers bulk loading with COPY.

#### Results files

Lines 235 to 237 re-run the eight queries at the end of load.py and overwrite queries/results/*.csv, so loading the database changes tracked files. Keep that in a separate script, or use the command from the project page:

```bash
psql "$DATABASE_URL" --csv -f queries/q01.sql | head -n 101 > queries/results/q01.csv
```

Lines 215 and 216 (`df = df[:100]`) limit each results file to 100 rows, which is what the project page asks for.

### Queries

q03 uses `LEFT JOIN Taxi_Zone ... WHERE t.borough = 'Queens'`. The WHERE removes the unmatched rows, so the join behaves as an inner join. That cost nothing because q06 meets the LEFT JOIN requirement. Write `JOIN` in q03 and keep `LEFT JOIN` for questions about missing rows, as q06 does.

q07 aliases a trip count as `vendors`, and `trips` says what it is. The question "List all vendors and the count of them" reads better as a stakeholder request, for example "How many trips did each vendor report?".

The set consists mostly of single-table filters and one-join counts. Add one query with a CTE and a window function before Project 3 so the planner has a different operator to work with, for example the three busiest pickup zones in each borough:

```sql
WITH pickups AS (
    SELECT z.borough, z.taxi_zone, count(*) AS trips
    FROM Trip_Point tp
    JOIN Taxi_Zone z ON z.taxi_zone = tp.taxi_zone
    WHERE tp.trip_type = 'Pickup'
    GROUP BY z.borough, z.taxi_zone
), ranked AS (
    SELECT borough, taxi_zone, trips,
           RANK() OVER (PARTITION BY borough ORDER BY trips DESC) AS borough_rank
    FROM pickups
)
SELECT borough, taxi_zone, trips
FROM ranked
WHERE borough_rank <= 3
ORDER BY borough, borough_rank;
```

The CTE lecture and the window functions lectures cover this pattern.

### Schema design

Payment and Price are one-to-one with Trip, and the Flag table has two rows for a Y and N value. Both choices are defensible when the README says why. Trip.duration is dropoff minus pickup, so a query can compute it and the column can go (the normalization lecture covers derived attributes).

### Documentation

- The README keeps the Project 0 conda steps (lines 18 to 27: `conda create`, `pip install psycopg` and `pip install duckdb --force`), which do not install the packages that load.py needs, and line 60 says "running the load.py script" without the command. None of that cost points, because `uv run --env-file .env load.py` syncs the environment by itself, but a reader needs to see the commands in order. Replace the conda block with the list below. pyproject.toml requires Python 3.11 or newer, and `uv sync` is the first step:

```
uv sync
cp .env.example .env     # then set DATABASE_URL in .env
uv run --env-file .env load.py
set -a; source .env; set +a
psql "$DATABASE_URL" -f queries/q01.sql
```

- `.env.example` has a `POSTGRES_PASSWORD` line that load.py never reads, and the `DATABASE_URL` line has no comment saying where to get the value. For example:

```
# PostgreSQL connection string. On HiPerGator, pg-info.sh prints it. With Docker, use postgresql://postgres:postgres@localhost:5432/postgres
DATABASE_URL=postgresql://user:password@localhost:5432/cop5725fa26
```

- The README, the file name and the URL say April 2024, but data/sample.csv has January pickups (997 January rows and 3 from December), your committed results add up to 2,964,624 rows, and source.md records that count. The April file has 3,514,289 rows, and your loader's counts match it exactly, so the sample and results came from a different file than the URL in source.md. Regenerate the sample and results from the file you document, correct the count in source.md, and state one month. The April file also contains a few pickups outside the month (the earliest is 2002-12-31, the latest 2024-05-01, and 3,514,280 of the 3,514,289 pickups fall in April), which belongs in the data caveats.
- The diagram matches schema.sql closely. Three small differences remain. Drives shows 1 on both ends, but one vendor appears on many trips, so the Trip end should read N. The Taxi Zone key is `zone_id` in the picture and `taxi_zone` in schema.sql. The Vendor attribute is `vendor_type` in the picture and `vendor_name` in schema.sql.

### COLLABORATORS.md

The project page asks for four things in COLLABORATORS.md: classmates you discussed concepts with and what was discussed, every AI tool you used with what it did, online resources beyond those linked from the project page, and an explicit statement when nothing helped. Your file lists one tool and nothing else, and a line for each of the four items makes it complete:

```
Classmates: <names and what we discussed, or "none">
AI tools: <each tool, what I asked it, how its answer shaped the schema, loader or queries>
Online resources: <links, or "none">
```

### Repository

analysis.duckdb (274 KB) and the Useless/ folder (a notebook, 2 PNGs and a schemas folder) are committed, and no file in the repository refers to them. They are small and cost nothing here. `git rm analysis.duckdb` removes the database file, and a `*.duckdb` line in .gitignore keeps a later analysis run from committing another one. Move anything you want to keep from Useless/ (the notebook, for example) into a docs/ folder, and run `git rm -r Useless` for the rest. Commit messages that say what changed ("Add zone lookup download") are easier to read than "Added P1".

### schema.md

schema.md reads best when each difference has one of the three labels from the project page: diagram ambiguity, reviewer misread, or flaw found. Your sentences already say whose diagram or schema each difference belongs to, and the stray "(3)" in the Taxi Zone section is the one place a label appears. Writing the label at the end of every item makes the record complete.

## Before Project 2 and 3

- Index the columns your queries filter and join on, and measure each change. `CREATE INDEX trip_point_zone_type_idx ON Trip_Point (taxi_zone, trip_type)` serves q03, and `CREATE INDEX price_total_idx ON Price (total_amount)` serves q02 and q08. q05 and q07 read every row of their tables, so expect no help there. Run `EXPLAIN (ANALYZE, BUFFERS)` before and after each index. An index is a separate, sorted structure that the database keeps up to date on every write (Textbook Ch. 14.1), and the PostgreSQL index types lecture covers partial and multi-column indexes.
- Trip_Point has about 7 million rows, which is enough to show differences between plans. The join algorithms lectures explain how the planner chooses between hash, merge and index nested-loop joins (Textbook §15.3.1, p. 719; §15.6.3, p. 742).
- Switch the load to `COPY`, as in the ETL example. Project 3 repeats the load many times.
- Revisit the constraints from the views, constraints and triggers lecture (Textbook §7.1-7.2, p. 311).

## Next steps, ordered by value

1. Add `fetch_raw()` to load.py and read the files from data/raw.
2. Add progress lines, final row counts and error handling to load.py.
3. Fix the zone column order, drop the "nan" replacement and the apostrophe removal, and send rows with `cur.copy`.
4. Declare pyarrow in pyproject.toml, and drop python-dotenv or declare it.
5. Add a `COMMENT ON TABLE` line for each of the 9 tables to schema.sql.
6. Add the green trip file and change trip_time to timestamptz.
7. Rewrite q01, q05, q06 and q08 as shown.
8. Add a stakeholder to the README and the missing cardinalities to the diagram.
9. Make both reconstruction files valid PostgreSQL and add the decisions the diagrams left open.
10. Compare A.sql and B.sql with your schema in schema.md, and add a closing paragraph.
11. Move psycopg into the base dependencies, and keep the query-results step out of load.py.
12. Add the README setup steps, the `.env.example` comments and the four COLLABORATORS.md lines.
13. Remove analysis.duckdb and the Useless/ folder from the repository.
14. Add the indexes and save `EXPLAIN (ANALYZE, BUFFERS)` plans as a baseline for Project 2.

## Note on the NYC TLC download links

The TLC trip record page now serves its files from https://d37ci6vzurychx.cloudfront.net/, and the older Amazon S3 bucket paths (s3.amazonaws.com/nyc-tlc/...) now return HTTP 403. That change could not have been known when the project was submitted, so nothing was lost for it.

Your data/source.md already gives the CloudFront URL for the April yellow file. The working URLs are https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-04.parquet, https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv and, for the second trip file, https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2024-04.parquet. Each returned the file when checked on Oct 14. Add the zone and green URLs to data/source.md, and call urllib.request.urlretrieve for any file that is missing, as in the ETL example above, so that a reader who clones the repository can run the load from an empty data/raw folder.

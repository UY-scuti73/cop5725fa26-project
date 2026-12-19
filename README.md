# NYC Taxi Trip Database and Map

A PostgreSQL database of NYC TLC trip records (yellow taxis, green taxis,
for-hire vehicles and high-volume for-hire vehicles such as Uber and Lyft),
the SQL written for COP5725 Projects 1-3, and an interactive map of the trips.

The map runs out of the box on a small local test database. This README
explains how to load the real TLC data into **your own** PostgreSQL database
and point everything at it.

## Repository layout

```
.env                    DATABASE_URL= (fill in; never committed)
pyproject.toml          Python dependencies (installed with uv)
uv.lock                 exact package versions for uv sync
Artifact/               the map app: app.py, sql/, static/ (see Projects/FinalProject/README.md)
data/
  load.py               loads trip files from their URLs into PostgreSQL
  schema.sql            the tables load.py creates
  taxi_data/
    sources.txt         the list of trip-file URLs load.py reads
    source/             lookup tables and the taxi zone shapefile
  sample_data/          small local data
    *_sample.csv        10,000 trips of each service, in the TLC file format
    schema.sql          the schema the local test database is built from
    taxi_test.duckdb    local test database (built on first run, not committed)
Projects/               the course write-ups, one folder per project
  README.md, COLLABORATORS.md, run_all.sh, .env.example
  Project1/  Project2/  Project3/  FinalProject/
```

## Quick start: the map on test data

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/). From the repo root:

```bash
uv sync
uv run Artifact/app.py
```

The first run builds `data/sample_data/taxi_test.duckdb` (60,000 synthetic
April 2024 trips, the same every time) and opens the map at
http://127.0.0.1:8050/. Add `--warning` to show visitors a pop-up saying the
site uses test data.

## Using your own database

### 1. Get a PostgreSQL database

Any PostgreSQL 14+ server works: a local install, a hosted one (Neon,
Supabase, RDS, ...) or Docker:

```bash
docker run --name taxi-db -e POSTGRES_PASSWORD=taxi -e POSTGRES_DB=taxi -p 5432:5432 -d postgres:16
```

### 2. Put its address in `.env`

The repo root has a `.env` file with one line. Fill it in:

```
DATABASE_URL=postgresql://postgres:taxi@localhost:5432/taxi
```

The format is `postgresql://USER:PASSWORD@HOST:PORT/DBNAME`
(`Projects/.env.example` has more examples). `.env` is in `.gitignore`, so
your password stays out of git. Every script reads it through
`uv run --env-file .env ...`.

### 3. Check the connection with the sample files

```bash
uv run --env-file .env data/load.py --reset --sample
```

This creates the tables from `data/schema.sql` and loads the four
small CSV files in `data/sample_data/` (40,000 trips) in a few seconds.

**`--reset` drops and recreates the project's tables** (`Trip`, `Price`,
`Taxi_Zone`, ...) every time. Use a database, or at least a schema, that
holds nothing else with those names.

### 4. Load the real data

```bash
uv run --env-file .env data/load.py --reset
```

This loads every file listed in `data/taxi_data/sources.txt`: by default the
April 2024 yellow, green, FHV and high-volume FHV files. The files are read
straight from the TLC's URLs, so nothing has to be downloaded by hand.
DuckDB streams each parquet file in batches; if that can't start, the file
is downloaded to a temporary folder instead (3 tries) and deleted afterwards.
Everything is loaded in one transaction, so a failed load leaves the
database as it was.

Useful options:

| Option | What it does |
|---|---|
| `--row-cap 50000` | At most this many trips per file. Good for a first try. Can also be set as `ROW_CAP=50000` in `.env`. |
| `--month 2024-05` | Load the four TLC files for that month instead of `sources.txt`. Repeat it for several months. |
| `--services yellow,green` | Only these services (`yellow`, `green`, `fhv`, `fhvhv`). |
| `--url URL_OR_PATH` | Load one file (a URL or a local `.parquet` / `.csv`). Repeatable. |
| `--sources my_list.txt` | Use another list of files. |
| `--hv-step 1` | Keep every high-volume trip. The default keeps every 10th, because that file alone has about 20 million trips a month. |
| `--fetch download` | Download each file to a temporary folder instead of streaming it. |

To load your own selection of files permanently, edit `sources.txt`: one URL
or path per line. The service is read from the TLC file name
(`yellow_tripdata_2024-04.parquet`); for other names put the service first,
e.g. `yellow https://example.com/my_trips.parquet`. Every month's URLs are on
the [TLC trip record page](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

A full month is several million trips and takes a while; start with
`--row-cap` to check everything works.

### 5. Point the map at it

```bash
uv run --env-file .env Artifact/app.py --source db
```

The app only reads (every query runs in a read-only transaction). To check
every data route against your database without opening a browser:

```bash
uv run --env-file .env Artifact/smoke_test.py --source db
```

### 6. Run the course queries (optional)

```bash
bash Projects/run_all.sh --skip-load
```

This runs the Project 1 queries, the Project 2 analytics, the Project 3
benchmarks and then the map, all against `DATABASE_URL`. Note that the
Project 1 queries and Project 3 benchmarks overwrite their saved results in
`Projects/Project1/queries/results/` and `Projects/Project3/bench/`.

## Using a different database for the website

The map has two backends that run the same SQL files in `Artifact/sql/`:

- `--source test` (default): DuckDB, `data/sample_data/taxi_test.duckdb`.
  Rebuild it with `uv run Artifact/make_test_db.py --trips 60000 --seed 42`.
- `--source db`: PostgreSQL at `DATABASE_URL`.

Both return the same JSON from the app's `/api/...` routes, so a front end
can switch between them without changes.

> This file is the course write-up for Projects 0-3 and the Final Project.
> Paths below are from the repo root. Each project's files are in
> `Projects/Project1/`, `Projects/Project2/`, `Projects/Project3/` and
> `Projects/FinalProject/`; the data and loader are in `data/`; the map app is
> in `Artifact/`. To load the data into your own database, see the root
> `README.md`.

# Project 0

## Information

Name - Jacob Busekrus

Program - CISE, Computer Science, MS, No-Thesis

## Data
NYC Taxi Routes, Yellow, April 2024

I chose April 
because that is the month my birthday is in, and I feel that 
yellow taxis will have more data because they feel more common.

## Install Commands

I made a new conda environment because psycopgm was not
installing properly. I also installed duckdb, but had to use a force 
keyword because it was not working properly without it.

```bash
conda create --name DatabaseSystems python=3.11
conda activate DatabaseSystems
pip install psycopg
pip install duckdb --force
```

>AI: Gemini 3.1 was used to help me understand how to create
> and switch conda environments.

## Parquet Format
The parquet format is unique because it is column based
instead of row based like CSV. This allows querying to take only the column(s)
needed and can speed up fetching times orders of magnitude faster than row based
queries. For example, if you needed to take an average of a column of data, it would
be inefficient to fetch every row, and only use the specified column of that row.

## Semester Plans
I would like to use something in machine
learning or graph theory to make predictions from taxi routes.

# Project 1

## Design Scenario

Creating a database that holds the taxi zones, trips, and payments.

There are four main categories of relations in my schema. The zones relations hold information
about the different taxi zones in NYC. This was obtained by a separate csv file also on the NYC
taxi website. The next type is the codes. There are four types of codes for payments, vendors, and
flags. These are each stored in their own relation containing the code and a description of what
each code means. Then there is the payment relations expressing the cost of the trip, and how
the trip was paid for. These are both weak relations dependent on the trip. And finally there is
the trip relation that explains information about the trip and references other relations. The trip
is the central relation to the database.

## Fetch & Run Data

All data can be obtained by running the load.py script. It created the schema from schema.sql
gets the data from `taxi_yellow-04.parquet` and `taxi_zone_lookup.csv` and compiles it into
sql INSERT statements.

The Project 1-3 loader is kept at `Projects/Project1/load.py`. The current loader is
`data/load.py`: it reads the trip files straight from their URLs (listed in
`data/taxi_data/sources.txt`), so nothing has to be downloaded first.

Doing one INSERT statement for each entry takes way too long, but putting all entries in one
INSERT statement uses too much ram and crashes. So I got around it by splitting it up in
INSERT statements each containing 10,000 entries. So it still cuts the time per INSERT command
lag by 10,000 but also removes the space per query by roughly 300.

## How To Run A Query

The load.py file runs and stores all 8 queries. This is the main and tested version. But to run an individual file you can just
run: 

```psql "$DATABASE_URL" --csv -f Projects/Project1/queries/q0#.sql | head -n 101 > Projects/Project1/queries/results/q0#.csv```

## Subset
I used the entirety of the yellow taxi dataset for April. And the entirety of the Taxi Zone
Lookup csv file.

## Caveats
There were some data points that resulted in nan instead of an actual response. I just replaced
it with either a 0 or N or 99 depending on what table.

# Project 2

## Queries Coverage

The queries I designed answer a multitude of different analytical questions. 
Many of which using aggregate functions and joins between the trip and various other 
entities.

## How to run analytics

```
uv run --env-file .env Projects/Project2/analytics/run_queries.py
```

## Analytics Pointer

Full information about queries at `Projects/Project2/analytics/README.md`

## Disclaimer

Some of the recommendations made in `Projects/Project1/project1Grade_UY-scuti73.md` are intended to be implemented
in between P2 and P3 when I have more time. The critical fixes like adding green taxi data
and imports have been implemented.

# Project 3

## Tuning Markdown File
Tuning File: `Projects/Project3/tuning.md`

## Notable Improvements
There were some runs which improved dramatically. `b07` and `b08` were especially optimistic.
These improved on an order of magnitude of $10^3$ and $10^5$. These were caused because
the index was able to properly tackle the bottleneck, unlike the other queries which only
slightly helped the overall runtime, but did not open the bottleneck. But of those, `b05`
performed the best with a $1.78$ times speedup.

## Default Row Cap
Rows were capped at 5000 but the queries mostly generated
selections that got nowhere near 5000. My computer was fine.

## Reproduction Recipe
Everything is ran through `Projects/Project3/run_benchmarks.sh`. To do it, open
a Git Bash Terminal in the repo root and run the following command:

```
bash Projects/Project3/run_benchmarks.sh
```

If loading from an empty database run these commands together:

```
uv run --env-file .env data/load.py --reset
bash Projects/Project3/run_benchmarks.sh
```

`load.py` reads the 2024-04 trip files from the NYC TLC URLs in
`data/taxi_data/sources.txt`, so there is nothing to download by hand.

This is the contents of `run_benchmarks.sh`:
```bash
#!/usr/bin/env bash
set -euo pipefail

# Runs from the repo root (where .env and pyproject.toml are), wherever it is called from.
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

BENCH=Projects/Project3/bench
uv run --env-file .env $BENCH/changes.py after
uv run --env-file .env $BENCH/benchmark.py before
uv run --env-file .env $BENCH/changes.py before
uv run --env-file .env $BENCH/benchmark.py after
uv run --env-file .env $BENCH/changes.py after
```

## Requirements

Aggregations: `[b01, b04, b06, b08]`

Joins Across Tables: `[b02, b04]`

Ranges: `[b03, b04, b05]`

Point Lookups: `[b02, b05, b07]`

# Final Project

## Title

NYC Interactive Taxi Map

## Project Summary

The final artifact is an interactive taxi map using the
NYC taxi information database constructed throughout the semester.
It uses modified queries from P1 - P3 in conjunction with a python leaflet map, 
dash settings options, and 4 unique views that displays a variety of different information.
Claude code was used as a tool to implement the map and modify my queries to be versitile
and develop a project that realized my vision for the dataset.

## Start command

```
bash Projects/run_all.sh
```

## Sample Data

The sample files are in `data/sample_data/` (made by `Projects/Project1/data/sample_parquet.py`).
Sample data takes every nth trip from each transportation file to get to the 10,000 threshold. So it should
still have significant informational integrity. It does not just take values from one day, but throughout the whole
month of April 2024.
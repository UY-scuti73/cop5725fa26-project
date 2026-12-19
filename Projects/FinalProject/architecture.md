# Architecture

```mermaid
flowchart LR
    subgraph Sources["Data sources"]
        TLC["NYC TLC parquet files<br/>April 2024: yellow, green, FHV, HVFHV"]
        SHP["TLC taxi zone shapefile<br/>+ zone lookup CSV"]
    end

    subgraph Storage["Databases"]
        PG[("PostgreSQL on HiPerGator<br/>schema.sql tables")]
        DDB[("DuckDB test database<br/>60,000 synthetic trips")]
    end

    subgraph Server["Python server: Artifact/app.py"]
        FLASK["Flask /api/... routes<br/>parse + validate filters"]
        DATA["data.py<br/>loads sql/*.sql, binds :placeholders,<br/>read-only transactions, 24-result cache"]
        GEO["geo.py<br/>shapefile to GeoJSON (cached)"]
        DASH["Dash layout<br/>trip filter controls"]
    end

    subgraph Browser["Browser"]
        FILTERS["Dash filters<br/>services, boroughs, dates, hours, days"]
        JS["app.js + Leaflet<br/>4 map types, panels, charts,<br/>animation, PNG export"]
    end

    TLC -- "data/load.py" --> PG
    TLC -. "same schema.sql,<br/>make_test_db.py" .-> DDB
    PG -- "SSH tunnel, psycopg" --> DATA
    DDB -- "duckdb" --> DATA
    SHP --> GEO
    DATA --> FLASK
    GEO --> FLASK
    DASH --> FILTERS
    FILTERS -- "clientside callback<br/>window.tripMapFilters()" --> JS
    JS -- "fetch /api/stats, /api/flows,<br/>/api/top, /api/percentiles" --> FLASK
    FLASK -- "JSON" --> JS
```

The system has three layers. At the bottom is the data. `data/load.py` reads the
NYC TLC parquet files for April 2024 and loads them into the normalized
PostgreSQL schema (`schema.sql`) on HiPerGator: a `Trip` table, `Taxi_Trip` and
`For_Hire_Trip` for each service family, `Trip_Point` for pickups and dropoffs,
`Price` and `Payment`, and small lookup tables. Because the real database is
only reachable through an SSH tunnel to a SLURM job, `make_test_db.py` runs the
same `schema.sql` in DuckDB and fills it with 60,000 synthetic trips. The app
can therefore run anywhere and switch to real data with one flag
(`--source db`).

The middle layer is a single Python process started by `app.py`. Flask serves
the JSON routes, and every query lives in its own file under `sql/`. `data.py`
reads those files, turns the `:name` placeholders into DuckDB or psycopg
parameters (values are never pasted into SQL), runs each Postgres query in a
`READ ONLY` transaction, and keeps the last 24 results in memory. The SQL does
the heavy work: grouping trips per zone and service, counting zone-to-zone
flows, picking the top N trips, and ranking zones with the window functions
`PERCENT_RANK`, `CUME_DIST`, `RANK` and `NTILE`. `geo.py` converts the TLC
shapefile into GeoJSON once and caches it, so the map needs no GIS libraries.

The top layer is the browser. Dash renders the trip filters into the page
template (`static/index.html`), and a clientside callback hands their values
to `app.js` without a server round trip. `app.js` fetches the route for the
current map type (Area stats, Trip flows, Top / bottom trips or Zone
percentiles) and draws the result with Leaflet, along with the stats panels,
the cumulative distribution chart and the flow animation. The SQL returns
per-service sums rather than final numbers, so ticking a service or switching
between zones and boroughs is recomputed in the browser instantly. Only a new
filter or ranking setting goes back to the database, and if that takes more
than a second the map shows a loading spinner.

## Indexes

Indexes used in the project:

- `idx_trip_point_pickup_time_trip`
- `idx_trip_point_pickup_zone_trip`
- `idx_trip_point_dropoff_time_trip`
- `idx_payment_rate_code_trip`
- `idx_price_total_amount_desc`
- `idx_zone_borough`

## Queries reused from `Projects/Project1/queries/` and `Projects/Project2/analytics/`

None of the files are run as-is. The Project 1 and 2 queries only cover yellow
taxis and have fixed values. The app's versions cover all four services and
take the map's filters as placeholders.

| App query | Based on | What was reused |
|---|---|---|
| `zone_percentiles.sql` | `analytics/a04-cumulative-distribution.sql` | The average total cost per pickup zone, ranked with `PERCENT_RANK()` and `CUME_DIST()`. It adds `RANK()`, `NTILE(4)`, `PARTITION BY` borough and a choice of measure. |
| `top_trips.sql` | `analytics/a07a-naive.sql`, `a07b-window.sql`, `queries/q08.sql` | The "most expensive trips" ordering, `ORDER BY total DESC, trip_id` with `LIMIT` (a07a, chosen over the `RANK()` version in a07b), plus q08's join from `Price` to the pickup `Trip_Point` and `Taxi_Zone` to place each trip on the map. `COUNT(*) OVER ()` reports how many trips were ranked. |
| `zone_stats.sql` | `queries/q03.sql`, `q04.sql`, `q05.sql`, `analytics/a06-cte-pipeline.sql`, `a10-price_stats.sql` | Pickup zone to borough join for the borough filter (q03), airport-fee trips (q04), the payment-type mix (q05), passengers per zone (a06), and averages of each fee in `Price` (a10). These are folded into one grouped pass per zone and service. |
| `flows.sql` | `analytics/a06-cte-pipeline.sql` | The self-join of `Trip_Point` pickup to dropoff on `trip_id` |
| `hourly_counts.sql` | `analytics/a03-period-over-period.sql` | Counting pickups from `Trip_Point.trip_time` per time period (per hour here, per day in a03) |
| `zones.sql` | `queries/q01.sql` | The `Taxi_Zone` lookup, for every borough instead of only Manhattan |


## What did not work

- **Connecting to the real database reliably.** Postgres runs as a 4-hour
  SLURM job, and each new job lands on a different node and port. The SSH
  tunnel kept pointing at the old node, and the cached connection info was
  stale, so connections failed until the node and port were looked up again.
  This is why the DuckDB test database exists.
- **Fast loading on the full database.** Each new combination of filters
  scans every matching trip, so the first load on millions of rows takes
  several seconds. Doing the service and borough roll-ups in the browser and
  caching results helps with repeat views, but not with the first query.
- **Normalization.** Checking the schema showed `For_Hire_Trip` and `Price`
  are only in 3NF/2NF: `hv_licence_number → high_volume`,
  `dispatching_base_num → hv_licence_number`, and `total_amount` is derived
  from the fee columns. They were not changed for this submission.
- **Using Dash for the whole page.** Rebuilding the map, animation and charts
  as Dash callbacks would have meant a server round trip for every hover and
  click. Dash ended up handling only the filters. Its controls also needed
  extra work to look like the original design: Dash has no native date input,
  so the dates use `DatePickerSingle`, which is styled to match.
- **Edge bundling at borough level.** With only five boroughs, every bundled
  line passes through the city centre and the map turns into a single knot,
  so bundling is only useful at zone level.

## What I would change with another month

- **More months than April 2024, to track trends.** The loader and test data
  cover one month only. With more months loaded, the app could add a month
  picker and a time-series view: how a zone's average fare, trip count or
  percentile changes month to month, and how services such as yellow taxis
  and high-volume FHVs gain or lose share over time.
- **Pre-aggregated summary tables** (per zone, day, hour and service), so the
  page reads thousands of rows instead of scanning millions of trips.
- **A stable database host** instead of a time-limited SLURM job, so the real
  data works without rebuilding the SSH tunnel.

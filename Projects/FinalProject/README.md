# NYC Trip Map

An interactive web map of NYC taxi and for-hire trips, built on the project
database. All of the app's code is in the repo's `Artifact/` folder; this README
sits in `Projects/FinalProject/`.

Contents:

1. [What it does](#1-what-it-does)
2. [Install](#2-install)
3. [Run](#3-run)
4. [Test](#4-test)
5. [Reading and extending the code](#5-reading-and-extending-the-code)
6. [Known limitations](#6-known-limitations)

---

## 1. What it does

The app colours NYC's 263 TLC taxi zones (or the boroughs) using trip data
from the project database. It covers yellow taxis, green taxis, for-hire
vehicles (FHV) and high-volume FHVs (Uber, Lyft and similar).

It runs locally in the browser. A small Python server runs the SQL in
`Artifact/sql/` and sends the results to the page.

It works with either of two data sources:

- **Test data:** a synthetic DuckDB database of 60,000 April 2024 trips. It is
  built from `data/sample_data/schema.sql` and saved as
  `data/sample_data/taxi_test.duckdb`, so it needs no network or SSH.
- **The real database:** the project's PostgreSQL database on HiPerGator,
  reached through an SSH tunnel. Every query runs in a
  `SET TRANSACTION READ ONLY` transaction, so the app can't change any data.

### Map types

Pick one from the **Map type** dropdown at the top of the left panel. Each
has its own settings and drilldowns.

**Area stats**

- Colours each zone or borough by one of 26 values: cost, fees, duration,
  speed, passengers, payment mix and more.
- Click an area for a detail view comparing it with the rest of the city.
- The right panel shows summary cards, a by-service table, a trips-by-hour
  chart, and the highest and lowest areas.

**Trip flows**

- Draws lines between zones or boroughs. Busier routes are thicker, more
  strongly coloured, or both.
- Lines bend to the right of the direction of travel so A→B and B→A don't
  overlap. You can also combine them into one A↔B line.
- Click an area to show only the flows leaving it, arriving at it, or both.
- Circles show trips that start and end in the same area.
- *Hierarchical edge bundling* (a checkbox, after Holten 2006) routes each
  line zone → its borough's centre → city centre → the other borough's
  centre → zone, smoothed into a curve. The strength slider blends between
  that path and a straight line.
- **The right panel animates the flows.**
  - Dots travel along each line, one dot per trip, so a 20-trip line sends 20
    dots over the animation length.
  - With more than 5,000 trips, each dot stands for several trips.
  - Controls: play/pause, scrub, length, trip speed, loop, dot size, motion
    trails, and fading the lines while it plays.

**Top / bottom trips**

- Finds the N individual trips with the highest or lowest value of one
  measure (total cost, duration, speed, tip and others).
- Puts a dot on each trip's pickup or dropoff zone or borough. Areas with more
  of those trips get bigger or more strongly coloured dots.
- The ranked trip list is in the left panel. Click a row to jump to it.

**Zone percentiles** (SQL window functions)

- Ranks every zone's average against the other zones with `PERCENT_RANK()`,
  `CUME_DIST()`, `RANK()` and `NTILE(4)`.
- Builds on Project 2's `Projects/Project2/analytics/a04-cumulative-distribution.sql`.
- Settings:
  - the measure: total cost, base fare, tip, distance or duration
  - pickup or dropoff zone
  - a minimum trip count
  - "Compare each zone with": all NYC zones, or only zones in its own borough
    (`PARTITION BY` borough)
- The map colours zones by percentile or by quartile.
- The right panel has:
  - summary cards
  - a **cumulative distribution chart**: x = zone average, y = `CUME_DIST`,
    with one line per borough when ranking within boroughs
  - the full ranking table
  - the exact window-function values for the selected zone
  - the SQL in use
- Click a zone, a chart dot or a table row to select that zone.

### Shared features

- **Trip filters** apply to every map type: services, pickup and dropoff
  borough, date range, hour range, and all days / weekdays / weekends. They
  are built with Dash (section 5).
- **Hover** over a zone to see its name, borough, zone ID and TLC service area.
- **Base map:** "Show base map" hides the street map. "Highlight NYC zones"
  dims everything outside the taxi zones.
- **Loading state:** if a query takes more than a second, the map blurs and a
  spinner with "Running query…" appears until the data arrives.
- **PNG export:** "Export map as PNG" downloads the map alone with its legend,
  at a fixed size framing all five boroughs and Newark Airport (about
  1716 × 1740 px).
- **Saved settings:** every setting is remembered in the browser between
  visits.

---

## 2. Install

### Requirements

| What | Version / notes |
|---|---|
| Python | 3.11 or newer (developed on 3.12) |
| [uv](https://docs.astral.sh/uv/) | Installs the packages and runs the scripts. pip works too (see below). |
| A modern browser | Chrome, Edge or Firefox, **with internet access**. The map libraries load from public CDNs, and the base map tiles come from OpenStreetMap. |
| The repo's data files | `data/sample_data/schema.sql`, `data/taxi_data/source/taxi_zone_lookup.csv` and `data/taxi_data/source/taxi_zones/taxi_zones.*` (the TLC shapefile). All are already in the repo. |
| Real data only | A PostgreSQL database (HiPerGator through an SSH tunnel, or your own; see the repo's root `README.md`) and `DATABASE_URL` set in the root `.env` |

### Python packages

These are listed in the repo's `pyproject.toml` and pinned in `uv.lock`:

| Package | Used for |
|---|---|
| `dash` (≥ 4.5.2) | The web server and the trip filters. It installs Flask, Werkzeug and Plotly with it. |
| `duckdb` | Runs the SQL on the local test database |
| `psycopg[binary]` | Connects to the real PostgreSQL database |
| `python-dotenv` | Reads `DATABASE_URL` from `.env` |
| `pandas` (with `numpy`) | Generates the synthetic test trips (`make_test_db.py`) |
| `pyarrow` | Fast data hand-off between pandas and DuckDB |

### Browser libraries

These load automatically from a CDN, so there is nothing to install:

- Leaflet 1.9.4
- topojson-server 3.0.1
- topojson-client 3.1.0
- html-to-image 1.11.11

### Commands (Windows PowerShell, from the repo root)

1. Install uv, if you don't have it:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. Create `.venv` and install every package from `pyproject.toml` / `uv.lock`:

   ```powershell
   uv sync
   ```

   **Without uv**, create the environment and install the packages with pip:

   ```powershell
   python -m venv .venv
   ```
   ```powershell
   .venv\Scripts\Activate.ps1
   ```
   ```powershell
   pip install "dash>=4.5.2" duckdb "psycopg[binary]" "python-dotenv>=1.2.4" pandas pyarrow
   ```

3. **Optional:** build the test database now. Otherwise it is built
   automatically on the first run, as `data/sample_data/taxi_test.duckdb`:

   ```powershell
   uv run Artifact/make_test_db.py --trips 60000 --seed 42
   ```

### Real database setup (optional)

1. The repo root has a `.env` file containing `DATABASE_URL=` (see
   `Projects/.env.example` for the format).

2. Edit `.env` so `DATABASE_URL` points at the tunnel's local port, e.g.
   `postgresql://USER:PASSWORD@localhost:15432/DBNAME`.

3. On HiPerGator, check that the Postgres job is running and get its node and
   port:

   ```
   squeue -u $USER
   ```
   ```
   pg-info.sh
   ```

4. On your computer, open the tunnel and leave it running. Use the node and
   port from step 3:

   ```powershell
   ssh -N -L 15432:<node>.ufhpc:<port> <gatorlink>@hpg.rc.ufl.edu
   ```

   The node and port change each time the Postgres job restarts (it has a
   4-hour limit). When the connection starts failing, check them again and
   reopen the tunnel.

---

## 3. Run

`Artifact/app.py` is the only file you run.

**Terminal**, from the repo root:

```powershell
uv run Artifact/app.py
```

That uses the test data (the default). It builds the test database first if
it's missing.

For the real database (start the SSH tunnel first):

```powershell
uv run --env-file .env Artifact/app.py --source db
```

**PyCharm:**

1. Open `Artifact/app.py` and press Run. Make sure the interpreter is
   the repo's `.venv`.
2. To switch data sources, set `USE_TEST_DATA` near the top of `app.py`:
   `True` = test data (the default), `False` = the real database.
3. Or put `--source db` / `--source test` in *Run > Edit Configurations >
   Parameters* to override it for one run.

`.env` is loaded automatically.

A browser tab opens at http://127.0.0.1:8050/. Stop the server with
**Ctrl+C** (or the Stop button in PyCharm).

| Option | Meaning |
|---|---|
| `--source test` / `--source db` | Test data or the real database (default: `USE_TEST_DATA` in `app.py`) |
| `--port 8050` | Web server port |
| `--host 127.0.0.1` | Address to listen on (default: this computer only) |
| `--rebuild-test-db` | Regenerate the test database before starting |
| `--test-trips 60000` | Number of trips when (re)building the test database |
| `--no-browser` | Don't open a browser tab |
| `--warning` | Show a pop-up when the site opens saying it uses test data, with a link to the [data-loading repo](https://github.com/UY-scuti73/cop5725fa26-project). Close it (button or Esc) and the site works as normal. It shows once per browser tab; reloading doesn't bring it back. |

Only one copy can use a port at a time. If you get "Port 8050 is already in
use", stop the other copy (e.g. in PyCharm) or pass `--port 8051`.

---

## 4. Test

### Smoke test (automated, under a minute)

`Artifact/smoke_test.py` runs the app in-process with Flask's test
client, so it needs no free port and opens no browser. It checks:

- **The page:** the HTML, JavaScript and CSS load, and Dash renders all eight
  trip filters.
- **Lookups:** the zone list, the date range and the 263 zone shapes.
- **Every SQL file** runs, with sanity checks on the results:
  - filters reduce the trip count
  - the top-25 trips come back sorted highest first
  - `PERCENT_RANK` / `CUME_DIST` stay between 0 and 1 and rise with the
    average
  - `RANK` 1 is the highest average
  - `PARTITION BY` borough gives each borough its own #1
- **Bad input** gets an HTTP 400 error instead of a crash.

On test data (it builds the test database if missing):

```powershell
uv run Artifact/smoke_test.py
```

Against the real database (SSH tunnel up):

```powershell
uv run --env-file .env Artifact/smoke_test.py --source db
```

Each check prints `PASS` or `FAIL`. The run ends with "All checks passed."
(exit code 0) or lists what failed (exit code 1).

### Demo flow (manual, about 5 minutes)

Start the app (`uv run Artifact/app.py`) and follow these steps in the
browser tab that opens.

1. **Area stats.** The map opens colored by *Average total cost*.
   - Hover a few zones to see their names and values.
   - Click **JFK Airport**. The right panel shows its detail view, and the
     hour chart switches to that zone.
   - Change *Value to map* to **Trip count**, then click **Boroughs**.
2. **Filters.** In *Filter trips*:
   - Set *Only trips from* to **Manhattan** and pick **Weekdays**. The map
     and the status line at the bottom left update ("… trips used").
   - Set *From* to a later date than *To*. The dates swap automatically.
   - Untick **Yellow taxi** under *Services*. The numbers change at once,
     with no new query.
3. **Trip flows.** Switch *Map type* to **Trip flows**.
   - Click a borough to focus on its flows, then click it again.
   - Choose **Zone to zone** and tick **Hierarchical edge bundling**.
   - In the right panel, press **▶ Play** to watch the trip animation.
4. **Top / bottom trips.** Switch to **Top / bottom trips**.
   - Set N to **100**. Dots mark where the 100 most expensive trips start.
   - Click a row in the trip list to jump to it.
5. **Zone percentiles.** Switch to **Zone percentiles**.
   - Hover a zone to see its percentile, rank and quartile.
   - Click a dot in the *Cumulative distribution* chart. The map zooms to
     that zone, and the panel shows its `PERCENT_RANK`, `CUME_DIST`, `RANK`
     and `NTILE` values.
   - Choose **Its own borough**. The chart splits into one line per borough.
6. **Export.** Press **Export map as PNG** and open the downloaded image.
7. **Loading state.** Run the app with `--source db`. Queries over millions of
   trips take more than a second, so the blur and the "Running query…"
   spinner appear. On the small test data, most queries finish too fast to
   show it.

---

## 5. Reading and extending the code

### Where to start

Read in this order (paths are inside `Artifact/`):

1. **`app.py`.** This is the entry point:
   - the `USE_TEST_DATA` setting
   - the Flask `/api/...` data routes
   - `filter_panel()`, the Dash trip filters
   - the Dash callback that hands the filters to the page
   - `main()`, which starts the server
2. **`static/app.js`.** This is everything the map does in the browser:
   - `main()` at the bottom: start-up
   - `loadData()` and `filterParams()`: which `/api/` route is called, with
     which parameters
   - `render()`: dispatches to one section per map type (`renderAreasMode`,
     `renderFlowsMode`, `renderTopMode`, `renderRankMode`), each under its
     own `/* ---------- … ---------- */` heading
   - `syncControls()` / `wireControls()`: the settings inputs
3. **`data.py`.** This runs the queries:
   - `Backend.query()` loads a `.sql` file and binds its placeholders
   - `_cached()` keeps the last 24 results in memory
   - one method per data route
4. **`sql/*.sql`.** Each file explains its question and lists its
   placeholders at the top.

### Files

| File (in `Artifact/`) | Purpose |
|---|---|
| `app.py` | Entry point: Dash/Flask server, `/api/...` routes, Dash trip filters |
| `data.py` | Loads the `sql/` files, fills in placeholders, runs them on DuckDB (test) or Postgres (real), caches results |
| `sql/zone_stats.sql` | Area stats: trip count plus `SUM`/`COUNT` of every measure per zone and service |
| `sql/hourly_counts.sql` | Trips per zone, service and pickup hour (the hour chart) |
| `sql/flows.sql` | Trip counts per (pickup zone, dropoff zone, service) |
| `sql/top_trips.sql` | The N highest or lowest trips by one measure |
| `sql/zone_percentiles.sql` | `PERCENT_RANK`, `CUME_DIST`, `RANK` and `NTILE` over each zone's average (from `Projects/Project2/analytics/a04`) |
| `sql/zones.sql`, `sql/date_range.sql` | Zone lookup and the available dates |
| `geo.py` | Reads the TLC shapefile and converts it to lon/lat GeoJSON, with no GIS libraries needed. Cached in `cache/`. |
| `make_test_db.py` | Builds the test DuckDB (`data/sample_data/taxi_test.duckdb`) from `data/sample_data/schema.sql` plus synthetic trips |
| `smoke_test.py` | The automated smoke test (section 4) |
| `static/index.html` | The page; Dash uses it as its page template |
| `static/app.js` | Map, settings, statistics and animation panels |
| `static/style.css` | All styling, including light and dark mode and the Dash controls |

### How the pieces fit together

**Data flow**

1. The page asks the server for data with one request (`/api/stats`,
   `/api/flows`, `/api/top` or `/api/percentiles`), carrying the current
   filters as URL parameters.
2. `data.py` runs the matching `.sql` file.
3. The browser does the rest:
   - Area stats and Trip flows get per-service sums. The browser adds up
     whichever services are ticked and rolls zones into boroughs, so those
     changes need no new query.
   - Top trips and Zone percentiles rank in SQL, so changing services or
     ranking settings there runs a new query.

**Dash**

- **The filters:** the *Services* and *Filter trips* sections are Dash
  components:
  - `dcc.Checklist` for the services
  - `dcc.Dropdown` for the boroughs and hours
  - `dcc.DatePickerSingle` for the dates
  - `dcc.RadioItems` for the days
- **Passing filters to the map:** a client-side Dash callback passes their
  values to `window.tripMapFilters` in `app.js`.
- **The rest of the page:** `static/index.html` is Dash's page template, and
  `{%app_entry%}` marks where the filters go. Everything else on the page is
  plain HTML and JavaScript.
- **Remembering choices:** Dash's `persistence` keeps the filters between
  visits.

**SQL placeholders**

- **How they work:** the `.sql` files use named placeholders such as
  `:pickup_borough`. `data.py` converts them to `$name` (DuckDB) or
  `%(name)s` (psycopg) and sends the values separately, so values are never
  pasted into the SQL text.
- **Running a file by hand** (e.g. in psql): replace each placeholder with a
  value, such as `CAST('Manhattan' AS text)`. Use `'All'` to turn a borough
  filter off.

### Common extensions

**Add a value to Area stats**

1. Add `s_<key>` / `n_<key>` sums to `sql/zone_stats.sql`.
2. Add an entry to the `METRICS` list near the top of `app.js` with
   `kind: 'avg'`, a `fmt`, the services it applies to (`avail`) and a
   description (`desc`).

**Add a trip filter**

1. Add a Dash component in `filter_panel()` in `app.py`.
2. Add it as an `Input` to the client-side callback and include it in the
   object that callback passes on.
3. Send it in `filterParams()` in `app.js`.
4. Read it in `parse_filters()` in `app.py`.
5. Use it as a `:placeholder` in each `.sql` file.

**Add a map type** (the Zone percentiles mode is a worked example)

1. Write a `sql/<name>.sql` file.
2. Add a `Backend` method in `data.py` and an `/api/<name>` route in `app.py`.
3. In `app.js`:
   - add an entry to `MODES` and `ENDPOINTS`
   - add a branch in `filterParams()`, `loadData()` and `render()`
   - write a `render<Name>Mode()` section
4. In `index.html`, add a `<div class="mode-<name>">` block of settings and a
   `<option>` in the *Map type* dropdown.
5. In `style.css`, add the `.mode-<name>` show/hide rules.
6. Add checks to `smoke_test.py`.

---

## 6. Known limitations

**Data**

- The test data is synthetic: random April 2024 trips shaped like the real
  schema. Its patterns don't reflect real NYC travel.
- Ordinary (non-high-volume) FHV trips have no price data, so cost measures
  leave them out.
  - Passengers and payment type exist only for taxis.
  - Wait time, driver pay and wheelchair requests exist only for high-volume
    FHVs.
  - The app warns when the selected services don't report the chosen measure.
- Obviously broken values are left out of averages but still counted as
  trips. These include negative fares, trips under 30 seconds or over 300
  minutes, and trips of 200+ miles.
- Zones in the *Unknown* / *N/A* boroughs have no map shape. Their trips
  count in the totals but aren't drawn.
- `Taxi_Zone.latitude/longitude` aren't used. Shapes and centroids come from
  the TLC shapefile.

**Performance**

- Every new filter set re-scans the matching trips. On the full database a
  query can take several seconds, so narrow the date range to speed things
  up.
- Results are cached in server memory (the last 24), so repeat views are
  instant. The cache is lost when the server restarts.
- The zone list and date range are read once per server start. If new data is
  loaded into the database, restart the app.

**Real database**

- It is only reachable through an SSH tunnel to a HiPerGator Postgres job.
- The job's node and port change when it restarts (every 4 hours at most),
  and the tunnel must then be reopened. Until then, every query fails with a
  connection error.

**Map types**

- Zone percentiles works at zone level only, since ranking five boroughs
  against each other says little.
  - In "Its own borough" mode, Newark Airport (EWR) is the only zone in its
    group, so its percentile is always 0.
  - Each zone's average comes from at least the minimum trip count you set.
  - In this mode the service checkboxes show no per-service counts.
- Trip flow animation:
  - Dots follow the plain curved lines, even when edge bundling is on.
  - Trips that start and end in the same area aren't animated.
  - Above 5,000 trips, one dot stands for several trips.
- Edge bundling is most useful at zone level. At borough level every line
  passes through the city centre.
- Top / bottom trips returns at most 5,000 trips. Ties are broken by trip ID.

**Browser and server**

- The page needs internet access for the CDN libraries and the OpenStreetMap
  tiles. It doesn't work offline.
- The PNG export always uses a fixed zoom and size.
  - It leaves out the "© OpenStreetMap contributors" credit. If you publish an
    export that shows the base map, credit OpenStreetMap nearby, e.g. in the
    caption.
  - It needs the html-to-image library from its CDN.
- Settings are stored in the browser (localStorage), so they don't follow you
  to another browser or computer.
- The Dash dropdowns and date pickers show their own arrow icons and calendar,
  styled to match but not identical to the browser's built-in controls.
- The app uses Werkzeug's built-in server and listens on `127.0.0.1` by
  default. It is meant for local use, not for deployment on the internet.
- The layout is designed for desktop screens. It adapts to narrow windows,
  but phones are cramped.

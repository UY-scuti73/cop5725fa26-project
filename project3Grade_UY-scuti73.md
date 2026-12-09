# Project 3 notes for Jacob Busekrus

These notes list what worked, what cost points, tips that did not cost points, and what to take into the final project.

Graded commit: `v3` at `b5a4306711` (2026-11-14 12:02).

## Score

| Area | Points | Out of | How the points were assigned |
|---|---|---|---|
| Workload selection | 8 | 10 | [-1] workload mix short: range=1 (need 2-3); [-1] file names off the bNN-{lookup,range,agg,join}-slug pattern: b02-join_trip_by_taxiZone.sql, b03-range_tripPoint_by_tripDistance.sql, b04-join_trip_by_taxiZone.sql, b05-lookup_trip_by_tripTime.sql |
| Baseline measurements | 15 | 15 |  |
| Tuning interventions | 25 | 25 |  |
| Post-tuning measurements | 15 | 15 |  |
| tuning.md narrative | 25 | 25 |  |
| Repo hygiene | 9 | 10 | [-1] load.py has no row-cap environment variable |
| Total | 97 | 100 | |

## What worked well

- `bench/queries/` has 8 files (2 lookup, 1 range, 3 agg, 2 join): `b01-agg-vendors-by-distance`, `b02-join_trip_by_taxiZone`, `b03-range_tripPoint_by_tripDistance`, `b04-join_trip_by_taxiZone`, `b05-lookup_trip_by_tripTime`, `b06-agg-cost-by-taxiZone`, `b07-lookup_taxiTrip_by_cost`, `b08-agg-trip-by-tripDateAvg`.
- `schema-changes.sql` creates HASH, partial on `idx_trip_point_pickup_time_trip`, `idx_trip_point_pickup_zone_trip`, `idx_trip_point_dropoff_time_trip`, `idx_payment_rate_code_trip`, `idx_price_total_amount_desc`, `idx_price_total_amount_desc_trip`, `idx_zone_borough`.
- Warm medians from the committed summary.csv files improved on b07-lookup_taxiTrip_by_cost: warm median 11647.05 ms to 0.03 ms (388235.0x); b08-agg-trip-by-tripDateAvg: warm median 142.31 ms to 0.10 ms (1423.1x); b05-lookup_trip_by_tripTime: warm median 1184.79 ms to 624.71 ms (1.9x).
- `tuning.md` is the narrative report. It is the place a reviewer reads hypotheses against the plans in `bench/before/` and `bench/after/`.
- `bench/before/` and `bench/after/` contain environment.txt, timings.csv, summary.csv, and a plan file per query.
- Repository: tag `v3` points at `b5a4306711`, `bench/benchmark.py` matches the given script, and `.env` is not committed.

## What cost points

### Workload selection

Workload mix short: range=1 (need 2-3)

File names off the bNN-{lookup,range,agg,join}-slug pattern: b02-join_trip_by_taxiZone.sql, b03-range_tripPoint_by_tripDistance.sql, b04-join_trip_by_taxiZone.sql, b05-lookup_trip_by_tripTime.sql

### Repo hygiene

Load.py has no row-cap environment variable

## Tips that did not cost points

- Record at least one failed experiment in tuning.md (an index the planner ignored, or a change that made a query slower). Honesty is part of the peer-review subset.

## Next steps, ordered by value

1. Rename each query to `bNN-lookup|range|agg|join-slug.sql` in lowercase hyphens and rerun benchmark.py so the plan files match.
2. Read a MAX_ROWS (or equivalent) cap from the environment, set a default that loads in about 10 minutes, and state the cap, table sizes, and load time in README.md and in the Test Environment section of tuning.md.

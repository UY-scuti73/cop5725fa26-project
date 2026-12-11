# Project 3 notes for Jacob Busekrus

Graded commit: `v3` at `b5a4306` (2026-11-14 12:02 EST).
No points were taken for lateness.

## Score

| Area | Points | Out of |
|---|---|---|
| Workload selection | 8 | 10 |
| Baseline measurements | 15 | 15 |
| Tuning interventions | 25 | 25 |
| Post-tuning measurements | 15 | 15 |
| `tuning.md` narrative | 25 | 25 |
| Repo hygiene | 9 | 10 |
| Total | 97 | 100 |

## What worked well

- Our rerun on HiPerGator reproduced your largest gains. The warm median for `b07` fell from 1564 ms to 0.02 ms and `b08` from 73 ms to 0.05 ms.
- The partial indexes on pickup and dropoff time turn sequential scans of `trip_point` into index-only scans in `b03`, `b04` and `b05`. The rerun of `b04` fell from 605 ms to 394 ms.
- You wrote a hypothesis for all 8 queries.
- You reported that the hash and BRIN trials did not help.
- The undo file returns the database to its starting indexes.

## What cost points

### Workload selection (-2)

- The page asks for 2 to 3 point lookups. `b02`, `b05` and `b07` are labelled as lookups, and they rank or sort large sets of trips. Only `b08` filters to a few rows by value. A lookup of one trip by `trip_id` would count.
- `b02`, `b03`, `b04`, `b05` and `b07` use an underscore after the pattern word. The form is `bNN-join-...`, with hyphens.

We kept the higher of the two scores for this area, so it loses fewer points than the issues listed.

### Repo hygiene (-1)

- `load.py` did not load an empty database without our edits. Your README recipe omits `--reset`. The loader looks for `licence_lookup.csv`, and the committed file is `license_lookup.csv`. It also stops on a duplicate license row and a blank one.

We kept the higher of the two scores for this area, so it loses fewer points than the issues listed.

## Issues we noted without taking points

These came up in review. We kept the higher of the two scores for each area, so they did not cost points. Fix them before the final project.

### Row cap

- The report and README give a row cap of 5000, but `load.py` never reads `ROW_CAP` and loads millions of rows. State the cap the loader applies. The project page asks for a row cap that `load.py` reads from an environment variable such as `MAX_ROWS`, with a default that loads in about 10 minutes. Add one, list it in `.env.example` and state it in `tuning.md`.

### Tuning interventions

- `idx_trip_point_pickup_zone_trip`, `idx_price_total_amount_desc` and `idx_zone_borough` appear in no `after` plan. `idx_price_total_amount_desc` is also a copy of `idx_price_total_amount_desc_trip`. Remove all 3 and describe them as failed trials.

### Narrative

- Every "How did the plan change?" answer says no new plan was provided. The plans are in `bench/after/`. For example, `b03` changed from a Parallel Seq Scan on `trip_point` to a Parallel Index Only Scan.
- Section 3 says `b05` spills a sort of millions of rows to disk. `bench/before/b05` shows an in-memory quicksort over about 89,000 rows.
- Section 7 says both pickup indexes are needed. No plan uses the zone index.
- Section 6 does not say what you would do with 10 times the data.

## Tips that did not cost points

- `data/source.md` gives the download link for the yellow file only. List all 4 files, or have `load.py` download them.
- Rebuild your tables from the committed files. Section 7 says they come from an earlier run, and `b02` is slower after tuning in `summary.csv`. The table sizes in Section 1 also come from a run after the indexes existed.
- Read the row cap from an environment variable in place of the `HV_ROW_STEP` constant.
- `.env.example` has a `POSTGRES_PASSWORD` line that no script reads. Delete it.

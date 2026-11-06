# Project 2 notes for Jacob Busekrus

These notes list what worked, what cost points, tips that did not cost points, and what to do before Project 3.

Graded commit: `v2` at `dd1af31668` (2026-10-23 13:33 EDT).

## Score

| Area | Points | Out of | How the points were assigned |
|---|---|---|---|
| Query coverage | 28 | 30 | -2: the naive half of a07 is not a correlated subquery or a self-join |
| Query craftsmanship | 20 | 20 |  |
| Naive vs window (a07a, a07b) | 11 | 15 | -4: README timings are run times, not `EXPLAIN ANALYZE` output |
| Analytics script and README | 15 | 15 |  |
| Documentation (root README) | 10 | 10 |  |
| Repo hygiene | 9 | 10 | -1: repeat error from Project 1, COLLABORATORS.md lacks the items the project page asks for |
| Total | 93 | 100 | |

## What worked well

- All 10 queries in `analytics/` ran without an error and returned rows.
- These required patterns appear in separate files, one question per file: top-N per group in `a02-top-n-per-group` (a rank function with `PARTITION BY`); running total in `a01-running-totals` (a window aggregate with `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`); period-over-period in `a03-period-over-period` (`lag()` or `lead()`); cumulative distribution in `a04-cumulative-distribution` (`cume_dist()` or `percent_rank()`); multi-step transformation in `a06-cte-pipeline` (a chain of CTEs); deduplication in `a08-deduplication` (`row_number()` filtered on its rank).
- The naive and window forms are in separate files, `a07a-naive` and `a07b-window` with the same Question line, so each runs and times on its own.
- Your own-choice queries go beyond the required patterns: `a09` asks "What is the average number of trips that used rate code 6 each day for the past 4 rows and past 4 days?"; `a10` asks "What are the average, minimum, and maximum for each fee in the price table?".
- The root README has a Project 2 section with the run command and a pointer to `analytics/README.md`, which the page asks for.
- Repository: `run_queries.py` matches the file on the project page, no `.env` is committed, the `v2` tag points at the graded commit.

## What cost points

### Query coverage

The naive half of a07 cost 2 points. The page asks a07a for a correlated subquery or a self-join. a07a sorts and takes the first 10 rows (`ORDER BY total_amount DESC, trip_id LIMIT 10`), a question that needs no comparison of each row with its group, so a07a and a07b do not show the contrast the pair is meant to show.

A correlated subquery compares each row with its own group, for example:

```sql
-- a07a-naive.sql
SELECT g.group_col, g.name, g.metric
FROM   some_table g
WHERE  g.metric = (SELECT max(g2.metric)
                   FROM   some_table g2
                   WHERE  g2.group_col = g.group_col);
```

Keep a07b as the window form of the same question, so the two files return the same rows.

### Naive vs window (a07a, a07b)

The README reports run times for a07a and a07b (2,028 ms for a07a and 7,275 ms for a07b) without `EXPLAIN ANALYZE` output, which cost 4 points. The page asks for the two `EXPLAIN ANALYZE` timings. `EXPLAIN ANALYZE` reports planning time and execution time separately and shows the plan nodes behind the difference, and a plain run time includes the work of fetching and printing the rows.

Run each query under `EXPLAIN (ANALYZE, BUFFERS)` in `psql`, copy the `Execution Time` line, and put both numbers under a07 in analytics/README.md with one sentence on which plan nodes explain the difference.

## Repeat errors from Project 1

Each repeat error costs 1 point in repo hygiene. An error counts when your Project 1 note raised it and the `v2` files still show it.

### COLLABORATORS.md lacks the items the project page asks for

Your Project 1 note raised this under "Tips that did not cost points". Cost: 1 point.

Add one line for each item: classmates you discussed concepts with and what you discussed, AI tools and what they did, online resources, and an explicit statement when nothing else helped.

```
Classmates: <names and what we discussed, or "none">
AI tools: <tool, what I asked it, how its answer shaped the work, or "none used">
Online resources: <links>
Other help: <or "no other outside help">
```

## Tips that did not cost points

- The page asks for comments past the header ("a `--` line above a CTE or a window clause costs one line"). None of your 10 files has a comment below the header. A line above each CTE and window clause saves you from re-deriving the logic when you return to the query.
- `run_queries.py` can fail with an import error for `psycopg` on a machine that lacks the system `libpq` library. Declare `psycopg[binary]` in `pyproject.toml` (`uv add "psycopg[binary]"`), which bundles the library.
- Project 1 item that still applies: `load.py` has no retry or backoff on its downloads. Wrap each download in a loop that tries 3 times and waits longer after each failure, so one dropped connection does not end a load that takes minutes.

## Before Project 3

- Project 3 repeats the a07a and a07b comparison at a larger scale. `bench/benchmark.py` runs each query 5 times under `EXPLAIN (ANALYZE, BUFFERS, VERBOSE)` and saves the plan, so keep your two a07 plans and the `Execution Time` values as your first before and after pair.
- Pick your candidates for `bench/queries/` from the Project 2 files. Project 3 asks for 5 to 10 `SELECT` queries, one statement per file, starting at `b01-...sql`, and the slowest of your analytics queries are the ones an index or a rewrite can change.
- Project 3 runs `uv sync` and then `uv run --env-file .env ...`, so every package your scripts import must be in `pyproject.toml`. Check that `psycopg[binary]` and `loguru` are listed.
- Project 3 asks for a loader that stops at a row cap you set in an environment variable (for example `MAX_ROWS`), sized so a fresh load takes about 10 minutes. State the default cap and the measured load time in README.md.

## Next steps, ordered by value

1. Capture `EXPLAIN (ANALYZE, BUFFERS)` for a07a and a07b and add both `Execution Time` values to analytics/README.md.
2. Rewrite a07a as a correlated subquery or self-join over the same question that a07b answers.
3. Complete COLLABORATORS.md with classmates, AI tools, online resources and other help. This is a Project 1 repeat error and costs 1 point.
4. Add `--` comments above each CTE and window clause.
5. Declare `psycopg[binary]` in `pyproject.toml`.
6. Add retry with backoff to the downloads in `load.py`.
7. Follow the Before Project 3 list when you start `bench/`.

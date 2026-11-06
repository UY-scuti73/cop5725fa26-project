# Project 2 notes for Jacob Busekrus

These notes list what worked, what cost points, tips that did not cost points, and what to do before Project 3. Scores below are provisional from automated static checks and a single execution pass; the TA may adjust after review.

Graded commit: **`v2`** → `dd1af31668` (2026-10-23 13:33 EDT).

Project 1 feedback (local): `/blue/cop5725/czzqunbe/project1/student-notes/UY-scuti73.md`

## Score

| Area | Points | Out of | How the points were assigned |
|---|---|---|---|
| Query coverage | 28 | 30 |  |
| Query craftsmanship | 20 | 20 |  |
| Naive vs window (a07a, a07b) | 11 | 15 |  |
| Analytics script and README | 15 | 15 |  |
| Documentation (root README) | 10 | 10 |  |
| Repo hygiene | 10 | 10 |  |
| **Total** | **94** | **100** | |

## What worked well

- Static review found most required SQL pattern groups in `analytics/*.sql`: top-N per group, running total, period-over-period, cumulative distribution, CTE pipeline, deduplication, window half of a07.
- SQL files generally include Question / Technique headers as required.

## What cost points

### Automated rubric deductions

- [-2] pattern not detected: naive half of a07
- [-4] no EXPLAIN ANALYZE timings in analytics README
### Execution notes (not always point deductions)

- **load.py** did not finish on the grading cluster (load.py did not finish successfully; analytics runner reported failures). Course policy: OpenAlex API limits, missing `data/raw` on HPG, and oversized IMDb/HN slices are usually treated as **infrastructure**, not an automatic ETL zero—if your README documents keys and downloads.

## Before Project 3

- Document **EXPLAIN ANALYZE** before/after timings for a07 naive vs window in `analytics/README.md`.

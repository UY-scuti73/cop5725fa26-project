# Final Project notes for Jacob Busekrus

These notes list what worked, what cost points, and tips. Video scored 19.67/20 from peer summary (or staff-only).

Graded commit: `final` at `61d51b259058` (2026-12-09 17:10:12 -0500).
Target: B

## Score

| Area | Points | Out of | How the points were assigned |
|---|---|---|---|
| Artifact completeness | 30 | 30 | All five Target B elements present including P2 window ranking view and >1s loading UX. |
| Video | 18.90 | 20 | Adjusted mean /50 × 20 (staff-only → 20) |
| Architecture document | 10 | 10 | Detailed mermaid, index list, query lineage, failures, and next-month plan. |
| README quality | 10 | 10 | Complete onboarding: install, one-command run, smoke test, demo flow, extension guide. |
| Code quality | 15 | 15 | Clean split across app/data/geo/sql/static; no committed secrets. |
| Integration with semester work | 15 | 15 | P1 TLC schema, extended P2 query patterns, and P3 indexes documented with traceability. |
| Subtotal (excl. video) | 80 | 80 |  |
| Total | 98.90 | 100 | Subtotal + video |

## What worked well
- Four rich map modes with filters, drilldowns, animation, and window-function percentiles view.
- `uv run final/ARTIFACT/app.py` builds DuckDB test data when missing; loading blur/spinner documented and implemented in JS.
- Outstanding `final/README.md`, architecture doc, and `smoke_test.py` coverage.

## What cost points
*(No point deductions on static review beyond normal rigor.)*
## Tips that did not cost points
- Static review only—live SSH-tunnel + Postgres path not executed here.

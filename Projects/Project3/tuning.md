# 1. Test Environment

- Server Location: HiPerGator
- PostgreSQL Version: 18.6
- Row Cap: 5000
- Database Size: 5125 MB

```
client_os                               Windows-11-10.0.26200-SP0
client_python                           3.12.14
postgresql_version                      PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit
database                                cop5725
database_size                           5041 MB
server_started                          2026-11-14 09:41:55.087546-05
autovacuum                              on
default_statistics_target               100
effective_cache_size                    4GB
effective_io_concurrency                16
enable_bitmapscan                       on
enable_indexscan                        on
enable_seqscan                          on
huge_pages                              try
jit                                     on
maintenance_work_mem                    64MB
max_connections                         100
max_parallel_workers_per_gather         2
max_worker_processes                    8
random_page_cost                        4
seq_page_cost                           1
server_version                          18.6 (Debian 18.6-1.pgdg13+2)
shared_buffers                          128MB
track_io_timing                         off
work_mem                                4MB
table:flag                              12 rows, 32 kB, last analyze 2026-11-14 10:09:49.496841-05
table:for_hire_trip                     3415541 rows, 356 MB, last analyze 2026-11-14 10:09:49.357616-05
table:green_trip                        56471 rows, 3720 kB, last analyze 2026-11-14 10:09:49.477192-05
table:hv_licence                        5 rows, 32 kB, last analyze 2026-11-14 10:09:49.361042-05
table:licence_number                    433 rows, 56 kB, last analyze 2026-11-14 10:09:49.362779-05
table:payment                           3570760 rows, 343 MB, last analyze 2026-11-14 10:09:51.114186-05
table:payment_type                      7 rows, 32 kB, last analyze 2026-11-14 10:09:51.115345-05
table:price                             5552746 rows, 1075 MB, last analyze 2026-11-14 10:09:51.434662-05
table:rate_code                         7 rows, 32 kB, last analyze 2026-11-14 10:09:51.11648-05
table:taxi_trip                         3573330 rows, 359 MB, last analyze 2026-11-14 10:09:50.776225-05
table:taxi_zone                         265 rows, 48 kB, last analyze 2026-11-14 10:09:51.003727-05
table:trip                              6979102 rows, 486 MB, last analyze 2026-11-14 10:09:50.545095-05
table:trip_point                        13975259 rows, 1931 MB, last analyze 2026-11-14 10:09:51.002527-05
table:trip_type                         2 rows, 32 kB, last analyze 2026-11-14 10:09:50.77734-05
table:vendor                            4 rows, 32 kB, last analyze 2026-11-14 10:09:50.777848-05
index:flag_pkey                         flag, 16 kB
index:for_hire_trip_pkey                for_hire_trip, 73 MB
index:green_trip_pkey                   green_trip, 1256 kB
index:hv_licence_pkey                   hv_licence, 16 kB
index:idx_payment_rate_code_trip        payment, 95 MB
index:idx_price_total_amount_desc       price, 167 MB
index:idx_price_total_amount_desc_trip  price, 167 MB
index:idx_trip_point_dropoff_time_trip  trip_point, 210 MB
index:idx_trip_point_pickup_time_trip   trip_point, 270 MB
index:idx_trip_point_pickup_zone_trip   trip_point, 210 MB
index:licence_number_pkey               licence_number, 32 kB
index:payment_pkey                      payment, 77 MB
index:payment_type_pkey                 payment_type, 16 kB
index:price_pkey                        price, 119 MB
index:rate_code_pkey                    rate_code, 16 kB
index:taxi_trip_pkey                    taxi_trip, 77 MB
index:taxi_zone_pkey                    taxi_zone, 16 kB
index:trip_pkey                         trip, 150 MB
index:trip_point_pkey                   trip_point, 421 MB
index:trip_type_pkey                    trip_type, 16 kB
index:vendor_pkey                       vendor, 16 kB
```

# 2. Workload Summary

The queries used were `[a01, a02, a03, a04, a05, a06, a07b, a08, a09]` from P2. I excluded 
the naive approach from `a07b` because it was too similar to `a07b` and `a10` because it wasn't good
at showcasing the effectiveness of indexing. I chose these queries because they had a lot
of features that I could use to showcase indexing, and have a lot of P3 requirements.

# 3. Initial Measurements

## b01-agg-vendors-by-distance
- PostgreSQL Plan:
  - Sequentially scans yellow `Taxi_Trip` rows, hash-joins them to `Vendor`, aggregates by vendor, then applies window functions.
- Bottleneck:
  - Reading and summing nearly all yellow trips. The new indexes do not target this broad aggregation, and the timing changed only slightly: 1529.54 ms to 1496.14 ms (1.02× faster).

## b02-join_trip_by_taxiZone
- PostgreSQL Plan:
  - The previously shared plan parallel-scans `Trip_Point` and `Taxi_Trip`, hash-joins through `Taxi_Zone`, then sorts millions of joined rows before `ROW_NUMBER()` selects the top trip per borough.
- Bottleneck:
  - The large sort and hash joins dominate. The new pickup-zone index may have changed the plan, but no updated plan was provided to confirm; runtime improved from 18428.62 ms to 14076.00 ms (1.31× faster).

## b03-range_tripPoint_by_tripDistance
- PostgreSQL Plan:
  - The previously shared plan parallel-scans pickup points, joins them to zones and yellow trips, sorts by date, groups daily counts, and applies lag/lead windows.
- Bottleneck:
  - Processing the large set of qualifying pickup rows dominates. The pickup-time and pickup-zone indexes were added; runtime improved from 6869.71 ms to 4389.04 ms (1.57× faster), but an updated plan is needed to confirm which index PostgreSQL used.

## b04-join_trip_by_taxiZone
- PostgreSQL Plan:
  - The previously shared plan uses parallel scans and hash joins across pickup points, dropoff points, and yellow trips, then aggregates passenger counts by zone and ranks the results.
- Bottleneck:
  - The broad scans and joins dominate, with temporary I/O in the earlier plan. Pickup-time, pickup-zone, and dropoff-time indexes were added; runtime improved from 1244.66 ms to 745.81 ms (1.67× faster).

## b05-lookup_trip_by_tripTime
- PostgreSQL Plan:
  - The previously shared plan parallel-scans and hash-joins pickup points, taxi trips, and payments, then externally sorts millions of rows by rate code and pickup time before selecting the first row per rate code.
- Bottleneck:
  - The large joins and disk-spilling sort dominate. Pickup-time and rate-code indexes were added; runtime improved from 1141.22 ms to 641.02 ms (1.78× faster), but the earlier plan still showed sequential scans, so an updated plan is needed to confirm index use.

## b06-agg-cost-by-taxiZone
- PostgreSQL Plan:
  - The previously shared plan parallel-scans and hash-joins `Price`, yellow `Taxi_Trip`, pickup `Trip_Point`, and `Taxi_Zone`, aggregates average cost by zone, then sorts the zone results for the percentile windows.
- Bottleneck:
  - Scanning and joining the large fact tables dominates; the final sort and window functions process only a few hundred zones. Runtime improved from 30936.55 ms to 29111.95 ms (1.06× faster), but the supplied total-amount index does not directly target this average-by-zone query.

## b07-lookup_taxiTrip_by_cost
- PostgreSQL Plan:
  - The earlier plan parallel-scanned `Price` and yellow `Taxi_Trip`, hash-joined them, then used a top-N sort to find the maximum amount.
- Bottleneck:
  - Without the descending total-amount index being used, PostgreSQL must process many joined rows to find the top result. The new index is intended to avoid that work; runtime fell from 12681.11 ms to 0.03 ms (about 422704× by the reported ratio). An updated plan is needed to confirm index use.

## b08-agg-trip-by-tripDateAvg
- PostgreSQL Plan:
  - The previously shared plan scans `Payment` for `rate_code_id = 6`, uses index lookups for matching pickup points and taxi trips, groups by date, then calculates the window averages.
- Bottleneck:
  - Finding the matching payment rows was the main scan cost in the earlier plan. The rate-code index targets this lookup; runtime fell from 154.11 ms to 0.10 ms (about 1541× by the reported ratio). An updated plan is needed to confirm the current access path.

## Before Measurements Table

| query                               |   cold_execution_ms |   warm_median_execution_ms |
|:------------------------------------|--------------------:|---------------------------:|
| b01-agg-vendors-by-distance         |             1573.43 |                    1529.54 |
| b02-join_trip_by_taxiZone           |            18832.1  |                   18428.6  |
| b03-range_tripPoint_by_tripDistance |             4146.02 |                    6869.71 |
| b04-join_trip_by_taxiZone           |             1244.73 |                    1244.66 |
| b05-lookup_trip_by_tripTime         |             1247.88 |                    1141.22 |
| b06-agg-cost-by-taxiZone            |            29544.2  |                   30936.5  |
| b07-lookup_taxiTrip_by_cost         |            12292.9  |                   12681.1  |
| b08-agg-trip-by-tripDateAvg         |              151.03 |                     154.11 |


# 4. Hypothesis and Interventions

### b01-agg-vendors-by-distance
- What did you think the bottleneck was?
  - Scanning and summing nearly all yellow taxi trips.
- What did you try?
  - Added indexes for pickup times/zones, rate codes, and total amount; none directly targets this broad distance aggregation.
- How did the plan change?
  - No new plan was provided. The earlier plan used a sequential scan, hash join, and aggregation; it may still be the planner’s preferred approach.
- How did the timing change?
  - Improved slightly from 1529.54 ms to 1496.14 ms (1.02×; about 33 ms faster).

### b02-join_trip_by_taxiZone
- What did you think the bottleneck was?
  - Joining millions of pickup and taxi-trip rows, then sorting by borough and distance to find the top trip per borough.
- What did you try?
  - Added a pickup-zone index on `(taxi_zone, trip_id)`.
- How did the plan change?
  - No new plan was provided. The earlier plan used parallel scans and hash joins, then a large external sort; the new index may have changed the access path, but this needs confirmation from a new plan.
- How did the timing change?
  - Improved from 18428.62 ms to 14076.00 ms (1.31×; about 4353 ms faster).

### b03-range_tripPoint_by_tripDistance
- What did you think the bottleneck was?
  - Filtering pickup points by date and joining many matching rows to zones and yellow taxi trips before daily aggregation.
- What did you try?
  - Added pickup-time and pickup-zone indexes.
- How did the plan change?
  - No new plan was provided. The earlier plan used broad scans and joins; a new plan can show whether it now uses either pickup index.
- How did the timing change?
  - Improved from 6869.71 ms to 4389.04 ms (1.57×; about 2481 ms faster).

### b04-join_trip_by_taxiZone
- What did you think the bottleneck was?
  - Finding trips within the date window, matching pickup and dropoff points, then aggregating passenger counts by zone.
- What did you try?
  - Added pickup-time, pickup-zone, and dropoff-time indexes.
- How did the plan change?
  - No new plan was provided. The earlier plan used scans and hash joins; check the updated plan to see whether the time indexes narrow the candidate trips.
- How did the timing change?
  - Improved from 1244.66 ms to 745.81 ms (1.67×; about 499 ms faster).

### b05-lookup_trip_by_tripTime
- What did you think the bottleneck was?
  - Finding April pickups, joining payment and taxi-trip records, then sorting by rate code and pickup time.
- What did you try?
  - Added pickup-time and rate-code indexes.
- How did the plan change?
  - No new plan was provided. The earlier plan performed large scans, joins, and a disk-spilling sort; the new plan is needed to verify which parts changed.
- How did the timing change?
  - Improved from 1141.22 ms to 641.02 ms (1.78×; about 500 ms faster).

### b06-agg-cost-by-taxiZone
- What did you think the bottleneck was?
  - Scanning and joining large trip, pickup-point, and price tables before calculating average cost per zone.
- What did you try?
  - Added a pickup-zone index and a descending total-amount index. The total-amount index is not directly suited to this query’s average calculation.
- How did the plan change?
  - No new plan was provided. The earlier plan used parallel scans and hash joins; a new plan is needed to confirm whether the pickup-zone index changed the join strategy.
- How did the timing change?
  - Improved slightly from 30936.55 ms to 29111.95 ms (1.06×; about 1825 ms faster).

### b07-lookup_taxiTrip_by_cost
- What did you think the bottleneck was?
  - Finding the highest-priced trip without scanning and sorting many joined rows.
- What did you try?
  - Added a descending index on `Price(total_amount, trip_id)`.
- How did the plan change?
  - No new plan was provided. The timing strongly suggests a much cheaper path, but the plan is needed to verify that PostgreSQL uses the index.
- How did the timing change?
  - Improved from 12681.11 ms to 0.03 ms (about 422704× by the reported ratio; the exact ratio is approximate because the after-time is tiny).

### b08-agg-trip-by-tripDateAvg
- What did you think the bottleneck was?
  - Finding the relatively few payment rows with `rate_code_id = 6`, then joining them to trips and grouping by date.
- What did you try?
  - Added a B-tree index on `(rate_code_id, trip_id)`.
- How did the plan change?
  - No new plan was provided. The earlier plan scanned `Payment` and then used index lookups for matching trips; the updated plan can confirm whether it now uses the rate-code index.
- How did the timing change?
  - Improved from 154.11 ms to 0.10 ms (about 1541× by the reported ratio; the exact ratio is approximate because the after-time is tiny).


# 5. Final Measurements

## After Measurements Table

| query                               |   cold_execution_ms |   warm_median_execution_ms |
|:------------------------------------|--------------------:|---------------------------:|
| b01-agg-vendors-by-distance         |             1505.64 |                    1496.14 |
| b02-join_trip_by_taxiZone           |            18470.9  |                   14076    |
| b03-range_tripPoint_by_tripDistance |             4562.59 |                    4389.04 |
| b04-join_trip_by_taxiZone           |              879.87 |                     745.81 |
| b05-lookup_trip_by_tripTime         |              771.57 |                     641.02 |
| b06-agg-cost-by-taxiZone            |            30014    |                   29112    |
| b07-lookup_taxiTrip_by_cost         |                1.1  |                       0.03 |
| b08-agg-trip-by-tripDateAvg         |                1.23 |                       0.1  |

## Analytics

| query   | query_name                          |   before_time |   after_time |   difference |      speedup |
|:--------|:------------------------------------|--------------:|-------------:|-------------:|-------------:|
| b01     | b01-agg-vendors-by-distance         |       1529.54 |      1496.14 |        33.4  |      1.02232 |
| b02     | b02-join_trip_by_taxiZone           |      18428.6  |     14076    |      4352.62 |      1.30922 |
| b03     | b03-range_tripPoint_by_tripDistance |       6869.71 |      4389.04 |      2480.67 |      1.5652  |
| b04     | b04-join_trip_by_taxiZone           |       1244.66 |       745.81 |       498.85 |      1.66887 |
| b05     | b05-lookup_trip_by_tripTime         |       1141.22 |       641.02 |       500.2  |      1.78032 |
| b06     | b06-agg-cost-by-taxiZone            |      30936.5  |     29112    |      1824.6  |      1.06268 |
| b07     | b07-lookup_taxiTrip_by_cost         |      12681.1  |         0.03 |     12681.1  | 422704       |
| b08     | b08-agg-trip-by-tripDateAvg         |        154.11 |         0.1  |       154.01 |   1541.1     |


## Results Graphs

![img](bench/analysis/graph_old.png)
Information of each subquery and how well it performed, before and after the optimizations. 
As well as the differences and ratio speedups.

# 6. What Would I Do Differently

I would develop queries that could be better optimized, I didn't have a lot that could
be optimized since it had to go through all entries most of the time. Perhaps a better selection
would have worked out better for me. Especially more point lookups, since that
was the query I had by far the most success with.

# 7. Final Notes

Some of the indexing optimizations felt counterproductive. There
were a lot of times I added an index expecting it to help and it negatively contributed to
the performance. 

## Index Diversity

I tried to use a range of different indexes, from a hash index for trip_id's
to BRIN on the dates, but each time they took a long time to load into the database
and negatively impacted the results. I could not find a way to use a non Btree
index without it making the runs worse. 

This was demonstrated by the borough hash index. This graph was rerun with this data, but
the tables and analysis were from a run before the hash index was added. The graph is like this
now.

![img](bench/analysis/graph.png)

## Double indexes

I have two indexes for the pickup trip point, which seems obsolete, but
removing one will cause an increase in run time. I think it is because they 
deal with different queries.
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
database_size                           5125 MB
server_started                          2026-11-13 15:14:31.635151-05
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
table:flag                              12 rows, 32 kB, last analyze 2026-11-13 19:12:49.973248-05
table:for_hire_trip                     3418294 rows, 356 MB, last analyze 2026-11-13 19:12:49.847588-05
table:green_trip                        56471 rows, 3720 kB, last analyze 2026-11-13 19:12:49.955855-05
table:hv_licence                        5 rows, 32 kB, last analyze 2026-11-13 19:12:49.848464-05
table:licence_number                    433 rows, 56 kB, last analyze 2026-11-13 19:12:49.849567-05
table:payment                           3570760 rows, 468 MB, last analyze 2026-11-13 19:12:51.362786-05
table:payment_type                      7 rows, 32 kB, last analyze 2026-11-13 19:12:51.363579-05
table:price                             5539043 rows, 909 MB, last analyze 2026-11-13 19:12:51.588836-05
table:rate_code                         7 rows, 32 kB, last analyze 2026-11-13 19:12:51.364285-05
table:taxi_trip                         3574580 rows, 484 MB, last analyze 2026-11-13 19:12:51.117342-05
table:taxi_zone                         265 rows, 48 kB, last analyze 2026-11-13 19:12:51.272532-05
table:trip                              6975653 rows, 486 MB, last analyze 2026-11-13 19:12:50.985967-05
table:trip_point                        13970545 rows, 1931 MB, last analyze 2026-11-13 19:12:51.271697-05
table:trip_type                         2 rows, 32 kB, last analyze 2026-11-13 19:12:51.118175-05
table:vendor                            4 rows, 32 kB, last analyze 2026-11-13 19:12:51.118577-05
index:flag_pkey                         flag, 16 kB
index:for_hire_trip_pkey                for_hire_trip, 73 MB
index:green_trip_pkey                   green_trip, 1256 kB
index:hv_licence_pkey                   hv_licence, 16 kB
index:idx_payment_rate_code_trip        payment, 95 MB
index:idx_payment_trip_id_hash          payment, 125 MB
index:idx_price_total_amount_desc_trip  price, 167 MB
index:idx_taxitrip_trip_id_hash         taxi_trip, 125 MB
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
of features that I could use to showcase indexing, and having a lot of P3 requirements.

# 3. Initial Measurements

## b01-agg-vendors-by-distance
- PostgreSQL Plan:
  - Sequentially scans yellow `Taxi_Trip` rows, hash-joins them to `Vendor`, aggregates by vendor, then applies window functions.
- Bottleneck:
  - Reading and summing nearly all yellow trips; the `service` filter is not selective, so an index on `distance` is unlikely to help.

## b02-join_trip_by_taxiZone
- PostgreSQL Plan:
  - Parallel-scans `Trip_Point` and `Taxi_Trip`, hash-joins through `Taxi_Zone`, then sorts millions of joined rows before `ROW_NUMBER()` selects the top trip per borough.
- Bottleneck:
  - The sort spills to disk, and the parallel hash join also spills into multiple batches, creating substantial temporary I/O.

## b03-range_tripPoint_by_tripDistance
- PostgreSQL Plan:
  - Parallel-scans pickup points in the date range, joins them to Manhattan zones and yellow trips, sorts by date, groups daily counts, and applies lag/lead windows.
- Bottleneck:
  - The range still matches millions of rows; the join and disk-spilling sort dominate. The supplied plan shows a parallel sequential scan, not use of the pickup-time index.

## b04-join_trip_by_taxiZone
- PostgreSQL Plan:
  - Parallel-scans pickup and dropoff points and yellow trips, hash-joins them, aggregates passenger totals by zone, then ranks the zone totals.
- Bottleneck:
  - The large scans and hash joins dominate. The plan shows hash operations spilling to temporary storage; ranking the small final zone result is minor.

## b05-lookup_trip_by_tripTime
- PostgreSQL Plan:
  - Parallel-scans and hash-joins `Trip_Point`, `Taxi_Trip`, and `Payment`, then externally sorts about 3.1 million rows by rate code and time before the window function returns one row per rate code.
- Bottleneck:
  - The large sort spills to disk, and the joins process millions of rows. The supplied plan does not show the rate-code or pickup-time index being used.

## b06-agg-cost-by-taxiZone
- PostgreSQL Plan:
  - Parallel-scans and hash-joins `Price`, `Taxi_Trip`, and pickup `Trip_Point`, aggregates average cost by zone, then sorts the zone results for the percentile windows.
- Bottleneck:
  - Scanning and joining the large fact tables dominates; the final sort and window operations handle only a few hundred zones. The supplied plan shows temporary I/O during the joins.

## b07-lookup_taxiTrip_by_cost
- PostgreSQL Plan:
  - The supplied plan parallel-scans `Price` and yellow `Taxi_Trip`, hash-joins them, and performs a top-N sort to find the maximum amount.
- Bottleneck:
  - Without the descending `Price(total_amount, trip_id)` index being used, PostgreSQL must read and join millions of rows to find the top result. The supplied plan does not confirm whether the current index is used.

## b08-agg-trip-by-tripDateAvg
- PostgreSQL Plan:
  - Parallel-scans `Payment` for `rate_code_id = 6`, then uses index scans on `Trip_Point` and `Taxi_Trip`, groups by date, and calculates the window averages.
- Bottleneck:
  - The payment scan removes about 1.19 million rows to find only a couple of matches; the supplied plan does not show the rate-code index being used.

## Before Measurements Table

| query                               |   cold_execution_ms |   warm_median_execution_ms |
|:------------------------------------|--------------------:|---------------------------:|
| b01-agg-vendors-by-distance         |             1469.69 |                    1419.61 |
| b02-join_trip_by_taxiZone           |            20404.2  |                   10046.2  |
| b03-range_tripPoint_by_tripDistance |            18218.7  |                   20058.1  |
| b04-join_trip_by_taxiZone           |            12054.2  |                   12999.7  |
| b05-lookup_trip_by_tripTime         |            25170.4  |                   21082.8  |
| b06-agg-cost-by-taxiZone            |            33891.2  |                   27588.3  |
| b07-lookup_taxiTrip_by_cost         |            15305    |                    9783.71 |
| b08-agg-trip-by-tripDateAvg         |              437.82 |                     173.44 |


# 4. Hypothesis and Interventions

## b01-agg-vendors-by-distance
- What did you think the bottleneck was?
  - Scanning and summing nearly all yellow-taxi trips.
- What did you try?
  - No useful selective index was identified; an index on `distance` would not avoid reading the rows being summed.
- How did the plan change?
  - No new plan was provided; the previously shared plan used a sequential scan, hash join, and aggregate.
- How did the timing change?
  - Slowed from 1419.61 ms to 1560.56 ms (0.91×; about 141 ms slower).

## b02-join_trip_by_taxiZone
- What did you think the bottleneck was?
  - Joining millions of pickup and taxi-trip rows, then sorting them to find the top trip per borough.
- What did you try?
  - Tested pickup-zone indexing, then removed it after it appeared to hurt broad join queries.
- How did the plan change?
  - No new plan was provided; the previously shared plan used parallel hash joins and a large external sort.
- How did the timing change?
  - Slowed from 10046.23 ms to 11929.95 ms (0.84×; about 1884 ms slower).

## b03-range_tripPoint_by_tripDistance
- What did you think the bottleneck was?
  - Processing many April pickup rows through joins and daily aggregation.
- What did you try?
  - Added a pickup-time index covering columns needed by the query.
- How did the plan change?
  - No new plan was provided; the earlier plan showed broad scans and joins, so the index may have reduced work, but that needs confirmation with a new `EXPLAIN`.
- How did the timing change?
  - Improved from 20058.06 ms to 9814.79 ms (2.04×; about 10243 ms faster).

## b04-join_trip_by_taxiZone
- What did you think the bottleneck was?
  - Joining pickup and dropoff points with taxi trips, then aggregating passenger counts by zone.
- What did you try?
  - Tested time and zone indexes; the broad join workload may limit their benefit.
- How did the plan change?
  - No new plan was provided; the previous plan description indicated parallel scans, hash joins, and aggregation.
- How did the timing change?
  - Slowed from 12999.71 ms to 14160.89 ms (0.92×; about 1161 ms slower).

## b05-lookup_trip_by_tripTime
- What did you think the bottleneck was?
  - Joining pickup, taxi-trip, and payment rows, then sorting by rate code and time.
- What did you try?
  - Added pickup-time and rate-code indexes.
- How did the plan change?
  - No new plan was provided; the previously shared plan showed a large sort and parallel hash joins.
- How did the timing change?
  - Improved from 21082.75 ms to 19254.85 ms (1.09×; about 1828 ms faster).

## b06-agg-cost-by-taxiZone
- What did you think the bottleneck was?
  - Scanning and joining large trip, pickup-point, and price tables before aggregating by zone.
- What did you try?
  - Tested indexes on pickup data; broad aggregation may still require many rows to be read.
- How did the plan change?
  - No new plan was provided; the earlier plan used parallel scans, hash joins, and partial aggregation.
- How did the timing change?
  - Improved from 27588.32 ms to 20353.41 ms (1.36×; about 7235 ms faster).

## b07-lookup_taxiTrip_by_cost
- What did you think the bottleneck was?
  - Finding the maximum fare by scanning and sorting many joined rows.
- What did you try?
  - Added a descending `total_amount` index that includes `trip_id`.
- How did the plan change?
  - No new plan was provided; the timing suggests the index was effective, but confirm with `EXPLAIN` to verify it is being used.
- How did the timing change?
  - Improved from 9783.71 ms to 0.03 ms (about 326124× by the reported ratio). Since the after-time is extremely small, treat the exact speedup as approximate.

## b08-agg-trip-by-tripDateAvg
- What did you think the bottleneck was?
  - Finding the relatively few payment rows with `rate_code_id = 6`.
- What did you try?
  - Added a rate-code index with `trip_id` to support filtering and joining.
- How did the plan change?
  - The previously shared plan used a payment scan and index lookups for matching trips; no new plan was provided to confirm the current path.
- How did the timing change?
  - Improved from 173.44 ms to 0.10 ms (about 1734× by the reported ratio). The very small after-time makes the exact speedup approximate.


# 5. Final Measurements

## After Measurements Table

| query                               |   cold_execution_ms |   warm_median_execution_ms |
|:------------------------------------|--------------------:|---------------------------:|
| b01-agg-vendors-by-distance         |             1552.57 |                    1560.56 |
| b02-join_trip_by_taxiZone           |            21501.7  |                   11930    |
| b03-range_tripPoint_by_tripDistance |             5175.01 |                    9814.79 |
| b04-join_trip_by_taxiZone           |            10576.5  |                   14160.9  |
| b05-lookup_trip_by_tripTime         |            12812.8  |                   19254.8  |
| b06-agg-cost-by-taxiZone            |            34495.3  |                   20353.4  |
| b07-lookup_taxiTrip_by_cost         |                1.57 |                       0.03 |
| b08-agg-trip-by-tripDateAvg         |                2.04 |                       0.1  |

## Analytics

| query   | query_name                          |   before_time |   after_time |   difference |       speedup |
|:--------|:------------------------------------|--------------:|-------------:|-------------:|--------------:|
| b01     | b01-agg-vendors-by-distance         |       1419.61 |      1560.56 |      -140.95 |      0.90968  |
| b02     | b02-join_trip_by_taxiZone           |      10046.2  |     11930    |     -1883.72 |      0.842102 |
| b03     | b03-range_tripPoint_by_tripDistance |      20058.1  |      9814.79 |     10243.3  |      2.04366  |
| b04     | b04-join_trip_by_taxiZone           |      12999.7  |     14160.9  |     -1161.18 |      0.918001 |
| b05     | b05-lookup_trip_by_tripTime         |      21082.8  |     19254.8  |      1827.9  |      1.09493  |
| b06     | b06-agg-cost-by-taxiZone            |      27588.3  |     20353.4  |      7234.91 |      1.35546  |
| b07     | b07-lookup_taxiTrip_by_cost         |       9783.71 |         0.03 |      9783.68 | 326124        |
| b08     | b08-agg-trip-by-tripDateAvg         |        173.44 |         0.1  |       173.34 |   1734.4      |


## Results Graphs

![img](bench/analysis/graph.png)
Information of each subquery and how well it performed, before and after the optimizations. 
As well as the differences and ratio speedups.

# 6. What Would I Do Differently

I would develop queries that could be better optimized, I didn't have a lot that could
be optimized since it had to go through all entries most of the time. Perhaps a better selection
would have worked out better for me.
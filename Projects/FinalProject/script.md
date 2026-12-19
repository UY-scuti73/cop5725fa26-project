# Part 1 (Scenario) (0:00 - 1:00)

## Title

```
### Short Title 
Interactive Taxi Map

### Full Title
New York City Taxi and For Hire Vehicle Interactive Map For April 2024
```
The title of the project is `Interactive Taxi Map`.

## Dataset Source & License

```
NYC Taxi Routes, April 2024

Link: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Licence:
City of New York. 2025 All Rights Reserved. 
NYC is a trademark and service mark of the City of New York.
```
This is a dataset provided by the city of NYC. The data I chose to use for this project was
the April 2024 subset of this data. The website has raw data files for yellow taxi, green taxi,
for hire vehicles, and high volume for hire vehicles (like Uber) data. It also has data files 
for taxi zone information, for hire vehicle codes, and a zone/borough shapefile. I used all of
these files to construct an interactive map in the final artifact.

## Row Count
```
Yellow Taxi Data
- Row Count: 3,514,289
- Column Count: 19

Green Taxi Data
- Row Count: 56,471
- Column Count: 20

For Hire Vehicles Data
- Row Count: 1,444,626
- Column Count: 7

High Volume For Hire Vehicles Data
- Row Count: 19,733,038
- Rows Used For Project: 1,973,303
- Column Count: 24

Total Used Rows
- 6,988,689
```
Combining yellow taxi, green taxi, for hire vehicle, and high volume for hire vehicles together
it accumulates to roughly 7 million unique trip id's to use for this project. For the high volume
for hire vehicle dataset, it had nearly 20 million entries, so I took every tenth entry to have a
reasonable sized database.

> Note: Projects 0 - 3 Were constructed using ONLY yellow taxi data. The other datasets were only
> used as to expand the final project.

## User Question
Question: What are the highest cost areas to taxi from?

## Sample Row
| Index | VendorID | tpep_pickup_datetime | tpep_dropoff_datetime | passenger_count | trip_distance | RatecodeID | store_and_fwd_flag | PULocationID | DOLocationID | payment_type | fare_amount | extra | mta_tax | tip_amount | tolls_amount | improvement_surcharge | total_amount | congestion_surcharge | Airport_fee |
|---:|---:|---|---|---:|---:|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 2.0 | 2024-01-01 00:57:55 | 2024-01-01 01:17:43 | 1.0 | 1.72 | 1.0 | N | 186.0 | 79.0 | 2.0 | 17.7 | 1.0 | 0.5 | 0.0 | 0.0 | 1.0 | 22.7 | 2.5 | 0.0 |

This is a sample row from the yellow taxi trip data. It had codes like a vendor id, payment code, store/forward flag, and rate code id.
Trip point information like pickup and drop off date times and zone locations. It also had extra trip information like 
passenger count and trip distance. Finally, there are price columns specifying total cost, and a breakdown of fees and taxes.

## Tables

The tables for project 1 - 3 were centered around yellow taxi data and are:

`[Trip, Trip Point, Taxi Zone, Payment, Price, Vendor, Flag, Payment Type, Rate Code]`

The tables for the final project were modified to add green taxi trips and for hire vehicle trips:

`[Trip, Taxi Trip, For Hire Trip, Trip Point, Taxi Zone, Payment, Price, Vendor, Licence Number, HV Licence, Flag, Payment Type, Rate Code, Trip Type]`

Vendor, license number, HV license, flag, payment type, rate code, and trip type are small code classes that are used to give more
context to a code, like code 99 is `other` for example.

# Part 2 (Project 1: schema and loading) (1:00 - 2:30)

## ER Diagram

![img](../Project1/er-diagram.png)

This is the ER Diagram used for projects 1 - 3. It has the taxi zones, which contain information about
the taxi zones such as the zone name and borough. Connecting it with the trip table is the trip point
relation which includes the time of the trip and the distinction whether it was a drop off or pickup.
Then there is the trip table which has information like the trip distance and passenger count. It connects
the payment and price weak relations. The fees are calculated into the total cost, and the payment and 
trip relations have codes stored that can be extrapolated for information using the code relations.

## Normal Forms
Most of my tables are in BCNF except for a few exceptions. 

In the for hire vehicles table the license number can be used to predict the app business
as well as the for hire business. There was initially a merged `license` table but this was
the simplest realistic option I could make the table with the functional dependencies (3NF).

The price table also does not satisfy BCNF because some prices can be implied by others.
Especially the total_cost. This decision was made out of simplicity since it does not take up
anymore space and does not create any more tables than it needs. But it only satisfies 2NF.

## Interesting Result

All airport fees across all trips and all taxi companies were $\$1.75$. I thought there would be
some variation throughout different companies, or different times of the day/month but the airport
fee was consistent according to query `q04.sql`.

# Part 3 (Project 2: advanced SQL) (2:30 - 4:00)

## Analytics 1

The first highlighted analytics is a query that identifies the taxi zones with the highest
number of passengers within the first week of April 2024.

The result shows what zones in NYC contribute the most taxi traffic, and can be used to identify
a correlation between taxi passengers and population density.

### Query
```sql
WITH in_range_ids AS (
    SELECT DISTINCT pickup.trip_id
    FROM Trip_Point AS pickup
    JOIN Trip_Point AS dropoff
        ON pickup.trip_id = dropoff.trip_id
    JOIN Taxi_Trip t
        ON t.trip_id = pickup.trip_id
    WHERE pickup.trip_type = 'Pickup'
      AND dropoff.trip_type = 'Dropoff'
      AND pickup.trip_time >= '2024-04-01'
      AND dropoff.trip_time < '2024-04-08'
      AND t.service = 'yellow'
),
sub_query AS (
    SELECT t.trip_id, t.passenger_cnt, tz.taxi_zone, tz.zone_name
    FROM Taxi_Trip t
    JOIN Trip_Point tp
        ON tp.trip_id = t.trip_id
    JOIN Taxi_Zone tz
        ON tz.taxi_zone = tp.taxi_zone
    WHERE t.service = 'yellow'
      AND tp.trip_id IN (
        SELECT trip_id
        FROM in_range_ids
    )
),
passenger_cnt AS (
    SELECT taxi_zone, zone_name, SUM(passenger_cnt) AS passenger_count
    FROM sub_query
    GROUP BY taxi_zone, zone_name
)
SELECT taxi_zone AS Zone_ID, zone_name AS Zone_Name, passenger_count AS Passenger_Count,
       RANK() OVER (ORDER BY passenger_cnt.passenger_count DESC) AS Rank
FROM passenger_cnt
ORDER BY Passenger_Count DESC;
```

### Result
```
=== a06-cte-pipeline.sql (1539.4 ms) ===
What is the total passenger count for each taxi zone within the first 7 days of April?
zone_id  zone_name                            passenger_count  rank
74       East Harlem North                    4624             1   
75       East Harlem South                    3898             2   
166      Morningside Heights                  1411             3   
95       Forest Hills                         1353             4   
82       Elmhurst                             1282             5
...
(232 rows)
```

The top most 5 most popular zones for taxi traffic are as follows.
1. East Harlem North (4,624)
2. East Harlem South (3,898)
3. Morningside Heights (1,411)
4. Forest Hills (1,353)
5. Elmhurst (1,282)

## Analytics 2

The second highlighted analytics is a query that identifies the distance traveled by each vendor type.

This shows the activity for each company that serves as a vendor for taxi trips in NYC.

### Query
```sql
SELECT v.vendor_id, v.vendor_name,
        COALESCE(SUM(t.distance), 0) AS total_distance,
        SUM(COALESCE(SUM(t.distance), 0)) OVER (
            ORDER BY v.vendor_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS running_distance,
        COALESCE(SUM(t.distance), 0) - LAG(COALESCE(SUM(t.distance), 0), 1) OVER (
            ORDER BY v.vendor_id
        ) AS change
FROM (
    SELECT *
    FROM Taxi_Trip
    WHERE service = 'yellow'
) t
FULL JOIN Vendor v
    ON t.vendor_id = v.vendor_id
GROUP BY v.vendor_id, v.vendor_name
ORDER BY v.vendor_id;
```

### Result
```
=== a01-running-totals.sql (1466.8 ms) ===
What is the total distance of each vendor type?
vendor_id  vendor_name                        total_distance      running_distance   change             
1          Creative Mobile Technologies, LLC  2184537.000000023   2184537.000000023  None               
2          Curb Mobility, LLC                 9322487.629999228   11507024.62999925  7137950.6299992055 
6          Myle Technologies Inc              2950.1799999999994  11509974.80999925  -9319537.449999228 
7          Helix                              0.0                 11509974.80999925  -2950.1799999999994
(4 rows)
```

The top 4 vendors by trip distance are as follows:
1. Curb Mobility, LLC (9,322,487 total miles)
2. Creative Mobile Technologies, LLC (2,184,538 total miles)
3. Myle Technologies Inc (2,950 total miles)
4. Helix (0 total miles)

# Part 4 (Project 3: indexing and plans) (4:00 - 5:30)

## Slowest Process

The largest speedup occurred with `b07-lookup_trip_by_tripTime` which started with a time of $11,647.05ms$ and ended with
a time of $0.03ms$. A $388,235$ times speedup.

The `idx_price_total_amount_desc_trip` id was used to cause this speedup. It puts Price.total_price
in a btree which speeds up processes. 

The planner seemed to cut a lot of needless processes out and use the index as a replacement. The analytics after
the index was implemented was significantly shorter, only requiring a few quick processes as opposed to costly sorting operations.

### Query
```sql
SELECT
    t.trip_id,
    p.total_amount
FROM Taxi_Trip t
JOIN Price p
    ON p.trip_id = t.trip_id
WHERE t.service = 'yellow'
ORDER BY p.total_amount DESC, t.trip_id
LIMIT 1;
```

### Before
```
Limit  (cost=224208.60..224208.72 rows=1 width=13) (actual time=11391.771..11486.491 rows=1.00 loops=1)
  Output: t.trip_id, p.total_amount
  Buffers: shared hit=10101 read=105821, temp read=36104 written=36404
  ->  Gather Merge  (cost=224208.60..633104.36 rows=3510845 width=13) (actual time=11386.949..11481.668 rows=1.00 loops=1)
        Output: t.trip_id, p.total_amount
        Workers Planned: 2
        Workers Launched: 2
        Buffers: shared hit=10101 read=105821, temp read=36104 written=36404
        ->  Sort  (cost=223208.58..226865.71 rows=1462852 width=13) (actual time=11362.588..11362.732 rows=1.00 loops=3)
              Output: t.trip_id, p.total_amount
              Sort Key: p.total_amount DESC, t.trip_id
              Sort Method: top-N heapsort  Memory: 25kB
              Buffers: shared hit=10101 read=105821, temp read=36104 written=36404
              Worker 0:  actual time=11350.637..11350.640 rows=1.00 loops=1
                Sort Method: top-N heapsort  Memory: 25kB
                JIT:
                  Functions: 12
                  Options: Inlining false, Optimization false, Expressions true, Deforming true
                  Timing: Generation 0.575 ms (Deform 0.209 ms), Inlining 0.000 ms, Optimization 0.270 ms, Emission 5.821 ms, Total 6.666 ms
                Buffers: shared hit=3932 read=44097, temp read=13435 written=14896
              Worker 1:  actual time=11356.628..11356.631 rows=1.00 loops=1
                Sort Method: top-N heapsort  Memory: 25kB
                JIT:
                  Functions: 12
                  Options: Inlining false, Optimization false, Expressions true, Deforming true
                  Timing: Generation 1.283 ms (Deform 0.264 ms), Inlining 0.000 ms, Optimization 0.296 ms, Emission 5.296 ms, Total 6.875 ms
                Buffers: shared hit=3136 read=31165, temp read=12277 written=10816
              ->  Parallel Hash Join  (cost=78740.49..215894.32 rows=1462852 width=13) (actual time=10428.864..11119.732 rows=1171429.67 loops=3)
                    Output: t.trip_id, p.total_amount
                    Inner Unique: true
                    Hash Cond: (p.trip_id = t.trip_id)
                    Buffers: shared hit=10071 read=105821, temp read=36104 written=36404
                    Worker 0:  actual time=10422.551..11108.023 rows=1280939.00 loops=1
                      Buffers: shared hit=3917 read=44097, temp read=13435 written=14896
                    Worker 1:  actual time=10427.264..11080.615 rows=1172829.00 loops=1
                      Buffers: shared hit=3121 read=31165, temp read=12277 written=10816
                    ->  Parallel Seq Scan on public.price p  (cost=0.00..102824.93 rows=2309293 width=13) (actual time=0.036..302.954 rows=1848021.33 loops=3)
                          Output: p.total_amount, p.trip_id
                          Buffers: shared hit=2778 read=76954
                          Worker 0:  actual time=0.025..302.005 rows=2479288.00 loops=1
                            Buffers: shared hit=1244 read=34489
                          Worker 1:  actual time=0.041..310.094 rows=1550203.00 loops=1
                            Buffers: shared hit=838 read=21665
                    ->  Parallel Hash  (cost=54739.84..54739.84 rows=1462852 width=8) (actual time=4965.814..4965.814 rows=1171429.67 loops=3)
                          Output: t.trip_id
                          Buckets: 262144  Batches: 32  Memory Usage: 6400kB
                          Buffers: shared hit=7293 read=28867, temp written=11840
                          Worker 0:  actual time=4954.857..4954.858 rows=1164536.00 loops=1
                            Buffers: shared hit=2673 read=9608, temp written=3932
                          Worker 1:  actual time=4958.996..4958.997 rows=1166057.00 loops=1
                            Buffers: shared hit=2283 read=9500, temp written=3936
                          ->  Parallel Seq Scan on public.taxi_trip t  (cost=0.00..54739.84 rows=1462852 width=8) (actual time=3.978..203.113 rows=1171429.67 loops=3)
                                Output: t.trip_id
                                Filter: (t.service = 'yellow'::text)
                                Rows Removed by Filter: 18824
                                Buffers: shared hit=7293 read=28867
                                Worker 0:  actual time=6.133..207.662 rows=1164536.00 loops=1
                                  Buffers: shared hit=2673 read=9608
                                Worker 1:  actual time=5.727..201.606 rows=1166057.00 loops=1
                                  Buffers: shared hit=2283 read=9500
Planning:
  Buffers: shared hit=12
Planning Time: 0.259 ms
JIT:
  Functions: 37
  Options: Inlining false, Optimization false, Expressions true, Deforming true
  Timing: Generation 2.447 ms (Deform 0.727 ms), Inlining 0.000 ms, Optimization 0.846 ms, Emission 15.719 ms, Total 19.013 ms
Execution Time: 11487.146 ms
```

### After
```
Limit  (cost=0.86..1.68 rows=1 width=13) (actual time=0.017..0.017 rows=1.00 loops=1)
  Output: t.trip_id, p.total_amount
  Buffers: shared hit=8
  ->  Nested Loop  (cost=0.86..2871692.86 rows=3518274 width=13) (actual time=0.016..0.017 rows=1.00 loops=1)
        Output: t.trip_id, p.total_amount
        Inner Unique: true
        Buffers: shared hit=8
        ->  Index Only Scan using idx_price_total_amount_desc_trip on public.price p  (cost=0.43..192851.41 rows=5544510 width=13) (actual time=0.009..0.010 rows=1.00 loops=1)
              Output: p.total_amount, p.trip_id
              Heap Fetches: 0
              Index Searches: 1
              Buffers: shared hit=4
        ->  Index Scan using taxi_trip_pkey on public.taxi_trip t  (cost=0.43..0.48 rows=1 width=8) (actual time=0.006..0.006 rows=1.00 loops=1)
              Output: t.trip_id, t.trip_type, t.passenger_cnt, t.duration, t.distance, t.flag, t.vendor_id, t.service
              Index Cond: (t.trip_id = p.trip_id)
              Filter: (t.service = 'yellow'::text)
              Index Searches: 1
              Buffers: shared hit=4
Planning:
  Buffers: shared hit=12
Planning Time: 0.195 ms
Execution Time: 0.033 ms
```

# Part 5 (The artifact) (5:30 - 7:30)

## Features

### Feature 1 - Area Stats

Feature 1 has area statistics that displays a heat map for different taxi zones or boroughs in NYC.
You can select a statistic from the database like average total cost, or average distance given the trips
that match the parameters.

![img](images/feature1.png)

### Feature 2 - Flow Map

Feature 2 has a flow map that shows patterns and trends from zone to zone or borough to borough. There
is also an animation feature where you can see a simulation of circles going from zone to zone at the frequency the
actual vehicles go from place to place.

![img](images/feature2.png)

### Feature 3 - Top / Bottom Trips

Shows circles for the zones with the highest or lowest values for the requested parameters. The
circles are bigger when more of the top/bottom n values occur within this zone.

![img](images/feature3.png)

### Feature 4 - Zone Percentiles

This utilizes analytic query `a04-cumulative-distribution` from P2 and modifies it to be applicable to
a variety of datapoints. This is similar to the area stats, but relies on percentiles over raw numbers.

![img](images/feature4.png)

### All Feature Settings

As with all features, you can filter out types of transportation, like yellow taxis, green taxis, 
fore hire vehicles, or high volume for higher vehicles (like Uber). And you can select stats that start or
end in a certain zone.

# Part 6 (Limits and next steps) (7:30 - 8:00)

It still is very centered around April 2024 data. If I had more time I would make it easier to import
more data and expand the database to contain years of data. That was I can track trends from month to month
and year to year instead of being confined to a single month. Unfortunately the issue is that loading data and filtering it
becomes time-consuming with millions of entries. Maybe putting everything in the database but having views with every hundredth
trip would be a better way of being able to track trends without having queries take hours.
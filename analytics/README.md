## a01: Running Totals

- Question: What is the total distance of each vendor type? 
- Purpose: To show the distances each types of vendors travel, and show which vendors drive more.
- Technique: Using the summation function
- Sample Result:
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
- Interesting Result: Creative Mobile Technologies and Curb Mobility drive significantly further than the other vendors.

## a02: top-n Per Group
- Question: What is the largest 3 trip distances for trips that started at each borough?
- Purpose: To show the distances of trips out of each borough.
- Technique: Using the row_number window function.
- Sample Result:
```
=== a02-top-n-per-group.sql (5671.2 ms) ===
What is the largest 3 trip distances for trips that started at each borough?
borough        rank  distance   trip_id
Bronx          1     25219.33   3019642
Bronx          2     233.25     76891  
Bronx          3     210.82     960355 
Brooklyn       1     82015.45   2911232
Brooklyn       2     71752.26   2891991
...
(18 rows)
```
- Interesting Result: The longest trips are not very long in EWR (Newark Airport) or Staten Island.

## a03: Period Over Period
- Question: What is the change in trip count for each day before and after the current day in Manhattan?
- Purpose: To show how the number of trips change day by day.
- Technique: Subtracting the count from the lag and lead functions.
- Sample Result:
```
=== a03-period-over-period.sql (529.8 ms) ===
What is the change in trip count for each day before and after the current day in Manhattan?
trip_date   trip_count  lagging_growth  leading_growth
2024-04-01  1163        None            -196          
2024-04-02  1359        196             -86           
2024-04-03  1445        86              127           
2024-04-04  1318        -127            137           
2024-04-05  1181        -137            413
(30 rows)
```
- Interesting Result: Trips seem to increase or decrease for days at a time, there are very few days when there is an 
increase followed by a decrease followed instantly by another increase (or vice versa).

## a04: Cumulative Distribution
- Question: What is the percentile and cumulative distribution for total cost for trips that started in each zone. Or what zones are most expensive?
- Purpose: To show the most expensive trip areas in NYC.
- Technique: Using percentile and cume_dist functions on the average cost per zone.
- Sample Result:
```
=== a04-cumulative-distribution.sql (3971.5 ms) ===
What is the percentile and cumulative distribution for total cost for trips that started in each zone. Or what zones are most expensive?
taxi_zone  zone_name                                      round   percentile  cummulative_distance
245        West Brighton                                  0.00    0.000       0.004               
199        Rikers Island                                  10.20   0.004       0.008               
193        Queensbridge/Ravenswood                        11.00   0.008       0.012               
207        Saint Michaels Cemetery/Woodside               13.13   0.012       0.015               
156        Mariners Harbor                                13.84   0.015       0.019               
...
(260 rows)
```
- Interesting Result: Charleston is the most expensive area for trips on average.

## a06: CTE Pipeline
- Question: What is the total passenger count for each taxi zone within the first 7 days of April?
- Purpose: To show what areas have the most passengers
- Technique: Identifying in range ID's, then creating a subquery, to sum them all together.
- Sample Result:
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
- Interesting Result: East Harlem (both north and south) have the most passengers for the first week of April 2024.

## a07

- Differences: The naive approach is quicker because it uses `limit` and does not calculate
the rank numbers, just the order. 

### a07a: Naive
- Question: What are top 10 most expensive trips?
- Purpose: To show the most expensive trips in all of april
- Technique: using count and order functions.
- Sample Result:
```
=== a07a-naive.sql (2028.2 ms) ===
What are top 10 most expensive trips?
trip_id  total_amount
1714869  5000.00     
1714870  5000.00     
1714871  2500.00
1714873  2500.00
2084560  2500.00
...
(10 rows)
```
- Interesting Result: There seems to be an issue with trips with a trip ID from 1714869-1714873, they are rounded perfectly to \$2.5k and \$5k

### a07a: Window
- Question: What are top 10 most expensive trips?
- Purpose: To show the most expensive trips in all of april
- Technique: using window functions.
- Sample Result:
```
=== a07b-window.sql (7274.6 ms) ===
What are top 10 most expensive trips?
trip_id  total_amount
1714869  5000.00     
1714870  5000.00     
1714871  2500.00     
1714873  2500.00     
2084560  2500.00
...
(10 rows)
```
- Interesting Result: Only 8 trips in April were over \$1000

## a08: Deduplication
- Question: What would be the first trip found if it went by rate code id instead of trip id?
- Purpose: To show the first trip taken by each vendor within the month
- Technique: Using row_numbers and pulling the top one sorted by date.
- Sample Result:
```
=== a08-deduplication.sql (468.5 ms) ===
What would be the first trip found if it went by rate code id instead of trip id?
rate_code_id  trip_time                
1             2024-04-01 04:00:48+00:00
2             2024-04-01 18:11:28+00:00
3             2024-04-01 19:06:15+00:00
4             2024-04-01 20:12:04+00:00
5             2024-04-01 04:08:17+00:00
99            2024-04-02 23:08:18+00:00
(6 rows)
```
- Interesting Result: All types of rate codes (except for 99) happened on the first day of April 2024. 

## a9: Dated Average
- Question: What is the average number of trips that used rate code 6 each day for the past 4 rows and past 4 days?
- Purpose: To show the count and average withing the past 4 rows and days to identify a difference.
- Technique: Using rows and range preceding to get the average of each date in the past 4 rows and past 4 days.
- Sample Result:
```
=== a09-dated_average.sql (505.7 ms) ===
What is the average number of trips that used rate code 6 each day for the past 4 rows and past 4 days?
trip_date   count  row_4_average  day_4_average
2024-01-01  1      1.00           1.00         
2024-01-14  1      1.00           1.00         
2024-01-27  1      1.00           1.00         
2024-01-31  2      1.25           1.50         
(4 rows)
```
- Interesting Result: Trips using a rate code of 6 happened more towards the end of the month.

## a10: Price Stats
- Question: What are the average, minimum, and maximum for each fee in the price table?
- Purpose: To identify important statistics about fees
- Technique: Using unions and aggregate functions.
- Sample Result:
```
=== a10-price_stats.sql (5444.1 ms) ===
What are the average, minimum, and maximum for each fee in the price table?
ord  price_class            average  maximum  minimum
1    Total                  27.36    5000.00  0.01   
2    Mta_Tax                0.50     4.00     0.50   
3    Tip_Amount             4.38     428.00   0.01   
4    Fare_Amount            18.64    5000.00  0.01   
5    Tolls_Amount           7.56     115.92   0.01   
...
(9 rows)
```
- Interesting Result: The fare amount is on average the most expensive part of the total cost.

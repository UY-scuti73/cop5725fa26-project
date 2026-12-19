-- b03-range_tripPoint_by_tripDistance.sql
-- Question: What is the change in trip count for each day before and after the current day in Manhattan on the first week?
-- Pattern: Subtracting the count from the lag and lead functions.
-- Requirement(s): Range Queries

WITH timestamps AS (
    SELECT
        DATE(tp.trip_time) AS trip_date,
        COUNT(*) AS cnt
    FROM Trip_Point tp
    JOIN Taxi_Zone tz
        ON tz.taxi_zone = tp.taxi_zone
    JOIN Taxi_Trip t
        ON t.trip_id = tp.trip_id
    WHERE tz.borough = 'Manhattan'
      AND tp.trip_type = 'Pickup'
      AND tp.trip_time >= '2024-04-01'
      AND tp.trip_time < '2024-04-08'
      AND t.service = 'yellow'
    GROUP BY DATE(tp.trip_time)
)
SELECT
    trip_date AS Trip_Date,
    cnt AS Trip_Count,
    cnt - LAG(cnt) OVER (ORDER BY trip_date) AS Lagging_Growth,
    cnt - LEAD(cnt) OVER (ORDER BY trip_date) AS Leading_Growth
FROM timestamps
ORDER BY trip_date;

-- a03-period-over-period.sql
-- Question: What is the change in trip count for each day before and after the current day in Manhattan?
-- Technique: Subtracting the count from the lag and lead functions.
-- Project 2 requirement: period over period

WITH timestamps AS (
    SELECT DATE(tp.trip_time) AS trip_date, count(*) AS cnt
    FROM Trip_Point tp
    JOIN Taxi_Zone tz
    ON tp.taxi_zone = tz.taxi_zone
    WHERE tz.borough = 'Manhattan'
    AND tp.trip_type = 'Pickup'
    AND tp.trip_time >= '2024-04-01'
    AND tp.trip_time < '2024-05-01'
    GROUP BY DATE(tp.trip_time)
)

SELECT
    trip_date AS Trip_Date,
    cnt AS Trip_Count,
    cnt - LAG(cnt, 1) OVER (ORDER BY trip_date) AS Lagging_Growth,
    cnt - LEAD(cnt, 1) OVER (ORDER BY trip_date) AS Leading_Growth
FROM (
    SELECT DATE(tp.trip_time) AS trip_date, count(*) AS cnt
    FROM Trip_Point tp
    JOIN Taxi_Zone tz
    ON tp.taxi_zone = tz.taxi_zone
    WHERE tz.borough = 'Manhattan'
    AND tp.trip_type = 'Pickup'
    AND tp.trip_time >= '2024-04-01'
    AND tp.trip_time < '2024-05-01'
    GROUP BY DATE(tp.trip_time)
)
ORDER BY trip_date;
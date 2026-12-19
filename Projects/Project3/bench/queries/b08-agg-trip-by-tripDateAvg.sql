-- b08-agg-trip-by-tripDateAvg.sql
-- Question: What is the average number of trips that used rate code 6 each day for the past 4 rows and past 4 days?
-- Technique: Using rows and range preceding to get the average of each date in the past 4 rows and past 4 days
-- Requirement(s): Aggregate

WITH daily_trips AS (
    SELECT
        DATE(tp.trip_time) AS trip_date,
        COUNT(*) AS trip_count
    FROM Payment p
    JOIN Taxi_Trip t
        ON t.trip_id = p.trip_id
    JOIN Trip_Point tp
        ON tp.trip_id = t.trip_id
    WHERE p.rate_code_id = 6
      AND tp.trip_type = 'Pickup'
      AND t.service = 'yellow'
    GROUP BY DATE(tp.trip_time)
)
SELECT
    trip_date,
    trip_count,
    ROUND(
        AVG(trip_count) OVER (
            ORDER BY trip_date
            ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
        )::numeric,
        2
    ) AS row_4_average,
    ROUND(
        AVG(trip_count) OVER (
            ORDER BY trip_date
            RANGE BETWEEN INTERVAL '4 days' PRECEDING AND CURRENT ROW
        )::numeric,
        2
    ) AS day_4_average
FROM daily_trips
ORDER BY trip_date;

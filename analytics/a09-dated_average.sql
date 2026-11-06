-- a09-dated_average.sql
-- Question: What is the average number of trips that used rate code 6 each day for the past 4 rows and past 4 days?
-- Technique: Using rows and range preceding to get the average of each date in the past 4 rows and past 4 days
-- Project 2 requirement: a09-.sql

SELECT trip_date, COUNT(*),
    ROUND(AVG(COUNT(*)) OVER (
        ORDER BY trip_date
        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
    )::numeric, 2) AS row_4_average,
    ROUND(AVG(COUNT(*)) OVER (
        ORDER BY trip_date
        RANGE BETWEEN INTERVAL '4 days' PRECEDING AND CURRENT ROW
    )::numeric, 2) AS day_4_average
FROM (
    SELECT DATE(trip_time) AS trip_date
    FROM (
        SELECT DISTINCT tp.trip_time
        FROM Taxi_Trip t
        JOIN Trip_Point tp
            ON t.trip_id = tp.trip_id
        JOIN Payment p
            ON t.trip_id = p.trip_id
        WHERE p.rate_code_id = 6
            AND tp.trip_type = 'Pickup'
            AND t.service = 'yellow'
    ) AS distinct_pickups
) AS trip_dates
GROUP BY trip_date
ORDER BY trip_date;
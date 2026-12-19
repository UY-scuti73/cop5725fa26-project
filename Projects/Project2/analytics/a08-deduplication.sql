-- a08-deduplication.sql
-- Question: What would be the first trip found if it went by rate code id instead of trip id?
-- Technique: Using row_numbers and pulling the top one sorted by date.
-- Project 2 requirement: deduplication

WITH ranked_records AS (
    SELECT rate_code_id, trip_time,
           ROW_NUMBER() OVER (PARTITION BY rate_code_id ORDER BY trip_time) AS rnk
    FROM (
        SELECT p.rate_code_id, tp.trip_time
        FROM Taxi_Trip t
        JOIN Payment p
            ON t.trip_id = p.trip_id
        JOIN Trip_Point tp
            ON t.trip_id = tp.trip_id
        WHERE tp.trip_type = 'Pickup'
            AND p.rate_code_id IS NOT NULL
            AND tp.trip_time >= '2024-04-01'
            AND tp.trip_time < '2024-05-01'
            AND t.service = 'yellow'
    ) AS pickup_records
)
SELECT rate_code_id, trip_time
FROM ranked_records
WHERE rnk = 1;
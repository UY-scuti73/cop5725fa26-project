-- b05-lookup_trip_by_tripTime.sql
-- Question: What would be the first trip found on day 1 if it went by rate code id instead of trip id?
-- Pattern: Using row_numbers and pulling the top one sorted by date.
-- Requirement(s): Range Queries, Point Lookup

WITH ranked_records AS (
    SELECT
        p.rate_code_id,
        tp.trip_time,
        ROW_NUMBER() OVER (
            PARTITION BY p.rate_code_id
            ORDER BY tp.trip_time, t.trip_id
        ) AS rnk
    FROM Trip_Point tp
    JOIN Taxi_Trip t
        ON t.trip_id = tp.trip_id
    JOIN Payment p
        ON p.trip_id = t.trip_id
    WHERE tp.trip_type = 'Pickup'
      AND p.rate_code_id IS NOT NULL
      AND tp.trip_time >= '2024-04-01'
      AND tp.trip_time < '2024-04-02'
      AND t.service = 'yellow'
)
SELECT rate_code_id, trip_time
FROM ranked_records
WHERE rnk = 1;

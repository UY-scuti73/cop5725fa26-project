-- b02-join_trip_by_taxiZone.sql
-- Question: What is the largest trip distances for trips that started at each borough?
-- Pattern: Using the row_number window function.
-- Requirement(s): Joins Across Tables, Point Lookup

WITH ranked_trips AS (
    SELECT
        tz.borough,
        t.distance,
        t.trip_id,
        ROW_NUMBER() OVER (
            PARTITION BY tz.borough
            ORDER BY t.distance DESC, t.trip_id
        ) AS rk
    FROM Trip_Point tp
    JOIN Taxi_Trip t
        ON t.trip_id = tp.trip_id
    JOIN Taxi_Zone tz
        ON tz.taxi_zone = tp.taxi_zone
    WHERE tp.trip_type = 'Pickup'
      AND tz.borough NOT IN ('Unknown', 'None')
      AND t.service = 'yellow'
)
SELECT
    borough AS Borough,
    rk AS Rank,
    distance AS Distance,
    trip_id
FROM ranked_trips
WHERE rk = 1;

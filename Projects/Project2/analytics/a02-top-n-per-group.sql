-- a02-top-n-per-group.sql
-- Question: What is the largest 3 trip distances for trips that started at each borough?
-- Technique: Using the row_number window function.
-- Project 2 requirement: top-N per group

SELECT borough AS Borough, rk AS Rank, distance AS Distance, trip_id
FROM (
    SELECT borough,
        ROW_NUMBER() OVER (PARTITION BY borough ORDER BY distance DESC) AS rk,
        distance,
        trip_id
    FROM (
        SELECT t.trip_id, t.distance, tz.borough
        FROM Taxi_Trip t
        JOIN Trip_Point tp
            ON t.trip_id = tp.trip_id
        JOIN Taxi_Zone tz
            ON tp.taxi_zone = tz.taxi_zone
        WHERE tp.trip_type = 'Pickup'
            AND tz.borough NOT IN ('Unknown', 'None')
            AND t.service = 'yellow'
    ) AS borough_trips
) AS ranked
WHERE rk <= 3;
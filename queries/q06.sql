-- q06.sql
-- Question: Find all zones that don't have any trips
-- Difficulty: medium

SELECT t.taxi_zone, t.area_name AS zone_name, t.borough
FROM Taxi_Zone t
LEFT JOIN (
    SELECT p.taxi_zone
    FROM Trip_Point p
    JOIN Taxi_Trip tt ON tt.trip_id = p.trip_id
    WHERE tt.service = 'yellow'
) p ON p.taxi_zone = t.taxi_zone
WHERE p.taxi_zone IS NULL
ORDER BY t.taxi_zone;
-- q06.sql
-- Question: Find all zones that don't have any trips
-- Difficulty: medium

SELECT t.taxi_zone, t.area_name AS zone_name, t.borough
FROM Taxi_Zone t
LEFT JOIN Trip_Point p ON p.taxi_zone = t.taxi_zone
WHERE p.taxi_zone IS NULL
ORDER BY t.taxi_zone;
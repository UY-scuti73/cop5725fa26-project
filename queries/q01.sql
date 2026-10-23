-- q01.sql
-- Question: List all taxi zones in Manhattan
-- Difficulty: easy

SELECT taxi_zone, area_name AS zone_name
FROM Taxi_Zone
WHERE borough = 'Manhattan'
ORDER BY taxi_zone;
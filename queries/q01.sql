-- q01.sql
-- Question: List all taxi zones in Manhattan
-- Difficulty: easy

SELECT taxi_zone FROM Taxi_Zone
WHERE borough = 'Manhattan';
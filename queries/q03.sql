-- q03.sql
-- Question: Select all trip id's that started in Queens
-- Difficulty: easy

SELECT p.trip_id FROM Trip_Point p
LEFT JOIN Taxi_Zone t ON t.taxi_zone = p.taxi_zone
WHERE t.borough = 'Queens' AND p.trip_type = 'Pickup'
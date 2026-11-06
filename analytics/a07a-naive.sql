-- a07-naive.sql
-- Question: What are top 10 most expensive trips?
-- Technique: using count and order functions
-- Project 2 requirement: naive approach

SELECT t.trip_id, p.total_amount
FROM Taxi_Trip t
JOIN Price p
    ON p.trip_id = t.trip_id
WHERE p.total_amount IS NOT NULL
    AND t.service = 'yellow'
ORDER BY p.total_amount DESC, t.trip_id
LIMIT 10;
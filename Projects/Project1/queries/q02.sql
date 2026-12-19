-- q02.sql
-- Question: Select all trip_id's and prices for total prices greater than $1,000
-- Difficulty: easy

SELECT p.trip_id, p.total_amount
FROM Price p
JOIN Taxi_Trip t ON t.trip_id = p.trip_id
WHERE p.total_amount > 1000
  AND t.service = 'yellow'
ORDER BY p.total_amount;
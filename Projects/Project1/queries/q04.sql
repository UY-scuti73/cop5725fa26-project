-- q04.sql
-- Question: Select all prices with an airport fee
-- Difficulty: easy

SELECT p.trip_id, p.total_amount, p.airport_fee
FROM Price p
JOIN Taxi_Trip t ON t.trip_id = p.trip_id
WHERE p.airport_fee > 0
  AND t.service = 'yellow';
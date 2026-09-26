-- q02.sql
-- Question: Select all trip_id's and prices for total prices greater than $1,000
-- Difficulty: easy

SELECT trip_id, total_amount FROM Price
WHERE total_amount > 1000
ORDER BY total_amount
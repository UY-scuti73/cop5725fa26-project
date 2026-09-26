-- q04.sql
-- Question: Select all prices with an airport fee
-- Difficulty: easy

SELECT trip_id, total_amount, airport_fee FROM Price
WHERE airport_fee > 0;
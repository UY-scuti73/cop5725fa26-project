-- q05.sql
-- Question: Find the count of all payment types
-- Difficulty: medium

SELECT pt.payment_code, pt.payment_type AS payment_name, COUNT(*) AS trips
FROM Payment_Type pt
JOIN Payment p ON p.payment_type = pt.payment_code
JOIN Taxi_Trip t ON t.trip_id = p.trip_id
WHERE t.service = 'yellow'
GROUP BY pt.payment_code, pt.payment_type
ORDER BY trips DESC;
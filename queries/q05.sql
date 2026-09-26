-- q05.sql
-- Question: Find the count of all payment types
-- Difficulty: medium

SELECT pt.payment_code, count(*) AS payment_types
FROM Payment_Type pt
JOIN Payment p ON pt.payment_code = p.payment_type
GROUP BY pt.payment_code
ORDER BY payment_types DESC
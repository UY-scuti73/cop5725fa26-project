-- q07.sql
-- Question: List all vendors and the count of them
-- Difficulty: medium

SELECT v.vendor_name, COUNT(*) AS vendors
FROM Taxi_Trip t
JOIN Vendor v ON v.vendor_id = t.vendor_id
WHERE t.service = 'yellow'
GROUP BY v.vendor_id
ORDER BY vendors DESC;
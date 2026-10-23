-- a07a-window.sql
-- Question: What are top 10 most expensive trips?
-- Technique: using window functions.
-- Project 2 requirement: window approach

SELECT trip_id, total_amount
FROM (
    SELECT trip_id, total_amount,
        rank() OVER (ORDER BY total_amount DESC) AS rnk
    FROM (
        SELECT t.trip_id, p.total_amount
        FROM Trip t JOIN Price p ON t.trip_id = p.trip_id
    )
) ranked
WHERE rnk <= 10
ORDER BY total_amount DESC, trip_id
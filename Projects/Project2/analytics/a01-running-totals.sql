-- a01-running-totals.sql
-- Question: What is the total distance of each vendor type?
-- Technique: Using the summation function
-- Project 2 requirement: running totals

SELECT v.vendor_id, v.vendor_name,
        COALESCE(SUM(t.distance), 0) AS total_distance,
        SUM(COALESCE(SUM(t.distance), 0)) OVER (
            ORDER BY v.vendor_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS running_distance,
        COALESCE(SUM(t.distance), 0) - LAG(COALESCE(SUM(t.distance), 0), 1) OVER (
            ORDER BY v.vendor_id
        ) AS change
FROM (
    SELECT *
    FROM Taxi_Trip
    WHERE service = 'yellow'
) t
FULL JOIN Vendor v
    ON t.vendor_id = v.vendor_id
GROUP BY v.vendor_id, v.vendor_name
ORDER BY v.vendor_id;
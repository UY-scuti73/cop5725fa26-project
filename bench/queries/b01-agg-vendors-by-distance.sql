-- b01-agg-vendors-by-distance.sql
-- Question: What is the total distance of each vendor type?
-- Pattern: Using the summation function
-- Requirement(s): Aggregations

WITH vendor_totals AS (
    SELECT
        v.vendor_id,
        v.vendor_name,
        COALESCE(SUM(t.distance), 0) AS total_distance
    FROM Vendor v
    LEFT JOIN Taxi_Trip t
        ON t.vendor_id = v.vendor_id
        AND t.service = 'yellow'
    GROUP BY v.vendor_id, v.vendor_name
)
SELECT
    vendor_id,
    vendor_name,
    total_distance,
    SUM(total_distance) OVER (
        ORDER BY vendor_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_distance,
    total_distance - LAG(total_distance) OVER (
        ORDER BY vendor_id
    ) AS change
FROM vendor_totals
ORDER BY vendor_id;

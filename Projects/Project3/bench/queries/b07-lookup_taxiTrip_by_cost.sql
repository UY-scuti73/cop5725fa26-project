-- b07-lookup_taxiTrip_by_cost.sql
-- Question: What is the most expensive trip?
-- Technique: using window functions.
-- Requirement(s): Point Lookup

SELECT
    t.trip_id,
    p.total_amount
FROM Taxi_Trip t
JOIN Price p
    ON p.trip_id = t.trip_id
WHERE t.service = 'yellow'
ORDER BY p.total_amount DESC, t.trip_id
LIMIT 1;

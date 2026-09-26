-- q08.sql
-- Question: Find the zone of the trip with the highest total price
-- Difficulty: hard

SELECT DISTINCT z.taxi_zone, z.zone_name, z.area_name, z.borough, tp.total_amount
FROM Taxi_Zone z
JOIN (
    SELECT t.taxi_zone, p.total_amount
    FROM Trip_Point t
    JOIN Price p ON p.trip_id = t.trip_id
    WHERE p.total_amount = (
        SELECT MAX(total_amount) FROM Price
    )
) tp ON tp.taxi_zone = z.taxi_zone
WHERE tp.taxi_zone = z.taxi_zone
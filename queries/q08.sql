-- q08.sql
-- Question: Find the zone of the trip with the highest total price
-- Difficulty: hard

SELECT z.taxi_zone, z.area_name AS zone_name, z.borough, p.total_amount
FROM Price p
JOIN Trip_Point tp ON tp.trip_id = p.trip_id AND tp.trip_type = 'Pickup'
JOIN Taxi_Zone z ON z.taxi_zone = tp.taxi_zone
WHERE p.total_amount = (SELECT MAX(total_amount) FROM Price);
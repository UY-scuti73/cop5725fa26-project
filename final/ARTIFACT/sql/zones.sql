-- zones.sql
-- Zone lookup used for names and borough roll-ups. No placeholders.

SELECT
    taxi_zone AS id,
    zone_name AS name,
    borough,
    area_name AS area
FROM Taxi_Zone
ORDER BY taxi_zone;

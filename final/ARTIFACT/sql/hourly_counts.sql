-- hourly_counts.sql
-- Trip counts per (zone, service, pickup hour) for the hour-of-day chart.
-- Uses the same placeholders and filters as zone_stats.sql:
--   :point, :start_date, :end_date, :hour_from, :hour_to, :days,
--   :pickup_borough, :dropoff_borough

WITH params AS (
    SELECT
        CAST(:point AS text)           AS point,
        CAST(:start_date AS date)      AS start_date,
        CAST(:end_date AS date)        AS end_date,
        CAST(:hour_from AS integer)    AS hour_from,
        CAST(:hour_to AS integer)      AS hour_to,
        CAST(:days AS text)            AS days,
        CAST(:pickup_borough AS text)  AS pickup_borough,
        CAST(:dropoff_borough AS text) AS dropoff_borough
)
SELECT
    CASE WHEN prm.point = 'dropoff' THEN dp.taxi_zone ELSE pp.taxi_zone END AS zone,
    CASE WHEN tr.is_for_hire
         THEN CASE WHEN fh.high_volume THEN 'hvfhv' ELSE 'fhv' END
         ELSE tx.service END AS service,
    CAST(EXTRACT(HOUR FROM pp.trip_time) AS integer) AS hour,
    COUNT(*) AS trips
FROM Trip tr
CROSS JOIN params prm
JOIN Trip_Point pp ON pp.trip_id = tr.trip_id AND pp.trip_type = 'Pickup'
LEFT JOIN Trip_Point dp ON dp.trip_id = tr.trip_id AND dp.trip_type = 'Dropoff'
LEFT JOIN Taxi_Zone pz ON pz.taxi_zone = pp.taxi_zone
LEFT JOIN Taxi_Zone dz ON dz.taxi_zone = dp.taxi_zone
LEFT JOIN Taxi_Trip tx ON tx.trip_id = tr.trip_id
LEFT JOIN For_Hire_Trip fh ON fh.trip_id = tr.trip_id
WHERE pp.trip_time >= prm.start_date
  AND pp.trip_time < prm.end_date + 1
  AND ((prm.hour_from <= prm.hour_to
        AND EXTRACT(HOUR FROM pp.trip_time) BETWEEN prm.hour_from AND prm.hour_to)
    OR (prm.hour_from > prm.hour_to
        AND (EXTRACT(HOUR FROM pp.trip_time) >= prm.hour_from
          OR EXTRACT(HOUR FROM pp.trip_time) <= prm.hour_to)))
  AND (prm.days = 'all'
    OR (prm.days = 'weekdays' AND EXTRACT(DOW FROM pp.trip_time) BETWEEN 1 AND 5)
    OR (prm.days = 'weekends' AND EXTRACT(DOW FROM pp.trip_time) IN (0, 6)))
  AND (prm.pickup_borough = 'All' OR pz.borough = prm.pickup_borough)
  AND (prm.dropoff_borough = 'All' OR dz.borough = prm.dropoff_borough)
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;

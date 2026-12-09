-- flows.sql
-- Trip movement between zones: one row per (pickup zone, dropoff zone, service)
-- with the trip count plus cost and duration sums for the flow map.
--
-- Placeholders (filled in by data.py when the query runs):
--   :start_date       first pickup date to include, e.g. 2024-04-01
--   :end_date         last pickup date to include (inclusive)
--   :hour_from        first pickup hour, 0-23
--   :hour_to          last pickup hour, 0-23 (smaller than hour_from = wraps midnight)
--   :days             'all', 'weekdays' or 'weekends'
--   :pickup_borough   only trips starting in this borough, or 'All'
--   :dropoff_borough  only trips ending in this borough, or 'All'

WITH params AS (
    SELECT
        CAST(:start_date AS date)      AS start_date,
        CAST(:end_date AS date)        AS end_date,
        CAST(:hour_from AS integer)    AS hour_from,
        CAST(:hour_to AS integer)      AS hour_to,
        CAST(:days AS text)            AS days,
        CAST(:pickup_borough AS text)  AS pickup_borough,
        CAST(:dropoff_borough AS text) AS dropoff_borough
),
trips AS (
    SELECT
        pp.taxi_zone AS from_zone,
        dp.taxi_zone AS to_zone,
        CASE WHEN tr.is_for_hire
             THEN CASE WHEN fh.high_volume THEN 'hvfhv' ELSE 'fhv' END
             ELSE tx.service END AS service,
        CASE WHEN NOT tr.is_for_hire THEN pr.total_amount
             WHEN fh.high_volume THEN pr.base_passenger_fare + pr.tolls_amount + pr.black_car_fund
                  + pr.sales_tax + pr.congestion_surcharge + pr.airport_fee
                  + pr.cbd_congestion_fee + pr.tip_amount END AS total_raw,
        EXTRACT(EPOCH FROM (dp.trip_time - pp.trip_time)) / 60.0 AS minutes_raw
    FROM Trip tr
    CROSS JOIN params prm
    JOIN Trip_Point pp ON pp.trip_id = tr.trip_id AND pp.trip_type = 'Pickup'
    JOIN Trip_Point dp ON dp.trip_id = tr.trip_id AND dp.trip_type = 'Dropoff'
    LEFT JOIN Taxi_Zone pz ON pz.taxi_zone = pp.taxi_zone
    LEFT JOIN Taxi_Zone dz ON dz.taxi_zone = dp.taxi_zone
    LEFT JOIN Taxi_Trip tx ON tx.trip_id = tr.trip_id
    LEFT JOIN For_Hire_Trip fh ON fh.trip_id = tr.trip_id
    LEFT JOIN Price pr ON pr.trip_id = tr.trip_id
    WHERE pp.taxi_zone IS NOT NULL
      AND dp.taxi_zone IS NOT NULL
      AND pp.trip_time >= prm.start_date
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
)
SELECT
    from_zone,
    to_zone,
    service,
    COUNT(*) AS trips,
    SUM(CASE WHEN total_raw > 0 AND total_raw < 1000 THEN total_raw END)   AS s_total,
    COUNT(CASE WHEN total_raw > 0 AND total_raw < 1000 THEN total_raw END) AS n_total,
    SUM(CASE WHEN minutes_raw > 0.5 AND minutes_raw < 300 THEN minutes_raw END)   AS s_minutes,
    COUNT(CASE WHEN minutes_raw > 0.5 AND minutes_raw < 300 THEN minutes_raw END) AS n_minutes
FROM trips
GROUP BY from_zone, to_zone, service
ORDER BY trips DESC;

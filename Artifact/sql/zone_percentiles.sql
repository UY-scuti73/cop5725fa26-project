-- zone_percentiles.sql
-- Where does each taxi zone rank? The average of one measure per zone, ranked
-- against the other zones with window functions. Used by the "Zone percentiles"
-- map type.
--
-- Based on Project 2's analytics/a04-cumulative-distribution.sql, which ranks
-- zones by average total cost with PERCENT_RANK() and CUME_DIST(). This version
-- keeps those two window functions and adds:
--   * the map's filters (dates, hours, days, boroughs, services)
--   * a choice of measure (a04 only uses total cost)
--   * pickup or dropoff zone
--   * ranking within each borough (PARTITION BY borough) as well as citywide
--   * RANK() for a "#n most expensive" position and NTILE(4) for quartiles
--
-- Window functions used:
--   PERCENT_RANK() OVER (...)  share of other zones below this one, 0..1
--   CUME_DIST()    OVER (...)  share of zones at or below this one, (0..1]
--   RANK()         OVER (...)  position from the highest (1 = highest)
--   NTILE(4)       OVER (...)  quartile, 1 (lowest) to 4 (highest)
--
-- Placeholders (filled in by data.py when the query runs):
--   :metric           total, fare, tip, miles or minutes
--   :within           'city' (rank against all zones) or 'borough' (only
--                     against zones in the same borough)
--   :min_trips        leave out zones with fewer trips than this
--   :point            'pickup' or 'dropoff': which zone a trip belongs to
--   :services         comma-separated services, e.g. 'yellow,green,fhv,hvfhv'
--   :start_date       first pickup date to include, e.g. 2024-04-01
--   :end_date         last pickup date to include (inclusive)
--   :hour_from        first pickup hour, 0-23
--   :hour_to          last pickup hour, 0-23 (smaller than hour_from = wraps midnight)
--   :days             'all', 'weekdays' or 'weekends'
--   :pickup_borough   only trips starting in this borough, or 'All'
--   :dropoff_borough  only trips ending in this borough, or 'All'
--
-- Zones in the 'Unknown' and 'N/A' boroughs have no map shape and are left
-- out, so the ranks match the zones drawn on the map.

WITH params AS (
    SELECT
        CAST(:metric AS text)          AS metric,
        CAST(:within AS text)          AS within,
        CAST(:min_trips AS integer)    AS min_trips,
        CAST(:point AS text)           AS point,
        CAST(:services AS text)        AS services,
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
        CASE WHEN prm.point = 'dropoff' THEN dp.taxi_zone ELSE pp.taxi_zone END AS taxi_zone,
        CASE WHEN tr.is_for_hire
             THEN CASE WHEN fh.high_volume THEN 'hvfhv' ELSE 'fhv' END
             ELSE tx.service END AS service,
        CASE WHEN NOT tr.is_for_hire THEN pr.total_amount
             WHEN fh.high_volume THEN pr.base_passenger_fare + pr.tolls_amount + pr.black_car_fund
                  + pr.sales_tax + pr.congestion_surcharge + pr.airport_fee
                  + pr.cbd_congestion_fee + pr.tip_amount END AS total_raw,
        CASE WHEN tr.is_for_hire THEN pr.base_passenger_fare ELSE pr.fare_amount END AS fare_raw,
        pr.tip_amount AS tip_raw,
        CASE WHEN tr.is_for_hire THEN fh.trip_miles ELSE tx.distance END AS miles_raw,
        EXTRACT(EPOCH FROM (dp.trip_time - pp.trip_time)) / 60.0 AS minutes_raw
    FROM Trip tr
    CROSS JOIN params prm
    JOIN Trip_Point pp ON pp.trip_id = tr.trip_id AND pp.trip_type = 'Pickup'
    LEFT JOIN Trip_Point dp ON dp.trip_id = tr.trip_id AND dp.trip_type = 'Dropoff'
    LEFT JOIN Taxi_Zone pz ON pz.taxi_zone = pp.taxi_zone
    LEFT JOIN Taxi_Zone dz ON dz.taxi_zone = dp.taxi_zone
    LEFT JOIN Taxi_Trip tx ON tx.trip_id = tr.trip_id
    LEFT JOIN For_Hire_Trip fh ON fh.trip_id = tr.trip_id
    LEFT JOIN Price pr ON pr.trip_id = tr.trip_id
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
),
trip_values AS (
    -- One value per trip for the chosen measure, with the same sanity bounds
    -- as zone_stats.sql. Trips without a value (e.g. FHV fares) drop out.
    SELECT t.taxi_zone,
        CASE prm.metric
            WHEN 'total'   THEN CASE WHEN total_raw > 0 AND total_raw < 1000 THEN total_raw END
            WHEN 'fare'    THEN CASE WHEN fare_raw > 0 AND fare_raw < 1000 THEN fare_raw END
            WHEN 'tip'     THEN CASE WHEN tip_raw >= 0 AND tip_raw < 500 THEN tip_raw END
            WHEN 'miles'   THEN CASE WHEN miles_raw > 0 AND miles_raw < 200 THEN miles_raw END
            WHEN 'minutes' THEN CASE WHEN minutes_raw > 0.5 AND minutes_raw < 300 THEN minutes_raw END
        END AS value
    FROM trips t
    CROSS JOIN params prm
    WHERE t.taxi_zone IS NOT NULL
      AND strpos(',' || prm.services || ',', ',' || t.service || ',') > 0
),
zone_averages AS (
    -- Same idea as the inner query of a04: the average per zone.
    SELECT tz.taxi_zone, tz.zone_name, tz.borough,
        COUNT(*) AS trips,
        AVG(tv.value) AS zone_average
    FROM trip_values tv
    JOIN Taxi_Zone tz ON tz.taxi_zone = tv.taxi_zone
    WHERE tv.value IS NOT NULL
      AND tz.borough NOT IN ('Unknown', 'N/A')
    GROUP BY tz.taxi_zone, tz.zone_name, tz.borough
    HAVING COUNT(*) >= (SELECT min_trips FROM params)
),
ranked AS (
    -- The window functions. The partition is either every zone ('city') or
    -- the zones of one borough ('borough').
    SELECT za.*,
        CASE WHEN prm.within = 'borough' THEN za.borough ELSE 'NYC' END AS peer_group
    FROM zone_averages za
    CROSS JOIN params prm
)
SELECT
    taxi_zone,
    zone_name,
    borough,
    trips,
    zone_average,
    PERCENT_RANK() OVER (PARTITION BY peer_group ORDER BY zone_average) AS percentile,
    CUME_DIST()    OVER (PARTITION BY peer_group ORDER BY zone_average) AS cume_dist,
    RANK()         OVER (PARTITION BY peer_group ORDER BY zone_average DESC) AS rank_from_top,
    NTILE(4)       OVER (PARTITION BY peer_group ORDER BY zone_average) AS quartile,
    COUNT(*)       OVER (PARTITION BY peer_group) AS peers
FROM ranked
ORDER BY peer_group, zone_average;

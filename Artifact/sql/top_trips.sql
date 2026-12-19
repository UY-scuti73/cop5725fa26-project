-- top_trips.sql
-- The N individual trips with the highest (or lowest) value of one measure,
-- e.g. the 4 most expensive trips. The map puts a dot on each trip's zone.
--
-- Placeholders (filled in by data.py when the query runs):
--   :metric           which value to rank by: total, fare, tip, tip_pct, tolls,
--                     congestion, airport_fee, taxes, other_fees, minutes, miles,
--                     mph, cost_per_mile, cost_per_min, passengers, wait,
--                     driver_pay, driver_share
--   :sort_order       'top' (highest first) or 'bottom' (lowest first)
--   :row_limit        how many trips to return (N)
--   :services         comma-separated services to include, e.g. 'yellow,green,fhv,hvfhv'
--   :start_date       first pickup date to include, e.g. 2024-04-01
--   :end_date         last pickup date to include (inclusive)
--   :hour_from        first pickup hour, 0-23
--   :hour_to          last pickup hour, 0-23 (smaller than hour_from = wraps midnight)
--   :days             'all', 'weekdays' or 'weekends'
--   :pickup_borough   only trips starting in this borough, or 'All'
--   :dropoff_borough  only trips ending in this borough, or 'All'
--
-- Trips without a value for the measure (e.g. passengers for FHV trips) are
-- skipped. Ties are broken by trip_id so the result is repeatable.

WITH params AS (
    SELECT
        CAST(:metric AS text)          AS metric,
        CAST(:sort_order AS text)      AS sort_order,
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
        tr.trip_id,
        CASE WHEN tr.is_for_hire
             THEN CASE WHEN fh.high_volume THEN 'hvfhv' ELSE 'fhv' END
             ELSE tx.service END AS service,
        pp.taxi_zone AS from_zone,
        dp.taxi_zone AS to_zone,
        CAST(pp.trip_time AS text) AS pickup_time,
        tx.passenger_cnt AS passengers_raw,
        CASE WHEN tr.is_for_hire THEN fh.trip_miles ELSE tx.distance END AS miles_raw,
        EXTRACT(EPOCH FROM (dp.trip_time - pp.trip_time)) / 60.0 AS minutes_raw,
        CASE WHEN fh.high_volume
             THEN EXTRACT(EPOCH FROM (pp.trip_time - fh.request_time)) / 60.0 END AS wait_raw,
        CASE WHEN NOT tr.is_for_hire THEN pr.total_amount
             WHEN fh.high_volume THEN pr.base_passenger_fare + pr.tolls_amount + pr.black_car_fund
                  + pr.sales_tax + pr.congestion_surcharge + pr.airport_fee
                  + pr.cbd_congestion_fee + pr.tip_amount END AS total_raw,
        CASE WHEN tr.is_for_hire THEN pr.base_passenger_fare ELSE pr.fare_amount END AS fare_raw,
        pr.tip_amount AS tip_raw,
        pr.tolls_amount AS tolls_raw,
        pr.congestion_surcharge AS congestion_raw,
        pr.airport_fee AS airport_raw,
        pr.mta_tax + pr.sales_tax AS taxes_raw,
        pr.extra + pr.improvement_surcharge + pr.ehail_fee + pr.black_car_fund AS other_raw,
        CASE WHEN fh.high_volume THEN pr.driver_pay END AS driver_raw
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
clean AS (
    -- Same sanity bounds as zone_stats.sql.
    SELECT trip_id, service, from_zone, to_zone, pickup_time,
        CASE WHEN passengers_raw BETWEEN 1 AND 9 THEN passengers_raw END AS passengers,
        CASE WHEN miles_raw > 0 AND miles_raw < 200 THEN miles_raw END AS miles,
        CASE WHEN minutes_raw > 0.5 AND minutes_raw < 300 THEN minutes_raw END AS minutes,
        CASE WHEN wait_raw >= 0 AND wait_raw < 120 THEN wait_raw END AS wait,
        CASE WHEN total_raw > 0 AND total_raw < 1000 THEN total_raw END AS total,
        CASE WHEN fare_raw > 0 AND fare_raw < 1000 THEN fare_raw END AS fare,
        CASE WHEN tip_raw >= 0 AND tip_raw < 500 THEN tip_raw END AS tip,
        CASE WHEN tolls_raw >= 0 AND tolls_raw < 200 THEN tolls_raw END AS tolls,
        CASE WHEN congestion_raw >= 0 AND congestion_raw < 50 THEN congestion_raw END AS congestion,
        CASE WHEN airport_raw >= 0 AND airport_raw < 50 THEN airport_raw END AS airport_fee,
        CASE WHEN taxes_raw >= 0 AND taxes_raw < 200 THEN taxes_raw END AS taxes,
        CASE WHEN other_raw >= 0 AND other_raw < 200 THEN other_raw END AS other_fees,
        CASE WHEN driver_raw >= 0 AND driver_raw < 1000 THEN driver_raw END AS driver_pay
    FROM trips
    WHERE strpos(',' || (SELECT services FROM params) || ',', ',' || service || ',') > 0
),
ranked AS (
    SELECT trip_id, service, from_zone, to_zone, pickup_time,
        CASE prm.metric
            WHEN 'total' THEN total
            WHEN 'fare' THEN fare
            WHEN 'tip' THEN tip
            WHEN 'tip_pct' THEN CASE WHEN fare > 0 THEN tip / fare * 100 END
            WHEN 'tolls' THEN tolls
            WHEN 'congestion' THEN congestion
            WHEN 'airport_fee' THEN airport_fee
            WHEN 'taxes' THEN taxes
            WHEN 'other_fees' THEN other_fees
            WHEN 'minutes' THEN minutes
            WHEN 'miles' THEN miles
            WHEN 'mph' THEN CASE WHEN minutes > 0 AND miles / (minutes / 60) < 80
                                 THEN miles / (minutes / 60) END
            WHEN 'cost_per_mile' THEN CASE WHEN miles >= 0.5 THEN total / miles END
            WHEN 'cost_per_min' THEN CASE WHEN minutes >= 1 THEN total / minutes END
            WHEN 'passengers' THEN passengers
            WHEN 'wait' THEN wait
            WHEN 'driver_pay' THEN driver_pay
            WHEN 'driver_share' THEN CASE WHEN total > 0 THEN driver_pay / total * 100 END
        END AS value,
        prm.sort_order
    FROM clean
    CROSS JOIN params prm
)
SELECT trip_id, service, from_zone, to_zone, pickup_time, value,
    -- How many trips were ranked in total (counted before LIMIT applies).
    COUNT(*) OVER () AS ranked_trips
FROM ranked
WHERE value IS NOT NULL
ORDER BY
    CASE WHEN sort_order = 'top' THEN value END DESC,
    CASE WHEN sort_order = 'bottom' THEN value END ASC,
    trip_id
LIMIT CAST(:row_limit AS integer);

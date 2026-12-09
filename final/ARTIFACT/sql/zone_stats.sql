-- zone_stats.sql
-- One row per (zone, service): trip count plus SUM and COUNT of every metric,
-- so averages can be combined across services and rolled up to boroughs.
--
-- Placeholders (filled in by data.py when the query runs):
--   :point            'pickup' or 'dropoff', which zone each trip is grouped by
--   :start_date       first pickup date to include, e.g. 2024-04-01
--   :end_date         last pickup date to include (inclusive)
--   :hour_from        first pickup hour, 0-23
--   :hour_to          last pickup hour, 0-23 (smaller than hour_from = wraps midnight)
--   :days             'all', 'weekdays' or 'weekends'
--   :pickup_borough   only trips starting in this borough, or 'All'
--   :dropoff_borough  only trips ending in this borough, or 'All'
--
-- Price columns default to 0 in schema.sql, so values that only make sense
-- for some services are set to NULL for the others. Basic sanity bounds
-- remove obviously broken rows from the averages (they still count as trips).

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
),
trips AS (
    SELECT
        CASE WHEN tr.is_for_hire
             THEN CASE WHEN fh.high_volume THEN 'hvfhv' ELSE 'fhv' END
             ELSE tx.service END AS service,
        CASE WHEN prm.point = 'dropoff' THEN dp.taxi_zone ELSE pp.taxi_zone END AS zone,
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
        pr.cbd_congestion_fee AS cbd_raw,
        pr.mta_tax + pr.sales_tax AS taxes_raw,
        pr.extra + pr.improvement_surcharge + pr.ehail_fee + pr.black_car_fund AS other_raw,
        CASE WHEN fh.high_volume THEN pr.driver_pay END AS driver_raw,
        pay.payment_type,
        fh.shared_request_flag,
        fh.shared_match_flag,
        fh.wav_request_flag
    FROM Trip tr
    CROSS JOIN params prm
    JOIN Trip_Point pp ON pp.trip_id = tr.trip_id AND pp.trip_type = 'Pickup'
    LEFT JOIN Trip_Point dp ON dp.trip_id = tr.trip_id AND dp.trip_type = 'Dropoff'
    LEFT JOIN Taxi_Zone pz ON pz.taxi_zone = pp.taxi_zone
    LEFT JOIN Taxi_Zone dz ON dz.taxi_zone = dp.taxi_zone
    LEFT JOIN Taxi_Trip tx ON tx.trip_id = tr.trip_id
    LEFT JOIN For_Hire_Trip fh ON fh.trip_id = tr.trip_id
    LEFT JOIN Price pr ON pr.trip_id = tr.trip_id
    LEFT JOIN Payment pay ON pay.trip_id = tr.trip_id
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
    SELECT service, zone,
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
        CASE WHEN cbd_raw >= 0 AND cbd_raw < 50 THEN cbd_raw END AS cbd_fee,
        CASE WHEN taxes_raw >= 0 AND taxes_raw < 200 THEN taxes_raw END AS taxes,
        CASE WHEN other_raw >= 0 AND other_raw < 200 THEN other_raw END AS other_fees,
        CASE WHEN driver_raw >= 0 AND driver_raw < 1000 THEN driver_raw END AS driver_pay,
        CASE WHEN service IN ('yellow', 'green')
             THEN CASE WHEN payment_type = 1 THEN 1.0 ELSE 0.0 END END AS card,
        CASE WHEN service IN ('yellow', 'green')
             THEN CASE WHEN payment_type = 2 THEN 1.0 ELSE 0.0 END END AS cash,
        CASE WHEN service IN ('fhv', 'hvfhv')
             THEN CASE WHEN shared_request_flag = 'Y' OR shared_match_flag = 'Y'
                       THEN 1.0 ELSE 0.0 END END AS shared,
        CASE WHEN service = 'hvfhv'
             THEN CASE WHEN wav_request_flag = 'Y' THEN 1.0 ELSE 0.0 END END AS wav,
        CASE WHEN airport_raw > 0 THEN 1.0
             WHEN airport_raw IS NOT NULL THEN 0.0 END AS airport_trip
    FROM trips
)
SELECT
    zone,
    service,
    COUNT(*) AS trips,
    -- Per-trip averages: average = s_x / n_x
    SUM(passengers)   AS s_passengers,   COUNT(passengers)   AS n_passengers,
    SUM(miles)        AS s_miles,        COUNT(miles)        AS n_miles,
    SUM(minutes)      AS s_minutes,      COUNT(minutes)      AS n_minutes,
    SUM(wait)         AS s_wait,         COUNT(wait)         AS n_wait,
    SUM(total)        AS s_total,        COUNT(total)        AS n_total,
    SUM(fare)         AS s_fare,         COUNT(fare)         AS n_fare,
    SUM(tip)          AS s_tip,          COUNT(tip)          AS n_tip,
    SUM(tolls)        AS s_tolls,        COUNT(tolls)        AS n_tolls,
    SUM(congestion)   AS s_congestion,   COUNT(congestion)   AS n_congestion,
    SUM(airport_fee)  AS s_airport_fee,  COUNT(airport_fee)  AS n_airport_fee,
    SUM(cbd_fee)      AS s_cbd_fee,      COUNT(cbd_fee)      AS n_cbd_fee,
    SUM(taxes)        AS s_taxes,        COUNT(taxes)        AS n_taxes,
    SUM(other_fees)   AS s_other_fees,   COUNT(other_fees)   AS n_other_fees,
    SUM(driver_pay)   AS s_driver_pay,   COUNT(driver_pay)   AS n_driver_pay,
    SUM(card)         AS s_card,         COUNT(card)         AS n_card,
    SUM(cash)         AS s_cash,         COUNT(cash)         AS n_cash,
    SUM(shared)       AS s_shared,       COUNT(shared)       AS n_shared,
    SUM(wav)          AS s_wav,          COUNT(wav)          AS n_wav,
    SUM(airport_trip) AS s_airport_trip, COUNT(airport_trip) AS n_airport_trip,
    -- Ratio-of-sums metrics: value = s_x / d_x, over trips that have both parts
    SUM(CASE WHEN tip IS NOT NULL AND fare > 0 THEN tip END)           AS s_tip_pct,
    SUM(CASE WHEN tip IS NOT NULL AND fare > 0 THEN fare END)          AS d_tip_pct,
    SUM(CASE WHEN miles IS NOT NULL AND minutes > 0 THEN miles END)    AS s_mph,
    SUM(CASE WHEN miles IS NOT NULL AND minutes > 0 THEN minutes END)  AS d_mph,
    SUM(CASE WHEN total IS NOT NULL AND miles > 0 THEN total END)      AS s_cost_per_mile,
    SUM(CASE WHEN total IS NOT NULL AND miles > 0 THEN miles END)      AS d_cost_per_mile,
    SUM(CASE WHEN total IS NOT NULL AND minutes > 0 THEN total END)    AS s_cost_per_min,
    SUM(CASE WHEN total IS NOT NULL AND minutes > 0 THEN minutes END)  AS d_cost_per_min,
    SUM(CASE WHEN driver_pay IS NOT NULL AND total > 0 THEN driver_pay END) AS s_driver_share,
    SUM(CASE WHEN driver_pay IS NOT NULL AND total > 0 THEN total END)      AS d_driver_share
FROM clean
GROUP BY zone, service
ORDER BY zone, service;

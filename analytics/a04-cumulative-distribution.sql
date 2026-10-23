-- a04-cumulative-distribution.sql
-- Question: What is the percentile and cumulative distribution for total cost for trips that started in each zone. Or what zones are most expensive?
-- Technique: Using percentile and cume_dist functions on the average cost per zone
-- Project 2 requirement: cumulative distribution.

SELECT taxi_zone, zone_name,
       ROUND(zone_average, 2),
       ROUND(percent_rank() OVER (ORDER BY zone_average)::numeric, 3) AS percentile,
       ROUND(cume_dist() OVER (ORDER BY zone_average)::numeric, 3) AS cummulative_distance
FROM (
    SELECT tf.taxi_zone, tf.zone_name, avg(p.total_amount) AS zone_average FROM
    (SELECT t.trip_id, ti.taxi_zone, ti.zone_name
        FROM Trip t
        JOIN (
        SELECT tp.trip_id, tz.taxi_zone, tz.zone_name
            FROM Trip_Point tp
            JOIN Taxi_Zone tz
            ON tp.taxi_zone = tz.taxi_zone
            WHERE tp.trip_type = 'Pickup'
        ) AS ti
        ON t.trip_id = ti.trip_id
    ) AS tf
    JOIN Price p
    ON tf.trip_id = p.trip_id
    GROUP BY tf.taxi_zone, tf.zone_name
)
ORDER BY zone_average
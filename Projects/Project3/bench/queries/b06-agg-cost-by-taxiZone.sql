-- b06-agg-cost-by-taxiZone.sql
-- Question: What is the percentile and cumulative distribution for total cost for trips that started in each zone. Or what zones are most expensive?
-- Technique: Using percentile and cume_dist functions on the average cost per zone
-- Requirement(s): Aggregations

WITH zone_averages AS (
    SELECT
        tz.taxi_zone,
        tz.zone_name,
        AVG(p.total_amount) AS zone_average,
        MAX(p.total_amount) AS zone_max,
        MIN(p.total_amount) AS zone_min
    FROM Trip_Point tp
    JOIN Taxi_Trip t
        ON t.trip_id = tp.trip_id
    JOIN Taxi_Zone tz
        ON tz.taxi_zone = tp.taxi_zone
    JOIN Price p
        ON p.trip_id = t.trip_id
    WHERE tp.trip_type = 'Pickup'
      AND t.service = 'yellow'
    GROUP BY tz.taxi_zone, tz.zone_name
)
SELECT
    taxi_zone,
    zone_name,
    zone_max,
    zone_min,
    ROUND(zone_average, 2),
    ROUND(PERCENT_RANK() OVER (ORDER BY zone_average)::numeric, 3) AS percentile,
    ROUND(CUME_DIST() OVER (ORDER BY zone_average)::numeric, 3) AS cumulative_distance
FROM zone_averages
ORDER BY zone_average;

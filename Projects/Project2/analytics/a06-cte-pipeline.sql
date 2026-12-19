-- a06-cte-pipeline.sql
-- Question: What is the total passenger count for each taxi zone within the first 7 days of April?
-- Technique: Identifying in range ID's, then creating a subquery, to sum them all together.
-- Project 2 requirement: cte pipeline

WITH in_range_ids AS (
    SELECT DISTINCT pickup.trip_id
    FROM Trip_Point AS pickup
    JOIN Trip_Point AS dropoff
        ON pickup.trip_id = dropoff.trip_id
    JOIN Taxi_Trip t
        ON t.trip_id = pickup.trip_id
    WHERE pickup.trip_type = 'Pickup'
      AND dropoff.trip_type = 'Dropoff'
      AND pickup.trip_time >= '2024-04-01'
      AND dropoff.trip_time < '2024-04-08'
      AND t.service = 'yellow'
),
sub_query AS (
    SELECT t.trip_id, t.passenger_cnt, tz.taxi_zone, tz.zone_name
    FROM Taxi_Trip t
    JOIN Trip_Point tp
        ON tp.trip_id = t.trip_id
    JOIN Taxi_Zone tz
        ON tz.taxi_zone = tp.taxi_zone
    WHERE t.service = 'yellow'
      AND tp.trip_id IN (
        SELECT trip_id
        FROM in_range_ids
    )
),
passenger_cnt AS (
    SELECT taxi_zone, zone_name, SUM(passenger_cnt) AS passenger_count
    FROM sub_query
    GROUP BY taxi_zone, zone_name
)
SELECT taxi_zone AS Zone_ID, zone_name AS Zone_Name, passenger_count AS Passenger_Count,
       RANK() OVER (ORDER BY passenger_cnt.passenger_count DESC) AS Rank
FROM passenger_cnt
ORDER BY Passenger_Count DESC;
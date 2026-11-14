-- b04-join_trip_by_taxiZone.sql
-- Question: What is the total passenger count for each taxi zone within the first 7 days of April?
-- Pattern: Identifying in range ID's, then creating a subquery, to sum them all together.
-- Requirement(s): Joins Across Tables, Range Queries, Aggregations

WITH in_range_trips AS (
    SELECT pickup.trip_id
    FROM Trip_Point pickup
    JOIN Trip_Point dropoff
        ON dropoff.trip_id = pickup.trip_id
       AND dropoff.trip_type = 'Dropoff'
    JOIN Taxi_Trip t
        ON t.trip_id = pickup.trip_id
    WHERE pickup.trip_type = 'Pickup'
      AND pickup.trip_time >= '2024-04-01'
      AND dropoff.trip_time < '2024-04-08'
      AND t.service = 'yellow'
)
SELECT
    tz.taxi_zone AS Zone_ID,
    tz.zone_name AS Zone_Name,
    SUM(t.passenger_cnt) AS Passenger_Count,
    RANK() OVER (
        ORDER BY SUM(t.passenger_cnt) DESC
    ) AS Rank
FROM in_range_trips irt
JOIN Taxi_Trip t
    ON t.trip_id = irt.trip_id
JOIN Trip_Point pickup
    ON pickup.trip_id = t.trip_id
   AND pickup.trip_type = 'Pickup'
JOIN Taxi_Zone tz
    ON tz.taxi_zone = pickup.taxi_zone
GROUP BY tz.taxi_zone, tz.zone_name
ORDER BY Passenger_Count DESC;

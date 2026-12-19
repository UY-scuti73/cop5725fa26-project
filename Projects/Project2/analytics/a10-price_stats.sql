-- a10-price_stats.sql
-- Question: What are the average, minimum, and maximum for each fee in the price table?
-- Technique: Using unions and aggregate functions.
-- Project 2 requirement: a10-.sql
WITH yellow_prices AS (
    SELECT p.*
    FROM Price p
    JOIN Taxi_Trip t
        ON t.trip_id = p.trip_id
    WHERE t.service = 'yellow'
),
total AS (
    SELECT 1 AS ord,
        'Total' AS price_class,
        ROUND(AVG(total_amount)::numeric, 2) AS average,
        MAX(total_amount) AS maximum,
        MIN(total_amount) AS minimum
    FROM yellow_prices WHERE total_amount > 0
),
mta AS (
    SELECT 2 AS ord,
        'Mta_Tax' AS price_class,
        ROUND(AVG(mta_tax)::numeric, 2) AS average,
        MAX(mta_tax) AS maximum,
        MIN(mta_tax) AS minimum
    FROM yellow_prices WHERE mta_tax > 0
),
tip AS (
    SELECT 3 AS ord,
        'Tip_Amount' AS price_class,
        ROUND(AVG(tip_amount)::numeric, 2) AS average,
        MAX(tip_amount) AS maximum,
        MIN(tip_amount) AS minimum
    FROM yellow_prices WHERE tip_amount > 0
),
fare AS (
    SELECT 4 AS ord,
        'Fare_Amount' AS price_class,
        ROUND(AVG(fare_amount)::numeric, 2) AS average,
        MAX(fare_amount) AS maximum,
        MIN(fare_amount) AS minimum
    FROM yellow_prices WHERE fare_amount > 0
),
tolls AS (
    SELECT 5 AS ord,
        'Tolls_Amount' AS price_class,
        ROUND(AVG(tolls_amount)::numeric, 2) AS average,
        MAX(tolls_amount) AS maximum,
        MIN(tolls_amount) AS minimum
    FROM yellow_prices WHERE tolls_amount > 0
),
congestion AS (
    SELECT 6 AS ord,
        'Congestion_Surcharge' AS price_class,
        ROUND(AVG(congestion_surcharge)::numeric, 2) AS average,
        MAX(congestion_surcharge) AS maximum,
        MIN(congestion_surcharge) AS minimum
    FROM yellow_prices WHERE congestion_surcharge > 0
),
improvement AS (
    SELECT 7 AS ord,
        'Improvement_Surcharge' AS price_class,
        ROUND(AVG(improvement_surcharge)::numeric, 2) AS average,
        MAX(improvement_surcharge) AS maximum,
        MIN(improvement_surcharge) AS minimum
    FROM yellow_prices WHERE improvement_surcharge > 0
),
airport AS (
    SELECT 8 AS ord,
        'Airport_Fee' AS price_class,
        ROUND(AVG(airport_fee)::numeric, 2) AS average,
        MAX(airport_fee) AS maximum,
        MIN(airport_fee) AS minimum
    FROM yellow_prices WHERE airport_fee > 0
),
extra AS (
    SELECT 9 AS ord,
        'Extra' AS price_class,
        ROUND(AVG(extra)::numeric, 2) AS average,
        MAX(extra) AS maximum,
        MIN(extra) AS minimum
    FROM yellow_prices WHERE extra > 0
),
unioned_prices AS (
    SELECT ord, price_class, average, maximum, minimum FROM total
    UNION SELECT ord, price_class, average, maximum, minimum FROM mta
    UNION SELECT ord, price_class, average, maximum, minimum FROM tip
    UNION SELECT ord, price_class, average, maximum, minimum FROM fare
    UNION SELECT ord, price_class, average, maximum, minimum FROM tolls
    UNION SELECT ord, price_class, average, maximum, minimum FROM congestion
    UNION SELECT ord, price_class, average, maximum, minimum FROM improvement
    UNION SELECT ord, price_class, average, maximum, minimum FROM airport
    UNION SELECT ord, price_class, average, maximum, minimum FROM extra
)
SELECT ord, price_class, average, maximum, minimum
FROM unioned_prices
ORDER BY ord;
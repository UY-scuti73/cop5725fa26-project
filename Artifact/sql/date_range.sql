-- date_range.sql
-- First and last pickup dates, used for the date pickers. No placeholders.
-- Cast to date in SQL (DuckDB would need the pytz package to return timestamptz).

SELECT
    CAST(MIN(trip_time) AS date) AS first_date,
    CAST(MAX(trip_time) AS date) AS last_date
FROM Trip_Point
WHERE trip_type = 'Pickup';

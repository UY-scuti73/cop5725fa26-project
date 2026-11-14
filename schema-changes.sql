-- Speeds up pickup date-range searches in b03, b04, and b05
-- (range scan on trip_time, then join lookup using trip_id)
CREATE INDEX IF NOT EXISTS idx_trip_point_pickup_time_trip
    ON Trip_Point (trip_time, taxi_zone, trip_id)
    WHERE trip_type = 'Pickup';

-- Speeds up pickup-zone joins in b02, b03, b04, and b06
-- (zone lookup followed by join lookup using trip_id)
CREATE INDEX IF NOT EXISTS idx_trip_point_pickup_zone_trip
    ON Trip_Point (taxi_zone, trip_id)
    WHERE trip_type = 'Pickup';

-- Speeds up dropoff date-range searches in b04
-- (range scan on trip_time, then join lookup using trip_id)
CREATE INDEX IF NOT EXISTS idx_trip_point_dropoff_time_trip
    ON Trip_Point (trip_time, trip_id)
    WHERE trip_type = 'Dropoff';

-- Speeds up rate-code lookups in b05 and b08
-- (rate-code filter followed by join lookup using trip_id)
CREATE INDEX IF NOT EXISTS idx_payment_rate_code_trip
    ON Payment (rate_code_id, trip_id)
    WHERE rate_code_id IS NOT NULL;

-- Speeds up highest-total-amount ordering in b06
-- (descending total amount scan)
CREATE INDEX IF NOT EXISTS idx_price_total_amount_desc
    ON Price (total_amount DESC, trip_id);

-- Speeds up highest-total-amount ordering in b07
-- (descending total amount scan, with trip_id available for the join)
CREATE INDEX IF NOT EXISTS idx_price_total_amount_desc_trip
    ON Price (total_amount DESC, trip_id);

CREATE INDEX IF NOT EXISTS idx_zone_borough
    ON Taxi_Zone USING hash (borough);

ANALYZE;
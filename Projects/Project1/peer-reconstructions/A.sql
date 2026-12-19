-- Peer reconstruction of your ER diagram. Reviewer identity withheld.

/* Reconstruction of ER Diagram 47
   -------------------------------
   Assumptions and Implications:
   - I renamed all relations and attributes to be lowercase.
   - I inferred the data types based on the diagram and naming of attributes.
   - I use taxi_zone(zone_id) as the PK and FK for LOCATION because DEFINES is drawn as a 1:1 relationship with TAXI_ZONE, but lists no keys in the location relation.
   - Attributes not explicitly defined as mandatory were left nullable (unless they are part of a PK).
   - I use (trip_id, zone_id, time) as the composite PK for the AT relation so that a trip may be associated with the same taxi zone at different times. The ER diagram does not explicitly identify the key attributes of the AT.
*/

 -- Drop statements so that the schema can be reconstructed repeatedly
DROP TABLE IF EXISTS price CASCADE;
DROP TABLE IF EXISTS payment CASCADE;
DROP TABLE IF EXISTS at CASCADE;
DROP TABLE IF EXISTS location CASCADE;
DROP TABLE IF EXISTS trip CASCADE;
DROP TABLE IF EXISTS taxi_zone CASCADE;
DROP TABLE IF EXISTS vendor CASCADE;

-- Relation that identifies vendors associated with trips
CREATE table vendor (
    vendor_id INTEGER PRIMARY KEY
);

-- Contains taxi zones
CREATE table taxi_zone (
    zone_id INTEGER PRIMARY KEY
);

-- Stores location data that defines taxi zones
CREATE table location (
    zone_id INTEGER PRIMARY KEY,
    longitude DOUBLE PRECISION,
    latitude DOUBLE PRECISION,

    FOREIGN KEY (zone_id) REFERENCES taxi_zone(zone_id)
);

-- Contains individual taxi trips
CREATE table trip (
    trip_id BIGINT PRIMARY KEY,
    duration NUMERIC,
    passenger_cnt INTEGER,
    distance NUMERIC,
    vendor_id INTEGER,

    FOREIGN KEY (vendor_id) REFERENCES vendor(vendor_id)
);

-- Relates taxi zones to trips and stores pickup/dropoff information
CREATE table at (
    zone_id INTEGER,
    trip_id BIGINT,
    time TIMESTAMP,
    is_pickup BOOLEAN,

    PRIMARY KEY (trip_id, zone_id, time),

    FOREIGN KEY (zone_id) REFERENCES taxi_zone(zone_id),
    FOREIGN KEY (trip_id) REFERENCES trip(trip_id)
);

-- Stores payment details associated with a trip
CREATE table payment (
    trip_id BIGINT PRIMARY KEY,
    payment_type INTEGER,
    rate_code_id INTEGER,

    FOREIGN KEY (trip_id) REFERENCES trip(trip_id)
);

-- Contains price information associated with a trip
CREATE table price (
    trip_id BIGINT PRIMARY KEY,
    total_price NUMERIC,
    fare_amount NUMERIC,
    tip NUMERIC,
    tax NUMERIC,
    airport_fee NUMERIC,
    extra NUMERIC,
    surcharge NUMERIC,
    tolls NUMERIC,
    congestion NUMERIC,
    improvement NUMERIC,

    FOREIGN KEY (trip_id) REFERENCES payment(trip_id)
);






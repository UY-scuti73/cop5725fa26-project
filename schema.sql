-- Drop Tables

DROP TABLE IF EXISTS Price CASCADE;
DROP TABLE IF EXISTS Payment CASCADE;
DROP TABLE IF EXISTS Trip_Point CASCADE;
DROP TABLE IF EXISTS Taxi_Zone CASCADE;
DROP TABLE IF EXISTS Trip CASCADE;
DROP TABLE IF EXISTS Vendor CASCADE;
DROP TABLE IF EXISTS Flag CASCADE;
DROP TABLE IF EXISTS Payment_Type CASCADE;
DROP TABLE IF EXISTS Rate_Code CASCADE;

-- Codes

CREATE TABLE Vendor (
    vendor_id       int,
    vendor_name     text,

    PRIMARY KEY (vendor_id)
);

CREATE TABLE Flag (
    store_and_fwd_flag  char,
    description         text,

    PRIMARY KEY (store_and_fwd_flag)
);

CREATE TABLE Payment_Type (
    payment_code    int,
    payment_type    text,

    PRIMARY KEY (payment_code)
);

CREATE TABLE Rate_Code (
    rate_code_id    int,
    rate_code_type  text,

    PRIMARY KEY (rate_code_id)
);

-- Trip

CREATE TABLE Trip (
    trip_id         bigint NOT NULL,
    passenger_cnt   int,
    duration        float,
    distance        float,
    flag            char,
    vendor_id       int,
    service         text NOT NULL DEFAULT 'yellow' CHECK (service IN ('yellow', 'green')),

    PRIMARY KEY (trip_id),
    FOREIGN KEY (flag) REFERENCES Flag(store_and_fwd_flag),
    FOREIGN KEY (vendor_id) REFERENCES Vendor(vendor_id)
);

CREATE TABLE Green_Trip (
    trip_id    bigint PRIMARY KEY REFERENCES Trip (trip_id),
    ehail_fee  numeric(8, 2),
    trip_type  int
);

-- Locations

CREATE TABLE Taxi_Zone (
    taxi_zone       int,
    zone_name       text,
    area_name       text,
    borough         text,
    latitude        numeric(8,6)    CHECK(latitude > -90 AND latitude < 90),
    longitude       numeric(9,6)    CHECK(longitude > -180 AND longitude < 180),

    PRIMARY KEY (taxi_zone)
);

CREATE TABLE Trip_Point (
    trip_id         bigint,
    trip_type       text        CHECK(trip_type IN ('Pickup', 'Dropoff')),
    taxi_zone       int,
    trip_time       timestamptz,

    PRIMARY KEY (trip_id, trip_type),

    FOREIGN KEY (trip_id) REFERENCES Trip(trip_id),
    FOREIGN KEY (taxi_zone) REFERENCES Taxi_Zone(taxi_zone)
);

-- Payment

CREATE TABLE Payment (
    trip_id         bigint,
    payment_type    int,
    rate_code_id    int,

    PRIMARY KEY (trip_id),

    FOREIGN KEY (trip_id) REFERENCES Trip(trip_id),
    FOREIGN KEY (payment_type) REFERENCES Payment_Type(payment_code),
    FOREIGN KEY (rate_code_id) REFERENCES Rate_Code(rate_code_id)
);

CREATE TABLE Price (
    trip_id                 bigint,
    total_amount            numeric(8, 2),
    mta_tax                 numeric(8, 2),
    tip_amount              numeric(8, 2),
    fare_amount             numeric(8, 2),
    tolls_amount            numeric(8, 2),
    congestion_surcharge    numeric(8, 2),
    improvement_surcharge   numeric(8, 2),
    airport_fee             numeric(8, 2),
    extra                   numeric(8, 2),

    PRIMARY KEY (trip_id),

    FOREIGN KEY (trip_id) REFERENCES Trip(trip_id)
);

COMMENT ON TABLE Vendor IS 'Taxi technology providers that report trips, one row per vendor id.';
COMMENT ON TABLE Flag IS 'The store-and-forward flag values, Y and N, with a description of each.';
COMMENT ON TABLE Payment_Type IS 'Payment method codes such as credit card and cash, with a description of each.';
COMMENT ON TABLE Rate_Code IS 'Fare rate codes such as standard rate and JFK, with a description of each.';
COMMENT ON TABLE Trip IS 'One row per yellow taxi trip, with its passenger count, distance, vendor and store-and-forward flag.';
COMMENT ON TABLE Green_Trip IS 'Green trip data information that does not exist with yellow taxi data.';
COMMENT ON TABLE Taxi_Zone IS 'One row per TLC taxi zone from the zone lookup file, with its zone name, service zone and borough.';
COMMENT ON TABLE Trip_Point IS 'Two rows per trip, one for the pickup and one for the dropoff, each with its zone and time.';
COMMENT ON TABLE Payment IS 'How a trip was paid, one row per trip, with its payment type and rate code.';
COMMENT ON TABLE Price IS 'The amounts charged for a trip, one row per trip, with the fare, tip, tolls, taxes and surcharges.';
DROP TABLE IF EXISTS Price, Payment, Trip_Point, Taxi_Trip, For_Hire_Trip,
    Trip, Taxi_Zone, Vendor, Licence_Number, Hv_Licence, Flag, Payment_Type,
    Rate_Code, Trip_Type CASCADE;

CREATE TABLE Vendor (
    vendor_id int PRIMARY KEY,
    vendor_name text
);

CREATE TABLE Licence_Number (
    licence_number text PRIMARY KEY,
    business text
);

CREATE TABLE Hv_Licence (
    hv_licence_number text PRIMARY KEY,
    app_business text
);

CREATE TABLE Flag (
    flag_type text NOT NULL,
    flag char(1) NOT NULL,
    description text,
    PRIMARY KEY (flag_type, flag)
);

CREATE TABLE Payment_Type (
    payment_code int PRIMARY KEY,
    payment_type text
);

CREATE TABLE Rate_Code (
    rate_code_id int PRIMARY KEY,
    rate_code_type text
);

CREATE TABLE Trip_Type (
    trip_type_id int PRIMARY KEY,
    trip_type text
);

CREATE TABLE Trip (
    trip_id         bigint PRIMARY KEY,
    is_for_hire     bool
);

CREATE TABLE Taxi_Trip (
    trip_id bigint PRIMARY KEY REFERENCES Trip(trip_id),
    trip_type int REFERENCES Trip_Type(trip_type_id),
    passenger_cnt int,
    duration double precision,
    distance double precision,
    flag char(1) CHECK (flag IN ('Y', 'N')),
    vendor_id int REFERENCES Vendor(vendor_id),
    service text NOT NULL CHECK (service IN ('yellow', 'green'))
);

CREATE TABLE For_Hire_Trip (
    trip_id bigint PRIMARY KEY REFERENCES Trip(trip_id),
    high_volume boolean NOT NULL,
    hv_licence_number text REFERENCES Hv_Licence(hv_licence_number),
    dispatching_base_num text REFERENCES Licence_Number(licence_number),
    originating_base_num text REFERENCES Licence_Number(licence_number),
    affiliated_base_num text,
    request_time timestamptz,
    on_scene_time timestamptz,
    trip_miles numeric,
    trip_time numeric,
    shared_request_flag char(1) CHECK (shared_request_flag IN ('Y', 'N')),
    shared_match_flag char(1) CHECK (shared_match_flag IN ('Y', 'N')),
    access_a_ride_flag char(1) CHECK (access_a_ride_flag IN ('Y', 'N')),
    wav_request_flag char(1) CHECK (wav_request_flag IN ('Y', 'N')),
    wav_match_flag char(1) CHECK (wav_match_flag IN ('Y', 'N'))
);

CREATE TABLE Taxi_Zone (
    taxi_zone int PRIMARY KEY,
    zone_name text,
    area_name text,
    borough text,
    latitude numeric(8, 6) CHECK (latitude BETWEEN -90 AND 90),
    longitude numeric(9, 6) CHECK (longitude BETWEEN -180 AND 180)
);

CREATE TABLE Trip_Point (
    trip_id bigint REFERENCES Trip(trip_id),
    trip_type text CHECK (trip_type IN ('Pickup', 'Dropoff')),
    taxi_zone int REFERENCES Taxi_Zone(taxi_zone),
    trip_time timestamptz,
    PRIMARY KEY (trip_id, trip_type)
);

CREATE TABLE Payment (
    trip_id bigint PRIMARY KEY REFERENCES Trip(trip_id),
    payment_type int REFERENCES Payment_Type(payment_code),
    rate_code_id int REFERENCES Rate_Code(rate_code_id)
);

CREATE TABLE Price (
    trip_id bigint PRIMARY KEY REFERENCES Trip(trip_id),
    total_amount numeric DEFAULT 0,
    mta_tax numeric DEFAULT 0,
    sales_tax numeric DEFAULT 0,
    tip_amount numeric DEFAULT 0,
    fare_amount numeric DEFAULT 0,
    tolls_amount numeric DEFAULT 0,
    congestion_surcharge numeric DEFAULT 0,
    improvement_surcharge numeric DEFAULT 0,
    airport_fee numeric DEFAULT 0,
    extra numeric DEFAULT 0,
    ehail_fee numeric DEFAULT 0,
    base_passenger_fare numeric DEFAULT 0,
    black_car_fund numeric DEFAULT 0,
    driver_pay numeric DEFAULT 0,
    cbd_congestion_fee numeric DEFAULT 0
);

COMMENT ON TABLE Vendor IS 'Taxi technology providers, one row per vendor ID.';
COMMENT ON TABLE Licence_Number IS 'FHV base license lookup; one row per base license (e.g. B02877) and its base name.';
COMMENT ON TABLE Hv_Licence IS 'High-volume FHV app license lookup; one row per HVL identifier (e.g. HV0003) and its app affiliation.';
COMMENT ON TABLE Flag IS 'Descriptive flag lookup. Trip flag validity is enforced by column CHECK constraints, not foreign keys to this table.';
COMMENT ON TABLE Payment_Type IS 'Payment method codes and descriptions.';
COMMENT ON TABLE Rate_Code IS 'Fare rate codes and descriptions.';
COMMENT ON TABLE Trip_Type IS 'Green taxi street-hail and dispatch codes.';
COMMENT ON TABLE Trip IS 'Central trip identifiers shared by the child tables.';
COMMENT ON TABLE Taxi_Trip IS 'Yellow and green taxi trip details.';
COMMENT ON TABLE For_Hire_Trip IS 'Ordinary FHV and high-volume FHV trip details.';
COMMENT ON TABLE Taxi_Zone IS 'TLC zone lookup; coordinates are optional and not supplied by the standard zone CSV.';
COMMENT ON TABLE Trip_Point IS 'Pickup and dropoff points; missing source zone IDs are stored as NULL.';
COMMENT ON TABLE Payment IS 'Payment method and rate code for taxi trips.';
COMMENT ON TABLE Price IS 'Reported fare components; unspecified columns default to zero, explicitly missing values remain NULL.';

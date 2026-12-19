-- Took constraints for vendor_id, store_and_fwd_flag, payment_type, and rate_code_id from the NYC Taxi Database website.
-- Used numeric(8,2) for all prices, because I don't think it is likely the price would exceed $999,999.99.

CREATE TABLE Trip {
    trip_id         bigint  PRIMARY KEY
    PULocationID    int
    DOLocationID    int
    passenger_count int
    vendor_id       int     REFERENCES Vendor(vendor_id)
    flag            char    REFERENCES Flag(store_and_fwd_flag)
    payment_type    int     REFERENCES Payment_Type(payment_type)
    rate_code_id    int     REFERENCES Rate_Code(rate_code_id)
};

CREATE TABLE Vendor {
    vendor_id           int     PRIMARY KEY CHECK (vendor_id IN [1, 2, 6, 7])
};

CREATE TABLE Flag {
    store_and_fwd_flag  char    PRIMARY KEY CHECK (store_and_fwd_flag IN ['Y', 'N'])
};

CREATE TABLE Payment_Type {
    payment_type        int     PRIMARY KEY CHECK (rate_code_id IN [0, 1, 2, 3, 4, 5, 6])
};

CREATE TABLE Rate_Code {
    rate_code_id        int     PRIMARY KEY CHECK (rate_code_id IN [1, 2, 3, 4, 5, 6, 99])
};

CREATE TABLE Trip_Information {
    trip_id                 bigint      PRIMARY KEY REFERENCES Trip(trip_id)
    trip_distance           float       CHECK (trip_distance > 0)
    tpep_pickup_datetime    DATETIME
    tpep_dropoff_datetime   DATETIME
};

CREATE TABLE Trip_Charge {
    trip_id                 bigint          PRIMARY KEY REFERENCES Trip(trip_id)
    total_amount            numeric(8, 2)
    mta_tax                 numeric(8, 2)
    tip_amount              numeric(8, 2)
    fare_amount             numeric(8, 2)
    tolls_amount            numeric(8, 2)
    congestion_surcharge    numeric(8, 2)
    improvement_surcharge   numeric(8, 2)
    airport_fee             numeric(8, 2)
    extra                   numeric(8, 2)
};
-- Took constraints for rate_code_id from the NYC Taxi Database website.
-- Used numeric(8,2) for all prices, because I don't think it is likely the price would exceed $999,999.99.

CREATE TABLE Trip {
    start_time      DATETIME    PRIMARY KEY
    start_hour      TIME
    start_day       DATE
    tip_amount      numeric(8,2)
    fare_amount     numeric(8,2)
    payment_method  int         REFERENCES Payment_Type(payment_method)
    vehicle         int         REFERENCES Vehicle(vehicle_id)
    pickup_zone     int         REFERENCES Zone(zone_id)
    dropoff_zone    int         REFERENCES Zone(zone_id)
};

CREATE TABLE Payment_Type {
    payment_method  int     PRIMARY KEY CHECK (rate_code_id IN [0, 1, 2, 3, 4, 5, 6])
};

CREATE TABLE Vehicle {
    vehicle_id      int     PRIMARY KEY
    company         text    REFERENCES Company(cname)
    zone            int     REFERENCES Zone(zone_id)
};

CREATE TABLE Company {
    cname       text    NOT NULL
};

CREATE TABLE Zone {
    zone_id     int     PRIMARY KEY
    zone_name   text    NOT NULL
    borough     text    REFERENCES Borough(bname)
};

CREATE TABLE Borough {
    bname       text    PRIMARY KEY
};
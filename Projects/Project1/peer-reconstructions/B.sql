-- Peer reconstruction of your ER diagram. Reviewer identity withheld.

-- =====================================================================
-- Reconstruction of ER diagram 47
-- COP5725 Project 1, peer review step 2
--
-- The diagram is in Chen notation, so it specifies an entity-relationship
-- model rather than a set of tables. Standard ER-to-relational mapping
-- was applied: regular entities become tables, 1:N relationships become
-- foreign keys on the N side, M:N relationships become their own tables,
-- weak entities take their owner's key into a composite or inherited
-- primary key, and composite attributes are flattened into their leaf
-- components.
--
-- Green ovals are read as key attributes, purple ovals as ordinary
-- attributes, double rectangles as weak entities, and double diamonds as
-- identifying relationships.
--
-- DECISIONS AND ASSUMPTIONS
--
-- 1. Location has no key attribute. Only Longitude and Latitude are
--    shown, neither marked as a key. `location_id` is
--    introduced. 
--
--
-- 3. At is M:N (N on Taxi Zone, M on Trip) and carries the attributes
--    Time and Is_Pickup, so it becomes its own table. Its primary key is
--    (trip_id, zone_id, is_pickup) rather than (trip_id, zone_id), so
--    that a trip beginning and ending in the same zone remains
--    representable. Could also use (trip_id, is_pickup), forcing exactly one pickup and one
--    dropoff per trip.
--
-- 4. is_pickup is typed boolean. The diagram gives no type; the name
--    reads as a flag distinguishing the pickup end from the dropoff end.
--
-- 5. Has is a double diamond between Trip (1) and Price (1), and Costs is
--    a double diamond between Price (1) and Payment (1). Both Price and
--    Payment are drawn as double rectangles, so both are weak entities.
--    Price is identified by Trip, and Payment is identified by Price,
--    which resolves to trip_id in both cases. AMBIGUITY: the connector
--    from Has is difficult to trace and could instead run to Payment,
--    making Payment identified by Trip and Price identified by Payment.
--    The chain read here is Trip -> Price -> Payment.
--
-- 6. Neither weak entity shows a partial key. With 1:1 identifying
--    relationships none is required, so the owner's key alone serves as
--    the primary key in both cases.
--
-- 7. total_price is a composite attribute whose components are fare_amount,
--    extra, tax, tip, tolls, congestion, surcharge, improvement and
--    airport_fee. Composite attributes are flattened to their leaves, so
--    the components are stored and `total_price` itself is not, being
--    derivable from them.
--
-- 8. Trip's Duration is stored as an interval. The diagram does not give
--    a type and shows no pickup or dropoff timestamps on Trip itself,
--    only a Time attribute on the At relationship.
--
-- 9. Monetary columns are numeric(10,2) and varchar columns varchar(255).
--    The diagram gives no types anywhere, so all types here are inferred
--    from attribute names.
--
-- 10. No CHECK or UNIQUE constraints appear in the diagram beyond those
--     implied by keys and by the 1:1 cardinalities, so none are added.
-- =====================================================================

DROP TABLE IF EXISTS payment CASCADE;
DROP TABLE IF EXISTS price CASCADE;
DROP TABLE IF EXISTS trip_zone_event CASCADE;
DROP TABLE IF EXISTS location CASCADE;
DROP TABLE IF EXISTS taxi_zone CASCADE;
DROP TABLE IF EXISTS trip CASCADE;
DROP TABLE IF EXISTS vendor CASCADE;


-- Entity: Vendor. Key attribute Vendor_ID.
CREATE TABLE vendor (
    vendor_id  integer  NOT NULL,
    CONSTRAINT pk_vendor PRIMARY KEY (vendor_id)
);
COMMENT ON TABLE vendor IS 'Regular entity; drives many trips (1:N).';


-- Entity: Taxi Zone. Key attribute zone_id.
CREATE TABLE taxi_zone (
    zone_id  integer  NOT NULL,
    CONSTRAINT pk_taxi_zone PRIMARY KEY (zone_id)
);
COMMENT ON TABLE taxi_zone IS 'Regular entity; defined by one location (1:1).';


-- Entity: Location. Attributes Longitude and Latitude; no key shown, so a
-- surrogate is supplied. Holds the 1:1 Defines foreign key.
CREATE TABLE location (
    location_id  integer        NOT NULL,
    longitude    numeric(9,6),
    latitude     numeric(9,6),
    zone_id      integer        NOT NULL,
    CONSTRAINT pk_location PRIMARY KEY (location_id),
    CONSTRAINT uq_location_zone UNIQUE (zone_id),
    CONSTRAINT fk_location_zone FOREIGN KEY (zone_id)
        REFERENCES taxi_zone (zone_id)
);
COMMENT ON TABLE location IS
    'Regular entity; UNIQUE zone_id enforces the 1:1 Defines relationship.';


-- Entity: Trip. Key attribute Trip_ID. Drives (N:1) resolves to vendor_id.
CREATE TABLE trip (
    trip_id          integer   NOT NULL,
    duration         interval,
    distance         numeric(8,2),
    passenger_cnt    integer,
    vendor_id        integer   NOT NULL,
    CONSTRAINT pk_trip PRIMARY KEY (trip_id),
    CONSTRAINT fk_trip_vendor FOREIGN KEY (vendor_id)
        REFERENCES vendor (vendor_id)
);
COMMENT ON TABLE trip IS
    'Regular entity; owner of the weak entity price via the identifying
     relationship Has.';


-- Relationship: At (M:N between Taxi Zone and Trip), with the descriptive
-- attributes Time and Is_Pickup.
CREATE TABLE trip_zone_event (
    trip_id     integer   NOT NULL,
    zone_id     integer   NOT NULL,
    is_pickup   boolean   NOT NULL,
    event_time  timestamp,
    CONSTRAINT pk_trip_zone_event PRIMARY KEY (trip_id, zone_id, is_pickup),
    CONSTRAINT fk_tze_trip FOREIGN KEY (trip_id)
        REFERENCES trip (trip_id),
    CONSTRAINT fk_tze_zone FOREIGN KEY (zone_id)
        REFERENCES taxi_zone (zone_id)
);
COMMENT ON TABLE trip_zone_event IS
    'Associative table for the M:N relationship At; is_pickup separates the
     pickup end of a trip from the dropoff end.';


-- Weak entity: Price, identified by Trip through the identifying
-- relationship Has. The composite attribute total_price is flattened into
-- its component attributes.
CREATE TABLE price (
    trip_id                integer        NOT NULL,
    fare_amount            numeric(10,2),
    extra                  numeric(10,2),
    tax                    numeric(10,2),
    tip                    numeric(10,2),
    tolls                  numeric(10,2),
    congestion             numeric(10,2),
    surcharge              numeric(10,2),
    improvement            numeric(10,2),
    airport_fee            numeric(10,2),
    CONSTRAINT pk_price PRIMARY KEY (trip_id),
    CONSTRAINT fk_price_trip FOREIGN KEY (trip_id)
        REFERENCES trip (trip_id)
);
COMMENT ON TABLE price IS
    'Weak entity identified by trip; components of the composite attribute
     total_price, which is itself derivable and not stored.';


-- Weak entity: Payment, identified by Price through the identifying
-- relationship Costs. Price is identified by Trip, so the key resolves to
-- trip_id.
CREATE TABLE payment (
    trip_id       integer       NOT NULL,
    payment_type  varchar(255),
    rate_code_id  integer,
    CONSTRAINT pk_payment PRIMARY KEY (trip_id),
    CONSTRAINT fk_payment_price FOREIGN KEY (trip_id)
        REFERENCES price (trip_id)
);
COMMENT ON TABLE payment IS
    'Weak entity identified by price through Costs; key inherited from trip.';
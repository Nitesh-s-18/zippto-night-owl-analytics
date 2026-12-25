-- ============================================================================
-- Zippto Night Owl: PostgreSQL-Compatible Analytical Schema
-- ============================================================================

CREATE TABLE IF NOT EXISTS customers (
    customer_id     VARCHAR(32) PRIMARY KEY,
    city            VARCHAR(32) NOT NULL,
    signup_date     DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS stores (
    store_id        VARCHAR(32) PRIMARY KEY,
    city            VARCHAR(32) NOT NULL,
    night_enabled   BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS riders (
    rider_id        VARCHAR(32) PRIMARY KEY,
    city            VARCHAR(32) NOT NULL
);

CREATE TABLE IF NOT EXISTS experiment_assignment (
    customer_id       VARCHAR(32) PRIMARY KEY REFERENCES customers(customer_id),
    experiment_group  VARCHAR(32) NOT NULL CHECK (experiment_group IN ('free_delivery', 'control')),
    assigned_at       DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS cost_rider_by_hour (
    hour                  INTEGER PRIMARY KEY CHECK (hour BETWEEN 0 AND 23),
    rider_cost_per_order  NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS orders_raw (
    order_id          VARCHAR(64) NOT NULL,
    customer_id       VARCHAR(32) NOT NULL,
    store_id          VARCHAR(32) NOT NULL,
    rider_id          VARCHAR(32) NOT NULL,
    city              VARCHAR(64) NOT NULL,
    created_at        VARCHAR(64) NOT NULL,
    source_system     VARCHAR(32) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    gmv               NUMERIC(12, 2) NOT NULL,
    discount          NUMERIC(12, 2) NOT NULL,
    delivery_fee      NUMERIC(10, 2) NOT NULL,
    promo_code        VARCHAR(32),
    promised_minutes  INTEGER NOT NULL,
    delivered_minutes NUMERIC(6, 2),
    is_test           BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS delivered_orders (
    order_id                    VARCHAR(64) PRIMARY KEY,
    customer_id                 VARCHAR(32) NOT NULL REFERENCES customers(customer_id),
    store_id                    VARCHAR(32) NOT NULL REFERENCES stores(store_id),
    rider_id                    VARCHAR(32) NOT NULL REFERENCES riders(rider_id),
    city                        VARCHAR(32) NOT NULL,
    city_raw                    VARCHAR(64) NOT NULL,
    created_at_ist              TIMESTAMP NOT NULL,
    order_date                  DATE NOT NULL,
    hour_ist                    INTEGER NOT NULL,
    hour_band                   VARCHAR(8) NOT NULL CHECK (hour_band IN ('Night', 'Day')),
    is_night                    BOOLEAN NOT NULL,
    week_num                    INTEGER NOT NULL,
    day_of_week                 VARCHAR(16) NOT NULL,
    since_launch                BOOLEAN NOT NULL,
    source_system               VARCHAR(32) NOT NULL,
    is_utc_raw                  BOOLEAN NOT NULL,
    gmv                         NUMERIC(12, 2) NOT NULL,
    discount                    NUMERIC(12, 2) NOT NULL,
    delivery_fee                NUMERIC(10, 2) NOT NULL,
    promo_code                  VARCHAR(32),
    promised_minutes            INTEGER NOT NULL,
    delivered_minutes           NUMERIC(6, 2) NOT NULL,
    is_on_time                  BOOLEAN NOT NULL,
    refund_amount               NUMERIC(12, 2) NOT NULL DEFAULT 0,
    refund_count                INTEGER NOT NULL DEFAULT 0,
    is_refunded                 BOOLEAN NOT NULL DEFAULT FALSE,
    net_gmv                     NUMERIC(12, 2) NOT NULL,
    experiment_group            VARCHAR(32) NOT NULL,
    night_enabled               BOOLEAN NOT NULL,
    gross_margin_goods          NUMERIC(12, 2) NOT NULL,
    net_revenue                 NUMERIC(12, 2) NOT NULL,
    packaging_cost              NUMERIC(10, 2) NOT NULL,
    rider_cost                  NUMERIC(10, 2) NOT NULL,
    cm_before_store             NUMERIC(12, 2) NOT NULL,
    allocated_night_store_cost  NUMERIC(12, 2) NOT NULL,
    contribution_margin         NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS refunds (
    order_id          VARCHAR(64) PRIMARY KEY,
    base_order_id     VARCHAR(64) NOT NULL REFERENCES delivered_orders(order_id),
    customer_id       VARCHAR(32) NOT NULL,
    store_id          VARCHAR(32) NOT NULL,
    city              VARCHAR(32) NOT NULL,
    created_at_ist    TIMESTAMP NOT NULL,
    orig_created_at_ist TIMESTAMP NOT NULL,
    orig_order_date   DATE NOT NULL,
    orig_hour_band    VARCHAR(8) NOT NULL,
    orig_since_launch BOOLEAN NOT NULL,
    refund_amount_abs NUMERIC(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS store_nights (
    store_id                  VARCHAR(32) NOT NULL REFERENCES stores(store_id),
    city                      VARCHAR(32) NOT NULL,
    order_date                DATE NOT NULL,
    week_num                  INTEGER NOT NULL,
    night_orders              INTEGER NOT NULL DEFAULT 0,
    store_night_cost          NUMERIC(10, 2) NOT NULL DEFAULT 2300.00,
    allocated_cost_per_order  NUMERIC(12, 4) NOT NULL DEFAULT 0.0000,
    is_zero_order_night       BOOLEAN NOT NULL,
    PRIMARY KEY (store_id, order_date)
);

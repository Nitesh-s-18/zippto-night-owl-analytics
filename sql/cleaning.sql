-- ============================================================================
-- Zippto Night Owl: Data Cleaning Transformation Logic (PostgreSQL Syntax)
-- ============================================================================

WITH standardized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        -- Normalize 13 raw city variants to 4 canonical cities
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr'       THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'
            WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'mum'       THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'
            WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'ggn'       THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd'       THEN 'Hyderabad'
            ELSE TRIM(city)
        END AS city_clean,
        -- Convert UTC (legacy_pos / trailing Z) to Asia/Kolkata; keep app rows in IST
        CASE
            WHEN source_system = 'legacy_pos' OR RIGHT(created_at, 1) = 'Z'
                THEN (CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata')
            ELSE CAST(created_at AS TIMESTAMP)
        END AS created_at_ist,
        source_system,
        (source_system = 'legacy_pos' OR RIGHT(created_at, 1) = 'Z') AS is_utc_raw,
        status,
        gmv,
        discount,
        delivery_fee,
        promo_code,
        promised_minutes,
        delivered_minutes,
        is_test,
        -- Deterministic deduplication: prefer 'app' over 'legacy_pos'
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at
        ) AS rn
    FROM orders_raw
),
deduplicated AS (
    SELECT *
    FROM standardized
    WHERE rn = 1
),
non_test AS (
    SELECT
        *,
        CAST(created_at_ist AS DATE) AS order_date,
        EXTRACT(HOUR FROM created_at_ist)::INT AS hour_ist,
        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist)::INT >= 0
             AND EXTRACT(HOUR FROM created_at_ist)::INT < 4
            THEN 'Night'
            ELSE 'Day'
        END AS hour_band,
        (created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch
    FROM deduplicated
    WHERE is_test = FALSE
      AND customer_id <> 'C_TEST_QA'
),
delivered_base AS (
    SELECT * FROM non_test WHERE status = 'DELIVERED'
),
refunds_linked AS (
    SELECT
        REGEXP_REPLACE(order_id, '-R$', '') AS base_order_id,
        SUM(ABS(gmv)) AS refund_amount,
        COUNT(*) AS refund_count
    FROM non_test
    WHERE status = 'REFUNDED'
    GROUP BY REGEXP_REPLACE(order_id, '-R$', '')
)
SELECT
    d.*,
    COALESCE(r.refund_amount, 0.00) AS refund_amount,
    COALESCE(r.refund_count, 0) AS refund_count,
    (d.gmv - COALESCE(r.refund_amount, 0.00)) AS net_gmv
FROM delivered_base d
LEFT JOIN refunds_linked r
    ON d.order_id = r.base_order_id;

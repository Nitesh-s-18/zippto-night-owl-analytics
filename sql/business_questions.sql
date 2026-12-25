-- ============================================================================
-- Zippto Night Owl: SQL Queries for All 12 Mandatory Business Questions
-- ============================================================================

-- Q1: Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders_all_16_weeks
FROM delivered_orders;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT
    city,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS total_refunds,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%)
SELECT
    SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(CASE WHEN hour_band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM delivered_orders
WHERE since_launch = TRUE;

-- Q4: Average order value (GMV) of night orders and day orders since launch
SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q5: On-time delivery % (delivered_minutes <= promised_minutes) since launch
SELECT
    hour_band,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time = TRUE THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN is_on_time = TRUE THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q6: Contribution margin per order for night and day since launch
-- (Includes ALL night-enabled store-nights, including zero-order nights)
WITH total_store_cost AS (
    SELECT SUM(store_night_cost) AS total_night_store_cost
    FROM store_nights
)
SELECT
    o.hour_band,
    COUNT(*) AS orders,
    ROUND(SUM(o.net_revenue), 2) AS net_revenue,
    ROUND(SUM(o.rider_cost), 2) AS rider_cost,
    ROUND(SUM(o.packaging_cost), 2) AS packaging_cost,
    ROUND(CASE WHEN o.hour_band = 'Night' THEN (SELECT total_night_store_cost FROM total_store_cost) ELSE 0.0 END, 2) AS night_store_cost,
    ROUND(
        (SUM(o.cm_before_store) - CASE WHEN o.hour_band = 'Night' THEN (SELECT total_night_store_cost FROM total_store_cost) ELSE 0.0 END) / COUNT(*),
        2
    ) AS contribution_margin_per_order
FROM delivered_orders o
WHERE o.since_launch = TRUE
GROUP BY o.hour_band
ORDER BY o.hour_band DESC;

-- Q7: City with the most negative contribution margin per night order
WITH city_store_cost AS (
    SELECT city, SUM(store_night_cost) AS total_night_store_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city,
    COUNT(*) AS night_orders,
    ROUND(SUM(o.cm_before_store) - csc.total_night_store_cost, 2) AS total_night_cm,
    ROUND((SUM(o.cm_before_store) - csc.total_night_store_cost) / COUNT(*), 2) AS cm_per_night_order
FROM delivered_orders o
JOIN city_store_cost csc ON o.city = csc.city
WHERE o.since_launch = TRUE
  AND o.hour_band = 'Night'
GROUP BY o.city, csc.total_night_store_cost
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate (customers with >= 2 night orders / customers with >= 1 night order since launch)
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered_orders
    WHERE since_launch = TRUE
      AND hour_band = 'Night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV / GMV * 100) for night and day orders since launch
-- Refunds linked back to the ORIGINAL order's hour_band and launch window.
SELECT
    hour_band,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q10: Duplicate order rows removed (raw orders.csv deduplicated on order_id)
SELECT
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM orders_raw;

-- Q11: Raw rows with timestamps stamped in UTC (source_system = 'legacy_pos')
SELECT COUNT(*) AS raw_utc_rows
FROM orders_raw
WHERE source_system = 'legacy_pos' OR RIGHT(created_at, 1) = 'Z';

-- Q12: Night orders per assigned user (free_delivery vs control) and % lift
WITH grp AS (
    SELECT
        ea.experiment_group,
        COUNT(DISTINCT ea.customer_id) AS assigned_users,
        COUNT(o.order_id) AS night_orders,
        1.0 * COUNT(o.order_id) / COUNT(DISTINCT ea.customer_id) AS orders_per_user
    FROM experiment_assignment ea
    LEFT JOIN delivered_orders o
        ON ea.customer_id = o.customer_id
       AND o.since_launch = TRUE
       AND o.hour_band = 'Night'
    GROUP BY ea.experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(orders_per_user, 4) AS night_orders_per_user,
    ROUND(100.0 * (
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN orders_per_user END) /
        NULLIF(MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END), 0) - 1
    ), 2) AS lift_pct
FROM grp
GROUP BY experiment_group, assigned_users, night_orders, orders_per_user;

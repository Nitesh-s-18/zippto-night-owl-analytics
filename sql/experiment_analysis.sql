-- ============================================================================
-- Zippto Night Owl: Free-Delivery Experiment Analysis SQL
-- Denominator: ALL assigned users in experiment_assignment (42,000 total)
-- ============================================================================

WITH user_night_metrics AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        c.city,
        c.signup_date,
        COUNT(o.order_id) AS night_orders,
        CASE WHEN COUNT(o.order_id) > 0 THEN 1 ELSE 0 END AS converted_night,
        COALESCE(SUM(o.gmv), 0.00) AS night_gmv,
        COALESCE(SUM(o.delivery_fee), 0.00) AS night_delivery_fee,
        COALESCE(SUM(o.contribution_margin), 0.00) AS night_cm
    FROM experiment_assignment ea
    JOIN customers c
        ON ea.customer_id = c.customer_id
    LEFT JOIN delivered_orders o
        ON ea.customer_id = o.customer_id
       AND o.since_launch = TRUE
       AND o.hour_band = 'Night'
    GROUP BY ea.customer_id, ea.experiment_group, c.city, c.signup_date
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(converted_night) AS converted_users,
    ROUND(100.0 * AVG(converted_night), 2) AS conversion_rate_pct,
    SUM(night_orders) AS total_night_orders,
    ROUND(1.0 * SUM(night_orders) / COUNT(*), 4) AS night_orders_per_user,
    ROUND(SUM(night_gmv) / NULLIF(SUM(night_orders), 0), 2) AS night_aov,
    ROUND(SUM(night_cm) / COUNT(*), 2) AS night_cm_per_user,
    ROUND(SUM(night_cm) / NULLIF(SUM(night_orders), 0), 2) AS night_cm_per_order
FROM user_night_metrics
GROUP BY experiment_group
ORDER BY experiment_group DESC;

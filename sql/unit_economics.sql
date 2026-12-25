-- ============================================================================
-- Zippto Night Owl: Unit Economics & Complete Store-Night Allocation SQL
-- Formula (from cost_sheet.json):
--   Net Revenue = 0.22 * (GMV - Discount) + Delivery Fee
--   Contribution Margin = Net Revenue - Rider Cost - Packaging (₹7) - Allocated Night Store Cost (₹2,300/store-night)
-- ============================================================================

WITH night_store_grid AS (
    -- Cross join ALL night-enabled stores with ALL calendar nights since launch
    -- Ensures zero-order store-nights are ALWAYS included in fixed-cost totals.
    SELECT
        s.store_id,
        s.city,
        d.order_date,
        2300.00 AS store_night_cost
    FROM stores s
    CROSS JOIN (
        SELECT DISTINCT order_date
        FROM delivered_orders
        WHERE since_launch = TRUE
    ) d
    WHERE s.night_enabled = TRUE
),
store_night_orders AS (
    SELECT
        g.store_id,
        g.city,
        g.order_date,
        g.store_night_cost,
        COUNT(o.order_id) AS night_orders
    FROM night_store_grid g
    LEFT JOIN delivered_orders o
        ON g.store_id = o.store_id
       AND g.order_date = o.order_date
       AND o.since_launch = TRUE
       AND o.hour_band = 'Night'
    GROUP BY g.store_id, g.city, g.order_date, g.store_night_cost
),
order_pnl AS (
    SELECT
        o.order_id,
        o.city,
        o.week_num,
        o.hour_ist,
        o.hour_band,
        o.experiment_group,
        o.gmv,
        o.discount,
        o.delivery_fee,
        o.refund_amount,
        (0.22 * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
        rc.rider_cost_per_order AS rider_cost,
        7.00 AS packaging_cost,
        CASE
            WHEN o.hour_band = 'Night' AND o.since_launch = TRUE AND sn.night_orders > 0
                THEN sn.store_night_cost / sn.night_orders
            ELSE 0.00
        END AS allocated_night_store_cost
    FROM delivered_orders o
    JOIN cost_rider_by_hour rc
        ON o.hour_ist = rc.hour
    LEFT JOIN store_night_orders sn
        ON o.store_id = sn.store_id
       AND o.order_date = sn.order_date
    WHERE o.since_launch = TRUE
)
-- Night vs Day Summary (includes ALL store-night fixed cost in Night)
SELECT
    hour_band,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(SUM(discount), 2) AS total_discount,
    ROUND(SUM(delivery_fee), 2) AS total_delivery_fee,
    ROUND(SUM(net_revenue), 2) AS total_net_revenue,
    ROUND(SUM(rider_cost), 2) AS total_rider_cost,
    ROUND(SUM(packaging_cost), 2) AS total_packaging_cost,
    ROUND(SUM(allocated_night_store_cost), 2) AS total_allocated_store_cost,
    ROUND(SUM(net_revenue - rider_cost - packaging_cost - allocated_night_store_cost), 2) AS total_contribution_margin,
    ROUND(AVG(net_revenue - rider_cost - packaging_cost - allocated_night_store_cost), 2) AS cm_per_order
FROM order_pnl
GROUP BY hour_band
ORDER BY hour_band DESC;

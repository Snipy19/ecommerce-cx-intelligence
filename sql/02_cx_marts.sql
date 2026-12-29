-- 02_cx_marts.sql
-- Reusable analytical views & marts demonstrating CTEs, window functions,
-- rolling baselines, Pareto contributors, RCA separation, and Pre/Post DiD.

-- 1. Enriched ticket view with cost attribution
CREATE OR REPLACE VIEW vw_tickets_enriched AS
SELECT
    t.*,
    b.business_type,
    b.price_tier,
    s.category AS product_category,
    s.product_name,
    w.warehouse_name,
    w.region AS warehouse_region,
    a.agent_tier,
    a.shift AS agent_shift,
    o.order_value_inr,
    o.discount_pct,
    CASE t.channel
        WHEN 'App Chat' THEN 48.0
        WHEN 'WhatsApp' THEN 42.0
        WHEN 'Email' THEN 65.0
        WHEN 'Call' THEN 115.0
        WHEN 'Social' THEN 140.0
        ELSE 55.0
    END AS handling_cost_inr,
    (t.sla_breached * 95.0) AS sla_penalty_inr,
    (t.repeat_contact_7d * 55.0) AS repeat_cost_inr,
    (
        CASE t.channel
            WHEN 'App Chat' THEN 48.0
            WHEN 'WhatsApp' THEN 42.0
            WHEN 'Email' THEN 65.0
            WHEN 'Call' THEN 115.0
            WHEN 'Social' THEN 140.0
            ELSE 55.0
        END
        + (t.sla_breached * 95.0)
        + (t.repeat_contact_7d * 55.0)
    ) AS total_support_cost_inr
FROM fact_tickets t
LEFT JOIN dim_brands b ON t.brand_id = b.brand_id
LEFT JOIN dim_skus s ON t.sku_id = s.sku_id
LEFT JOIN dim_warehouses w ON t.warehouse_id = w.warehouse_id
LEFT JOIN dim_agents a ON t.agent_id = a.agent_id
LEFT JOIN fact_orders o ON t.order_id = o.order_id;

-- 2. Daily Executive Pulse with 28-day rolling baseline & WoW deltas
CREATE OR REPLACE VIEW vw_daily_cx_pulse AS
WITH daily_orders AS (
    SELECT order_date AS dt, COUNT(*) AS orders_count, SUM(order_value_inr) AS gmv_inr
    FROM fact_orders
    GROUP BY 1
),
daily_tickets AS (
    SELECT
        ticket_date AS dt,
        COUNT(*) AS tickets_count,
        SUM(is_dispute) AS disputes_count,
        SUM(dispute_amount_inr) AS dispute_amount_inr,
        SUM(refund_issued_inr) AS refund_issued_inr,
        SUM(total_support_cost_inr) AS support_cost_inr,
        AVG(first_response_hrs) AS avg_frt_hrs,
        AVG(resolution_hrs) AS avg_resolution_hrs,
        AVG(sla_breached) AS sla_breach_rate,
        AVG(repeat_contact_7d) AS repeat_contact_rate,
        AVG(reopened_flag) AS reopen_rate,
        SUM(csat_score) AS csat_sum, COUNT(csat_score) AS csat_count,
        SUM(resolution_hrs) AS resolution_sum, COUNT(resolution_hrs) AS resolution_count,
        SUM(sla_breached) AS breaches, SUM(repeat_contact_7d) AS repeats,
        AVG(csat_score) AS avg_csat,
        AVG(CASE WHEN sentiment_label = 'Negative' THEN 1.0 ELSE 0.0 END) AS negative_sentiment_rate
    FROM vw_tickets_enriched
    GROUP BY 1
)
SELECT
    d.full_date AS dt,
    d.year_month,
    d.is_weekend,
    COALESCE(o.orders_count, 0) AS orders_count,
    COALESCE(o.gmv_inr, 0) AS gmv_inr,
    COALESCE(t.tickets_count, 0) AS tickets_count,
    ROUND(100.0 * COALESCE(t.tickets_count, 0) / NULLIF(o.orders_count, 0), 2) AS contact_rate_pct,
    COALESCE(t.disputes_count, 0) AS disputes_count,
    ROUND(COALESCE(t.dispute_amount_inr, 0), 0) AS dispute_amount_inr,
    ROUND(COALESCE(t.refund_issued_inr, 0), 0) AS refund_issued_inr,
    ROUND(COALESCE(t.support_cost_inr, 0), 0) AS support_cost_inr,
    COALESCE(t.csat_sum, 0) AS csat_sum,
    COALESCE(t.csat_count, 0) AS csat_count,
    COALESCE(t.resolution_sum, 0) AS resolution_sum,
    COALESCE(t.resolution_count, 0) AS resolution_count,
    COALESCE(t.breaches, 0) AS breaches,
    COALESCE(t.repeats, 0) AS repeats,
    ROUND(t.avg_frt_hrs, 2) AS avg_frt_hrs,
    ROUND(t.avg_resolution_hrs, 2) AS avg_resolution_hrs,
    ROUND(100.0 * t.sla_breach_rate, 2) AS sla_breach_pct,
    ROUND(100.0 * t.repeat_contact_rate, 2) AS repeat_contact_pct,
    ROUND(100.0 * t.reopen_rate, 2) AS reopen_pct,
    ROUND(t.avg_csat, 2) AS avg_csat,
    ROUND(100.0 * t.negative_sentiment_rate, 2) AS negative_sentiment_pct,
    ROUND(AVG(t.tickets_count) OVER (ORDER BY d.full_date ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING), 1) AS rolling_28d_tickets_avg,
    ROUND(AVG(100.0 * t.sla_breach_rate) OVER (ORDER BY d.full_date ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING), 2) AS rolling_28d_sla_breach_pct,
    LAG(t.tickets_count, 7) OVER (ORDER BY d.full_date) AS tickets_wow_lag
FROM dim_date d
LEFT JOIN daily_orders o ON d.full_date = o.dt
LEFT JOIN daily_tickets t ON d.full_date = t.dt
ORDER BY d.full_date;

-- 3. Intent Pareto & Cost Attribution
CREATE OR REPLACE VIEW vw_intent_pareto AS
WITH agg AS (
    SELECT
        intent_category,
        COUNT(*) AS tickets,
        SUM(is_dispute) AS disputes,
        SUM(dispute_amount_inr) AS dispute_exposure_inr,
        SUM(total_support_cost_inr) AS support_cost_inr,
        AVG(sla_breached) AS sla_breach_rate,
        AVG(repeat_contact_7d) AS repeat_rate,
        AVG(csat_score) AS avg_csat,
        AVG(resolution_hrs) AS avg_res_hrs,
        AVG(CASE WHEN sentiment_label = 'Negative' THEN 1.0 ELSE 0.0 END) AS neg_sent_rate
    FROM vw_tickets_enriched
    GROUP BY 1
)
SELECT
    intent_category,
    tickets,
    ROUND(100.0 * tickets / SUM(tickets) OVER (), 2) AS ticket_share_pct,
    ROUND(100.0 * SUM(tickets) OVER (ORDER BY tickets DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) / SUM(tickets) OVER (), 2) AS cumulative_share_pct,
    disputes,
    ROUND(dispute_exposure_inr, 0) AS dispute_exposure_inr,
    ROUND(support_cost_inr, 0) AS support_cost_inr,
    ROUND(100.0 * sla_breach_rate, 2) AS sla_breach_pct,
    ROUND(100.0 * repeat_rate, 2) AS repeat_contact_pct,
    ROUND(avg_csat, 2) AS avg_csat,
    ROUND(avg_res_hrs, 2) AS avg_res_hrs,
    ROUND(100.0 * neg_sent_rate, 2) AS neg_sentiment_pct,
    RANK() OVER (ORDER BY support_cost_inr DESC) AS cost_rank
FROM agg
ORDER BY tickets DESC;

-- 4. Brand x Warehouse x Intent RCA Matrix (separates Warehouse ops vs Brand defect!)
CREATE OR REPLACE VIEW vw_rca_brand_warehouse AS
SELECT
    warehouse_id,
    warehouse_name,
    brand_name,
    business_type,
    intent_category,
    COUNT(*) AS tickets,
    SUM(is_dispute) AS disputes,
    ROUND(SUM(total_support_cost_inr), 0) AS support_cost_inr,
    ROUND(100.0 * AVG(sla_breached), 2) AS sla_breach_pct,
    ROUND(AVG(csat_score), 2) AS avg_csat
FROM vw_tickets_enriched
GROUP BY 1, 2, 3, 4, 5;

-- 5. Channel & Urgency Post-Purchase Funnel
CREATE OR REPLACE VIEW vw_channel_sla_funnel AS
SELECT
    channel,
    urgency_level,
    COUNT(*) AS tickets,
    ROUND(AVG(first_response_hrs), 2) AS avg_frt_hrs,
    ROUND(AVG(resolution_hrs), 2) AS avg_resolution_hrs,
    ROUND(AVG(sla_target_hrs), 1) AS sla_target_hrs,
    ROUND(100.0 * AVG(sla_breached), 2) AS sla_breach_pct,
    ROUND(100.0 * AVG(repeat_contact_7d), 2) AS repeat_contact_pct,
    ROUND(100.0 * AVG(reopened_flag), 2) AS reopen_pct,
    ROUND(AVG(csat_score), 2) AS avg_csat,
    ROUND(SUM(total_support_cost_inr), 0) AS total_cost_inr
FROM vw_tickets_enriched
GROUP BY 1, 2
ORDER BY channel, urgency_level;

-- 6. Customer Segment & City Tier Cohort Summary
CREATE OR REPLACE VIEW vw_cohort_city_summary AS
SELECT
    customer_segment,
    city_tier,
    payment_mode,
    COUNT(*) AS tickets,
    SUM(repeat_contact_7d) AS repeats,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(is_dispute) AS disputes,
    ROUND(100.0 * AVG(is_dispute), 2) AS dispute_rate_pct,
    ROUND(100.0 * AVG(sla_breached), 2) AS sla_breach_pct,
    ROUND(100.0 * AVG(repeat_contact_7d), 2) AS repeat_contact_pct,
    ROUND(AVG(csat_score), 2) AS avg_csat,
    ROUND(SUM(total_support_cost_inr), 0) AS total_cost_inr
FROM vw_tickets_enriched
GROUP BY 1, 2, 3;

-- 7. Agent Tier Performance
CREATE OR REPLACE VIEW vw_agent_tier_perf AS
SELECT
    agent_tier,
    agent_shift,
    COUNT(DISTINCT agent_id) AS active_agents,
    COUNT(*) AS tickets_handled,
    ROUND(1.0 * COUNT(*) / COUNT(DISTINCT agent_id), 1) AS tickets_per_agent,
    ROUND(AVG(first_response_hrs), 2) AS avg_frt_hrs,
    ROUND(AVG(resolution_hrs), 2) AS avg_res_hrs,
    ROUND(100.0 * AVG(sla_breached), 2) AS sla_breach_pct,
    ROUND(AVG(csat_score), 2) AS avg_csat
FROM vw_tickets_enriched
GROUP BY 1, 2
ORDER BY agent_tier, agent_shift;

-- 8. Pre vs Post Difference-in-Differences (DiD) for tracked interventions
CREATE OR REPLACE VIEW vw_intervention_did AS
WITH inc1 AS (
    SELECT
        'ACT-001' AS action_id,
        'WH-BOM Wrong/Missing Item Share (%)' AS metric_name,
        AVG(CASE WHEN warehouse_id = 'WH-BOM' AND ticket_date BETWEEN DATE '2026-08-10' AND DATE '2026-08-24'
                 THEN CASE WHEN intent_category IN ('Wrong Item Delivered','Missing Item') THEN 100.0 ELSE 0.0 END END) AS treat_pre,
        AVG(CASE WHEN warehouse_id = 'WH-BOM' AND ticket_date >= DATE '2026-11-06'
                 THEN CASE WHEN intent_category IN ('Wrong Item Delivered','Missing Item') THEN 100.0 ELSE 0.0 END END) AS treat_post,
        AVG(CASE WHEN warehouse_id <> 'WH-BOM' AND ticket_date BETWEEN DATE '2026-08-10' AND DATE '2026-08-24'
                 THEN CASE WHEN intent_category IN ('Wrong Item Delivered','Missing Item') THEN 100.0 ELSE 0.0 END END) AS ctrl_pre,
        AVG(CASE WHEN warehouse_id <> 'WH-BOM' AND ticket_date >= DATE '2026-11-06'
                 THEN CASE WHEN intent_category IN ('Wrong Item Delivered','Missing Item') THEN 100.0 ELSE 0.0 END END) AS ctrl_post
    FROM vw_tickets_enriched
),
inc2 AS (
    SELECT
        'ACT-002' AS action_id,
        'VelvetKnot Size/Quality Share (%)' AS metric_name,
        AVG(CASE WHEN brand_name = 'VelvetKnot' AND ticket_date BETWEEN DATE '2026-09-05' AND DATE '2026-09-22'
                 THEN CASE WHEN intent_category IN ('Size / Fit Issue','Damaged / Quality Defect') THEN 100.0 ELSE 0.0 END END),
        AVG(CASE WHEN brand_name = 'VelvetKnot' AND ticket_date >= DATE '2026-11-06'
                 THEN CASE WHEN intent_category IN ('Size / Fit Issue','Damaged / Quality Defect') THEN 100.0 ELSE 0.0 END END),
        AVG(CASE WHEN brand_name <> 'VelvetKnot' AND business_type = 'Apparel' AND ticket_date BETWEEN DATE '2026-09-05' AND DATE '2026-09-22'
                 THEN CASE WHEN intent_category IN ('Size / Fit Issue','Damaged / Quality Defect') THEN 100.0 ELSE 0.0 END END),
        AVG(CASE WHEN brand_name <> 'VelvetKnot' AND business_type = 'Apparel' AND ticket_date >= DATE '2026-11-06'
                 THEN CASE WHEN intent_category IN ('Size / Fit Issue','Damaged / Quality Defect') THEN 100.0 ELSE 0.0 END END)
    FROM vw_tickets_enriched
),
inc3 AS (
    SELECT
        'ACT-003' AS action_id,
        'Prepaid Refund SLA Breach (%)' AS metric_name,
        AVG(CASE WHEN payment_mode = 'Prepaid' AND intent_category = 'Refund Delay' AND ticket_date BETWEEN DATE '2026-10-02' AND DATE '2026-10-09'
                 THEN sla_breached * 100.0 END),
        AVG(CASE WHEN payment_mode = 'Prepaid' AND intent_category = 'Refund Delay' AND ticket_date >= DATE '2026-11-06'
                 THEN sla_breached * 100.0 END),
        AVG(CASE WHEN intent_category NOT IN ('Refund Delay','Payment / Double Charge') AND ticket_date BETWEEN DATE '2026-10-02' AND DATE '2026-10-09'
                 THEN sla_breached * 100.0 END),
        AVG(CASE WHEN intent_category NOT IN ('Refund Delay','Payment / Double Charge') AND ticket_date >= DATE '2026-11-06'
                 THEN sla_breached * 100.0 END)
    FROM vw_tickets_enriched
),
inc4 AS (
    SELECT
        'ACT-004' AS action_id,
        'Tier-2/3 Late Delivery/Pickup Share (%)' AS metric_name,
        AVG(CASE WHEN city_tier IN ('Tier-2','Tier-3') AND ticket_date BETWEEN DATE '2026-10-22' AND DATE '2026-11-05'
                 THEN CASE WHEN intent_category IN ('Late Delivery','Return Pickup Failed') THEN 100.0 ELSE 0.0 END END),
        AVG(CASE WHEN city_tier IN ('Tier-2','Tier-3') AND ticket_date >= DATE '2026-11-06'
                 THEN CASE WHEN intent_category IN ('Late Delivery','Return Pickup Failed') THEN 100.0 ELSE 0.0 END END),
        AVG(CASE WHEN city_tier = 'Metro' AND ticket_date BETWEEN DATE '2026-10-22' AND DATE '2026-11-05'
                 THEN CASE WHEN intent_category IN ('Late Delivery','Return Pickup Failed') THEN 100.0 ELSE 0.0 END END),
        AVG(CASE WHEN city_tier = 'Metro' AND ticket_date >= DATE '2026-11-06'
                 THEN CASE WHEN intent_category IN ('Late Delivery','Return Pickup Failed') THEN 100.0 ELSE 0.0 END END)
    FROM vw_tickets_enriched
),
combined AS (
    SELECT * FROM inc1
    UNION ALL SELECT * FROM inc2
    UNION ALL SELECT * FROM inc3
    UNION ALL SELECT * FROM inc4
)
SELECT
    a.action_id,
    a.issue_area,
    a.owner,
    a.status,
    c.metric_name,
    ROUND(c.treat_pre, 2) AS treat_pre_pct,
    ROUND(c.treat_post, 2) AS treat_post_pct,
    ROUND(c.ctrl_pre, 2) AS ctrl_pre_pct,
    ROUND(c.ctrl_post, 2) AS ctrl_post_pct,
    ROUND((c.treat_post - c.treat_pre), 2) AS naive_diff_pp,
    ROUND((c.treat_post - c.treat_pre) - (c.ctrl_post - c.ctrl_pre), 2) AS did_impact_pp
FROM combined c
JOIN action_tracker a ON c.action_id = a.action_id
ORDER BY a.action_id;

-- Orders with at least one ticket within seven days of placement.
-- Keep only orders with a complete observation window.
CREATE OR REPLACE VIEW vw_order_contact_7d AS
WITH eligible AS (
    SELECT order_id, order_date, warehouse_id FROM fact_orders
    WHERE order_date <= (SELECT MAX(full_date) FROM dim_date) - INTERVAL 7 DAY
)
SELECT e.order_date, e.warehouse_id, COUNT(DISTINCT e.order_id) AS eligible_orders,
       COUNT(DISTINCT t.order_id) AS contacted_orders
FROM eligible e LEFT JOIN fact_tickets t ON e.order_id = t.order_id
    AND t.ticket_date BETWEEN e.order_date AND e.order_date + INTERVAL 7 DAY
GROUP BY e.order_date, e.warehouse_id;

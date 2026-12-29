-- 01_schema_load.sql
-- Loads normalized raw CSVs into DuckDB star schema tables.
-- Paths are bound dynamically via Python replace('{RAW_DIR}', ...).

CREATE OR REPLACE TABLE dim_brands AS
SELECT * FROM read_csv_auto('{RAW_DIR}/dim_brands.csv', header=true);

CREATE OR REPLACE TABLE dim_warehouses AS
SELECT * FROM read_csv_auto('{RAW_DIR}/dim_warehouses.csv', header=true);

CREATE OR REPLACE TABLE dim_skus AS
SELECT
    sku_id,
    brand_id,
    brand_name,
    business_type,
    category,
    product_name,
    CAST(mrp_inr AS DOUBLE) AS mrp_inr,
    CAST(launch_date AS DATE) AS launch_date
FROM read_csv_auto('{RAW_DIR}/dim_skus.csv', header=true);

CREATE OR REPLACE TABLE dim_customers AS
SELECT
    customer_id,
    city_tier,
    city,
    customer_segment,
    CAST(signup_date AS DATE) AS signup_date,
    preferred_channel
FROM read_csv_auto('{RAW_DIR}/dim_customers.csv', header=true);

CREATE OR REPLACE TABLE dim_agents AS
SELECT
    agent_id,
    agent_tier,
    shift,
    CAST(tenure_months AS INTEGER) AS tenure_months
FROM read_csv_auto('{RAW_DIR}/dim_agents.csv', header=true);

CREATE OR REPLACE TABLE dim_date AS
WITH date_series AS (
    SELECT CAST(d AS DATE) AS full_date
    FROM generate_series(DATE '2026-06-01', DATE '2026-11-27', INTERVAL 1 DAY) AS t(d)
)
SELECT
    full_date,
    EXTRACT(YEAR FROM full_date) AS year_num,
    EXTRACT(MONTH FROM full_date) AS month_num,
    STRFTIME(full_date, '%Y-%m') AS year_month,
    EXTRACT(DAY FROM full_date) AS day_of_month,
    STRFTIME(full_date, '%a') AS day_name,
    CASE WHEN EXTRACT(ISODOW FROM full_date) IN (6, 7) THEN 1 ELSE 0 END AS is_weekend,
    EXTRACT(WEEK FROM full_date) AS week_num
FROM date_series;

CREATE OR REPLACE TABLE fact_orders AS
SELECT
    order_id,
    CAST(order_date AS DATE) AS order_date,
    customer_id,
    sku_id,
    brand_id,
    warehouse_id,
    city_tier,
    city,
    payment_mode,
    CAST(discount_pct AS DOUBLE) AS discount_pct,
    CAST(order_value_inr AS DOUBLE) AS order_value_inr,
    CAST(promised_delivery_date AS DATE) AS promised_delivery_date
FROM read_csv_auto('{RAW_DIR}/fact_orders.csv', header=true);

CREATE OR REPLACE TABLE fact_tickets AS
SELECT
    ticket_id,
    order_id,
    CAST(ticket_date AS DATE) AS ticket_date,
    customer_id,
    customer_segment,
    brand_id,
    brand_name,
    sku_id,
    warehouse_id,
    city_tier,
    city,
    payment_mode,
    channel,
    agent_id,
    message_text,
    intent_category,
    sentiment_label,
    urgency_level,
    CAST(is_dispute AS INTEGER) AS is_dispute,
    CAST(dispute_amount_inr AS DOUBLE) AS dispute_amount_inr,
    CAST(refund_issued_inr AS DOUBLE) AS refund_issued_inr,
    CAST(first_response_hrs AS DOUBLE) AS first_response_hrs,
    CAST(resolution_hrs AS DOUBLE) AS resolution_hrs,
    CAST(sla_target_hrs AS DOUBLE) AS sla_target_hrs,
    CAST(sla_breached AS INTEGER) AS sla_breached,
    CAST(repeat_contact_7d AS INTEGER) AS repeat_contact_7d,
    CAST(reopened_flag AS INTEGER) AS reopened_flag,
    CAST(csat_score AS INTEGER) AS csat_score,
    status
FROM read_csv_auto('{RAW_DIR}/fact_tickets.csv', header=true);

CREATE OR REPLACE TABLE ground_truth_spikes AS
SELECT
    incident_id,
    incident_name,
    dimension,
    entity,
    primary_intents,
    CAST(start_date AS DATE) AS start_date,
    CAST(end_date AS DATE) AS end_date,
    root_cause,
    owner
FROM read_csv_auto('{RAW_DIR}/ground_truth_spikes.csv', header=true);

CREATE OR REPLACE TABLE action_tracker AS
SELECT
    action_id,
    incident_id,
    issue_area,
    root_cause,
    agreed_fix,
    owner,
    status,
    CAST(pre_start_date AS DATE) AS pre_start_date,
    CAST(fix_live_date AS DATE) AS fix_live_date,
    CAST(target_date AS DATE) AS target_date,
    target_metric,
    control_group
FROM read_csv_auto('{RAW_DIR}/action_tracker.csv', header=true);

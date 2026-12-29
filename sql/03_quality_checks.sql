-- 03_quality_checks.sql
-- Automated Data Quality Assertions for DuckDB Warehouse.

SELECT
    'orders_row_count' AS check_name,
    COUNT(*) AS metric_value,
    CASE WHEN COUNT(*) >= 50000 THEN 'PASS' ELSE 'FAIL' END AS status
FROM fact_orders
UNION ALL
SELECT
    'tickets_row_count',
    COUNT(*),
    CASE WHEN COUNT(*) >= 15000 THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets
UNION ALL
SELECT
    'tickets_duplicate_ids',
    COUNT(*) - COUNT(DISTINCT ticket_id),
    CASE WHEN COUNT(*) = COUNT(DISTINCT ticket_id) THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets
UNION ALL
SELECT
    'orders_duplicate_ids',
    COUNT(*) - COUNT(DISTINCT order_id),
    CASE WHEN COUNT(*) = COUNT(DISTINCT order_id) THEN 'PASS' ELSE 'FAIL' END
FROM fact_orders
UNION ALL
SELECT
    'tickets_null_message_text',
    SUM(CASE WHEN message_text IS NULL OR TRIM(message_text) = '' THEN 1 ELSE 0 END),
    CASE WHEN SUM(CASE WHEN message_text IS NULL OR TRIM(message_text) = '' THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets
UNION ALL
SELECT
    'tickets_orphan_order_fk',
    COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets t
LEFT JOIN fact_orders o ON t.order_id = o.order_id
WHERE o.order_id IS NULL
UNION ALL
SELECT
    'tickets_invalid_csat_range',
    SUM(CASE WHEN csat_score < 1 OR csat_score > 5 THEN 1 ELSE 0 END),
    CASE WHEN SUM(CASE WHEN csat_score < 1 OR csat_score > 5 THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets
UNION ALL
SELECT
    'tickets_negative_resolution_hrs',
    SUM(CASE WHEN resolution_hrs <= 0 OR first_response_hrs <= 0 THEN 1 ELSE 0 END),
    CASE WHEN SUM(CASE WHEN resolution_hrs <= 0 OR first_response_hrs <= 0 THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets
UNION ALL
SELECT
    'distinct_intents_count',
    COUNT(DISTINCT intent_category),
    CASE WHEN COUNT(DISTINCT intent_category) = 12 THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets
UNION ALL
SELECT
    'tickets_orphan_agent_fk',
    COUNT(*),
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
FROM fact_tickets t
LEFT JOIN dim_agents a ON t.agent_id = a.agent_id
WHERE a.agent_id IS NULL;

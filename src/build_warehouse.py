"""Build DuckDB star-schema warehouse, create SQL marts, and enforce DQ checks."""
from __future__ import annotations

import json
import duckdb
import pandas as pd

from config import DB_PATH, OUTPUTS_DIR, PROCESSED_DIR, RAW_DIR, SQL_DIR, ensure_dirs


def build_warehouse() -> dict:
    ensure_dirs()
    raw_posix = RAW_DIR.resolve().as_posix()

    if DB_PATH.exists():
        DB_PATH.unlink()

    con = duckdb.connect(str(DB_PATH))
    try:
        # 1. Load star schema
        load_sql = (SQL_DIR / "01_schema_load.sql").read_text(encoding="utf-8")
        load_sql = load_sql.replace("{RAW_DIR}", raw_posix)
        con.execute(load_sql)

        # 2. Create analytical views
        marts_sql = (SQL_DIR / "02_cx_marts.sql").read_text(encoding="utf-8")
        con.execute(marts_sql)

        # 3. Execute DQ checks
        dq_sql = (SQL_DIR / "03_quality_checks.sql").read_text(encoding="utf-8")
        dq_df = con.execute(dq_sql).fetchdf()
        dq_df.to_csv(OUTPUTS_DIR / "dq_checks.csv", index=False)

        failures = dq_df[dq_df["status"] != "PASS"]
        if not failures.empty:
            raise RuntimeError(f"Data quality checks FAILED:\n{failures.to_string(index=False)}")

        # 4. Materialize fast CSV snapshots for dashboard, Excel & Power BI
        exports = {
            "daily_cx_pulse.csv": "SELECT * FROM vw_daily_cx_pulse",
            "intent_pareto.csv": "SELECT * FROM vw_intent_pareto",
            "rca_brand_warehouse.csv": "SELECT * FROM vw_rca_brand_warehouse",
            "channel_sla_funnel.csv": "SELECT * FROM vw_channel_sla_funnel",
            "cohort_city_summary.csv": "SELECT * FROM vw_cohort_city_summary",
            "agent_tier_perf.csv": "SELECT * FROM vw_agent_tier_perf",
            "intervention_did.csv": "SELECT * FROM vw_intervention_did",
            "tickets_enriched_summary.csv": """
                SELECT
                    ticket_id, order_id, ticket_date, customer_id, customer_segment,
                    brand_name, business_type, product_category, warehouse_id,
                    warehouse_name, city_tier, city, payment_mode, channel,
                    agent_tier, intent_category, sentiment_label, urgency_level,
                    is_dispute, dispute_amount_inr, refund_issued_inr,
                    first_response_hrs, resolution_hrs, sla_target_hrs,
                    sla_breached, repeat_contact_7d, reopened_flag, csat_score,
                    status, total_support_cost_inr, message_text
                FROM vw_tickets_enriched
            """,
        }
        row_counts = {}
        for fname, query in exports.items():
            df = con.execute(query).fetchdf()
            df.to_csv(PROCESSED_DIR / fname, index=False)
            row_counts[fname] = int(len(df))

        summary = {
            "db_path": str(DB_PATH),
            "dq_checks_passed": int((dq_df["status"] == "PASS").sum()),
            "dq_checks_total": int(len(dq_df)),
            "exports": row_counts,
        }
        (OUTPUTS_DIR / "warehouse_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("Warehouse built cleanly:", json.dumps(summary, indent=2))
        return summary
    finally:
        con.close()


if __name__ == "__main__":
    build_warehouse()

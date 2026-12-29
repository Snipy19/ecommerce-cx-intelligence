"""Export Power BI-ready star-schema CSVs, DAX measures, build guide & 1-page Incident Evidence Packs."""
from __future__ import annotations

import json
import pandas as pd

from build_powerbi_project import build_project
from config import EVIDENCE_DIR, OUTPUTS_DIR, POWERBI_DIR, PROCESSED_DIR, RAW_DIR, ensure_dirs

DAX_MEASURES = """// =========================================================================
// VoC, Dispute & Support Triage AI — Power BI DAX Measures
// Copy-paste into a dedicated `_Measures` table inside Power BI Desktop.
// =========================================================================

Total Orders = COUNTROWS(fact_orders)

Total Tickets = COUNTROWS(fact_tickets)

Contact Rate % =
DIVIDE([Total Tickets], [Total Orders], 0)

Total Disputes =
CALCULATE(COUNTROWS(fact_tickets), fact_tickets[is_dispute] = 1)

Dispute Rate % =
DIVIDE([Total Disputes], [Total Tickets], 0)

Dispute Exposure (INR) =
SUM(fact_tickets[dispute_amount_inr])

SLA Breach Count =
CALCULATE(COUNTROWS(fact_tickets), fact_tickets[sla_breached] = 1)

SLA Breach % =
DIVIDE([SLA Breach Count], [Total Tickets], 0)

SLA Compliance % =
1 - [SLA Breach %]

Avg First Response (Hrs) =
AVERAGE(fact_tickets[first_response_hrs])

Avg Resolution (Hrs) =
AVERAGE(fact_tickets[resolution_hrs])

Repeat Contact 7d % =
AVERAGE(fact_tickets[repeat_contact_7d])

Reopen Rate % =
AVERAGE(fact_tickets[reopened_flag])

Avg CSAT =
AVERAGE(fact_tickets[csat_score])

Negative Sentiment % =
DIVIDE(
    CALCULATE(COUNTROWS(fact_tickets), fact_tickets[sentiment_label] = "Negative"),
    [Total Tickets],
    0
)

Total Support Cost (INR) =
SUMX(
    fact_tickets,
    SWITCH(
        fact_tickets[channel],
        "App Chat", 48,
        "WhatsApp", 42,
        "Email", 65,
        "Call", 115,
        "Social", 140,
        55
    )
    + (fact_tickets[sla_breached] * 95)
    + (fact_tickets[repeat_contact_7d] * 55)
)

Tickets 28d Rolling Avg =
VAR MaxDate = MAX(dim_date[full_date])
RETURN
CALCULATE(
    AVERAGEX(VALUES(dim_date[full_date]), [Total Tickets]),
    DATESINPERIOD(dim_date[full_date], MaxDate, -28, DAY)
)

Critical Spike Alerts =
CALCULATE(COUNTROWS(daily_spike_alerts), daily_spike_alerts[severity] = "Critical")

Estimated Cost at Risk (INR) =
SUM(daily_spike_alerts[est_cost_at_risk_inr])
"""

BUILD_GUIDE = """# Power BI Desktop Build Guide (10-Minute Import)

Open [CX Operations/CX.pbip](CX%20Operations/CX.pbip) in Power BI Desktop. Choose Refresh to load the embedded synthetic snapshot. Select August and Mumbai on Warehouse Investigation to explore the incident. The following instructions cover building an additional model using the detailed CSV exports.

## 1. Load Data (`Get Data -> Text/CSV`)
Import every CSV from `powerbi/star_schema/`:
- `dim_date.csv` (Mark as Date Table on `full_date`)
- `dim_brands.csv`
- `dim_skus.csv`
- `dim_customers.csv`
- `dim_warehouses.csv`
- `dim_agents.csv`
- `fact_orders.csv`
- `fact_tickets.csv`
- `daily_spike_alerts.csv` (disconnected or joined on `alert_date` -> `dim_date[full_date]`)
- `intervention_did.csv`

## 2. Create Relationships (Model View)
All **One-to-Many (`1:*`)**, Single cross-filter direction:
- `dim_date[full_date]` -> `fact_orders[order_date]` & `fact_tickets[ticket_date]`
- `dim_brands[brand_id]` -> `fact_orders[brand_id]` & `fact_tickets[brand_id]`
- `dim_skus[sku_id]` -> `fact_orders[sku_id]` & `fact_tickets[sku_id]`
- `dim_customers[customer_id]` -> `fact_orders[customer_id]` & `fact_tickets[customer_id]`
- `dim_warehouses[warehouse_id]` -> `fact_orders[warehouse_id]` & `fact_tickets[warehouse_id]`
- `dim_agents[agent_id]` -> `fact_tickets[agent_id]`

## 3. Add Measures
Create a blank table `_Measures` and paste the formulas from `dax_measures.dax`.

## 4. Recommended 4 Pages
1. **Executive CX Pulse:** KPI cards (`Total Tickets`, `Contact Rate %`, `SLA Breach %`, `Avg CSAT`, `Dispute Exposure (INR)`), daily trend line with `Tickets 28d Rolling Avg`, Intent Pareto bar chart.
2. **Spike Alerts & RCA Matrix:** Slicers (`severity`, `dimension`, `intent_category`), Matrix of `warehouse_name × brand_name × intent_category` showing `Total Tickets` & `SLA Breach %` to isolate warehouse vs brand issues.
3. **Post-Purchase Disputes & Cohorts:** Channel × Urgency table, `city_tier × customer_segment` heatmap for `Repeat Contact 7d %`, `Negative Sentiment %` by channel.
4. **Action Tracker & Impact (DiD):** Bar chart of `intervention_did` (`treat_pre_pct` vs `treat_post_pct` and `did_impact_pp`).
"""




def build_powerbi_and_evidence_packs() -> dict:
    ensure_dirs()
    build_project()
    ss_dir = POWERBI_DIR / "star_schema"
    ss_dir.mkdir(parents=True, exist_ok=True)

    # Copy normalized star-schema CSVs cleanly
    dim_files = [
        "dim_brands.csv",
        "dim_warehouses.csv",
        "dim_skus.csv",
        "dim_customers.csv",
        "dim_agents.csv",
        "fact_orders.csv",
        "fact_tickets.csv",
        "action_tracker.csv",
    ]
    for fn in dim_files:
        df = pd.read_csv(RAW_DIR / fn)
        df.to_csv(ss_dir / fn, index=False)

    # Generate dim_date CSV matching DuckDB
    dates = pd.date_range("2026-06-01", "2026-11-27", freq="D")
    dim_date = pd.DataFrame({
        "full_date": dates.strftime("%Y-%m-%d"),
        "year_num": dates.year,
        "month_num": dates.month,
        "year_month": dates.strftime("%Y-%m"),
        "day_of_month": dates.day,
        "day_name": dates.strftime("%a"),
        "is_weekend": (dates.dayofweek >= 5).astype(int),
        "week_num": dates.isocalendar().week.astype(int),
    })
    dim_date.to_csv(ss_dir / "dim_date.csv", index=False)

    for fn in ("daily_spike_alerts.csv", "intervention_did.csv"):
        pd.read_csv(PROCESSED_DIR / fn).to_csv(ss_dir / fn, index=False)

    (POWERBI_DIR / "dax_measures.dax").write_text(DAX_MEASURES, encoding="utf-8")
    (POWERBI_DIR / "powerbi_build_guide.md").write_text(BUILD_GUIDE, encoding="utf-8")

    # Auto-generate 1-page Incident Evidence Packs (Markdown)
    gt_df = pd.read_csv(RAW_DIR / "ground_truth_spikes.csv")
    did_df = pd.read_csv(PROCESSED_DIR / "intervention_did.csv")
    spike_eval = json.loads((OUTPUTS_DIR / "spike_eval_metrics.json").read_text(encoding="utf-8"))
    eval_by_id = {x["incident_id"]: x for x in spike_eval["incidents"]}
    did_by_inc = {
        "INC-001": "ACT-001",
        "INC-002": "ACT-002",
        "INC-003": "ACT-003",
        "INC-004": "ACT-004",
    }

    written = []
    for gt in gt_df.itertuples(index=False):
        ev = eval_by_id.get(gt.incident_id, {})
        act_id = did_by_inc.get(gt.incident_id)
        did_row = did_df[did_df["action_id"] == act_id]
        did_section = "_No intervention measurement recorded._"
        if not did_row.empty:
            r = did_row.iloc[0]
            did_section = (
                f"- **Metric:** {r['metric_name']}\n"
                f"- **Treated Pre → Post:** {r['treat_pre_pct']}% → {r['treat_post_pct']}%\n"
                f"- **Control Pre → Post:** {r['ctrl_pre_pct']}% → {r['ctrl_post_pct']}%\n"
                f"- **Difference-in-Differences (DiD) contrast:** **{r['did_impact_pp']:+.2f} pp**"
            )

        md = f"""# Incident Evidence Pack — {gt.incident_id}: {gt.incident_name}

> *Auto-generated from DuckDB marts + MAD Anomaly Detector (simulated dataset, seed=42)*

| Field | Detail |
|---|---|
| **Incident ID** | `{gt.incident_id}` |
| **Dimension / Scope** | `{gt.dimension}` → `{gt.entity}` |
| **Impacted Intents** | `{gt.primary_intents.replace('|', ', ')}` |
| **Incident Window** | `{gt.start_date}` to `{gt.end_date}` |
| **Owner** | {gt.owner} |
| **Detected?** | {'YES' if ev.get('detected') else 'NO'} |
| **First Alert Date** | `{ev.get('first_alert_date')}` (lag: **{ev.get('detection_lag_days')} days**) |
| **Days Faster vs Monthly Review** | **{ev.get('days_earlier_than_monthly_review')} days** |
| **Peak Modified Z-Score** | `{ev.get('peak_modified_z')}` |
| **Estimated Excess Cost at Risk** | **₹{ev.get('est_cost_at_risk_inr', 0):,.0f}** |

## Scenario explanation supplied by the simulator
{gt.root_cause}

## Simulated recovery (Difference-in-Differences)
{did_section}

## Recommended Playbook
1. **Immediate Containment (0–24h):** Route matching incoming tickets to priority queue with Grounded RAG SOP citations.
2. **Proactive Customer Comms:** Trigger WhatsApp/Email notice for impacted cohort before repeat contacts accumulate.
3. **Structural Fix & Handover:** Close action item only after 14 consecutive days below rolling 28-day warning threshold (`Modified Z < 2.5`).
"""
        out_path = EVIDENCE_DIR / f"{gt.incident_id}_evidence_pack.md"
        out_path.write_text(md, encoding="utf-8")
        written.append(str(out_path))

    result = {"powerbi_tables_exported": len(dim_files) + 3, "evidence_packs_written": len(written)}
    print("Power BI pack & Evidence Packs built:", json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    build_powerbi_and_evidence_packs()

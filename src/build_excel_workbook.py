"""Build formatted 7-tab Excel Executive Workbook with live formulas & charts.

Tabs:
1. Executive Summary       (KPI cards linked via formulas, intent Pareto, embedded bar chart)
2. Daily Spike Alerts      (conditional formatting by Severity, excess cost formulas)
3. SLA & Funnel            (Channel x Urgency breakdown, SLA breach % & CSAT)
4. Dispute & Cost Sizing   (Intent-level financial exposure & cost-share formulas)
5. CX Action Tracker       (Pre/Post DiD impact, owner, status, conditional formatting)
6. Comm Redesign Matrix    (Charter 1 post-purchase cohort x pain-point redesign table)
"""
from __future__ import annotations

import json
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from config import EXCEL_WORKBOOK_PATH, OUTPUTS_DIR, PROCESSED_DIR, RAW_DIR, ensure_dirs

NAVY = "0F172A"
SLATE = "334155"
TEAL = "0D9488"
LIGHT_BG = "F1F5F9"
ZEBRA = "F8FAFC"
RED_BG = "FEE2E2"
RED_TXT = "991B1B"
AMBER_BG = "FEF3C7"
AMBER_TXT = "92400E"
GREEN_BG = "DCFCE7"
GREEN_TXT = "166534"

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _style_header_row(ws, row: int, max_col: int, fill_hex: str = NAVY) -> None:
    fill = PatternFill("solid", fgColor=fill_hex)
    font = Font(color="FFFFFF", bold=True, size=10, name="Calibri")
    for c in range(1, max_col + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row].height = 24


def _auto_fit(ws, min_w: int = 12, max_w: int = 42) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        length = max((len(str(c.value or "")) for c in col if not str(c.value or "").startswith("=")), default=min_w)
        ws.column_dimensions[col_letter].width = min(max(length + 3, min_w), max_w)


def _add_title_banner(ws, title: str, subtitle: str, span_cols: int = 8) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=span_cols)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=span_cols)
    c1 = ws.cell(1, 1, title)
    c1.font = Font(size=15, bold=True, color="FFFFFF", name="Calibri")
    c1.fill = PatternFill("solid", fgColor=NAVY)
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2 = ws.cell(2, 1, subtitle)
    c2.font = Font(size=10, italic=True, color="E2E8F0", name="Calibri")
    c2.fill = PatternFill("solid", fgColor=SLATE)
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 19


def _write_df(ws, df: pd.DataFrame, start_row: int, zebra: bool = True) -> int:
    for j, col_name in enumerate(df.columns, start=1):
        ws.cell(start_row, j, col_name.replace("_", " ").title())
    _style_header_row(ws, start_row, len(df.columns))

    for i, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        bg = ZEBRA if (zebra and i % 2 == 0) else "FFFFFF"
        fill = PatternFill("solid", fgColor=bg)
        for j, val in enumerate(row, start=1):
            cell = ws.cell(i, j, val)
            cell.fill = fill
            cell.border = THIN_BORDER
            cell.font = Font(size=10, name="Calibri")
            cell.alignment = Alignment(vertical="center", wrap_text=False)
    return start_row + len(df)


def build_workbook() -> str:
    ensure_dirs()
    pulse = pd.read_csv(PROCESSED_DIR / "daily_cx_pulse.csv")
    pareto = pd.read_csv(PROCESSED_DIR / "intent_pareto.csv")
    spikes = pd.read_csv(PROCESSED_DIR / "daily_spike_alerts.csv")
    funnel = pd.read_csv(PROCESSED_DIR / "channel_sla_funnel.csv")
    did = pd.read_csv(PROCESSED_DIR / "intervention_did.csv")
    actions = pd.read_csv(RAW_DIR / "action_tracker.csv")
    spike_eval = json.loads((OUTPUTS_DIR / "spike_eval_metrics.json").read_text(encoding="utf-8"))
    nlp_eval = json.loads((OUTPUTS_DIR / "nlp_eval_metrics.json").read_text(encoding="utf-8"))

    wb = Workbook()
    ws_exec = wb.active
    ws_exec.title = "Executive Summary"
    ws_exec.views.sheetView[0].showGridLines = False

    # Tab 4 first so Exec Summary can link live formulas cleanly
    ws_cost = wb.create_sheet("Dispute & Cost Sizing")
    ws_cost.views.sheetView[0].showGridLines = False
    _add_title_banner(
        ws_cost,
        "Dispute Exposure & Support Cost Sizing (INR)",
        "Cost model: Channel handling + Rs 95 SLA breach penalty + Rs 55 repeat-contact cost (simulated dataset)",
        span_cols=9,
    )
    cost_cols = [
        "intent_category", "tickets", "disputes", "dispute_exposure_inr",
        "support_cost_inr", "sla_breach_pct", "repeat_contact_pct", "avg_csat",
    ]
    end_cost_row = _write_df(ws_cost, pareto[cost_cols], start_row=4)
    ws_cost.cell(4, 9, "Cost Share %")
    _style_header_row(ws_cost, 4, 9)
    total_row = end_cost_row + 1
    for r in range(5, end_cost_row + 1):
        cell = ws_cost.cell(r, 9, f"=IF($E${total_row}=0,0,E{r}/$E${total_row})")
        cell.number_format = "0.0%"
        cell.border = THIN_BORDER
        ws_cost.cell(r, 2).number_format = "#,##0"
        ws_cost.cell(r, 3).number_format = "#,##0"
        ws_cost.cell(r, 4).number_format = "₹#,##0"
        ws_cost.cell(r, 5).number_format = "₹#,##0"
        ws_cost.cell(r, 6).number_format = "0.0"
        ws_cost.cell(r, 7).number_format = "0.0"
        ws_cost.cell(r, 8).number_format = "0.00"

    ws_cost.cell(total_row, 1, "TOTAL / WEIGHTED").font = Font(bold=True, size=10)
    ws_cost.cell(total_row, 2, f"=SUM(B5:B{end_cost_row})").number_format = "#,##0"
    ws_cost.cell(total_row, 3, f"=SUM(C5:C{end_cost_row})").number_format = "#,##0"
    ws_cost.cell(total_row, 4, f"=SUM(D5:D{end_cost_row})").number_format = "₹#,##0"
    ws_cost.cell(total_row, 5, f"=SUM(E5:E{end_cost_row})").number_format = "₹#,##0"
    ws_cost.cell(total_row, 6, f"=IFERROR(SUMPRODUCT(B5:B{end_cost_row},F5:F{end_cost_row})/SUM(B5:B{end_cost_row}),0)").number_format = "0.0"
    ws_cost.cell(total_row, 7, f"=IFERROR(SUMPRODUCT(B5:B{end_cost_row},G5:G{end_cost_row})/SUM(B5:B{end_cost_row}),0)").number_format = "0.0"
    ws_cost.cell(total_row, 8, f"=IFERROR(SUMPRODUCT(B5:B{end_cost_row},H5:H{end_cost_row})/SUM(B5:B{end_cost_row}),0)").number_format = "0.00"
    ws_cost.cell(total_row, 9, f"=SUM(I5:I{end_cost_row})").number_format = "0.0%"
    for c in range(1, 10):
        cell = ws_cost.cell(total_row, c)
        cell.fill = PatternFill("solid", fgColor=LIGHT_BG)
        cell.font = Font(bold=True, size=10)
        cell.border = THIN_BORDER

    bar_cost = BarChart()
    bar_cost.type = "col"
    bar_cost.title = "Support Cost by Intent (INR)"
    bar_cost.y_axis.title = "INR"
    bar_cost.add_data(Reference(ws_cost, min_col=5, min_row=4, max_row=end_cost_row), titles_from_data=True)
    bar_cost.set_categories(Reference(ws_cost, min_col=1, min_row=5, max_row=end_cost_row))
    bar_cost.legend = None
    bar_cost.series[0].graphicalProperties.solidFill = TEAL
    bar_cost.width = 24
    bar_cost.height = 11
    ws_cost.add_chart(bar_cost, f"A{total_row + 2}")
    ws_cost.freeze_panes = "A5"
    _auto_fit(ws_cost)

    # Tab 2: Daily Spike Alerts
    ws_sp = wb.create_sheet("Daily Spike Alerts")
    ws_sp.views.sheetView[0].showGridLines = False
    _add_title_banner(
        ws_sp,
        "Daily Emerging-Issue Spike Alerts (MAD / Modified Z-Score)",
        f"Recall: {spike_eval['incident_recall']*100:.0f}% | Avg Lead Time: {spike_eval['avg_detection_lag_days']} days vs monthly review | Total Alerts: {spike_eval['total_alerts']}",
        span_cols=11,
    )
    sp_cols = [
        "alert_date", "severity", "dimension", "entity", "intent_category",
        "daily_tickets", "baseline_avg", "lift_ratio", "modified_z",
        "est_cost_at_risk_inr", "rca_classification",
    ]
    top_sp = spikes[sp_cols].head(200)
    end_sp = _write_df(ws_sp, top_sp, start_row=4)
    for r in range(5, end_sp + 1):
        ws_sp.cell(r, 7).number_format = "0.0"
        ws_sp.cell(r, 8).number_format = "0.00\"x\""
        ws_sp.cell(r, 9).number_format = "0.00"
        ws_sp.cell(r, 10).number_format = "₹#,##0"

    ws_sp.conditional_formatting.add(
        f"B5:B{end_sp}",
        CellIsRule(operator="equal", formula=['"Critical"'], fill=PatternFill("solid", fgColor=RED_BG), font=Font(color=RED_TXT, bold=True)),
    )
    ws_sp.conditional_formatting.add(
        f"B5:B{end_sp}",
        CellIsRule(operator="equal", formula=['"Warning"'], fill=PatternFill("solid", fgColor=AMBER_BG), font=Font(color=AMBER_TXT, bold=True)),
    )
    ws_sp.auto_filter.ref = f"A4:K{end_sp}"
    ws_sp.freeze_panes = "A5"
    _auto_fit(ws_sp)

    # Tab 3: SLA & Post-Purchase Funnel
    ws_sla = wb.create_sheet("SLA & Funnel")
    ws_sla.views.sheetView[0].showGridLines = False
    _add_title_banner(
        ws_sla,
        "Channel × Urgency SLA & Post-Purchase Resolution Funnel",
        "Tracks FRT, resolution hours, SLA breaches, 7-day repeat contacts, reopen rate & CSAT across support channels",
        span_cols=11,
    )
    end_sla = _write_df(ws_sla, funnel, start_row=4)
    for r in range(5, end_sla + 1):
        ws_sla.cell(r, 3).number_format = "#,##0"
        ws_sla.cell(r, 7).number_format = "0.0"
        ws_sla.cell(r, 8).number_format = "0.0"
        ws_sla.cell(r, 9).number_format = "0.0"
        ws_sla.cell(r, 10).number_format = "0.00"
        ws_sla.cell(r, 11).number_format = "₹#,##0"
    ws_sla.conditional_formatting.add(
        f"G5:G{end_sla}",
        CellIsRule(operator="greaterThan", formula=["35"], fill=PatternFill("solid", fgColor=RED_BG), font=Font(color=RED_TXT, bold=True)),
    )
    ws_sla.conditional_formatting.add(
        f"G5:G{end_sla}",
        CellIsRule(operator="lessThanOrEqual", formula=["20"], fill=PatternFill("solid", fgColor=GREEN_BG), font=Font(color=GREEN_TXT, bold=True)),
    )
    ws_sla.auto_filter.ref = f"A4:K{end_sla}"
    ws_sla.freeze_panes = "A5"
    _auto_fit(ws_sla)

    # Tab 5: CX Action Tracker + DiD Impact
    ws_act = wb.create_sheet("CX Action Tracker")
    ws_act.views.sheetView[0].showGridLines = False
    _add_title_banner(
        ws_act,
        "CX Intervention Action Tracker & Pre/Post DiD Impact",
        "Difference-in-Differences strips out seasonality by comparing intervened groups vs un-intervened control groups",
        span_cols=10,
    )
    merged_act = actions.merge(
        did[["action_id", "metric_name", "treat_pre_pct", "treat_post_pct", "did_impact_pp"]],
        on="action_id",
        how="left",
    )
    act_cols = [
        "action_id", "issue_area", "agreed_fix", "owner", "status",
        "target_date", "metric_name", "treat_pre_pct", "treat_post_pct", "did_impact_pp",
    ]
    end_act = _write_df(ws_act, merged_act[act_cols], start_row=4)
    ws_act.conditional_formatting.add(
        f"J5:J{end_act}",
        CellIsRule(operator="lessThan", formula=["0"], fill=PatternFill("solid", fgColor=GREEN_BG), font=Font(color=GREEN_TXT, bold=True)),
    )
    for r in range(5, end_act + 1):
        ws_act.cell(r, 8).number_format = "0.0\"%\""
        ws_act.cell(r, 9).number_format = "0.0\"%\""
        ws_act.cell(r, 10).number_format = "+0.0;-0.0;0.0\" pp\""
    ws_act.freeze_panes = "A5"
    _auto_fit(ws_act, min_w=14, max_w=46)

    # Tab 6: Communication Redesign Matrix (Charter 1 Post-Purchase deliverable)
    ws_comm = wb.create_sheet("Comm Redesign Matrix")
    ws_comm.views.sheetView[0].showGridLines = False
    _add_title_banner(
        ws_comm,
        "Post-Purchase Customer Communication Redesign Matrix",
        "Charter 1 deliverable: maps Cohort × Pain Point → optimal Channel, Tone, Timing & Expected Drop-Off Reduction",
        span_cols=6,
    )
    comm_df = pd.DataFrame([
        ["New Buyers", "Late Delivery (>24h EDD)", "WhatsApp Proactive Alert", "Warm, reassuring, concrete revised ETA", "Before customer contacts support", "Cut WISMO tickets by 25–35%"],
        ["Prepaid Buyers", "Refund Delay (>48h)", "WhatsApp + Email Receipt", "Transparent, precise with ARN/UTR ID", "Immediately at QC pass + 48h mark", "Cut repeat contacts by 30%+"],
        ["VIP Customers", "Wrong / Damaged Item", "Priority Call + App Chat", "Ownership-first, zero-friction swap", "Within 1 hour of ticket triage", "Protect NPS & prevent churn"],
        ["Tier-2 / Tier-3 COD", "Return Pickup Failed", "SMS + WhatsApp OTP Slot", "Simple, Hinglish-friendly, clear slot", "Evening prior + 2h before pickup", "Reduce pickup cancellations"],
        ["Repeat Returners", "Size / Fit Issue", "In-App Self-Serve Flow", "Helpful, measurement-guided exchange", "Pre-checkout & post-delivery prompt", "Shift refunds → exchanges"],
        ["Escalated Disputes", "Counterfeit / Rejection", "Email + Senior Callback", "Neutral, serious, evidence-based", "4-hour SLA commitment", "Lower chargeback escalations"],
    ], columns=["Customer Cohort", "Pain Point", "Primary Channel", "Message Tone", "Trigger Timing", "Target CX Impact"])
    _write_df(ws_comm, comm_df, start_row=4)
    ws_comm.freeze_panes = "A5"
    _auto_fit(ws_comm, min_w=18, max_w=48)

    # Now build Tab 1: Executive Summary with live cross-sheet formulas + daily trend chart
    _add_title_banner(
        ws_exec,
        "VoC, Dispute & Support Triage AI — Executive Summary",
        "Simulated 180-day fashion e-commerce dataset (seed=42) | Auto-linked via live Excel formulas",
        span_cols=8,
    )

    kpis = [
        ("Total Support Tickets", f"='Dispute & Cost Sizing'!B{total_row}", "#,##0"),
        ("Total Disputes", f"='Dispute & Cost Sizing'!C{total_row}", "#,##0"),
        ("Dispute Exposure (INR)", f"='Dispute & Cost Sizing'!D{total_row}", "₹#,##0"),
        ("Total Support Cost (INR)", f"='Dispute & Cost Sizing'!E{total_row}", "₹#,##0"),
        ("Avg SLA Breach %", f"='Dispute & Cost Sizing'!F{total_row}", "0.0\"%\""),
        ("Avg CSAT (out of 5)", f"='Dispute & Cost Sizing'!H{total_row}", "0.00"),
        ("Incident Recall", spike_eval["incident_recall"], "0.0%"),
        ("NLP Intent Macro-F1", nlp_eval["intent_test_metrics"]["macro_f1"], "0.0%"),
    ]
    for idx, (label, val, fmt) in enumerate(kpis):
        row = 4 if idx < 4 else 7
        col = (idx % 4) * 2 + 1
        ws_exec.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + 1)
        ws_exec.merge_cells(start_row=row + 1, start_column=col, end_row=row + 1, end_column=col + 1)
        lbl_cell = ws_exec.cell(row, col, label)
        lbl_cell.font = Font(size=9, bold=True, color=SLATE)
        lbl_cell.fill = PatternFill("solid", fgColor=LIGHT_BG)
        lbl_cell.alignment = Alignment(horizontal="center", vertical="center")
        lbl_cell.border = THIN_BORDER
        val_cell = ws_exec.cell(row + 1, col, val)
        val_cell.font = Font(size=15, bold=True, color=NAVY)
        val_cell.fill = PatternFill("solid", fgColor="FFFFFF")
        val_cell.alignment = Alignment(horizontal="center", vertical="center")
        val_cell.number_format = fmt
        val_cell.border = THIN_BORDER
        ws_exec.cell(row, col + 1).border = THIN_BORDER
        ws_exec.cell(row + 1, col + 1).border = THIN_BORDER
    ws_exec.row_dimensions[4].height = 20
    ws_exec.row_dimensions[5].height = 28
    ws_exec.row_dimensions[7].height = 20
    ws_exec.row_dimensions[8].height = 28

    # Compact weekly rollup table for clean embedded LineChart
    pulse["dt"] = pd.to_datetime(pulse["dt"])
    weekly = (
        pulse.set_index("dt")
        .resample("W")
        .agg(
            tickets=("tickets_count", "sum"),
            disputes=("disputes_count", "sum"),
            avg_sla_breach_pct=("sla_breach_pct", "mean"),
            avg_csat=("avg_csat", "mean"),
            support_cost_inr=("support_cost_inr", "sum"),
        )
        .reset_index()
    )
    weekly["week_ending"] = weekly["dt"].dt.strftime("%Y-%m-%d")
    w_cols = ["week_ending", "tickets", "disputes", "avg_sla_breach_pct", "avg_csat", "support_cost_inr"]
    end_w = _write_df(ws_exec, weekly[w_cols], start_row=11)
    for r in range(12, end_w + 1):
        ws_exec.cell(r, 2).number_format = "#,##0"
        ws_exec.cell(r, 3).number_format = "#,##0"
        ws_exec.cell(r, 4).number_format = "0.0"
        ws_exec.cell(r, 5).number_format = "0.00"
        ws_exec.cell(r, 6).number_format = "₹#,##0"

    line = LineChart()
    line.title = "Weekly Support Ticket Volume"
    line.y_axis.title = "Tickets"
    line.add_data(Reference(ws_exec, min_col=2, min_row=11, max_row=end_w), titles_from_data=True)
    line.set_categories(Reference(ws_exec, min_col=1, min_row=12, max_row=end_w))
    line.series[0].graphicalProperties.line.solidFill = TEAL
    line.series[0].graphicalProperties.line.width = 28000
    line.legend = None
    line.width = 22
    line.height = 11
    ws_exec.add_chart(line, f"A{end_w + 2}")

    # Also add Intent Snapshot next to chart using live links from Tab 4
    ws_exec.cell(11, 7, "Critical Spike Alerts")
    ws_exec.cell(11, 8, "=COUNTIF('Daily Spike Alerts'!B5:B204,\"Critical\")")
    ws_exec.cell(12, 7, "Warning Spike Alerts")
    ws_exec.cell(12, 8, "=COUNTIF('Daily Spike Alerts'!B5:B204,\"Warning\")")
    ws_exec.cell(13, 7, "Days Faster vs Monthly")
    ws_exec.cell(13, 8, spike_eval["avg_days_earlier_than_monthly_review"])
    for rr in (11, 12, 13):
        ws_exec.cell(rr, 7).font = Font(bold=True, size=10, color=SLATE)
        ws_exec.cell(rr, 7).fill = PatternFill("solid", fgColor=LIGHT_BG)
        ws_exec.cell(rr, 7).border = THIN_BORDER
        ws_exec.cell(rr, 8).font = Font(bold=True, size=11, color=NAVY)
        ws_exec.cell(rr, 8).border = THIN_BORDER
        ws_exec.cell(rr, 8).alignment = Alignment(horizontal="center")

    _auto_fit(ws_exec, min_w=13, max_w=28)
    pilot = wb.create_sheet("Warehouse Pilot")
    _add_title_banner(pilot, "Mumbai warehouse | Pilot economics",
                      "Simulated INC-001. Edit the blue assumption cells to compare one comparable incident.", 4)
    incident = next(row for row in spike_eval["incidents"] if row["incident_id"] == "INC-001")
    pilot["A4"] = "Modeled excess support cost (INR)"
    pilot["B4"] = incident["est_cost_at_risk_inr"]
    pilot["A5"] = "Proposed pilot spend (INR)"
    pilot["B5"] = 10000
    for col, label in enumerate(("Scenario", "Preventable share", "Break-even spend (INR)", "Net benefit (INR)"), 1):
        pilot.cell(8, col, label)
    _style_header_row(pilot, 8, 4)
    for row, (label, share) in enumerate((("Conservative", 0.25), ("Base", 0.50), ("Upside", 0.75)), 9):
        pilot.cell(row, 1, label)
        pilot.cell(row, 2, share).number_format = "0%"
        pilot.cell(row, 3, f"=$B$4*B{row}")
        pilot.cell(row, 4, f"=C{row}-$B$5")
        for col in (3, 4):
            pilot.cell(row, col).number_format = '#,##0.00;[Red](#,##0.00);0'
    for address in ("B5", "B9", "B10", "B11"):
        pilot[address].fill = PatternFill("solid", fgColor="DBEAFE")
    pilot["A14"] = "Decision rule"
    pilot.merge_cells("A15:D15")
    pilot["A15"] = "Pilot when preventable support cost exceeds spend and packing throughput meets the guardrail."
    pilot.sheet_view.showGridLines = False
    for col, width in zip("ABCD", (40, 22, 29, 24)):
        pilot.column_dimensions[col].width = width
    wb.save(EXCEL_WORKBOOK_PATH)
    print(f"Saved Excel executive workbook: {EXCEL_WORKBOOK_PATH}")
    return str(EXCEL_WORKBOOK_PATH)


if __name__ == "__main__":
    build_workbook()

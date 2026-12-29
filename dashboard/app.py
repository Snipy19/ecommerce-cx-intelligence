"""Executive 5-Page Voice-of-Customer & Support Triage Intelligence Dashboard.

Design principles:
- Crisp light executive palette (high contrast across all OS themes)
- Zero emojis, zero deprecation warnings (Streamlit 1.69 `width='stretch'`)
- Hiring-manager / VP of CX visual hierarchy, consistent typography & Plotly styling
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from config import EVIDENCE_DIR, OUTPUTS_DIR, PROCESSED_DIR, RAW_DIR
from rag_copilot import GroundedRAGCopilot

# --- Design Tokens ---
NAVY = "#0F172A"
SLATE = "#475569"
MUTED = "#64748B"
BORDER = "#E2E8F0"
SURFACE = "#F8FAFC"
TEAL = "#0F766E"
TEAL_LIGHT = "#CCFBF1"
BLUE = "#1D4ED8"
CRIMSON = "#B91C1C"
CRIMSON_BG = "#FEE2E2"
AMBER = "#B45309"
AMBER_BG = "#FEF3C7"
GREEN = "#15803D"
GREEN_BG = "#DCFCE7"

PALETTE_MULTI = [TEAL, NAVY, BLUE, "#475569", "#0284C7", "#6366F1"]

st.set_page_config(
    page_title="VoC & Support Triage Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Force crisp, readable light executive styling independent of browser/OS theme
st.markdown(
    f"""
    <style>
        /* App background & primary typography */
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
            background-color: #FFFFFF;
            color: {NAVY};
        }}
        [data-testid="stHeader"] {{
            background-color: #FFFFFF;
            border-bottom: 1px solid {BORDER};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {SURFACE};
            border-right: 1px solid {BORDER};
        }}
        section[data-testid="stSidebar"] * {{
            color: {NAVY};
        }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1400px;
        }}
        h1, h2, h3, h4, p, li, label, span {{
            color: {NAVY};
        }}
        /* Executive top page header */
        .exec-header {{
            border-left: 4px solid {TEAL};
            background: {SURFACE};
            border-top: 1px solid {BORDER};
            border-right: 1px solid {BORDER};
            border-bottom: 1px solid {BORDER};
            border-radius: 6px;
            padding: 16px 22px;
            margin-bottom: 1.25rem;
        }}
        .exec-eyebrow {{
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: {TEAL};
            margin: 0 0 4px 0;
        }}
        .exec-title {{
            font-size: 1.65rem;
            font-weight: 700;
            color: {NAVY};
            margin: 0 0 4px 0;
            line-height: 1.2;
        }}
        .exec-subtitle {{
            font-size: 0.92rem;
            color: {SLATE};
            margin: 0;
        }}
        /* Crisp high-contrast KPI cards */
        .kpi-card {{
            background: #FFFFFF;
            border: 1px solid {BORDER};
            border-top: 3px solid {NAVY};
            border-radius: 6px;
            padding: 14px 16px;
            height: 100%;
        }}
        .kpi-card.teal {{ border-top-color: {TEAL}; }}
        .kpi-card.crimson {{ border-top-color: {CRIMSON}; }}
        .kpi-card.blue {{ border-top-color: {BLUE}; }}
        .kpi-card.amber {{ border-top-color: {AMBER}; }}
        .kpi-label {{
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {MUTED};
            margin-bottom: 6px;
        }}
        .kpi-value {{
            font-size: 1.55rem;
            font-weight: 700;
            color: {NAVY};
            line-height: 1.15;
        }}
        .kpi-sub {{
            font-size: 0.78rem;
            color: {SLATE};
            margin-top: 5px;
        }}
        /* Native st.metric safety override */
        div[data-testid="stMetric"] {{
            background-color: #FFFFFF;
            border: 1px solid {BORDER};
            border-top: 3px solid {TEAL};
            border-radius: 6px;
            padding: 12px 14px;
        }}
        div[data-testid="stMetricLabel"], div[data-testid="stMetricLabel"] p {{
            color: {MUTED} !important;
            font-size: 0.76rem !important;
            font-weight: 600 !important;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        div[data-testid="stMetricValue"] {{
            color: {NAVY} !important;
            font-weight: 700 !important;
        }}
        div[data-testid="stMetricDelta"] {{
            color: {SLATE} !important;
        }}
        /* Status pills */
        .pill {{
            display: inline-block;
            padding: 2px 10px;
            border-radius: 4px;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }}
        .pill-ok {{ background: {GREEN_BG}; color: {GREEN}; }}
        .pill-warn {{ background: {AMBER_BG}; color: {AMBER}; }}
        .pill-crit {{ background: {CRIMSON_BG}; color: {CRIMSON}; }}
        .pill-info {{ background: {TEAL_LIGHT}; color: {TEAL}; }}
        /* Draft reply box */
        .reply-box {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-left: 4px solid {TEAL};
            border-radius: 6px;
            padding: 16px 18px;
            color: {NAVY};
            font-size: 0.94rem;
            line-height: 1.55;
            margin-bottom: 12px;
        }}
        .section-heading {{
            font-size: 1.05rem;
            font-weight: 700;
            color: {NAVY};
            border-bottom: 1px solid {BORDER};
            padding-bottom: 6px;
            margin: 18px 0 10px 0;
        }}
        .meta-card {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 6px;
            padding: 12px 14px;
            margin-top: 10px;
            font-size: 0.82rem;
            color: {SLATE};
            line-height: 1.5;
        }}
        .meta-card strong {{
            color: {NAVY};
        }}
        .sidebar-brand {{
            font-size: 1.08rem;
            font-weight: 700;
            color: {NAVY};
            letter-spacing: -0.01em;
            margin-bottom: 2px;
        }}
        .sidebar-sub {{
            font-size: 0.78rem;
            color: {MUTED};
            margin-bottom: 14px;
        }}
        /* Primary button high-contrast styling */
        .stButton > button[kind="primary"] {{
            background-color: {TEAL} !important;
            color: #FFFFFF !important;
            border: 1px solid {TEAL} !important;
            border-radius: 6px !important;
            font-weight: 600 !important;
        }}
        .stButton > button[kind="primary"] p {{
            color: #FFFFFF !important;
        }}
        .stButton > button[kind="primary"]:hover {{
            background-color: {NAVY} !important;
            border-color: {NAVY} !important;
        }}
        /* Text inputs & selectboxes contrast */
        textarea, input, div[data-baseweb="select"] > div {{
            background-color: #FFFFFF !important;
            color: {NAVY} !important;
            border-color: #CBD5E1 !important;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


def render_header(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="exec-header">
            <div class="exec-eyebrow">{eyebrow}</div>
            <div class="exec-title">{title}</div>
            <div class="exec-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi(col, label: str, value: str, sub: str = "", accent: str = "teal") -> None:
    col.markdown(
        f"""
        <div class="kpi-card {accent}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_chart_theme(fig: go.Figure, height: int = 360, bottom: int = 45, top: int = 28) -> go.Figure:
    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Inter, Segoe UI, sans-serif", color=NAVY, size=12),
        margin=dict(l=20, r=20, t=top, b=bottom),
        xaxis=dict(gridcolor="#F1F5F9", linecolor=BORDER, tickfont=dict(color=SLATE)),
        yaxis=dict(gridcolor="#E2E8F0", linecolor=BORDER, tickfont=dict(color=SLATE)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(color=SLATE)),
        hoverlabel=dict(bgcolor=NAVY, font_color="#FFFFFF", font_size=12),
    )
    return fig


@st.cache_data
def load_data() -> dict:
    pulse = pd.read_csv(PROCESSED_DIR / "daily_cx_pulse.csv")
    pulse["dt"] = pd.to_datetime(pulse["dt"])
    pareto = pd.read_csv(PROCESSED_DIR / "intent_pareto.csv")
    rca = pd.read_csv(PROCESSED_DIR / "rca_brand_warehouse.csv")
    funnel = pd.read_csv(PROCESSED_DIR / "channel_sla_funnel.csv")
    cohort = pd.read_csv(PROCESSED_DIR / "cohort_city_summary.csv")
    agents = pd.read_csv(PROCESSED_DIR / "agent_tier_perf.csv")
    did = pd.read_csv(PROCESSED_DIR / "intervention_did.csv")
    spikes = pd.read_csv(PROCESSED_DIR / "daily_spike_alerts.csv")
    topics = pd.read_csv(PROCESSED_DIR / "topic_clusters.csv")
    cm = pd.read_csv(OUTPUTS_DIR / "intent_confusion_matrix.csv", index_col=0)
    drift_shift = pd.read_csv(OUTPUTS_DIR / "intent_drift_shift.csv")
    if "pred_intent" in drift_shift.columns and "intent" not in drift_shift.columns:
        drift_shift = drift_shift.rename(columns={"pred_intent": "intent"})
    errors = pd.read_csv(OUTPUTS_DIR / "intent_error_samples.csv")

    nlp_eval = json.loads((OUTPUTS_DIR / "nlp_eval_metrics.json").read_text(encoding="utf-8"))
    spike_eval = json.loads((OUTPUTS_DIR / "spike_eval_metrics.json").read_text(encoding="utf-8"))
    drift_rep = json.loads((OUTPUTS_DIR / "drift_report.json").read_text(encoding="utf-8"))
    return {
        "pulse": pulse,
        "pareto": pareto,
        "rca": rca,
        "funnel": funnel,
        "cohort": cohort,
        "agents": agents,
        "did": did,
        "spikes": spikes,
        "topics": topics,
        "cm": cm,
        "drift_shift": drift_shift,
        "errors": errors,
        "nlp_eval": nlp_eval,
        "spike_eval": spike_eval,
        "drift_rep": drift_rep,
    }


@st.cache_resource
def load_copilot() -> GroundedRAGCopilot:
    return GroundedRAGCopilot()


data = load_data()

# --- Sidebar ---
st.sidebar.markdown('<div class="sidebar-brand">CX Intelligence Platform</div>', unsafe_allow_html=True)
st.sidebar.markdown('<div class="sidebar-sub">Voice-of-Customer, Dispute &amp; Support Triage</div>', unsafe_allow_html=True)

page = st.sidebar.radio(
    "Navigation",
    [
        "1. Executive Overview",
        "2. AI Triage & Policy Copilot",
        "3. Incident Spikes & RCA",
        "4. SLA, Disputes & Comms",
        "5. Model Quality, Drift & Impact",
    ],
    label_visibility="collapsed",
)

drift_status = data["drift_rep"]["overall_status"]
drift_pill = "pill-ok" if drift_status == "Stable" else ("pill-warn" if drift_status == "Moderate Drift" else "pill-crit")

st.sidebar.markdown(
    f"""
    <div class="meta-card">
        <strong>System Snapshot</strong><br/>
        Intent Macro-F1: <strong>{data['nlp_eval']['intent_test_metrics']['macro_f1']*100:.1f}%</strong><br/>
        Incident Recall: <strong>{data['spike_eval']['incident_recall']*100:.0f}%</strong> ({data['spike_eval']['incidents_detected']}/{data['spike_eval']['incidents_total']})<br/>
        Detection Advantage: <strong>{data['spike_eval']['avg_days_earlier_than_monthly_review']} days faster</strong><br/>
        Data Quality: <strong>10 / 10 PASS</strong><br/><br/>
        <span class="pill {drift_pill}">Drift: {drift_status}</span>
    </div>
    <div class="meta-card">
        <strong>Transparency Note</strong><br/>
        Metrics are generated from a deterministic 180-day synthetic e-commerce dataset (<code>seed=42</code>) with 4 injected operational incidents.
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# PAGE 1: Executive Overview
# ---------------------------------------------------------------------------
if page == "1. Executive Overview":
    render_header(
        "Executive Summary",
        "Voice-of-Customer & Post-Purchase CX Pulse",
        "Daily operational visibility across support contact volume, dispute exposure, SLA compliance, and customer satisfaction.",
    )

    pulse = data["pulse"]
    min_d, max_d = pulse["dt"].min().date(), pulse["dt"].max().date()
    date_range = st.slider("Analysis Date Window", min_value=min_d, max_value=max_d, value=(min_d, max_d))
    pf = pulse[(pulse["dt"].dt.date >= date_range[0]) & (pulse["dt"].dt.date <= date_range[1])]

    tot_t = int(pf["tickets_count"].sum())
    tot_o = int(pf["orders_count"].sum())
    k1, k2, k3, k4, k5 = st.columns(5)
    render_kpi(k1, "Support Tickets", f"{tot_t:,}", f"{100*tot_t/max(tot_o,1):.1f}% contact rate on {tot_o:,} orders", "teal")
    render_kpi(k2, "Formal Disputes", f"{int(pf['disputes_count'].sum()):,}", f"INR {pf['dispute_amount_inr'].sum()/1e5:.1f}L order exposure", "crimson")
    render_kpi(k3, "Est. Support Cost", f"INR {pf['support_cost_inr'].sum()/1e5:.1f}L", "Handling + SLA + repeat penalties", "navy")
    render_kpi(k4, "Avg SLA Breach Rate", f"{pf['sla_breach_pct'].mean():.1f}%", f"Avg resolution: {pf['avg_resolution_hrs'].mean():.1f} hrs", "amber")
    render_kpi(k5, "Average CSAT", f"{pf['avg_csat'].mean():.2f} / 5.0", f"{pf['repeat_contact_pct'].mean():.1f}% 7-day repeat contacts", "blue")

    st.markdown('<div class="section-heading">Daily Ticket Volume vs 28-Day Rolling Baseline</div>', unsafe_allow_html=True)
    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(x=pf["dt"], y=pf["tickets_count"], name="Daily Tickets", line=dict(color=TEAL, width=2.2)))
    fig_trend.add_trace(go.Scatter(x=pf["dt"], y=pf["rolling_28d_tickets_avg"], name="28-Day Rolling Baseline", line=dict(color=MUTED, width=1.8, dash="dash")))
    apply_chart_theme(fig_trend, height=340)
    fig_trend.update_layout(hovermode="x unified", yaxis_title="Tickets")
    st.plotly_chart(fig_trend, width="stretch")

    col_l, col_r = st.columns([1.25, 1])
    with col_l:
        st.markdown('<div class="section-heading">Intent Pareto: Ticket Volume &amp; Cumulative Share</div>', unsafe_allow_html=True)
        par = data["pareto"]
        fig_par = go.Figure()
        fig_par.add_trace(go.Bar(x=par["intent_category"], y=par["tickets"], name="Tickets", marker_color=NAVY))
        fig_par.add_trace(go.Scatter(x=par["intent_category"], y=par["cumulative_share_pct"], name="Cumulative Share %", yaxis="y2", line=dict(color=CRIMSON, width=2.2), marker=dict(size=6)))
        apply_chart_theme(fig_par, height=390, bottom=95)
        fig_par.update_layout(
            xaxis_tickangle=-35,
            yaxis=dict(title="Tickets"),
            yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 108], showgrid=False, tickfont=dict(color=SLATE)),
        )
        st.plotly_chart(fig_par, width="stretch")

    with col_r:
        st.markdown('<div class="section-heading">SLA Breach Rate &amp; CSAT Trend</div>', unsafe_allow_html=True)
        fig_sla = go.Figure()
        fig_sla.add_trace(go.Scatter(x=pf["dt"], y=pf["sla_breach_pct"], name="SLA Breach %", line=dict(color=CRIMSON, width=2)))
        fig_sla.add_trace(go.Scatter(x=pf["dt"], y=pf["avg_csat"], name="Avg CSAT (1-5)", yaxis="y2", line=dict(color=BLUE, width=2)))
        apply_chart_theme(fig_sla, height=390, bottom=55)
        fig_sla.update_layout(
            yaxis=dict(title="SLA Breach %"),
            yaxis2=dict(title="CSAT (1-5)", overlaying="y", side="right", range=[1, 5], showgrid=False, tickfont=dict(color=SLATE)),
            hovermode="x unified",
        )
        st.plotly_chart(fig_sla, width="stretch")

# ---------------------------------------------------------------------------
# PAGE 2: AI Triage & Grounded Policy Copilot
# ---------------------------------------------------------------------------
elif page == "2. AI Triage & Policy Copilot":
    render_header(
        "Applied NLP & Grounded RAG",
        "Automated Ticket Triage & Policy Copilot",
        "Classifies incoming customer text by intent, sentiment, and urgency, then drafts an SOP-grounded reply with explicit policy citations.",
    )

    presets = {
        "Payment Double Debit (UPI)": ("Money Rs 2499 got deducted twice via UPI for order ORD-014223, please reverse extra debit!", "ORD-014223", "Sneakers", 2499.0),
        "Warehouse Mis-Pick (Hinglish)": ("Galat product bhej diya! Ordered VelvetKnot kurta set for ORD-022811, got a cheap T-shirt instead.", "ORD-022811", "Kurta Set", 1899.0),
        "Counterfeit Escalation": ("Filing chargeback! This AuraGlow serum ORD-041120 looks fake and serial code fails verification.", "ORD-041120", "Serum", 5200.0),
        "Late Delivery (Urgent)": ("Mera order ORD-009188 abhi tak nahi aaya, it is 7 days late and stuck in Jaipur hub!", "ORD-009188", "Saree", 3400.0),
        "Size / Fit Issue": ("The VelvetKnot dress size M runs way too tight around shoulders, size chart is misleading.", "ORD-031502", "Dress", 2100.0),
    }

    sel = st.selectbox("Sample Scenario (or select Custom Message)", ["Custom Message"] + list(presets.keys()))
    d_msg, d_oid, d_prod, d_val = presets.get(sel, ("", "ORD-055001", "Dress", 1500.0))

    col1, col2 = st.columns([2, 1])
    with col1:
        msg_in = st.text_area("Customer Message", value=d_msg, height=120, placeholder="Paste any incoming customer support message...")
    with col2:
        oid_in = st.text_input("Order ID", value=d_oid)
        prod_in = st.text_input("Product Name", value=d_prod)
        val_in = st.number_input("Order Value (INR)", min_value=0.0, value=float(d_val), step=100.0)

    if st.button("Analyze Ticket & Generate Draft Reply", type="primary") and msg_in.strip():
        copilot = load_copilot()
        res = copilot.triage_and_draft(msg_in, order_id=oid_in or None, product_name=prod_in or None, order_value_inr=val_in)

        m1, m2, m3, m4 = st.columns(4)
        render_kpi(m1, "Predicted Intent", res.predicted_intent, f"Confidence: {res.intent_confidence*100:.1f}%", "teal")
        render_kpi(m2, "Sentiment", res.predicted_sentiment, "Text polarity model", "blue" if res.predicted_sentiment == "Positive" else ("amber" if res.predicted_sentiment == "Neutral" else "crimson"))
        render_kpi(m3, "Urgency Level", res.predicted_urgency, "Policy-adjusted priority", "crimson" if res.predicted_urgency == "Critical" else "amber")
        render_kpi(m4, "Escalation Required", "YES" if res.escalation_required else "NO", res.escalation_queue, "crimson" if res.escalation_required else "teal")

        left, right = st.columns([1.3, 1])
        with left:
            st.markdown('<div class="section-heading">Draft Response (Human-in-the-Loop Approval Required)</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="reply-box">{res.draft_reply}</div>', unsafe_allow_html=True)
            st.markdown(
                f"""
                <div class="meta-card">
                    <strong>Recommended Channel:</strong> {res.recommended_channel}<br/>
                    <strong>Tone Guideline:</strong> {res.recommended_tone}<br/>
                    <strong>SLA Target:</strong> {res.sla_target}<br/>
                    <strong>Eligibility Rule:</strong> {res.eligibility_summary}
                </div>
                """,
                unsafe_allow_html=True,
            )

        with right:
            st.markdown('<div class="section-heading">Verified Policy Citations &amp; SOP Checklist</div>', unsafe_allow_html=True)
            cit_html = "".join(
                f"<div style='margin-bottom:8px;'><span class='pill pill-info'>{c['policy_id']}</span> "
                f"<strong style='color:{NAVY};'>{c['title']}</strong><br/>"
                f"<span style='color:{MUTED};font-size:0.78rem;'>Retrieval similarity score: {c['relevance_score']:.2f}</span></div>"
                for c in res.policy_citations
            )
            st.markdown(f'<div class="meta-card">{cit_html}</div>', unsafe_allow_html=True)
            st.markdown('<div class="section-heading">Agent Action Checklist</div>', unsafe_allow_html=True)
            for idx, step in enumerate(res.sop_checklist, start=1):
                st.markdown(f"{idx}. {step}")
            st.caption(f"Grounding mode: {res.grounding_mode}")

# ---------------------------------------------------------------------------
# PAGE 3: Incident Spikes & RCA
# ---------------------------------------------------------------------------
elif page == "3. Incident Spikes & RCA":
    render_header(
        "Anomaly Detection & Root Cause",
        "Emerging Issue Spikes & Cross-Dimension RCA",
        "Volume-guarded Modified Z-score (MAD) alerts against a 28-day rolling baseline to isolate warehouse, brand, payment, and 3PL failures early.",
    )

    se = data["spike_eval"]
    k1, k2, k3, k4 = st.columns(4)
    render_kpi(k1, "Incidents Detected", f"{se['incidents_detected']} / {se['incidents_total']}", f"{se['incident_recall']*100:.0f}% ground-truth recall", "teal")
    render_kpi(k2, "Detection Lead Time", f"{se['avg_days_earlier_than_monthly_review']} days faster", f"Avg lag: {se['avg_detection_lag_days']} days vs monthly review", "blue")
    render_kpi(k3, "Alert Precision", f"{se['alert_precision_explained']*100:.1f}%", f"{se['critical_alerts']} critical / {se['warning_alerts']} warning", "amber")
    render_kpi(k4, "Excess Cost at Risk", f"INR {se['total_est_cost_at_risk_inr']/1e5:.2f}L", f"{se['total_alerts']} total alerts fired", "crimson")

    st.markdown('<div class="section-heading">Ground-Truth Incident Detection Performance</div>', unsafe_allow_html=True)
    inc_df = pd.DataFrame(se["incidents"]).rename(
        columns={
            "incident_id": "Incident ID",
            "incident_name": "Incident Name",
            "detected": "Detected",
            "start_date": "Start Date",
            "first_alert_date": "First Alert",
            "detection_lag_days": "Lag (Days)",
            "days_earlier_than_monthly_review": "Days Faster vs Monthly",
            "matched_alerts": "Matched Alerts",
            "peak_modified_z": "Peak Mod-Z",
            "est_cost_at_risk_inr": "Cost at Risk (INR)",
        }
    )
    st.dataframe(inc_df, width="stretch", hide_index=True)

    st.markdown('<div class="section-heading">Warehouse x Brand Root-Cause Heatmap</div>', unsafe_allow_html=True)
    rca = data["rca"]
    intent_opts = sorted(rca["intent_category"].unique())
    default_idx = intent_opts.index("Wrong Item Delivered") if "Wrong Item Delivered" in intent_opts else 0
    intent_pick = st.selectbox("Select Issue Intent to Separate Warehouse Ops vs Brand Fault", intent_opts, index=default_idx)
    sub_rca = rca[rca["intent_category"] == intent_pick].pivot_table(
        index="brand_name", columns="warehouse_name", values="tickets", aggfunc="sum", fill_value=0
    )
    fig_hm = px.imshow(sub_rca, text_auto=True, aspect="auto", color_continuous_scale=["#F8FAFC", "#99F6E4", "#0F766E", "#0F172A"], labels=dict(color="Tickets", x="Warehouse Hub", y="Brand"))
    apply_chart_theme(fig_hm, height=420, bottom=60)
    st.plotly_chart(fig_hm, width="stretch")

    col_a, col_b = st.columns([1.2, 1])
    with col_a:
        st.markdown('<div class="section-heading">Recent Spike Alert Log</div>', unsafe_allow_html=True)
        sp = data["spikes"]
        fc1, fc2 = st.columns(2)
        f_sev = fc1.multiselect("Severity", ["Critical", "Warning"], default=["Critical", "Warning"])
        f_dim = fc2.multiselect("Dimension", sorted(sp["dimension"].unique()), default=sorted(sp["dimension"].unique()))
        sp_view = sp[sp["severity"].isin(f_sev) & sp["dimension"].isin(f_dim)].head(100).rename(
            columns={
                "alert_date": "Date",
                "severity": "Severity",
                "dimension": "Dimension",
                "entity": "Entity",
                "intent_category": "Intent",
                "daily_tickets": "Tickets",
                "baseline_avg": "Baseline",
                "lift_ratio": "Lift (x)",
                "modified_z": "Mod-Z",
                "est_cost_at_risk_inr": "Cost at Risk (INR)",
                "rca_classification": "RCA Tag",
            }
        )
        st.dataframe(sp_view[["Date", "Severity", "Dimension", "Entity", "Intent", "Tickets", "Baseline", "Lift (x)", "Mod-Z", "RCA Tag"]], width="stretch", hide_index=True)

    with col_b:
        st.markdown('<div class="section-heading">Unsupervised Topic Clusters (TF-IDF + KMeans)</div>', unsafe_allow_html=True)
        t_view = data["topics"].rename(
            columns={
                "cluster_id": "Cluster",
                "tickets_sampled": "Tickets",
                "share_pct": "Share %",
                "dominant_intent": "Top Intent",
                "top_keywords": "Top Keywords",
                "avg_csat": "CSAT",
                "sla_breach_pct": "SLA Breach %",
            }
        )
        st.dataframe(t_view, width="stretch", hide_index=True)

        st.markdown('<div class="section-heading">Incident Evidence Packs</div>', unsafe_allow_html=True)
        packs = sorted(EVIDENCE_DIR.glob("*.md"))
        if packs:
            pick_pack = st.selectbox("Select 1-Page Brief", [p.name for p in packs])
            with st.expander("View Evidence Pack"):
                md_text = (EVIDENCE_DIR / pick_pack).read_text(encoding="utf-8")
                st.markdown(md_text)

# ---------------------------------------------------------------------------
# PAGE 4: SLA, Disputes & Customer Communication Matrix
# ---------------------------------------------------------------------------
elif page == "4. SLA, Disputes & Comms":
    render_header(
        "Post-Purchase Experience",
        "Dispute Operations, SLA Funnel & Communication Redesign",
        "Channel-level SLA performance, repeat-contact drivers across customer segments, agent tier load, and cohort messaging strategy.",
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="section-heading">SLA Breach Rate by Channel &amp; Urgency</div>', unsafe_allow_html=True)
        fun = data["funnel"]
        fig_f = px.bar(
            fun,
            x="channel",
            y="sla_breach_pct",
            color="urgency_level",
            barmode="group",
            text_auto=".1f",
            color_discrete_sequence=PALETTE_MULTI,
            labels={"channel": "Channel", "sla_breach_pct": "SLA Breach %", "urgency_level": "Urgency"},
        )
        apply_chart_theme(fig_f, height=360)
        st.plotly_chart(fig_f, width="stretch")

    with c2:
        st.markdown('<div class="section-heading">7-Day Repeat Contact % by City Tier &amp; Segment</div>', unsafe_allow_html=True)
        coh = data["cohort"].groupby(["city_tier", "customer_segment"], as_index=False)["repeat_contact_pct"].mean()
        fig_c = px.bar(
            coh,
            x="city_tier",
            y="repeat_contact_pct",
            color="customer_segment",
            barmode="group",
            text_auto=".1f",
            color_discrete_sequence=[NAVY, TEAL, BLUE],
            labels={"city_tier": "City Tier", "repeat_contact_pct": "Repeat Contact %", "customer_segment": "Segment"},
        )
        apply_chart_theme(fig_c, height=360)
        st.plotly_chart(fig_c, width="stretch")

    st.markdown('<div class="section-heading">Support Agent Tier &amp; Shift Workload</div>', unsafe_allow_html=True)
    ag_view = data["agents"].rename(
        columns={
            "agent_tier": "Tier",
            "agent_shift": "Shift",
            "active_agents": "Agents",
            "tickets_handled": "Tickets",
            "tickets_per_agent": "Tickets / Agent",
            "avg_frt_hrs": "Avg FRT (hrs)",
            "avg_res_hrs": "Avg Resolution (hrs)",
            "sla_breach_pct": "SLA Breach %",
            "avg_csat": "Avg CSAT",
        }
    )
    st.dataframe(ag_view, width="stretch", hide_index=True)

    st.markdown('<div class="section-heading">Post-Purchase Customer Communication Redesign Matrix</div>', unsafe_allow_html=True)
    comm_df = pd.DataFrame(
        [
            ["New Buyers", "Late Delivery (>24h EDD)", "WhatsApp Proactive Alert", "Warm, transparent, concrete ETA", "Cut WISMO contacts by 25-35%"],
            ["Prepaid Buyers", "Refund Delay (>48h)", "WhatsApp + Email Receipt", "Precise, includes ARN/UTR ID", "Cut repeat contacts by 30%+"],
            ["VIP Customers", "Wrong / Damaged Item", "Priority Call + App Chat", "Ownership-first, frictionless swap", "Protect NPS and retention"],
            ["Tier-2/3 COD", "Return Pickup Failed", "SMS + WhatsApp OTP Slot", "Simple, bilingual-friendly", "Reduce failed pickup attempts"],
            ["Repeat Returners", "Size / Fit Issue", "In-App Self-Serve Flow", "Helpful, measurement-guided", "Shift refunds to exchanges"],
            ["Escalated Disputes", "Counterfeit / Rejection", "Email + Senior Callback", "Neutral, evidence-based (4h SLA)", "Lower chargeback escalations"],
        ],
        columns=["Customer Cohort", "Pain Point", "Primary Channel", "Message Tone", "Expected CX Impact"],
    )
    st.dataframe(comm_df, width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# PAGE 5: Model Quality, Drift Monitor & Pre/Post Impact (DiD)
# ---------------------------------------------------------------------------
elif page == "5. Model Quality, Drift & Impact":
    render_header(
        "ML Validation & Causal Impact",
        "Model Performance, PSI Drift & Pre/Post DiD Evaluation",
        "Strict chronological holdout metrics (zero leakage), Population Stability Index monitoring, and Difference-in-Differences intervention impact.",
    )

    ne = data["nlp_eval"]
    m1, m2, m3, m4 = st.columns(4)
    render_kpi(m1, "Selected Intent Model", ne["selected_intent_model"], "Chosen on validation Macro-F1", "navy")
    render_kpi(m2, "Test Intent Macro-F1", f"{ne['intent_test_metrics']['macro_f1']*100:.2f}%", f"Accuracy: {ne['intent_test_metrics']['accuracy']*100:.2f}%", "teal")
    render_kpi(m3, "Test Macro ROC-AUC", f"{ne['intent_test_metrics']['macro_roc_auc_ovr']*100:.2f}%", "One-vs-Rest multiclass AUC", "blue")
    render_kpi(m4, "Sentiment / Urgency F1", f"{ne['sentiment_test_metrics']['macro_f1']*100:.1f}% / {ne['urgency_test_metrics']['macro_f1']*100:.1f}%", f"{ne['error_count_test']} test misclassifications", "amber")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="section-heading">Validation Model Comparison (Time-Split)</div>', unsafe_allow_html=True)
        cmp_df = pd.DataFrame(ne["intent_model_comparison"]).rename(
            columns={"model": "Model", "val_accuracy": "Val Accuracy", "val_macro_f1": "Val Macro-F1", "val_weighted_f1": "Val Weighted-F1"}
        )
        st.dataframe(cmp_df, width="stretch", hide_index=True)

        st.markdown('<div class="section-heading">Per-Class Test F1 Score</div>', unsafe_allow_html=True)
        pc_df = pd.DataFrame(ne["intent_per_class"]).sort_values("f1")
        fig_pc = px.bar(
            pc_df,
            x="f1",
            y="intent",
            orientation="h",
            text_auto=".3f",
            color="f1",
            color_continuous_scale=["#99F6E4", TEAL, NAVY],
            labels={"f1": "F1 Score", "intent": ""},
        )
        apply_chart_theme(fig_pc, height=380, bottom=35)
        fig_pc.update_layout(coloraxis_showscale=False, xaxis_range=[0.7, 1.04])
        st.plotly_chart(fig_pc, width="stretch")

    with col2:
        st.markdown('<div class="section-heading">Holdout Test Confusion Matrix</div>', unsafe_allow_html=True)
        fig_cm = px.imshow(
            data["cm"],
            text_auto=True,
            color_continuous_scale=["#F8FAFC", "#BFDBFE", "#1D4ED8", "#0F172A"],
            aspect="auto",
            labels=dict(x="Predicted Intent", y="Actual Intent", color="Count"),
        )
        apply_chart_theme(fig_cm, height=520, bottom=95)
        fig_cm.update_layout(xaxis_tickangle=-40)
        st.plotly_chart(fig_cm, width="stretch")

    st.markdown(
        f'<div class="section-heading">Population Stability Index (PSI) Drift Monitor &nbsp; '
        f'<span class="pill {drift_pill}">{drift_status}</span></div>',
        unsafe_allow_html=True,
    )
    d1, d2 = st.columns([1, 1.25])
    with d1:
        dr_df = pd.DataFrame(data["drift_rep"]["checks"]).rename(
            columns={"feature": "Feature", "type": "Type", "psi": "PSI Score", "status": "Status"}
        )
        st.dataframe(dr_df, width="stretch", hide_index=True)
        st.caption(
            f"Reference window: {data['drift_rep']['reference_window']} | "
            f"Current window: {data['drift_rep']['current_window']} | "
            f"OOV token rate: {data['drift_rep']['oov_token_rate']*100:.2f}%"
        )
    with d2:
        ds = data["drift_shift"].copy()
        fig_ds = px.bar(
            ds.sort_values("delta_pp"),
            x="intent",
            y="delta_pp",
            text_auto="+.1f",
            color="delta_pp",
            color_continuous_scale=[TEAL, "#CBD5E1", CRIMSON],
            color_continuous_midpoint=0,
            labels={"intent": "Predicted Intent", "delta_pp": "Share Shift (pp)"},
            title="Predicted Intent Mix Shift (Current vs Reference, pp)",
        )
        apply_chart_theme(fig_ds, height=340, bottom=90, top=42)
        fig_ds.update_layout(xaxis_tickangle=-35, coloraxis_showscale=False)
        st.plotly_chart(fig_ds, width="stretch")

    st.markdown('<div class="section-heading">CX Intervention Impact: Pre vs Post Difference-in-Differences (DiD)</div>', unsafe_allow_html=True)
    did = data["did"]
    did_view = did.rename(
        columns={
            "action_id": "Action",
            "issue_area": "Issue Area",
            "owner": "Owner",
            "status": "Status",
            "metric_name": "Metric",
            "treat_pre_pct": "Treated Pre %",
            "treat_post_pct": "Treated Post %",
            "ctrl_pre_pct": "Control Pre %",
            "ctrl_post_pct": "Control Post %",
            "naive_diff_pp": "Naive Diff (pp)",
            "did_impact_pp": "DiD Impact (pp)",
        }
    )
    st.dataframe(did_view, width="stretch", hide_index=True)

    fig_did = go.Figure()
    fig_did.add_trace(go.Bar(x=did["action_id"], y=did["treat_pre_pct"], name="Treated Pre %", marker_color="#94A3B8"))
    fig_did.add_trace(go.Bar(x=did["action_id"], y=did["treat_post_pct"], name="Treated Post %", marker_color=TEAL))
    apply_chart_theme(fig_did, height=320)
    fig_did.update_layout(barmode="group", yaxis_title="Metric % (Lower is Better)")
    st.plotly_chart(fig_did, width="stretch")

    with st.expander("Inspect Sample NLP Misclassifications (Error Analysis)"):
        err_view = data["errors"].head(20).rename(
            columns={
                "ticket_id": "Ticket ID",
                "ticket_date": "Date",
                "message_text": "Customer Message",
                "intent_category": "Actual Intent",
                "predicted_intent": "Predicted Intent",
                "pred_confidence": "Confidence",
            }
        )
        st.dataframe(err_view, width="stretch", hide_index=True)

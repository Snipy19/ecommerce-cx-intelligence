"""5-Page Interactive Streamlit + Plotly CX Intelligence Dashboard.

Pages:
1. Executive CX Pulse
2. Live AI Triage & Grounded RAG Reply Copilot
3. Emerging Issue Spikes & RCA Drill-Down
4. Post-Purchase Disputes, SLA & Comm Matrix
5. Model Performance, Drift Monitor & Action Tracker (DiD)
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

st.set_page_config(
    page_title="VoC, Dispute & Support Triage AI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle clean executive styling
st.markdown(
    """
    <style>
        .block-container { padding-top: 1.4rem; padding-bottom: 1.5rem; }
        div[data-testid="stMetric"] {
            background-color: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 12px 16px;
        }
        .badge-crit { background:#fee2e2; color:#991b1b; padding:3px 10px; border-radius:999px; font-weight:600; font-size:0.85rem; }
        .badge-warn { background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:999px; font-weight:600; font-size:0.85rem; }
        .badge-ok   { background:#dcfce7; color:#166534; padding:3px 10px; border-radius:999px; font-weight:600; font-size:0.85rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_data():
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
    actions = pd.read_csv(RAW_DIR / "action_tracker.csv")
    cm = pd.read_csv(OUTPUTS_DIR / "intent_confusion_matrix.csv", index_col=0)
    drift_shift = pd.read_csv(OUTPUTS_DIR / "intent_drift_shift.csv")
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
        "actions": actions,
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

# Sidebar navigation
st.sidebar.title("🧭 CX Intelligence")
st.sidebar.caption("VoC, Dispute & Support Triage AI")
page = st.sidebar.radio(
    "Navigate",
    [
        "1. Executive CX Pulse",
        "2. Live AI Triage & RAG Copilot",
        "3. Emerging Spikes & RCA",
        "4. Disputes, SLA & Comms",
        "5. ML Perf, Drift & Impact (DiD)",
    ],
)
st.sidebar.divider()
st.sidebar.info(
    "**Data Note:** Simulated 180-day e-commerce dataset (`seed=42`) with 4 injected incidents for reproducible anomaly & causal testing."
)
st.sidebar.metric("Incident Recall", f"{data['spike_eval']['incident_recall']*100:.0f}%")
st.sidebar.metric("Intent Macro-F1 (Test)", f"{data['nlp_eval']['intent_test_metrics']['macro_f1']*100:.1f}%")
st.sidebar.metric("Drift Status", data["drift_rep"]["overall_status"])

# ---------------------------------------------------------------------------
# PAGE 1: Executive CX Pulse
# ---------------------------------------------------------------------------
if page == "1. Executive CX Pulse":
    st.title("Executive Voice-of-Customer Pulse")
    pulse = data["pulse"]
    min_d, max_d = pulse["dt"].min().date(), pulse["dt"].max().date()
    date_range = st.slider("Date window", min_value=min_d, max_value=max_d, value=(min_d, max_d))
    pf = pulse[(pulse["dt"].dt.date >= date_range[0]) & (pulse["dt"].dt.date <= date_range[1])]

    c1, c2, c3, c4, c5 = st.columns(5)
    tot_t = int(pf["tickets_count"].sum())
    tot_o = int(pf["orders_count"].sum())
    c1.metric("Support Tickets", f"{tot_t:,}", f"{100*tot_t/max(tot_o,1):.1f}% contact rate")
    c2.metric("Disputes", f"{int(pf['disputes_count'].sum()):,}", f"₹{pf['dispute_amount_inr'].sum()/1e5:.1f}L exposure")
    c3.metric("Support Cost", f"₹{pf['support_cost_inr'].sum()/1e5:.1f}L")
    c4.metric("SLA Breach %", f"{pf['sla_breach_pct'].mean():.1f}%")
    c5.metric("Avg CSAT", f"{pf['avg_csat'].mean():.2f} / 5")

    st.subheader("Daily Ticket Volume vs 28-Day Rolling Baseline")
    fig_trend = go.Figure()
    fig_trend.add_trace(go.Scatter(x=pf["dt"], y=pf["tickets_count"], name="Daily Tickets", line=dict(color="#0d9488", width=2)))
    fig_trend.add_trace(go.Scatter(x=pf["dt"], y=pf["rolling_28d_tickets_avg"], name="28d Rolling Baseline", line=dict(color="#64748b", width=2, dash="dash")))
    fig_trend.update_layout(height=360, margin=dict(l=20, r=20, t=20, b=20), hovermode="x unified", legend=dict(orientation="h", y=1.12))
    st.plotly_chart(fig_trend, use_container_width=True)

    col_l, col_r = st.columns([1.25, 1])
    with col_l:
        st.subheader("Intent Pareto — Tickets & Support Cost")
        par = data["pareto"]
        fig_par = go.Figure()
        fig_par.add_trace(go.Bar(x=par["intent_category"], y=par["tickets"], name="Tickets", marker_color="#0f172a"))
        fig_par.add_trace(go.Scatter(x=par["intent_category"], y=par["cumulative_share_pct"], name="Cumulative %", yaxis="y2", line=dict(color="#e11d48", width=2)))
        fig_par.update_layout(
            height=380,
            margin=dict(l=20, r=20, t=20, b=90),
            xaxis_tickangle=-35,
            yaxis=dict(title="Tickets"),
            yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 105]),
            legend=dict(orientation="h", y=1.12),
        )
        st.plotly_chart(fig_par, use_container_width=True)

    with col_r:
        st.subheader("SLA Breach % & CSAT Over Time")
        fig_sla = go.Figure()
        fig_sla.add_trace(go.Scatter(x=pf["dt"], y=pf["sla_breach_pct"], name="SLA Breach %", line=dict(color="#dc2626", width=2)))
        fig_sla.add_trace(go.Scatter(x=pf["dt"], y=pf["avg_csat"], name="Avg CSAT", yaxis="y2", line=dict(color="#2563eb", width=2)))
        fig_sla.update_layout(
            height=380,
            margin=dict(l=20, r=20, t=20, b=40),
            yaxis=dict(title="SLA Breach %"),
            yaxis2=dict(title="CSAT (1-5)", overlaying="y", side="right", range=[1, 5]),
            legend=dict(orientation="h", y=1.12),
        )
        st.plotly_chart(fig_sla, use_container_width=True)

# ---------------------------------------------------------------------------
# PAGE 2: Live AI Triage & Grounded RAG Copilot
# ---------------------------------------------------------------------------
elif page == "2. Live AI Triage & RAG Copilot":
    st.title("Live AI Ticket Triage & Grounded RAG Copilot")
    st.caption("Deterministic TF-IDF NLP classification + verified Support Policy KB retrieval (zero hallucination, offline-ready).")

    presets = {
        "Payment Double Debit (UPI)": ("Money Rs 2499 got deducted twice via UPI for order ORD-014223, please reverse extra debit!", "ORD-014223", "Sneakers", 2499.0),
        "Warehouse Mis-Pick (Hinglish)": ("Galat product bhej diya! Ordered VelvetKnot kurta set for ORD-022811, got a cheap T-shirt instead.", "ORD-022811", "Kurta Set", 1899.0),
        "Counterfeit Escalation": ("Filing chargeback! This AuraGlow serum ORD-041120 looks fake and serial code fails verification.", "ORD-041120", "Serum", 5200.0),
        "Late Delivery Wedding": ("Mera order ORD-009188 abhi tak nahi aaya, it is 7 days late and stuck in Jaipur hub!", "ORD-009188", "Saree", 3400.0),
        "Size / Fit Issue": ("The VelvetKnot dress size M runs way too tight around shoulders, size chart is misleading.", "ORD-031502", "Dress", 2100.0),
    }

    sel = st.selectbox("Load realistic preset (or type your own below):", ["Custom Message"] + list(presets.keys()))
    d_msg, d_oid, d_prod, d_val = presets.get(sel, ("", "ORD-055001", "Dress", 1500.0))

    col1, col2 = st.columns([2, 1])
    with col1:
        msg_in = st.text_area("Customer message:", value=d_msg, height=110, placeholder="Paste any support ticket message here...")
    with col2:
        oid_in = st.text_input("Order ID", value=d_oid)
        prod_in = st.text_input("Product", value=d_prod)
        val_in = st.number_input("Order Value (₹)", min_value=0.0, value=float(d_val), step=100.0)

    if st.button("🚀 Run AI Triage & Draft Reply", type="primary") and msg_in.strip():
        copilot = load_copilot()
        res = copilot.triage_and_draft(msg_in, order_id=oid_in or None, product_name=prod_in or None, order_value_inr=val_in)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Predicted Intent", res.predicted_intent, f"{res.intent_confidence*100:.1f}% confidence")
        m2.metric("Sentiment", res.predicted_sentiment)
        m3.metric("Urgency", res.predicted_urgency)
        m4.metric("Escalation", "YES" if res.escalation_required else "NO", res.escalation_queue)

        left, right = st.columns([1.3, 1])
        with left:
            st.subheader("Grounded Draft Reply (Human-in-the-Loop)")
            st.success(res.draft_reply)
            st.markdown(f"**Recommended Channel:** `{res.recommended_channel}` &nbsp;|&nbsp; **Tone:** *{res.recommended_tone}*")
            st.markdown(f"**SLA Target:** {res.sla_target}")
            st.markdown(f"**Eligibility:** {res.eligibility_summary}")

        with right:
            st.subheader("Verified Policy Citations & SOP Checklist")
            for cit in res.policy_citations:
                st.markdown(f"- **`{cit['policy_id']}` — {cit['title']}** (score: `{cit['relevance_score']:.2f}`)")
            st.markdown("**Agent Action Checklist:**")
            for step in res.sop_checklist:
                st.markdown(f"- [ ] {step}")
            st.caption(f"Mode: `{res.grounding_mode}`")

# ---------------------------------------------------------------------------
# PAGE 3: Emerging Spikes & RCA Drill-Down
# ---------------------------------------------------------------------------
elif page == "3. Emerging Spikes & RCA":
    st.title("Emerging-Issue Spike Detection & Root-Cause Analysis")
    se = data["spike_eval"]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Ground-Truth Incidents Caught", f"{se['incidents_detected']} / {se['incidents_total']}", f"{se['incident_recall']*100:.0f}% recall")
    k2.metric("Avg Detection Lag", f"{se['avg_detection_lag_days']} days", f"{se['avg_days_earlier_than_monthly_review']}d faster vs monthly")
    k3.metric("Total Alerts Fired", f"{se['total_alerts']}", f"{se['critical_alerts']} critical / {se['warning_alerts']} warning")
    k4.metric("Est. Excess Cost at Risk", f"₹{se['total_est_cost_at_risk_inr']/1e5:.2f}L")

    st.subheader("Ground-Truth Incident Detection Summary")
    inc_df = pd.DataFrame(se["incidents"])
    st.dataframe(inc_df, use_container_width=True, hide_index=True)

    st.subheader("Warehouse × Intent RCA Heatmap (Isolates Ops Fault vs Brand Fault)")
    rca = data["rca"]
    intent_pick = st.selectbox("Select Intent to inspect Warehouse × Brand matrix:", sorted(rca["intent_category"].unique()), index=sorted(rca["intent_category"].unique()).index("Wrong Item Delivered"))
    sub_rca = rca[rca["intent_category"] == intent_pick].pivot_table(index="brand_name", columns="warehouse_name", values="tickets", aggfunc="sum", fill_value=0)
    fig_hm = px.imshow(sub_rca, text_auto=True, aspect="auto", color_continuous_scale="YlOrRd", labels=dict(color="Tickets"))
    fig_hm.update_layout(height=420, margin=dict(l=20, r=20, t=20, b=20))
    st.plotly_chart(fig_hm, use_container_width=True)

    col_a, col_b = st.columns([1.2, 1])
    with col_a:
        st.subheader("Daily Spike Alert Log")
        sp = data["spikes"]
        f_sev = st.multiselect("Severity", ["Critical", "Warning"], default=["Critical", "Warning"])
        f_dim = st.multiselect("Dimension", sorted(sp["dimension"].unique()), default=sorted(sp["dimension"].unique()))
        st.dataframe(sp[sp["severity"].isin(f_sev) & sp["dimension"].isin(f_dim)].head(100), use_container_width=True, hide_index=True)
    with col_b:
        st.subheader("Unsupervised Topic Clusters (KMeans + TF-IDF)")
        st.dataframe(data["topics"], use_container_width=True, hide_index=True)

        st.subheader("1-Page Incident Evidence Packs")
        packs = sorted(EVIDENCE_DIR.glob("*.md"))
        if packs:
            pick_pack = st.selectbox("View Evidence Pack:", [p.name for p in packs])
            with st.expander("Open Evidence Pack", expanded=False):
                st.markdown((EVIDENCE_DIR / pick_pack).read_text(encoding="utf-8"))

# ---------------------------------------------------------------------------
# PAGE 4: Post-Purchase Disputes, SLA & Communication Matrix
# ---------------------------------------------------------------------------
elif page == "4. Disputes, SLA & Comms":
    st.title("Post-Purchase Disputes, SLA Funnel & Communication Redesign")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("SLA Breach % by Channel & Urgency")
        fun = data["funnel"]
        fig_f = px.bar(fun, x="channel", y="sla_breach_pct", color="urgency_level", barmode="group", text_auto=".1f", color_discrete_sequence=px.colors.qualitative.Set2)
        fig_f.update_layout(height=360, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig_f, use_container_width=True)
    with c2:
        st.subheader("7-Day Repeat Contact % by City Tier & Segment")
        coh = data["cohort"].groupby(["city_tier", "customer_segment"], as_index=False)["repeat_contact_pct"].mean()
        fig_c = px.bar(coh, x="city_tier", y="repeat_contact_pct", color="customer_segment", barmode="group", text_auto=".1f")
        fig_c.update_layout(height=360, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig_c, use_container_width=True)

    st.subheader("Agent Tier & Shift Workload")
    st.dataframe(data["agents"], use_container_width=True, hide_index=True)

    st.subheader("Charter 1: Customer Communication Redesign Matrix")
    comm_df = pd.DataFrame([
        ["New Buyers", "Late Delivery (>24h EDD)", "WhatsApp Proactive Alert", "Warm, reassuring, concrete ETA", "Cut WISMO tickets 25–35%"],
        ["Prepaid Buyers", "Refund Delay (>48h)", "WhatsApp + Email Receipt", "Transparent with ARN/UTR ID", "Cut repeat contacts 30%+"],
        ["VIP Customers", "Wrong / Damaged Item", "Priority Call + App Chat", "Ownership-first, zero-friction swap", "Protect NPS & retention"],
        ["Tier-2/3 COD", "Return Pickup Failed", "SMS + WhatsApp OTP Slot", "Simple, Hinglish-friendly", "Reduce failed pickups"],
        ["Repeat Returners", "Size / Fit Issue", "In-App Self-Serve Flow", "Helpful, measurement-guided", "Shift refunds → exchanges"],
        ["Escalated Disputes", "Counterfeit / Rejection", "Email + Senior Callback", "Neutral, evidence-based (4h SLA)", "Lower chargebacks"],
    ], columns=["Cohort", "Pain Point", "Channel", "Tone", "Expected Impact"])
    st.dataframe(comm_df, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# PAGE 5: Model Performance, Drift Monitor & Pre/Post Impact (DiD)
# ---------------------------------------------------------------------------
elif page == "5. ML Perf, Drift & Impact (DiD)":
    st.title("NLP Performance, Drift Monitoring & Causal Intervention Impact")

    ne = data["nlp_eval"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Winning Intent Model", ne["selected_intent_model"])
    m2.metric("Test Macro-F1", f"{ne['intent_test_metrics']['macro_f1']*100:.2f}%")
    m3.metric("Test Macro ROC-AUC", f"{ne['intent_test_metrics']['macro_roc_auc_ovr']*100:.2f}%")
    m4.metric("Sentiment / Urgency F1", f"{ne['sentiment_test_metrics']['macro_f1']*100:.1f}% / {ne['urgency_test_metrics']['macro_f1']*100:.1f}%")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Validation Model Comparison (Time-Split)")
        st.dataframe(pd.DataFrame(ne["intent_model_comparison"]), use_container_width=True, hide_index=True)
        st.subheader("Per-Class Test F1 Breakdown")
        pc_df = pd.DataFrame(ne["intent_per_class"])
        fig_pc = px.bar(pc_df.sort_values("f1"), x="f1", y="intent", orientation="h", text_auto=".3f", color="f1", color_continuous_scale="Teal")
        fig_pc.update_layout(height=360, margin=dict(l=20, r=20, t=20, b=20), showlegend=False)
        st.plotly_chart(fig_pc, use_container_width=True)
    with col2:
        st.subheader("Test Set Confusion Matrix")
        fig_cm = px.imshow(data["cm"], text_auto=True, color_continuous_scale="Blues", aspect="auto")
        fig_cm.update_layout(height=470, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig_cm, use_container_width=True)

    st.divider()
    st.subheader(f"Population Stability Index (PSI) Drift Monitor — Overall: {data['drift_rep']['overall_status']}")
    d1, d2 = st.columns([1, 1.2])
    with d1:
        st.dataframe(pd.DataFrame(data["drift_rep"]["checks"]), use_container_width=True, hide_index=True)
        st.caption(
            f"Reference: `{data['drift_rep']['reference_window']}` | Current: `{data['drift_rep']['current_window']}` | "
            f"OOV Token Rate: `{data['drift_rep']['oov_token_rate']*100:.2f}%`"
        )
    with d2:
        ds = data["drift_shift"]
        fig_ds = px.bar(ds, x="intent", y="delta_pp", text_auto="+.1f", color="delta_pp", color_continuous_scale="RdYlGn_r", title="Predicted Intent Share Shift (Current − Reference, pp)")
        fig_ds.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=80), xaxis_tickangle=-35)
        st.plotly_chart(fig_ds, use_container_width=True)

    st.divider()
    st.subheader("CX Intervention Impact — Pre vs Post Difference-in-Differences (DiD)")
    did = data["did"]
    st.dataframe(did, use_container_width=True, hide_index=True)
    fig_did = go.Figure()
    fig_did.add_trace(go.Bar(x=did["action_id"], y=did["treat_pre_pct"], name="Treated Pre %", marker_color="#94a3b8"))
    fig_did.add_trace(go.Bar(x=did["action_id"], y=did["treat_post_pct"], name="Treated Post %", marker_color="#0d9488"))
    fig_did.update_layout(barmode="group", height=320, margin=dict(l=20, r=20, t=20, b=20), yaxis_title="Metric % (Lower is Better)")
    st.plotly_chart(fig_did, use_container_width=True)

    with st.expander("Inspect Sample NLP Misclassifications (Error Analysis)"):
        st.dataframe(data["errors"].head(20), use_container_width=True, hide_index=True)

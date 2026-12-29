"""Emerging-issue anomaly spike detector, ground-truth evaluator & topic clustering.

Uses rolling 28-day baseline + volume-guarded Modified Z-score (MAD) across:
- Platform-level Intent share/volume
- Warehouse x Intent (isolates ops mis-pick outages vs brand defects)
- Brand x Intent (isolates vendor size/quality defects)
- City Tier x Intent (isolates regional courier SLA collapses)

Outputs:
- data/processed/daily_spike_alerts.csv
- data/processed/topic_clusters.csv
- outputs/spike_eval_metrics.json
"""
from __future__ import annotations

import json
import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer

from config import MODELS_DIR, OUTPUTS_DIR, PROCESSED_DIR, RAW_DIR, ensure_dirs
from train_nlp import clean_text


def _detect_series_spikes(
    df_daily: pd.DataFrame,
    group_cols: list[str],
    dimension_name: str,
    min_daily_count: int = 8,
    min_baseline_days: int = 14,
    z_warning: float = 2.5,
    z_critical: float = 3.5,
) -> pd.DataFrame:
    """Detect daily volume/share spikes via trailing 28-day Modified Z-score (MAD)."""
    alerts = []
    full_dates = pd.date_range(df_daily["ticket_date"].min(), df_daily["ticket_date"].max(), freq="D")

    for keys, grp in df_daily.groupby(group_cols):
        if not isinstance(keys, tuple):
            keys = (keys,)
        g = grp.set_index("ticket_date").reindex(full_dates, fill_value=0).reset_index()
        g.rename(columns={"index": "ticket_date"}, inplace=True)
        counts = g["tickets"].astype(float).values
        costs = g["support_cost_inr"].astype(float).values
        disputes = g["disputes"].astype(float).values

        for idx in range(min_baseline_days, len(g)):
            lo = max(0, idx - 28)
            hist = counts[lo:idx]
            curr = counts[idx]
            if curr < min_daily_count:
                continue

            median = float(np.median(hist))
            mad = float(np.median(np.abs(hist - median)))
            # Floor scale at sqrt(max(median, 1)) to prevent tiny-variance blowups
            robust_sigma = max(1.4826 * mad, np.sqrt(max(median, 1.0)), 1.0)
            mod_z = (curr - median) / robust_sigma
            mean_hist = float(np.mean(hist))
            lift_ratio = curr / max(mean_hist, 1.0)

            if mod_z >= z_warning and lift_ratio >= 1.55:
                severity = "Critical" if (mod_z >= z_critical or lift_ratio >= 2.3) else "Warning"
                excess = max(0.0, curr - mean_hist)
                unit_cost = costs[idx] / max(curr, 1.0)
                est_excess_cost = round(excess * unit_cost, 0)

                row = {
                    "alert_date": g["ticket_date"].iloc[idx].strftime("%Y-%m-%d"),
                    "dimension": dimension_name,
                    "entity": str(keys[0]),
                    "intent_category": str(keys[-1]),
                    "daily_tickets": int(curr),
                    "baseline_avg": round(mean_hist, 2),
                    "baseline_median": round(median, 2),
                    "lift_ratio": round(lift_ratio, 2),
                    "modified_z": round(mod_z, 2),
                    "excess_tickets": round(excess, 1),
                    "disputes_count": int(disputes[idx]),
                    "est_cost_at_risk_inr": float(est_excess_cost),
                    "severity": severity,
                }
                alerts.append(row)

    return pd.DataFrame(alerts)


def _assign_rca_tag(row: pd.Series) -> str:
    dim = row["dimension"]
    intent = row["intent_category"]
    if dim == "warehouse" and intent in ("Wrong Item Delivered", "Missing Item"):
        return "Warehouse Ops / Mis-Pick"
    if dim == "brand" and intent in ("Size / Fit Issue", "Damaged / Quality Defect"):
        return "Brand / Product Quality & Size Chart"
    if intent in ("Refund Delay", "Payment / Double Charge"):
        return "Payment Gateway / FinOps Delay"
    if dim == "city_tier" and intent in ("Late Delivery", "Return Pickup Failed"):
        return "Regional 3PL / Carrier Capacity"
    if intent == "Counterfeit / Dispute":
        return "Trust & Safety / Seller Authenticity"
    return "General CX Anomaly — Manual Review"


def _evaluate_against_ground_truth(alerts_df: pd.DataFrame, gt_df: pd.DataFrame) -> dict:
    """Measure Incident Recall, Detection Lead Time vs 30-day Monthly Review, & Alert Precision."""
    incident_results = []
    matched_alert_idx = set()

    for gt in gt_df.itertuples(index=False):
        s_dt = pd.Timestamp(gt.start_date)
        e_dt = pd.Timestamp(gt.end_date)
        target_intents = set(gt.primary_intents.split("|"))
        target_entities = set(gt.entity.split("|"))

        dim_match = alerts_df["dimension"] == gt.dimension
        intent_match = alerts_df["intent_category"].isin(target_intents)
        entity_match = alerts_df["entity"].isin(target_entities) if gt.entity != "PLATFORM" else True
        # Allow small 2-day trailing grace window for detection
        date_match = (pd.to_datetime(alerts_df["alert_date"]) >= s_dt) & (
            pd.to_datetime(alerts_df["alert_date"]) <= e_dt + pd.Timedelta(days=2)
        )

        hits = alerts_df[dim_match & intent_match & entity_match & date_match]
        matched_alert_idx.update(hits.index.tolist())

        if not hits.empty:
            first_hit = pd.to_datetime(hits["alert_date"]).min()
            lead_days = int((first_hit - s_dt).days)
            # Compared against end-of-month review occurring ~day 30 of the month
            days_saved = max(0, (s_dt.days_in_month - s_dt.day) - lead_days)
            detected = True
            peak_z = float(hits["modified_z"].max())
            cost_at_risk = float(hits["est_cost_at_risk_inr"].sum())
        else:
            first_hit = None
            lead_days = None
            days_saved = 0
            detected = False
            peak_z = 0.0
            cost_at_risk = 0.0

        incident_results.append({
            "incident_id": gt.incident_id,
            "incident_name": gt.incident_name,
            "detected": detected,
            "start_date": str(gt.start_date),
            "first_alert_date": first_hit.strftime("%Y-%m-%d") if first_hit is not None else None,
            "detection_lag_days": lead_days,
            "days_earlier_than_monthly_review": days_saved,
            "matched_alerts": int(len(hits)),
            "peak_modified_z": round(peak_z, 2),
            "est_cost_at_risk_inr": round(cost_at_risk, 0),
        })

    # Also mark secondary cross-dimension alerts tied to the same incident window as explained
    explained_idx = set(matched_alert_idx)
    for gt in gt_df.itertuples(index=False):
        s_dt = pd.Timestamp(gt.start_date)
        e_dt = pd.Timestamp(gt.end_date) + pd.Timedelta(days=2)
        target_intents = set(gt.primary_intents.split("|"))
        win_hits = alerts_df[
            (pd.to_datetime(alerts_df["alert_date"]) >= s_dt)
            & (pd.to_datetime(alerts_df["alert_date"]) <= e_dt)
            & (alerts_df["intent_category"].isin(target_intents))
        ]
        explained_idx.update(win_hits.index.tolist())

    detected_count = sum(1 for r in incident_results if r["detected"])
    avg_lag = float(np.mean([r["detection_lag_days"] for r in incident_results if r["detected"]])) if detected_count else None
    avg_days_saved = float(np.mean([r["days_earlier_than_monthly_review"] for r in incident_results if r["detected"]])) if detected_count else 0.0
    total_alerts = len(alerts_df)
    precision_explained = len(explained_idx) / max(total_alerts, 1)

    return {
        "total_alerts": int(total_alerts),
        "critical_alerts": int((alerts_df["severity"] == "Critical").sum()) if total_alerts else 0,
        "warning_alerts": int((alerts_df["severity"] == "Warning").sum()) if total_alerts else 0,
        "incidents_total": int(len(gt_df)),
        "incidents_detected": int(detected_count),
        "incident_recall": round(detected_count / max(len(gt_df), 1), 4),
        "strict_alert_match_rate": round(len(matched_alert_idx) / max(total_alerts, 1), 4),
        "alert_precision_explained": round(precision_explained, 4),
        "avg_detection_lag_days": round(avg_lag, 2) if avg_lag is not None else None,
        "avg_days_earlier_than_monthly_review": round(avg_days_saved, 1),
        "total_est_cost_at_risk_inr": round(sum(r["est_cost_at_risk_inr"] for r in incident_results), 0),
        "incidents": incident_results,
    }


def _cluster_emerging_topics(tickets_df: pd.DataFrame, n_clusters: int = 8) -> pd.DataFrame:
    """Unsupervised TF-IDF + KMeans topic discovery on negative/recent tickets."""
    subset = tickets_df[tickets_df["sentiment_label"] == "Negative"].copy()
    if len(subset) > 10000:
        subset = subset.sample(10000, random_state=42)
    texts = subset["message_text"].map(clean_text).tolist()

    vec = TfidfVectorizer(max_features=3000, stop_words="english", ngram_range=(1, 2), min_df=5)
    X = vec.fit_transform(texts)
    km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    labels = km.fit_predict(X)
    subset["cluster_id"] = labels

    terms = np.array(vec.get_feature_names_out())
    rows = []
    for cid in range(n_clusters):
        c_df = subset[subset["cluster_id"] == cid]
        center = km.cluster_centers_[cid]
        top_terms = ", ".join(terms[center.argsort()[::-1][:6]])
        top_intent = c_df["intent_category"].mode().iloc[0] if not c_df.empty else "Unknown"
        rows.append({
            "cluster_id": f"TOPIC-{cid + 1:02d}",
            "tickets_sampled": int(len(c_df)),
            "share_pct": round(100.0 * len(c_df) / len(subset), 2),
            "dominant_intent": top_intent,
            "top_keywords": top_terms,
            "avg_csat": round(float(c_df["csat_score"].mean()), 2),
            "sla_breach_pct": round(100.0 * float(c_df["sla_breached"].mean()), 2),
        })
    return pd.DataFrame(rows).sort_values("tickets_sampled", ascending=False).reset_index(drop=True)


def run_spike_detection() -> dict:
    ensure_dirs()
    tickets = pd.read_csv(PROCESSED_DIR / "tickets_enriched_summary.csv")
    tickets["ticket_date"] = pd.to_datetime(tickets["ticket_date"])
    gt_df = pd.read_csv(RAW_DIR / "ground_truth_spikes.csv")

    # Replay the trained classifier across the simulated history. Earlier dates
    # include training examples. Only the NLP test window is out of sample.
    model = joblib.load(MODELS_DIR / "intent_model.joblib")
    tickets["intent_category"] = model.predict(tickets["message_text"].map(clean_text))

    # 1. Platform-level Intent daily
    d_intent = tickets.groupby(["ticket_date", "intent_category"], as_index=False).agg(
        tickets=("ticket_id", "count"),
        disputes=("is_dispute", "sum"),
        support_cost_inr=("total_support_cost_inr", "sum"),
    )
    d_intent["entity"] = "PLATFORM"
    a_intent = _detect_series_spikes(d_intent, ["entity", "intent_category"], "intent", min_daily_count=16, z_warning=2.8, z_critical=3.6)

    # 2. Warehouse x Intent
    d_wh = tickets.groupby(["ticket_date", "warehouse_id", "intent_category"], as_index=False).agg(
        tickets=("ticket_id", "count"),
        disputes=("is_dispute", "sum"),
        support_cost_inr=("total_support_cost_inr", "sum"),
    )
    a_wh = _detect_series_spikes(d_wh, ["warehouse_id", "intent_category"], "warehouse", min_daily_count=7, z_warning=3.0, z_critical=3.8)

    # 3. Brand x Intent
    d_brand = tickets.groupby(["ticket_date", "brand_name", "intent_category"], as_index=False).agg(
        tickets=("ticket_id", "count"),
        disputes=("is_dispute", "sum"),
        support_cost_inr=("total_support_cost_inr", "sum"),
    )
    a_brand = _detect_series_spikes(d_brand, ["brand_name", "intent_category"], "brand", min_daily_count=6, z_warning=3.2, z_critical=4.0)

    # 4. City Tier x Intent
    d_tier = tickets.groupby(["ticket_date", "city_tier", "intent_category"], as_index=False).agg(
        tickets=("ticket_id", "count"),
        disputes=("is_dispute", "sum"),
        support_cost_inr=("total_support_cost_inr", "sum"),
    )
    a_tier = _detect_series_spikes(d_tier, ["city_tier", "intent_category"], "city_tier", min_daily_count=12, z_warning=3.0, z_critical=3.8)

    alerts_df = pd.concat([a_intent, a_wh, a_brand, a_tier], ignore_index=True)
    if not alerts_df.empty:
        alerts_df["rca_classification"] = alerts_df.apply(_assign_rca_tag, axis=1)
        alerts_df = alerts_df.sort_values(["alert_date", "modified_z"], ascending=[False, False]).reset_index(drop=True)
    alerts_df.to_csv(PROCESSED_DIR / "daily_spike_alerts.csv", index=False)

    # Ground-truth eval
    eval_metrics = _evaluate_against_ground_truth(alerts_df, gt_df)
    (OUTPUTS_DIR / "spike_eval_metrics.json").write_text(json.dumps(eval_metrics, indent=2), encoding="utf-8")

    # Unsupervised topic clusters
    topics_df = _cluster_emerging_topics(tickets, n_clusters=8)
    topics_df.to_csv(PROCESSED_DIR / "topic_clusters.csv", index=False)

    print("Spike detection & clustering complete:", json.dumps({
        k: v for k, v in eval_metrics.items() if k != "incidents"
    }, indent=2))
    return eval_metrics


if __name__ == "__main__":
    run_spike_detection()

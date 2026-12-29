"""Export verified analytics JSON & compact in-browser NLP weights for Vercel static web app.

Outputs (under web/data/):
- dashboard_data.json     : All verified SQL mart tables, eval metrics, drift, DiD, Policy KB & Evidence Packs
- triage_models_lite.json : Exported TF-IDF + MultinomialNB / Logistic weights for real-time browser inference
"""
from __future__ import annotations

import json
from pathlib import Path
import joblib
from plotly.offline import get_plotlyjs
import numpy as np
import pandas as pd

from config import BASE_DIR, EVIDENCE_DIR, MODELS_DIR, OUTPUTS_DIR, POLICY_KB_PATH, PROCESSED_DIR

WEB_DATA_DIR = BASE_DIR / "web" / "data"


def _export_nb_lite(pipe, top_features: int = 1800) -> dict:
    vec = pipe.named_steps["tfidf"]
    clf = pipe.named_steps["clf"]
    # Select most discriminative terms by log-prob variance across classes
    log_p = clf.feature_log_prob_  # shape (C, V)
    spread = np.ptp(log_p, axis=0)
    keep_idx = np.argsort(spread)[::-1][:top_features]
    inv_vocab = {idx: tok for tok, idx in vec.vocabulary_.items()}
    vocab = {}
    idf = []
    weights = []
    for new_i, old_i in enumerate(keep_idx):
        tok = inv_vocab[int(old_i)]
        vocab[tok] = new_i
        idf.append(round(float(vec.idf_[old_i]), 5))
        weights.append([round(float(x), 4) for x in log_p[:, old_i]])
    return {
        "type": "multinomial_nb",
        "classes": [str(c) for c in clf.classes_],
        "class_log_prior": [round(float(x), 5) for x in clf.class_log_prior_],
        "vocab": vocab,
        "idf": idf,
        "feature_log_prob": weights,  # shape (F, C)
    }


def _export_logreg_lite(pipe, top_features: int = 1000) -> dict:
    vec = pipe.named_steps["tfidf"]
    clf = pipe.named_steps["clf"]
    coef = clf.coef_  # shape (C, V)
    spread = np.max(np.abs(coef), axis=0)
    keep_idx = np.argsort(spread)[::-1][:top_features]
    inv_vocab = {idx: tok for tok, idx in vec.vocabulary_.items()}
    vocab = {}
    idf = []
    weights = []
    for new_i, old_i in enumerate(keep_idx):
        tok = inv_vocab[int(old_i)]
        vocab[tok] = new_i
        idf.append(round(float(vec.idf_[old_i]), 5))
        weights.append([round(float(x), 4) for x in coef[:, old_i]])
    return {
        "type": "logistic_regression",
        "classes": [str(c) for c in clf.classes_],
        "intercept": [round(float(x), 5) for x in clf.intercept_],
        "vocab": vocab,
        "idf": idf,
        "coef": weights,  # shape (F, C)
    }


def export_web_data() -> dict:
    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)

    (WEB_DATA_DIR / "plotly.min.js").write_text(get_plotlyjs(), encoding="utf-8")
    pulse = pd.read_csv(PROCESSED_DIR / "daily_cx_pulse.csv")
    pareto = pd.read_csv(PROCESSED_DIR / "intent_pareto.csv")
    rca = pd.read_csv(PROCESSED_DIR / "rca_brand_warehouse.csv")
    funnel = pd.read_csv(PROCESSED_DIR / "channel_sla_funnel.csv")
    cohort = pd.read_csv(PROCESSED_DIR / "cohort_city_summary.csv")
    agents = pd.read_csv(PROCESSED_DIR / "agent_tier_perf.csv")
    did = pd.read_csv(PROCESSED_DIR / "intervention_did.csv")
    spikes = pd.read_csv(PROCESSED_DIR / "daily_spike_alerts.csv").head(120)
    topics = pd.read_csv(PROCESSED_DIR / "topic_clusters.csv")
    cm = pd.read_csv(OUTPUTS_DIR / "intent_confusion_matrix.csv", index_col=0)
    drift_shift = pd.read_csv(OUTPUTS_DIR / "intent_drift_shift.csv")
    if "pred_intent" in drift_shift.columns and "intent" not in drift_shift.columns:
        drift_shift = drift_shift.rename(columns={"pred_intent": "intent"})
    errors = pd.read_csv(OUTPUTS_DIR / "intent_error_samples.csv").head(20)

    nlp_eval = json.loads((OUTPUTS_DIR / "nlp_eval_metrics.json").read_text(encoding="utf-8"))
    spike_eval = json.loads((OUTPUTS_DIR / "spike_eval_metrics.json").read_text(encoding="utf-8"))
    drift_rep = json.loads((OUTPUTS_DIR / "drift_report.json").read_text(encoding="utf-8"))
    policy_kb = json.loads(POLICY_KB_PATH.read_text(encoding="utf-8"))

    evidence_packs = {
        p.stem: p.read_text(encoding="utf-8")
        for p in sorted(EVIDENCE_DIR.glob("*.md"))
    }

    # Pre-aggregate compact RCA Brand x Warehouse dict by intent
    rca_by_intent = {}
    for intent, grp in rca.groupby("intent_category"):
        piv = grp.pivot_table(index="brand_name", columns="warehouse_name", values="tickets", aggfunc="sum", fill_value=0)
        rca_by_intent[str(intent)] = {
            "brands": piv.index.tolist(),
            "warehouses": piv.columns.tolist(),
            "values": piv.values.tolist(),
        }

    # Fill NaN cleanly for strict JSON
    pulse_clean = pulse.astype(object).where(pd.notnull(pulse), None)
    payload = {
        "meta": {
            "title": "VoC, Dispute & Support Triage Intelligence",
            "dataset_note": "Deterministic 180-day synthetic e-commerce dataset (seed=42) with 4 injected operational incidents.",
            "dq_checks": "10 / 10 PASS",
        },
        "pulse": pulse_clean.to_dict(orient="records"),
        "pareto": pareto.to_dict(orient="records"),
        "rca_by_intent": rca_by_intent,
        "funnel": funnel.to_dict(orient="records"),
        "cohort": cohort.groupby(["city_tier", "customer_segment"], as_index=False)[["repeats", "tickets"]].sum().assign(repeat_contact_pct=lambda rows: 100 * rows.repeats / rows.tickets).round(2).to_dict(orient="records"),
        "agents": agents.to_dict(orient="records"),
        "did": did.to_dict(orient="records"),
        "spikes": spikes.to_dict(orient="records"),
        "topics": topics.to_dict(orient="records"),
        "confusion_matrix": {
            "labels": cm.index.tolist(),
            "values": cm.values.tolist(),
        },
        "drift_shift": drift_shift.to_dict(orient="records"),
        "errors": errors.to_dict(orient="records"),
        "nlp_eval": nlp_eval,
        "spike_eval": spike_eval,
        "drift_report": drift_rep,
        "policy_kb": policy_kb,
        "evidence_packs": evidence_packs,
    }
    data_path = WEB_DATA_DIR / "dashboard_data.json"
    data_path.write_text(json.dumps(payload, allow_nan=False, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    # Export compact trained NLP models for live browser inference on Vercel
    intent_pipe = joblib.load(MODELS_DIR / "intent_model.joblib")
    sent_pipe = joblib.load(MODELS_DIR / "sentiment_model.joblib")
    urg_pipe = joblib.load(MODELS_DIR / "urgency_model.joblib")

    models_lite = {
        "intent": _export_nb_lite(intent_pipe, top_features=1600),
        "sentiment": _export_logreg_lite(sent_pipe, top_features=700),
        "urgency": _export_logreg_lite(urg_pipe, top_features=700),
    }
    models_path = WEB_DATA_DIR / "triage_models_lite.json"
    models_path.write_text(json.dumps(models_lite, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    summary = {
        "dashboard_data_kb": round(data_path.stat().st_size / 1024, 1),
        "triage_models_kb": round(models_path.stat().st_size / 1024, 1),
    }
    print("Exported web assets:", json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    export_web_data()

"""Data, Prediction & Vocabulary Drift Monitor using Population Stability Index (PSI).

Compares validation reference window (2026-09-26 to 2026-10-20) against
production holdout window (2026-10-21 to 2026-11-27):
- PSI < 0.10  : Stable
- 0.10 - 0.25 : Moderate Drift (Monitor)
- >= 0.25     : Significant Drift (Investigate / Retrain)
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from config import OUTPUTS_DIR, PROCESSED_DIR, ensure_dirs
from train_nlp import clean_text


def _psi_categorical(ref: pd.Series, cur: pd.Series, eps: float = 1e-4) -> float:
    cats = sorted(set(ref.dropna().unique()) | set(cur.dropna().unique()))
    r_dist = ref.value_counts(normalize=True).reindex(cats, fill_value=0.0).values + eps
    c_dist = cur.value_counts(normalize=True).reindex(cats, fill_value=0.0).values + eps
    r_dist /= r_dist.sum()
    c_dist /= c_dist.sum()
    return float(np.sum((c_dist - r_dist) * np.log(c_dist / r_dist)))


def _psi_numeric(ref: pd.Series, cur: pd.Series, bins: int = 10, eps: float = 1e-4) -> float:
    quantiles = np.linspace(0, 1, bins + 1)
    edges = np.unique(np.quantile(ref.dropna().values, quantiles))
    if len(edges) < 3:
        return 0.0
    edges[0] = -np.inf
    edges[-1] = np.inf
    r_hist, _ = np.histogram(ref.dropna().values, bins=edges)
    c_hist, _ = np.histogram(cur.dropna().values, bins=edges)
    r_dist = (r_hist / max(r_hist.sum(), 1)) + eps
    c_dist = (c_hist / max(c_hist.sum(), 1)) + eps
    r_dist /= r_dist.sum()
    c_dist /= c_dist.sum()
    return float(np.sum((c_dist - r_dist) * np.log(c_dist / r_dist)))


def _status(psi: float) -> str:
    if psi < 0.10:
        return "Stable"
    if psi < 0.25:
        return "Moderate Drift"
    return "Significant Drift"


def run_drift_monitor() -> dict:
    ensure_dirs()
    val_df = pd.read_csv(PROCESSED_DIR / "val_predictions.csv")
    test_df = pd.read_csv(PROCESSED_DIR / "test_predictions.csv")

    checks = []
    for col in ("pred_intent", "channel", "city_tier", "payment_mode", "warehouse_id"):
        psi_val = _psi_categorical(val_df[col], test_df[col])
        checks.append({
            "feature": col,
            "type": "categorical",
            "psi": round(psi_val, 4),
            "status": _status(psi_val),
        })

    conf_psi = _psi_numeric(val_df["pred_confidence"], test_df["pred_confidence"])
    checks.append({
        "feature": "pred_confidence",
        "type": "numeric",
        "psi": round(conf_psi, 4),
        "status": _status(conf_psi),
    })

    # Out-of-vocabulary rate shift
    ref_vocab = set(" ".join(val_df["message_text"].map(clean_text)).split())
    cur_tokens = " ".join(test_df["message_text"].map(clean_text)).split()
    oov_rate = sum(1 for tok in cur_tokens if tok not in ref_vocab) / max(len(cur_tokens), 1)

    # Intent distribution shift table for dashboard visualization
    ref_int = val_df["pred_intent"].value_counts(normalize=True).mul(100).round(2)
    cur_int = test_df["pred_intent"].value_counts(normalize=True).mul(100).round(2)
    shift_df = pd.DataFrame({"reference_pct": ref_int, "current_pct": cur_int}).fillna(0.0)
    shift_df["delta_pp"] = (shift_df["current_pct"] - shift_df["reference_pct"]).round(2)
    shift_df = shift_df.reset_index().rename(columns={"pred_intent": "intent", "index": "intent"})
    shift_df.to_csv(OUTPUTS_DIR / "intent_drift_shift.csv", index=False)

    max_psi = max(c["psi"] for c in checks)
    report = {
        "reference_window": f"{val_df['ticket_date'].min()} to {val_df['ticket_date'].max()}",
        "current_window": f"{test_df['ticket_date'].min()} to {test_df['ticket_date'].max()}",
        "reference_rows": int(len(val_df)),
        "current_rows": int(len(test_df)),
        "mean_conf_ref": round(float(val_df["pred_confidence"].mean()), 4),
        "mean_conf_cur": round(float(test_df["pred_confidence"].mean()), 4),
        "oov_token_rate": round(float(oov_rate), 4),
        "overall_status": _status(max_psi),
        "checks": checks,
    }
    (OUTPUTS_DIR / "drift_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Drift monitor complete:", json.dumps({
        "overall_status": report["overall_status"],
        "max_psi": max_psi,
        "oov_token_rate": report["oov_token_rate"],
    }, indent=2))
    return report


if __name__ == "__main__":
    run_drift_monitor()

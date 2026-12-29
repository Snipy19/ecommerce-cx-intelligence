"""Train & evaluate NLP classifiers for Intent, Sentiment, and Urgency.

Uses a STRICT chronological train/val/test split (zero data leakage):
- Train: <= 2026-09-25
- Val:   2026-09-26 to 2026-10-20 (model selection)
- Test:  >= 2026-10-21 (final unbiased holdout evaluation)

Artifacts written to outputs/models/ and outputs/nlp_eval_metrics.json.
"""
from __future__ import annotations

import json
import re
import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from config import (
    INTENTS,
    MODELS_DIR,
    OUTPUTS_DIR,
    PROCESSED_DIR,
    RAW_DIR,
    TRAIN_END_DATE,
    VAL_END_DATE,
    ensure_dirs,
)


def clean_text(text: str) -> str:
    """Normalize order IDs, amounts, and punctuation while keeping strong domain tokens."""
    t = str(text).lower()
    t = re.sub(r"ord-\d+", " orderid ", t)
    t = re.sub(r"\brs\.?\s*\d+\b", " rsamt ", t)
    t = re.sub(r"\b\d{4,}\b", " numtok ", t)
    t = re.sub(r"[^a-z0-9\s']", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _build_candidate_pipelines() -> dict[str, Pipeline]:
    vec_kwargs = dict(ngram_range=(1, 2), min_df=2, max_features=12000, sublinear_tf=True)
    return {
        "MultinomialNB": Pipeline([
            ("tfidf", TfidfVectorizer(**vec_kwargs)),
            ("clf", MultinomialNB(alpha=0.25)),
        ]),
        "LogisticRegression": Pipeline([
            ("tfidf", TfidfVectorizer(**vec_kwargs)),
            ("clf", LogisticRegression(C=3.0, max_iter=1000, class_weight="balanced", random_state=42)),
        ]),
        "CalibratedLinearSVC": Pipeline([
            ("tfidf", TfidfVectorizer(**vec_kwargs)),
            ("clf", CalibratedClassifierCV(LinearSVC(C=1.0, class_weight="balanced", random_state=42), cv=3)),
        ]),
    }


def train_and_evaluate() -> dict:
    ensure_dirs()
    df = pd.read_csv(RAW_DIR / "fact_tickets.csv")
    df["ticket_date"] = pd.to_datetime(df["ticket_date"])
    df["text_clean"] = df["message_text"].map(clean_text)

    train_df = df[df["ticket_date"] <= pd.Timestamp(TRAIN_END_DATE)].copy()
    val_df = df[(df["ticket_date"] > pd.Timestamp(TRAIN_END_DATE)) & (df["ticket_date"] <= pd.Timestamp(VAL_END_DATE))].copy()
    test_df = df[df["ticket_date"] > pd.Timestamp(VAL_END_DATE)].copy()

    # Combine train+val for final refit of winning model? Keep strict val selection -> evaluate on test
    X_train, y_train = train_df["text_clean"], train_df["intent_category"]
    X_val, y_val = val_df["text_clean"], val_df["intent_category"]
    X_test, y_test = test_df["text_clean"], test_df["intent_category"]

    # 1. Compare 3 Intent models on validation split
    candidates = _build_candidate_pipelines()
    comparison = []
    fitted = {}
    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        val_pred = pipe.predict(X_val)
        val_acc = float(accuracy_score(y_val, val_pred))
        val_macro = float(f1_score(y_val, val_pred, average="macro"))
        val_weighted = float(f1_score(y_val, val_pred, average="weighted"))
        comparison.append({
            "model": name,
            "val_accuracy": round(val_acc, 4),
            "val_macro_f1": round(val_macro, 4),
            "val_weighted_f1": round(val_weighted, 4),
        })
        fitted[name] = pipe

    comparison = sorted(comparison, key=lambda x: x["val_macro_f1"], reverse=True)
    best_name = comparison[0]["model"]
    best_intent_model = fitted[best_name]

    # Evaluate selected intent model on strictly future TEST split
    test_pred = best_intent_model.predict(X_test)
    test_proba = best_intent_model.predict_proba(X_test)
    intent_classes = list(best_intent_model.classes_)

    test_acc = float(accuracy_score(y_test, test_pred))
    test_macro = float(f1_score(y_test, test_pred, average="macro"))
    test_weighted = float(f1_score(y_test, test_pred, average="weighted"))
    test_roc_ovr = float(roc_auc_score(y_test, test_proba, multi_class="ovr", average="macro"))

    cls_report = classification_report(y_test, test_pred, output_dict=True, zero_division=0)
    per_class = [
        {
            "intent": cls,
            "precision": round(float(cls_report[cls]["precision"]), 4),
            "recall": round(float(cls_report[cls]["recall"]), 4),
            "f1": round(float(cls_report[cls]["f1-score"]), 4),
            "support": int(cls_report[cls]["support"]),
        }
        for cls in sorted(intent_classes)
        if cls in cls_report
    ]

    cm = confusion_matrix(y_test, test_pred, labels=INTENTS)
    cm_df = pd.DataFrame(cm, index=INTENTS, columns=INTENTS)
    cm_df.to_csv(OUTPUTS_DIR / "intent_confusion_matrix.csv")

    # Save sample misclassified tickets for qualitative error analysis
    err_mask = test_pred != y_test.values
    err_df = test_df.loc[err_mask, ["ticket_id", "ticket_date", "message_text", "intent_category"]].copy()
    err_df["predicted_intent"] = test_pred[err_mask]
    err_df["pred_confidence"] = np.round(test_proba[err_mask].max(axis=1), 4)
    err_df.head(50).to_csv(OUTPUTS_DIR / "intent_error_samples.csv", index=False)

    # 2. Train Sentiment Classifier (text + predicted cues)
    sent_model = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=10000, sublinear_tf=True)),
        ("clf", LogisticRegression(C=2.0, max_iter=1000, class_weight="balanced", random_state=42)),
    ])
    sent_model.fit(X_train, train_df["sentiment_label"])
    sent_pred = sent_model.predict(X_test)
    sent_macro = float(f1_score(test_df["sentiment_label"], sent_pred, average="macro"))
    sent_acc = float(accuracy_score(test_df["sentiment_label"], sent_pred))

    # 3. Train Urgency / Escalation Classifier
    urg_model = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=10000, sublinear_tf=True)),
        ("clf", LogisticRegression(C=2.0, max_iter=1000, class_weight="balanced", random_state=42)),
    ])
    urg_model.fit(X_train, train_df["urgency_level"])
    urg_pred = urg_model.predict(X_test)
    urg_macro = float(f1_score(test_df["urgency_level"], urg_pred, average="macro"))
    urg_acc = float(accuracy_score(test_df["urgency_level"], urg_pred))

    # Persist artifacts
    joblib.dump(best_intent_model, MODELS_DIR / "intent_model.joblib")
    joblib.dump(sent_model, MODELS_DIR / "sentiment_model.joblib")
    joblib.dump(urg_model, MODELS_DIR / "urgency_model.joblib")

    # Persist test predictions (used by drift monitor & dashboard)
    test_scored = test_df[["ticket_id", "ticket_date", "intent_category", "sentiment_label", "urgency_level", "channel", "city_tier", "payment_mode", "warehouse_id", "brand_name", "message_text"]].copy()
    test_scored["pred_intent"] = test_pred
    test_scored["pred_confidence"] = np.round(test_proba.max(axis=1), 4)
    test_scored["pred_sentiment"] = sent_pred
    test_scored["pred_urgency"] = urg_pred
    test_scored.to_csv(PROCESSED_DIR / "test_predictions.csv", index=False)

    # Also save reference prediction confidences on validation split for PSI confidence drift
    val_proba = best_intent_model.predict_proba(X_val)
    val_scored = val_df[["ticket_id", "ticket_date", "intent_category", "channel", "city_tier", "payment_mode", "warehouse_id", "brand_name", "message_text"]].copy()
    val_scored["pred_intent"] = best_intent_model.predict(X_val)
    val_scored["pred_confidence"] = np.round(val_proba.max(axis=1), 4)
    val_scored.to_csv(PROCESSED_DIR / "val_predictions.csv", index=False)

    metrics = {
        "split": {
            "train_rows": int(len(train_df)),
            "val_rows": int(len(val_df)),
            "test_rows": int(len(test_df)),
            "train_end_date": TRAIN_END_DATE,
            "val_end_date": VAL_END_DATE,
        },
        "intent_model_comparison": comparison,
        "selected_intent_model": best_name,
        "intent_test_metrics": {
            "accuracy": round(test_acc, 4),
            "macro_f1": round(test_macro, 4),
            "weighted_f1": round(test_weighted, 4),
            "macro_roc_auc_ovr": round(test_roc_ovr, 4),
        },
        "intent_per_class": per_class,
        "sentiment_test_metrics": {
            "accuracy": round(sent_acc, 4),
            "macro_f1": round(sent_macro, 4),
        },
        "urgency_test_metrics": {
            "accuracy": round(urg_acc, 4),
            "macro_f1": round(urg_macro, 4),
        },
        "error_count_test": int(err_mask.sum()),
    }
    (OUTPUTS_DIR / "nlp_eval_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("NLP training complete:", json.dumps({
        "selected_model": best_name,
        "intent_test": metrics["intent_test_metrics"],
        "sentiment_test": metrics["sentiment_test_metrics"],
        "urgency_test": metrics["urgency_test_metrics"],
    }, indent=2))
    return metrics


if __name__ == "__main__":
    train_and_evaluate()

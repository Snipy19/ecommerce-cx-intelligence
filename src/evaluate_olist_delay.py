"""Evaluate order-time delay risk on chronologically later Olist deliveries."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import confusion_matrix, precision_recall_curve, precision_score, recall_score, f1_score
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from import_olist import ROOT


def evaluate(archive):
    with ZipFile(archive) as source:
        orders = pd.read_csv(source.open("olist_orders_dataset.csv"),
                             parse_dates=["order_purchase_timestamp", "order_estimated_delivery_date",
                                          "order_delivered_customer_date"])
    df = orders.loc[orders.order_status.eq("delivered")].dropna(subset=[
        "order_purchase_timestamp", "order_estimated_delivery_date", "order_delivered_customer_date"])
    bought = df.order_purchase_timestamp
    promised = df.order_estimated_delivery_date.dt.normalize()
    delivered = df.order_delivered_customer_date.dt.normalize()
    x = pd.DataFrame({"promised_days": (promised - bought.dt.normalize()).dt.days,
                      "weekend_purchase": bought.dt.dayofweek.ge(5).astype(int),
                      "purchase_hour": bought.dt.hour})
    y = delivered.gt(promised).astype(int)
    cutoff = pd.Timestamp("2018-05-01")
    train = bought.lt(cutoff) & delivered.lt(cutoff)
    test = bought.ge(cutoff)
    model = make_pipeline(StandardScaler(), LogisticRegression()).fit(x[train], y[train])
    # Choose the operating point without looking at test labels.
    split = pd.Timestamp("2018-02-01")
    earlier = bought.lt(split) & delivered.lt(split)
    validation = bought.ge(split) & bought.lt(cutoff) & delivered.lt(cutoff)
    candidate = make_pipeline(StandardScaler(), LogisticRegression()).fit(x[earlier], y[earlier])
    precision, recall, thresholds = precision_recall_curve(y[validation], candidate.predict_proba(x[validation])[:, 1])
    scores = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    threshold = float(thresholds[np.argmax(scores)])
    predictions = model.predict_proba(x[test])[:, 1]
    predicted = predictions >= threshold
    observed, estimated = calibration_curve(y[test], predictions, n_bins=5, strategy="quantile")
    return {"threshold": threshold, "threshold_objective": "Maximum validation F1",
            "validation_orders": int(validation.sum()), "validation_start": str(split.date()),
            "precision": precision_score(y[test], predicted), "recall": recall_score(y[test], predicted),
            "f1": f1_score(y[test], predicted), "confusion_matrix": confusion_matrix(y[test], predicted).tolist(),
            "calibration": [{"mean_prediction": a, "observed_frequency": b} for a,b in zip(estimated, observed)],
            "standardized_coefficients": dict(zip(x.columns, model[-1].coef_[0])),
            "cutoff": str(cutoff.date()), "train_orders": int(train.sum()), "test_orders": int(test.sum()),
            "features": list(x.columns), "roc_auc": roc_auc_score(y[test], predictions),
            "average_precision": average_precision_score(y[test], predictions),
            "baseline_average_precision": float(y[test].mean()),
            "brier_score": brier_score_loss(y[test], predictions)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    result = evaluate(parser.parse_args().archive)
    (ROOT / "outputs/olist_delay_evaluation.json").write_text(json.dumps(result, indent=2))
    print(result)

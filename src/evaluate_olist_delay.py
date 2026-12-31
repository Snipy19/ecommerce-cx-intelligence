"""Evaluate order-time delay risk on chronologically later Olist deliveries."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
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
    predictions = model.predict_proba(x[test])[:, 1]
    return {"cutoff": str(cutoff.date()), "train_orders": int(train.sum()), "test_orders": int(test.sum()),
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

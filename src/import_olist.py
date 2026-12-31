"""Build public aggregates from an unmodified Olist Kaggle ZIP; keep raw rows local."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def build(archive: Path, output: Path) -> None:
    with ZipFile(archive) as source, duckdb.connect() as db:
        for table, columns in {
            "orders": ["order_id", "order_status", "order_purchase_timestamp",
                       "order_estimated_delivery_date", "order_delivered_customer_date"],
            "order_items": ["order_id", "price", "freight_value"],
            "order_payments": ["order_id", "payment_value"],
            "order_reviews": ["order_id", "review_score"],
        }.items():
            frame = pd.read_csv(source.open(f"olist_{table}_dataset.csv"), usecols=columns)
            db.register("incoming", frame)
            db.execute(f"CREATE TABLE {table} AS SELECT * FROM incoming")
            db.unregister("incoming")
        if db.sql("SELECT count(*) <> count(distinct order_id) FROM orders").fetchone()[0]:
            raise ValueError("Duplicate or null order keys")
        db.execute((ROOT / "sql/04_olist_history.sql").read_text())
        rows = db.sql("SELECT * FROM monthly ORDER BY month").df()
        counts = db.sql("SELECT count(*) FROM orders").fetchone()[0]
        assert rows.orders.sum() == counts
        for field, table, source_col in [("merchandise", "order_items", "price"),
                                          ("payments", "order_payments", "payment_value")]:
            expected = db.sql(f"SELECT sum({source_col}) FROM {table}").fetchone()[0]
            if abs(rows[field].sum() - expected) > 0.01:
                raise ValueError(f"{field} reconciliation failed")
        payload = {"source": "Olist Brazilian E-Commerce Public Dataset", "currency": "BRL",
                   "license": "CC BY-NC-SA 4.0", "months": json.loads(rows.to_json(orient="records"))}
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "web/data/olist-monthly.json")
    args = parser.parse_args()
    build(args.archive, args.output)

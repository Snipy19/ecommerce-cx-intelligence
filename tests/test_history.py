"""Regression checks for the public historical snapshot and metric boundaries."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_olist_public_snapshot():
    payload = json.loads((ROOT / "web/data/olist-monthly.json").read_text())
    months = payload["months"]
    assert payload["currency"] == "BRL"
    assert [m["month"] for m in months] == sorted({m["month"] for m in months})
    assert sum(m["orders"] for m in months) == 99441
    assert sum(m["late"] for m in months) == 6534
    assert all(0 <= m["late"] <= m["eligible"] <= m["orders"] for m in months)
    assert all(m["responses"] <= m["scores"] <= 5 * m["responses"] for m in months)
    assert round(sum(m["payments"] for m in months), 2) == 16008872.12
    assert all(set(m) == {"month", "orders", "canceled", "eligible", "late", "merchandise",
                          "freight", "payments", "scores", "responses"} for m in months)

def test_historical_breakdowns_reconcile():
    data = json.loads((ROOT / "web/data/olist-breakdowns.json").read_text())
    assert sum(r["orders"] for r in data["geography"]) == data["quality"]["orders"]
    assert sum(r["customers"] for r in data["segments"]) == data["quality"]["delivered_buyers"]
    assert round(sum(r["sum"] for r in data["categories"]), 2) == 13591643.70
    assert round(sum(r["merchandise"] for r in data["sellers"]), 2) == 13591643.70
    assert sum(r["reviews"] for r in data["ratings"]) == data["quality"]["source_review_rows"]
    assert all(0 < r["active"] <= r["acquired"] for r in data["cohorts"])

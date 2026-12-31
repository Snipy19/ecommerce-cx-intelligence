"""Regression checks for the public historical snapshot and metric boundaries."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_cross_filter_totals_by_month():
    monthly = json.loads((ROOT / "web/data/olist-monthly.json").read_text())["months"]
    for name, count, measure in [("items", 112650, "merchandise"), ("orders", 99441, "payments")]:
        data = json.loads((ROOT / f"web/data/olist-{name}-mix.json").read_text())
        labels = data["labels"]
        assert not any(key.endswith("_id") for key in labels)
        assert sum(row[-2] for row in data["rows"]) == count
        for row in data["rows"]:
            assert len(row) == len(labels) + 2
            assert all(0 <= code < len(levels) for code, levels in zip(row, labels.values()))
        for month in monthly:
            rows = [r for r in data["rows"] if labels["month"][r[0]] == month["month"]]
            assert sum(r[-1] for r in rows) == round(month[measure] * 100)
            if name == "orders":
                assert sum(r[-2] for r in rows) == month["orders"]
                assert sum(r[-2] for r in rows if labels["delivery"][r[3]] == "Late") == month["late"]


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

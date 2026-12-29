"""Automated end-to-end verification tests for the VoC, Dispute & Support Triage AI Platform."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from config import (
    DB_PATH,
    EVIDENCE_DIR,
    EXCEL_WORKBOOK_PATH,
    OUTPUTS_DIR,
    POLICY_KB_PATH,
    POWERBI_DIR,
    PROCESSED_DIR,
    RAW_DIR,
)
from api import app
from rag_copilot import GroundedRAGCopilot


def test_raw_data_and_policy_kb_exist():
    for fn in (
        "dim_brands.csv",
        "dim_warehouses.csv",
        "dim_skus.csv",
        "dim_customers.csv",
        "dim_agents.csv",
        "fact_orders.csv",
        "fact_tickets.csv",
        "ground_truth_spikes.csv",
        "action_tracker.csv",
    ):
        assert (RAW_DIR / fn).exists(), f"Missing raw file: {fn}"
    kb = json.loads(POLICY_KB_PATH.read_text(encoding="utf-8"))
    assert len(kb) == 12
    assert all("policy_id" in d and "reply_template" in d for d in kb)


def test_duckdb_quality_checks_all_pass():
    assert DB_PATH.exists()
    dq = pd.read_csv(OUTPUTS_DIR / "dq_checks.csv")
    assert len(dq) >= 10
    assert (dq["status"] == "PASS").all(), f"DQ failures:\n{dq[dq['status'] != 'PASS']}"

    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        cnt = con.execute("SELECT COUNT(*) FROM vw_daily_cx_pulse").fetchone()[0]
        assert cnt == 180
        did_cnt = con.execute("SELECT COUNT(*) FROM vw_intervention_did").fetchone()[0]
        assert did_cnt == 4
    finally:
        con.close()


def test_nlp_metrics_meet_quality_bar():
    metrics = json.loads((OUTPUTS_DIR / "nlp_eval_metrics.json").read_text(encoding="utf-8"))
    assert metrics["intent_test_metrics"]["macro_f1"] >= 0.85
    assert metrics["intent_test_metrics"]["macro_roc_auc_ovr"] >= 0.95
    assert metrics["sentiment_test_metrics"]["macro_f1"] >= 0.50
    assert metrics["urgency_test_metrics"]["macro_f1"] >= 0.50


def test_spike_detector_catches_all_injected_incidents():
    se = json.loads((OUTPUTS_DIR / "spike_eval_metrics.json").read_text(encoding="utf-8"))
    assert se["incidents_detected"] == se["incidents_total"] == 4
    assert se["avg_detection_lag_days"] is not None
    assert se["avg_detection_lag_days"] <= 5.0
    assert se["avg_days_earlier_than_monthly_review"] >= 5.0
    topics = pd.read_csv(PROCESSED_DIR / "topic_clusters.csv")
    assert len(topics) == 8


def test_drift_report_generated():
    dr = json.loads((OUTPUTS_DIR / "drift_report.json").read_text(encoding="utf-8"))
    assert dr["overall_status"] in ("Stable", "Moderate Drift", "Significant Drift")
    assert len(dr["checks"]) == 6
    assert 0.0 <= dr["oov_token_rate"] <= 1.0


def test_grounded_rag_copilot_citations_and_escalation():
    cp = GroundedRAGCopilot()
    resp = cp.triage_and_draft(
        "Filing chargeback! This AuraGlow serum ORD-041120 is fake counterfeit.",
        order_id="ORD-041120",
        product_name="Serum",
        order_value_inr=5200.0,
    )
    assert resp.predicted_intent == "Counterfeit / Dispute"
    assert resp.escalation_required is True
    assert len(resp.policy_citations) >= 1
    assert any(c["policy_id"] == "POL-11" for c in resp.policy_citations)
    assert "ORD-041120" in resp.draft_reply


def test_fastapi_endpoints():
    client = TestClient(app)

    r_health = client.get("/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_pol = client.get("/policies")
    assert r_pol.status_code == 200
    assert r_pol.json()["count"] == 12

    r_sp = client.get("/spikes?limit=5")
    assert r_sp.status_code == 200
    assert r_sp.json()["count"] == 5

    r_tri = client.post(
        "/triage",
        json={"message_text": "Money Rs 1999 deducted twice via UPI for ORD-002345"},
    )
    assert r_tri.status_code == 200
    body = r_tri.json()
    assert body["predicted_intent"] == "Payment / Double Charge"
    assert len(body["policy_citations"]) >= 1

    r_batch = client.post(
        "/batch-triage",
        json={
            "tickets": [
                {"message_text": "Where is my order ORD-001122, stuck in transit for 6 days"},
                {"message_text": "Size M runs way too tight on shoulders, misleading size chart"},
            ]
        },
    )
    assert r_batch.status_code == 200
    assert r_batch.json()["count"] == 2


def test_excel_powerbi_and_evidence_deliverables():
    assert EXCEL_WORKBOOK_PATH.exists()
    wb = load_workbook(EXCEL_WORKBOOK_PATH)
    expected_tabs = [
        "Executive Summary",
        "Dispute & Cost Sizing",
        "Daily Spike Alerts",
        "SLA & Funnel",
        "CX Action Tracker",
        "Comm Redesign Matrix",
        "Warehouse Pilot",
    ]
    assert wb.sheetnames == expected_tabs
    pilot = wb["Warehouse Pilot"]
    assert pilot["C10"].value == "=$B$4*B10"
    assert pilot["D10"].value == "=C10-$B$5"
    ws_exec = wb["Executive Summary"]
    assert str(ws_exec["A5"].value).startswith("=")

    assert (POWERBI_DIR / "dax_measures.dax").exists()
    assert (POWERBI_DIR / "powerbi_build_guide.md").exists()
    assert len(list((POWERBI_DIR / "star_schema").glob("*.csv"))) == 11
    assert len(list(EVIDENCE_DIR.glob("*.md"))) == 4


def test_browser_payload_is_strict_json_and_totals_reconcile():
    def reject(value):
        raise ValueError(value)

    data = json.loads((BASE_DIR / "web/data/dashboard_data.json").read_text(encoding="utf-8"),
                      parse_constant=reject)
    tickets = pd.read_csv(RAW_DIR / "fact_tickets.csv")
    assert sum(day["breaches"] for day in data["pulse"]) == tickets.sla_breached.sum()
    assert sum(day["csat_count"] for day in data["pulse"]) == tickets.csat_score.count()
    results = data["spike_eval"]
    assert results["total_est_cost_at_risk_inr"] == sum(
        incident["est_cost_at_risk_inr"] for incident in results["incidents"]
    )
    assert results["strict_alert_match_rate"] <= results["alert_precision_explained"]


def test_powerbi_snapshot_matches_ticket_facts():
    import base64
    import re
    import zlib

    project = POWERBI_DIR / "CX Operations"
    model = json.loads((project / "CX.SemanticModel/model.bim").read_text())
    table = model["model"]["tables"][0]
    source = " ".join(table["partitions"][0]["source"]["expression"])
    chunks = re.search(r"Text.Combine\(\{(.*?)\}\)", source).group(1)
    rows = json.loads(zlib.decompress(base64.b64decode("".join(json.loads("[" + chunks + "]"))), -15))
    snapshot = pd.DataFrame(rows, columns=[column["name"] for column in table["columns"]])
    tickets = pd.read_csv(PROCESSED_DIR / "tickets_enriched_summary.csv")
    assert snapshot.Tickets.sum() == len(tickets)
    assert snapshot.Breaches.sum() == tickets.sla_breached.sum()
    assert snapshot.SupportCost.sum() == pytest.approx(tickets.total_support_cost_inr.sum())
    report = project / "CX.Report/definition/pages"
    pages = json.loads((report / "pages.json").read_text())["pageOrder"]
    assert pages == ["Executive", "Warehouse"]
    known = {field["name"] for field in table["columns"] + table["measures"]}
    for page in pages:
        visuals = list((report / page / "visuals").glob("*/visual.json"))
        assert len(visuals) >= 5
        for visual in visuals:
            content = json.loads(visual.read_text())
            for role in content["visual"]["query"]["queryState"].values():
                for projection in role["projections"]:
                    assert projection["queryRef"].removeprefix("CX.") in known

def test_legacy_service_snapshots_match_current_exports(tmp_path):
    from shutil import copyfile
    from dashboard_snapshots import load_service_snapshots

    pulse, cohort = load_service_snapshots(PROCESSED_DIR)
    metrics = ["breaches", "repeats", "csat_sum", "csat_count", "resolution_sum", "resolution_count"]
    pulse.drop(columns=metrics).to_csv(tmp_path / "daily_cx_pulse.csv", index=False)
    cohort.drop(columns="repeats").to_csv(tmp_path / "cohort_city_summary.csv", index=False)
    name = "tickets_enriched_summary.csv"
    copyfile(PROCESSED_DIR / name, tmp_path / name)
    restored, restored_cohort = load_service_snapshots(tmp_path)
    pd.testing.assert_frame_equal(restored[metrics], pulse[metrics], check_dtype=False)
    pd.testing.assert_series_equal(restored_cohort.repeats, cohort.repeats, check_dtype=False)

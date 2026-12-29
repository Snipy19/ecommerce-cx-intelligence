"""FastAPI inference & intelligence service for Support Triage and Grounded RAG.

Endpoints:
- GET  /health        : service readiness & artifact check
- GET  /policies      : list verified support SOP policies in KB
- GET  /spikes        : recent detected emerging-issue alerts
- POST /triage        : single ticket NLP triage + policy citations + draft reply
- POST /batch-triage  : batch triage (up to 50 tickets per request)
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from config import POLICY_KB_PATH, PROCESSED_DIR
from rag_copilot import GroundedRAGCopilot

app = FastAPI(
    title="VoC, Dispute & Support Triage AI API",
    version="1.0.0",
    description="Real-time NLP ticket triage, policy-grounded RAG reply drafting, and emerging-issue spike alerts.",
)


class TriageRequest(BaseModel):
    message_text: str = Field(..., min_length=3, max_length=2000, description="Raw customer message text")
    order_id: Optional[str] = Field(None, description="Optional order reference ID (e.g., ORD-001234)")
    product_name: Optional[str] = Field(None, description="Optional SKU/product name")
    order_value_inr: Optional[float] = Field(None, ge=0, description="Optional order value in INR for escalation rules")


class BatchTriageRequest(BaseModel):
    tickets: list[TriageRequest] = Field(..., min_length=1, max_length=50)


@lru_cache(maxsize=1)
def get_copilot() -> GroundedRAGCopilot:
    return GroundedRAGCopilot()


@app.get("/health")
def health() -> dict:
    try:
        cp = get_copilot()
        return {
            "status": "ok",
            "kb_policies_loaded": len(cp.kb_docs),
            "intent_classes": len(cp.intent_model.classes_),
            "grounding_mode": "offline_deterministic_rag",
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Model artifacts unavailable: {exc}")


@app.get("/policies")
def list_policies() -> dict:
    if not POLICY_KB_PATH.exists():
        raise HTTPException(status_code=404, detail="Policy KB not found")
    docs = json.loads(POLICY_KB_PATH.read_text(encoding="utf-8"))
    return {
        "count": len(docs),
        "policies": [
            {
                "policy_id": d["policy_id"],
                "intent": d["intent"],
                "title": d["title"],
                "sla_target": d["sla_target"],
                "recommended_channel": d["recommended_channel"],
            }
            for d in docs
        ],
    }


@app.get("/spikes")
def get_spikes(
    severity: Optional[str] = Query(None, description="Filter by Critical or Warning"),
    dimension: Optional[str] = Query(None, description="Filter by intent, warehouse, brand, or city_tier"),
    limit: int = Query(25, ge=1, le=200),
) -> dict:
    path = PROCESSED_DIR / "daily_spike_alerts.csv"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Spike alerts not generated yet")
    df = pd.read_csv(path)
    if severity:
        df = df[df["severity"].str.lower() == severity.lower()]
    if dimension:
        df = df[df["dimension"].str.lower() == dimension.lower()]
    df = df.head(limit)
    return {"count": int(len(df)), "alerts": df.to_dict(orient="records")}


@app.post("/triage")
def triage_ticket(req: TriageRequest) -> dict:
    cp = get_copilot()
    resp = cp.triage_and_draft(
        message_text=req.message_text,
        order_id=req.order_id,
        product_name=req.product_name,
        order_value_inr=req.order_value_inr,
    )
    return resp.to_dict()


@app.post("/batch-triage")
def batch_triage(req: BatchTriageRequest) -> dict:
    cp = get_copilot()
    results = [
        cp.triage_and_draft(
            message_text=t.message_text,
            order_id=t.order_id,
            product_name=t.product_name,
            order_value_inr=t.order_value_inr,
        ).to_dict()
        for t in req.tickets
    ]
    return {"count": len(results), "results": results}

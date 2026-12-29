"""Offline Grounded RAG Draft-Reply & SOP Copilot.

Retrieves verified policies from data/raw/policy_kb.json using TF-IDF cosine
similarity (deterministic, zero hallucination, zero paid API keys required),
combines them with predicted intent/sentiment/urgency, and generates an
agent-ready response brief with explicit policy citations and escalation flags.

An optional LLM plug-in hook (`use_llm=True` when OPENAI_API_KEY is set) is
provided as a clean extension point without affecting offline execution.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, asdict
from typing import Any

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import MODELS_DIR, POLICY_KB_PATH
from train_nlp import clean_text


@dataclass
class CopilotResponse:
    message_text: str
    predicted_intent: str
    intent_confidence: float
    predicted_sentiment: str
    predicted_urgency: str
    escalation_required: bool
    escalation_queue: str
    recommended_channel: str
    recommended_tone: str
    sla_target: str
    eligibility_summary: str
    sop_checklist: list[str]
    policy_citations: list[dict[str, Any]]
    draft_reply: str
    grounding_mode: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_entities(text: str) -> dict[str, str]:
    oid_match = re.search(r"\bORD-\d{4,6}\b", text, flags=re.IGNORECASE)
    amt_match = re.search(r"\bRs\.?\s*(\d{2,6})\b", text, flags=re.IGNORECASE)
    return {
        "order_id": oid_match.group(0).upper() if oid_match else "[your Order ID]",
        "product": "your item",
        "amount": f"Rs {amt_match.group(1)}" if amt_match else "",
    }


class GroundedRAGCopilot:
    """Deterministic TF-IDF RAG Copilot backed by verified Support Policy KB + trained NLP models."""

    def __init__(self, kb_path=POLICY_KB_PATH, models_dir=MODELS_DIR) -> None:
        self.kb_docs: list[dict[str, Any]] = json.loads(kb_path.read_text(encoding="utf-8"))
        self.kb_by_intent = {doc["intent"]: doc for doc in self.kb_docs}

        corpus = [
            " ".join([
                doc["intent"],
                doc["title"],
                doc["eligibility"],
                " ".join(doc["checklist"]),
                doc["reply_template"],
            ])
            for doc in self.kb_docs
        ]
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        self.kb_matrix = self.vectorizer.fit_transform(corpus)

        self.intent_model = joblib.load(models_dir / "intent_model.joblib")
        self.sentiment_model = joblib.load(models_dir / "sentiment_model.joblib")
        self.urgency_model = joblib.load(models_dir / "urgency_model.joblib")

    def retrieve_policies(self, query: str, predicted_intent: str | None = None, top_k: int = 2) -> list[dict[str, Any]]:
        """Retrieve top-k verified policy documents with similarity scores."""
        q_vec = self.vectorizer.transform([clean_text(query)])
        sims = cosine_similarity(q_vec, self.kb_matrix)[0]

        # Small boost for exact matched intent policy to align retrieval with classifier
        if predicted_intent:
            for idx, doc in enumerate(self.kb_docs):
                if doc["intent"] == predicted_intent:
                    sims[idx] += 0.25

        top_indices = np.argsort(sims)[::-1][:top_k]
        results = []
        for idx in top_indices:
            doc = self.kb_docs[int(idx)]
            results.append({
                "policy_id": doc["policy_id"],
                "title": doc["title"],
                "intent": doc["intent"],
                "relevance_score": round(float(min(sims[idx], 1.0)), 4),
                "sla_target": doc["sla_target"],
            })
        return results

    def triage_and_draft(
        self,
        message_text: str,
        order_id: str | None = None,
        product_name: str | None = None,
        order_value_inr: float | None = None,
        use_llm: bool = False,
    ) -> CopilotResponse:
        cleaned = clean_text(message_text)

        # Predict intent + confidence
        proba = self.intent_model.predict_proba([cleaned])[0]
        top_idx = int(np.argmax(proba))
        pred_intent = str(self.intent_model.classes_[top_idx])
        intent_conf = float(proba[top_idx])

        pred_sentiment = str(self.sentiment_model.predict([cleaned])[0])
        pred_urgency = str(self.urgency_model.predict([cleaned])[0])

        # Risk-aware escalation rule (hybrid ML + policy guardrail)
        high_risk_keywords = ("chargeback", "consumer forum", "fraud", "fake", "counterfeit", "legal")
        kw_escalate = any(k in cleaned for k in high_risk_keywords)
        high_val_escalate = (order_value_inr is not None and order_value_inr >= 4500 and pred_sentiment == "Negative")

        if kw_escalate or pred_intent == "Counterfeit / Dispute" or pred_urgency == "Critical" or high_val_escalate:
            escalation_required = True
            escalation_queue = "L2 Trust & Safety / Dispute Desk"
            if pred_urgency not in ("Critical",):
                pred_urgency = "Critical"
        elif pred_urgency == "High" or intent_conf < 0.45:
            escalation_required = True
            escalation_queue = "L2 Specialist Queue" if pred_urgency == "High" else "L1 Manual Review (Low Confidence)"
        else:
            escalation_required = False
            escalation_queue = "L1 Automated / Standard Queue"

        # Retrieve verified SOP citations
        citations = self.retrieve_policies(message_text, predicted_intent=pred_intent, top_k=2)
        primary_doc = self.kb_by_intent.get(pred_intent, self.kb_docs[0])

        # Grounded reply drafting
        entities = _extract_entities(message_text)
        oid_val = order_id or entities["order_id"]
        prod_val = product_name or entities["product"]
        draft = primary_doc["reply_template"].format(order_id=oid_val, product=prod_val)

        grounding_mode = "offline_deterministic_rag"
        if use_llm and os.getenv("OPENAI_API_KEY"):
            # Optional external extension point; kept cleanly disabled offline
            grounding_mode = "llm_hook_configured_fallback_offline"

        return CopilotResponse(
            message_text=message_text,
            predicted_intent=pred_intent,
            intent_confidence=round(intent_conf, 4),
            predicted_sentiment=pred_sentiment,
            predicted_urgency=pred_urgency,
            escalation_required=escalation_required,
            escalation_queue=escalation_queue,
            recommended_channel=primary_doc["recommended_channel"],
            recommended_tone=primary_doc["tone"],
            sla_target=primary_doc["sla_target"],
            eligibility_summary=primary_doc["eligibility"],
            sop_checklist=primary_doc["checklist"],
            policy_citations=citations,
            draft_reply=draft,
            grounding_mode=grounding_mode,
        )


if __name__ == "__main__":
    copilot = GroundedRAGCopilot()
    sample = "Money Rs 2499 got deducted twice via UPI for order ORD-014223, please reverse extra debit!"
    print(json.dumps(copilot.triage_and_draft(sample).to_dict(), indent=2))

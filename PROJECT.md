# PROJECT.md — Voice-of-Customer (VoC), Dispute & Support Triage AI Platform

**Status:** Active Build (A–Z)  
**Target Directory:** `C:\E-Commerce_Intelligence`  
**Primary Domain:** E-Commerce Post-Purchase & Customer Experience (CX) Intelligence  
**Target Roles:**
- **Myntra** — Business Analyst Intern (Customer Experience — Post-Purchase Charter 1)
- **AJIO** — Customer Experience Analyst
- **Flipkart** — Data Analyst
- **Amazon** — Business Intelligence Engineer (BIE)
- **Meesho** — Product Analyst
- **Nykaa** — Data Science
- **E-Commerce AI/ML Engineer** (Applied NLP, Triage, RAG & MLOps)

> **Data Transparency Note:** All datasets in this repository are **synthetically generated** with a fixed random seed (`42`) and realistic injected operational incidents so that anomaly detection, NLP evaluation, and causal pre/post impact can be rigorously measured against known ground truth.

---

## 1. Business Problem Statement

Large e-commerce CX teams handle tens of thousands of daily contacts across App Chat, Email, Call, WhatsApp, and Social channels (`Where is my order?`, wrong product delivered, delayed refunds, size/fit complaints, quality defects, payment failures). Without automated intelligence:

1. **Manual triage is slow and inconsistent**, delaying high-urgency refund/dispute escalations and breaching SLAs.
2. **Emerging operational issues are spotted too late** (in weekly/monthly reviews), letting warehouse mis-picks, brand defects, or payment outages snowball into repeat contacts and dispute losses.
3. **Support replies lack policy consistency**, especially across agents handling complex refund/exchange disputes.
4. **Business leaders lack a single view** connecting unstructured customer voice → operational root cause (Warehouse vs Brand vs Payment vs Carrier) → ₹ financial impact → post-fix impact measurement.

---

## 2. What We WILL Build (In Scope)

### A. Data Generation & Star-Schema Warehouse (DE / BIE / DA)
- [x] Normalized synthetic e-commerce dataset (`seed=42`): **60,000 orders**, **~24,000 multi-channel support tickets** with realistic free-text customer messages (including informal phrasing/typos/Indian e-commerce context), 18 brands, 320 SKUs, 18,000 customers, 5 regional warehouses, and 45 support agents.
- [x] **4 injected ground-truth incidents** + **post-intervention recovery** for objective detection & causal evaluation:
  1. `WH-BOM` (Mumbai Warehouse) wrong/missing-item surge across multiple brands.
  2. Brand `VelvetKnot` size/fit & quality defect surge.
  3. Platform-wide prepaid refund-delay / payment-failure outage.
  4. Festive peak Tier-2/Tier-3 late-delivery & pickup-failure surge.
  5. Measured post-fix recovery (for Pre vs Post Difference-in-Differences).
- [x] Structured **12-document Support Policy & SOP Knowledge Base** (`policy_kb.json`) for grounded RAG retrieval.
- [x] **DuckDB Star-Schema Warehouse** (`voc_warehouse.duckdb`) with automated data-quality assertions (nulls, duplicates, referential integrity, date ranges, valid enumerations) and reusable SQL analytical marts (CTEs, window functions, rolling baselines, cohorts, funnels, DiD).

### B. NLP, AI Triage & Applied ML Engineering (DS / AI-ML)
- [x] **Multi-class Intent Classifier** (12 support intents) comparing 3 models (MultinomialNB, LogisticRegression, LinearSVC/Calibrated) with a **strict time-based train/val/test split** (zero leakage).
- [x] **Sentiment Classifier** (`Negative`, `Neutral`, `Positive`) and **Urgency / Escalation Classifier** (`Low`, `Medium`, `High`, `Critical`).
- [x] Evaluation artifacts: Macro/Weighted F1, per-class metrics, confusion matrices, calibration/ROC-AUC/PR-AUC where applicable, error analysis samples.
- [x] **Unsupervised Emerging-Topic Clustering** (`TF-IDF + KMeans`) to surface hidden ticket themes.
- [x] **Offline Grounded RAG Draft-Reply Copilot** — BM25/TF-IDF cosine retrieval over `policy_kb.json` returning policy-cited draft replies, SOP checklist, recommended channel/tone, escalation flag, and refund eligibility guidance (**zero hallucination, no paid API key required**, optional LLM hook interface ready).
- [x] **FastAPI Serving Layer** (`src/api.py`): `/health`, `/triage`, `/batch-triage`, `/spikes`, `/policies`.
- [x] **Data & Prediction Drift Monitor** (`src/drift_monitor.py`): PSI (Population Stability Index) on key categorical/numeric features + vocabulary/confidence drift alerts.

### C. Anomaly Detection, Business & CX Analytics (BA / CX / PA)
- [x] **Daily Emerging-Issue Spike Detector** using rolling 28-day baseline + **volume-guarded Modified Z-score (MAD)** across `Intent`, `Brand × Intent`, `Warehouse × Intent`, and `City Tier × Intent`.
- [x] **Ground-truth detector evaluation**: Precision, Recall, False Alert Rate, and **Detection Lead Time (days earlier than a monthly review)**.
- [x] **Root-Cause Separation Logic**: distinguish Warehouse ops failures vs Brand quality/size defects vs Payment outages vs Carrier delays.
- [x] **Financial Sizing**: estimate **₹ Dispute & Support Cost at Risk** (handling cost + SLA penalty/goodwill + dispute exposure).
- [x] **Post-Purchase Funnel & Communication Matrix** (Charter 1): SLA compliance, repeat-contact rate, reopen rate, CSAT drivers, and Cohort × Pain-Point → Channel/Tone redesign table.
- [x] **Pre vs Post Difference-in-Differences (DiD)** impact analysis on tracked CX interventions.

### D. BI, Excel & Business Deliverables (BI / BA / Executive)
- [x] **Excel Executive Workbook** (`deliverables/voc_cx_executive_workbook.xlsx`) with 6 formatted tabs, **live Excel formulas** (`SUMIFS`, `AVERAGEIFS`, `IF`, conditional formatting), and embedded charts:
  - Executive Summary, Daily Spike Alerts, SLA & Post-Purchase Funnel, Dispute & Cost Sizing, CX Action Tracker, Customer Communication Redesign Matrix.
- [x] **Power BI Ready Pack** (`powerbi/`): clean star-schema CSV exports, copy-paste `dax_measures.dax`, and page-by-page build checklist.
- [x] **Auto-Generated 1-Page Incident Evidence Packs** (`deliverables/evidence_packs/`) for top detected spikes.
- [x] **Interactive 5-Page Streamlit + Plotly Dashboard** (`dashboard/app.py`):
  1. Executive CX Pulse
  2. Live AI Triage & Grounded RAG Reply Copilot
  3. Emerging Issue Spikes & RCA Drill-Down
  4. Post-Purchase Disputes, SLA & Communication Matrix
  5. Model Performance, Drift Monitor & Pre/Post Impact Tracker

### E. Reliability & Verification
- [x] Single orchestrator script (`src/run_pipeline.py`) that reproduces all outputs end-to-end.
- [x] Automated `pytest` test suite (`tests/test_pipeline.py`) covering data schema, DuckDB DQ checks, NLP inference, RAG citations, spike detection, FastAPI routes, Excel formulas/tabs, and drift report.
- [x] Atomic, milestone-by-milestone Git commits.

---

## 3. What We Will NOT Build (Out of Scope)

To keep this project sharp, honest, reproducible, and free of bloat, the following are **explicitly excluded**:

- **No `README.md` or Architecture Diagrams yet** — deferred per explicit user request (*will be added in a later phase*).
- **No paid LLM API dependencies** — core RAG copilot runs 100% locally and deterministically using verified SOP documents (no OpenAI/Gemini billing required to run or demo).
- **No real/scraped customer PII or proprietary company data** — strictly simulated data with transparent labeling.
- **No native binary Power BI `.pbix` file** — `.pbix` requires Power BI Desktop GUI; clean star-schema CSVs + DAX + build guide are provided instead alongside the live Streamlit dashboard.
- **No auto-sending emails/WhatsApp messages to real users** — human-in-the-loop draft replies only.
- **No heavy deep-learning GPU fine-tuning (BERT/LLaMA training)** — keeps training fast (<2 min on CPU), explainable, reproducible, and interview-defensible.
- **No cloud deployment / Kubernetes / Terraform / billing infrastructure** — runs cleanly on localhost (`.venv`).
- **No authentication / RBAC user-management UI** — out of scope for an analytics & AI triage prototype.

---

## 4. Planned Milestone Commit Sequence

| # | Commit Scope | Key Files |
|---|---|---|
| 1 | Project scope & setup | `PROJECT.md`, `.gitignore`, `requirements.txt` |
| 2 | Synthetic VoC data & Policy KB | `src/config.py`, `src/generate_data.py` |
| 3 | DuckDB warehouse, SQL marts & DQ checks | `sql/*.sql`, `src/build_warehouse.py` |
| 4 | NLP intent, sentiment & urgency models | `src/train_nlp.py` |
| 5 | Anomaly spike detector & topic clustering | `src/spike_detector.py` |
| 6 | Grounded RAG copilot & FastAPI service | `src/rag_copilot.py`, `src/api.py` |
| 7 | PSI & vocabulary drift monitor | `src/drift_monitor.py` |
| 8 | Excel workbook, Power BI pack & Evidence Packs | `src/build_excel_workbook.py`, `src/build_powerbi_pack.py`, `powerbi/*` |
| 9 | 5-page Streamlit + Plotly dashboard | `dashboard/app.py` |
| 10 | Pipeline orchestrator & pytest verification | `src/run_pipeline.py`, `tests/test_pipeline.py` |

---

## 5. Acceptance Criteria (Definition of Done)

- Full pipeline executes cleanly from scratch in a single command (`python src/run_pipeline.py`) with zero errors.
- All DuckDB data-quality checks pass (0 critical failures).
- Multi-class NLP intent model achieves strong macro-F1 on strictly future holdout test data (zero leakage).
- Anomaly spike detector catches all 4 injected ground-truth incidents with measurable precision, recall, and detection lead time clearly beating a 30-day monthly review.
- Grounded RAG copilot always returns non-empty policy citations drawn strictly from `policy_kb.json`.
- FastAPI `/health`, `/triage`, `/batch-triage`, and `/spikes` endpoints pass automated `TestClient` tests.
- Excel workbook opens cleanly with 6 tabs, live formulas, and embedded charts.
- All `pytest` tests pass.
- Git log shows clean, incremental 1-by-1 milestone commits (with no `README.md` or architecture docs added yet).

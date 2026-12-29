"""Central configuration and paths for the VoC, Dispute & Support Triage AI Platform."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SQL_DIR = BASE_DIR / "sql"
OUTPUTS_DIR = BASE_DIR / "outputs"
MODELS_DIR = OUTPUTS_DIR / "models"
DELIVERABLES_DIR = BASE_DIR / "deliverables"
EVIDENCE_DIR = DELIVERABLES_DIR / "evidence_packs"
POWERBI_DIR = BASE_DIR / "powerbi"
DOCS_DIR = BASE_DIR / "docs"

DB_PATH = PROCESSED_DIR / "voc_warehouse.duckdb"
POLICY_KB_PATH = RAW_DIR / "policy_kb.json"
EXCEL_WORKBOOK_PATH = DELIVERABLES_DIR / "voc_cx_executive_workbook.xlsx"

RANDOM_SEED = 42
START_DATE = "2026-06-01"
NUM_DAYS = 180  # 2026-06-01 to 2026-11-27
N_ORDERS = 60_000
N_CUSTOMERS = 18_000
N_SKUS = 320
N_AGENTS = 45

# Strictly chronological split boundaries for NLP models (zero data leakage)
TRAIN_END_DATE = "2026-09-25"
VAL_END_DATE = "2026-10-20"
# Test period: 2026-10-21 to 2026-11-27

INTENTS = [
    "Late Delivery",
    "Wrong Item Delivered",
    "Refund Delay",
    "Size / Fit Issue",
    "Damaged / Quality Defect",
    "Missing Item",
    "Payment / Double Charge",
    "Return Pickup Failed",
    "Order Cancellation Issue",
    "Coupon / Promo Issue",
    "Counterfeit / Dispute",
    "Wallet / Loyalty Query",
]

CHANNELS = ["App Chat", "Email", "Call", "WhatsApp", "Social"]
CITY_TIERS = ["Metro", "Tier-2", "Tier-3"]
PAYMENT_MODES = ["Prepaid", "COD"]
BUSINESS_TYPES = ["Apparel", "Footwear", "Beauty", "Accessories"]
SENTIMENTS = ["Negative", "Neutral", "Positive"]
URGENCIES = ["Low", "Medium", "High", "Critical"]

# Cost assumptions in INR for business impact sizing (transparent, documented)
COST_PER_TICKET_INR = {
    "App Chat": 48,
    "WhatsApp": 42,
    "Email": 65,
    "Call": 115,
    "Social": 140,
}
SLA_BREACH_PENALTY_INR = 95.0
REPEAT_CONTACT_EXTRA_INR = 55.0

# SLA targets (hours) by urgency level
SLA_TARGET_HOURS = {
    "Critical": 4.0,
    "High": 12.0,
    "Medium": 24.0,
    "Low": 48.0,
}

# Injected ground-truth operational incidents for detector evaluation
GROUND_TRUTH_SPIKES = [
    {
        "incident_id": "INC-001",
        "incident_name": "WH-BOM Barcode Mis-Pick Outage",
        "dimension": "warehouse",
        "entity": "WH-BOM",
        "primary_intents": "Wrong Item Delivered|Missing Item",
        "start_date": "2026-08-10",
        "end_date": "2026-08-24",
        "root_cause": "Faulty barcode scanner on Mumbai warehouse packing lane B caused SKU swaps and omitted add-on items across multiple brands.",
        "owner": "Supply Chain Ops — West",
    },
    {
        "incident_id": "INC-002",
        "incident_name": "VelvetKnot Festive Line Size & Stitching Defect",
        "dimension": "brand",
        "entity": "VelvetKnot",
        "primary_intents": "Size / Fit Issue|Damaged / Quality Defect",
        "start_date": "2026-09-05",
        "end_date": "2026-09-22",
        "root_cause": "Vendor switched fabric mill for Autumn-Festive batch without updating size chart specs or seam QC checks.",
        "owner": "Category & Brand QA",
    },
    {
        "incident_id": "INC-003",
        "incident_name": "Prepaid Refund Gateway Settlement Delay",
        "dimension": "intent",
        "entity": "PLATFORM",
        "primary_intents": "Refund Delay|Payment / Double Charge",
        "start_date": "2026-10-02",
        "end_date": "2026-10-09",
        "root_cause": "UPI/card settlement webhook retry bug delayed automated refunds and caused duplicate debit authorizations.",
        "owner": "Payments & FinOps",
    },
    {
        "incident_id": "INC-004",
        "incident_name": "Festive Peak Tier-2/3 Courier SLA Collapse",
        "dimension": "city_tier",
        "entity": "Tier-2|Tier-3",
        "primary_intents": "Late Delivery|Return Pickup Failed",
        "start_date": "2026-10-22",
        "end_date": "2026-11-05",
        "root_cause": "Diwali volume surge overwhelmed regional 3PL line-haul and reverse-pickup capacity in Tier-2 and Tier-3 hubs.",
        "owner": "Logistics & 3PL Partnerships",
    },
]


def ensure_dirs() -> None:
    """Create all project output directories if they do not exist."""
    for d in (RAW_DIR, PROCESSED_DIR, OUTPUTS_DIR, MODELS_DIR, DELIVERABLES_DIR, EVIDENCE_DIR, POWERBI_DIR, DOCS_DIR):
        d.mkdir(parents=True, exist_ok=True)

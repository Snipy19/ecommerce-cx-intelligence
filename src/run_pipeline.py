"""End-to-end orchestrator running every stage of the VoC & Support Triage AI Platform."""
from __future__ import annotations

import time

from generate_data import generate_all
from build_warehouse import build_warehouse
from train_nlp import train_and_evaluate
from spike_detector import run_spike_detection
from drift_monitor import run_drift_monitor
from build_excel_workbook import build_workbook
from build_powerbi_pack import build_powerbi_and_evidence_packs


def main() -> None:
    t0 = time.time()
    steps = [
        ("1/7 Generating synthetic VoC dataset & Policy KB", generate_all),
        ("2/7 Building DuckDB warehouse, SQL marts & DQ checks", build_warehouse),
        ("3/7 Training & evaluating NLP models (time-split)", train_and_evaluate),
        ("4/7 Running MAD anomaly spike detector & topic clustering", run_spike_detection),
        ("5/7 Running PSI & vocabulary drift monitor", run_drift_monitor),
        ("6/7 Building 6-tab Excel executive workbook", build_workbook),
        ("7/7 Exporting Power BI star-schema pack & Evidence Packs", build_powerbi_and_evidence_packs),
    ]
    for label, fn in steps:
        print(f"\n=== {label} ===")
        fn()
    print(f"\nPipeline completed cleanly in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()

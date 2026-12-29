# Incident Evidence Pack — INC-002: VelvetKnot Festive Line Size & Stitching Defect

> *Auto-generated from DuckDB marts + MAD Anomaly Detector (simulated dataset, seed=42)*

| Field | Detail |
|---|---|
| **Incident ID** | `INC-002` |
| **Dimension / Scope** | `brand` → `VelvetKnot` |
| **Impacted Intents** | `Size / Fit Issue, Damaged / Quality Defect` |
| **Incident Window** | `2026-09-05` to `2026-09-22` |
| **Owner** | Category & Brand QA |
| **Detected?** | YES |
| **First Alert Date** | `2026-09-05` (lag: **0 days**) |
| **Days Faster vs Monthly Review** | **25 days** |
| **Peak Modified Z-Score** | `4.72` |
| **Estimated Excess Cost at Risk** | **₹4,350** |

## Scenario explanation supplied by the simulator
Vendor switched fabric mill for Autumn-Festive batch without updating size chart specs or seam QC checks.

## Simulated recovery (Difference-in-Differences)
- **Metric:** VelvetKnot Size/Quality Share (%)
- **Treated Pre → Post:** 67.02% → 14.89%
- **Control Pre → Post:** 22.09% → 23.26%
- **Difference-in-Differences (DiD) contrast:** **-53.29 pp**

## Recommended Playbook
1. **Immediate Containment (0–24h):** Route matching incoming tickets to priority queue with Grounded RAG SOP citations.
2. **Proactive Customer Comms:** Trigger WhatsApp/Email notice for impacted cohort before repeat contacts accumulate.
3. **Structural Fix & Handover:** Close action item only after 14 consecutive days below rolling 28-day warning threshold (`Modified Z < 2.5`).

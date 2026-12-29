# Incident Evidence Pack — INC-001: WH-BOM Barcode Mis-Pick Outage

> *Auto-generated from DuckDB marts + MAD Anomaly Detector (simulated dataset, seed=42)*

| Field | Detail |
|---|---|
| **Incident ID** | `INC-001` |
| **Dimension / Scope** | `warehouse` → `WH-BOM` |
| **Impacted Intents** | `Wrong Item Delivered, Missing Item` |
| **Incident Window** | `2026-08-10` to `2026-08-24` |
| **Owner** | Supply Chain Ops — West |
| **Detected?** | YES |
| **First Alert Date** | `2026-08-10` (lag: **0 days**) |
| **Days Faster vs Monthly Review** | **21 days** |
| **Peak Modified Z-Score** | `14.84` |
| **Estimated Excess Cost at Risk** | **₹23,049** |

## Scenario explanation supplied by the simulator
Faulty barcode scanner on Mumbai warehouse packing lane B caused SKU swaps and omitted add-on items across multiple brands.

## Simulated recovery (Difference-in-Differences)
- **Metric:** WH-BOM Wrong/Missing Item Share (%)
- **Treated Pre → Post:** 60.68% → 6.07%
- **Control Pre → Post:** 11.41% → 12.01%
- **Difference-in-Differences (DiD) contrast:** **-55.21 pp**

## Recommended Playbook
1. **Immediate Containment (0–24h):** Route matching incoming tickets to priority queue with Grounded RAG SOP citations.
2. **Proactive Customer Comms:** Trigger WhatsApp/Email notice for impacted cohort before repeat contacts accumulate.
3. **Structural Fix & Handover:** Close action item only after 14 consecutive days below rolling 28-day warning threshold (`Modified Z < 2.5`).

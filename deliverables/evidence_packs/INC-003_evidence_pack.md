# Incident Evidence Pack — INC-003: Prepaid Refund Gateway Settlement Delay

> *Auto-generated from DuckDB marts + MAD Anomaly Detector (simulated dataset, seed=42)*

| Field | Detail |
|---|---|
| **Incident ID** | `INC-003` |
| **Dimension / Scope** | `intent` → `PLATFORM` |
| **Impacted Intents** | `Refund Delay, Payment / Double Charge` |
| **Incident Window** | `2026-10-02` to `2026-10-09` |
| **Owner** | Payments & FinOps |
| **Detected?** | YES |
| **First Alert Date** | `2026-10-02` (lag: **0 days**) |
| **Days Faster vs Monthly Review** | **29 days** |
| **Peak Modified Z-Score** | `8.57` |
| **Estimated Excess Cost at Risk** | **₹33,166** |

## Scenario explanation supplied by the simulator
UPI/card settlement webhook retry bug delayed automated refunds and caused duplicate debit authorizations.

## Simulated recovery (Difference-in-Differences)
- **Metric:** Prepaid Refund SLA Breach (%)
- **Treated Pre → Post:** 76.34% → 20.97%
- **Control Pre → Post:** 32.49% → 34.64%
- **Difference-in-Differences (DiD) contrast:** **-57.52 pp**

## Recommended Playbook
1. **Immediate Containment (0–24h):** Route matching incoming tickets to priority queue with Grounded RAG SOP citations.
2. **Proactive Customer Comms:** Trigger WhatsApp/Email notice for impacted cohort before repeat contacts accumulate.
3. **Structural Fix & Handover:** Close action item only after 14 consecutive days below rolling 28-day warning threshold (`Modified Z < 2.5`).

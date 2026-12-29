# Incident Evidence Pack — INC-004: Festive Peak Tier-2/3 Courier SLA Collapse

> *Auto-generated from DuckDB marts + MAD Anomaly Detector (simulated dataset, seed=42)*

| Field | Detail |
|---|---|
| **Incident ID** | `INC-004` |
| **Dimension / Scope** | `city_tier` → `Tier-2|Tier-3` |
| **Impacted Intents** | `Late Delivery, Return Pickup Failed` |
| **Incident Window** | `2026-10-22` to `2026-11-05` |
| **Owner** | Logistics & 3PL Partnerships |
| **Detected?** | YES |
| **First Alert Date** | `2026-10-22` (lag: **0 days**) |
| **Days Faster vs Monthly Review** | **9 days** |
| **Peak Modified Z-Score** | `10.39` |
| **Estimated Excess Cost at Risk** | **₹83,483** |

## Scenario explanation supplied by the simulator
Diwali volume surge overwhelmed regional 3PL line-haul and reverse-pickup capacity in Tier-2 and Tier-3 hubs.

## Simulated recovery (Difference-in-Differences)
- **Metric:** Tier-2/3 Late Delivery/Pickup Share (%)
- **Treated Pre → Post:** 59.96% → 24.04%
- **Control Pre → Post:** 24.69% → 26.59%
- **Difference-in-Differences (DiD) contrast:** **-37.82 pp**

## Recommended Playbook
1. **Immediate Containment (0–24h):** Route matching incoming tickets to priority queue with Grounded RAG SOP citations.
2. **Proactive Customer Comms:** Trigger WhatsApp/Email notice for impacted cohort before repeat contacts accumulate.
3. **Structural Fix & Handover:** Close action item only after 14 consecutive days below rolling 28-day warning threshold (`Modified Z < 2.5`).

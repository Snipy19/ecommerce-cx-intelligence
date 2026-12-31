# E-commerce CX Intelligence

![CX Intelligence logo](web/cx.svg)
[![Pipeline verification](https://github.com/Snipy19/ecommerce-cx-intelligence/actions/workflows/test.yml/badge.svg)](https://github.com/Snipy19/ecommerce-cx-intelligence/actions/workflows/test.yml)

[Open the live dashboard](https://ecommerce-cx-intelligence.vercel.app) · [Historical source and rebuild](docs/DATA_SOURCES.md) · [Delay model card](docs/MODEL_CARD.md)

Explore 99,441 historical Brazilian marketplace orders by purchase month. Of 96,470 delivered orders with known delivery and promise dates, 6,534 arrived late (6.77%). Recorded payments totaled BRL 16.01 million. Partial months and changes in order mix matter when comparing rates. Choose a period to inspect its denominator or download the selected aggregates.

## Try the support simulation

**[Start with a sample ticket](https://ecommerce-cx-intelligence.vercel.app/simulation.html#copilot)** and select **Analyze Ticket**. Check the predicted urgency, escalation queue and policy references before accepting the reply. [Investigate incident spikes](https://ecommerce-cx-intelligence.vercel.app/simulation.html#spikes) and [evaluate recovery](https://ecommerce-cx-intelligence.vercel.app/simulation.html#ml) using synthetic Indian support data. All outcomes in this exercise are simulated.

![Homepage with the primary simulation button and a separate historical workspace](web/overview.png)

For a historical comparison, [inspect Q1 2018 health and beauty items](https://ecommerce-cx-intelligence.vercel.app/?mix=items&year=2018&quarter=Q1&category=health_beauty&customer_state=SP#mix). Filter by seller city, copy the link or download monthly totals. Switch to orders to analyze delivery, payment and review outcomes without duplicating payments across items.

**Author** — Dhruv Raj Ghai, Electronics and Communication Engineering, Thapar Institute of Engineering and Technology. [GitHub](https://github.com/Snipy19)

## Separate simulation case study

A post-purchase analytics case study for business, CX, and technology consulting roles. [Read the one-page Mumbai warehouse decision memo](docs/decision-memo.md).

## Situation

An operations team at a fictional Indian marketplace needs to distinguish a warehouse mis-pick problem from routine complaint volume. During the simulated Mumbai incident, wrong or missing items made up **60.68% of Mumbai support tickets** versus **11.41% at peer warehouses**. The project uses a 180-day simulation with 60,000 orders and 19,162 support tickets. [Mumbai incident evidence](deliverables/evidence_packs/INC-001_evidence_pack.md)

## Task

Decide where to investigate first, estimate the support cost at stake, and define what would justify a pilot. The warehouse lead needs a defensible comparison group, a measurable customer outcome, and a packing-throughput guardrail. [Decision memo](docs/decision-memo.md)

## Action

1. **Build a consistent data foundation.** Join synthetic order, product, warehouse, and ticket data in DuckDB. Run 10 quality checks and calculate service metrics and a seven-day order contact rate using explicit denominators. [SQL marts](sql/02_cx_marts.sql) · [Quality results](outputs/dq_checks.csv)
2. **Detect and investigate spikes.** Train and evaluate text classifiers on chronological splits. Feed predicted intents into rolling 28-day alert baselines, then compare alert scope and timing with the injected scenarios. [Model evaluation](outputs/nlp_eval_metrics.json) · [Detector](src/spike_detector.py)
3. **Turn findings into an operational decision.** Produce incident packs, Excel and Power BI views, and a policy-assisted triage tool. Use Excel to test how preventability and pilot spend change the decision, and use an agent review step for draft replies. [Decision memo](docs/decision-memo.md) · [Excel workbook](deliverables/voc_cx_executive_workbook.xlsx) · [Triage logic](src/rag_copilot.py)

### Architecture and data flow

[![Architecture diagram tracing DuckDB reporting, machine learning alerts, and policy-assisted triage to the Mumbai warehouse pilot decision](docs/architecture-overview.png)](docs/architecture-overview.png)

The left lane shows how synthetic records become verified SQL metrics and reporting snapshots. The middle lane shows how ticket text becomes predicted intents, alerts, cost estimates, and incident evidence. Injected incident definitions enter during retrospective evaluation. The right lane shows how classifier output and the policy catalog produce a draft an agent can review. [Full architecture, data contracts, and verification](docs/architecture.md)

## Result

The simulated Mumbai episode produced an estimated **₹23,049 in excess support cost**. At 50% preventability, that gives a modeled break-even spend of **₹11,524.50 per comparable episode**. The recommendation is to audit packing records first and pilot a change only if the evidence implicates a lane. Confirm value by measuring affected contacts per 1,000 fulfilled orders and monitoring packing throughput. [Decision memo](docs/decision-memo.md)

### Results a reviewer can verify

| Finding from this simulation | Interpretation | Evidence |
|---|---|---|
| **32.04%** seven-day order contact rate | 18,516 of 57,791 orders with complete follow-up generated at least one ticket within seven days of placement. | [Reproduce the SQL calculation](docs/architecture.md#verify-the-seven-day-contact-rate) |
| **4 of 4** incidents detected on their first day | 75 of 267 alerts matched the target scope, intent and time window. Detecting every injected incident still left substantial review work. | [Per-incident matches and alert counts](outputs/spike_eval_metrics.json) |
| **0.9343** intent macro-F1 | The Python classifier was evaluated on 5,379 later synthetic tickets. Template families recur across periods. | [Split, model comparison and class metrics](outputs/nlp_eval_metrics.json) |
| **INR 144,048** estimated excess support cost | Sum of the four matched incident estimates using simulated handling, breach and repeat-contact costs. Realized savings would require a measured intervention. | [Incident estimates](outputs/spike_eval_metrics.json) and [unit-cost assumptions](sql/02_cx_marts.sql) |

## Hiring review

| Role | Decision or skill to examine | Evidence to open |
|---|---|---|
| Business analyst or CX operations | Choose an intervention, name its owner and define a success measure with a throughput guardrail. | [Pilot recommendation](docs/decision-memo.md) and [Mumbai incident evidence](deliverables/evidence_packs/INC-001_evidence_pack.md) |
| Fashion marketplace or category analyst | Investigate a brand-level increase in size and quality complaints. Determine what evidence would justify revising the size chart or auditing a batch. | [VelvetKnot incident](deliverables/evidence_packs/INC-002_evidence_pack.md) and [brand-by-warehouse analysis](sql/02_cx_marts.sql) |
| Business technology or analytics consulting | Explain which parts of triage can be automated, how to evaluate missed incidents and how much alert review the client would inherit. | [Alert evaluation](outputs/spike_eval_metrics.json), [policy and escalation logic](src/rag_copilot.py) and [architecture](docs/architecture.md) |
| BI or data analyst | Reconcile a dashboard KPI to ticket facts and explain the effect of the denominator on a recommendation. | [Executive workbook](deliverables/voc_cx_executive_workbook.xlsx), [SQL definitions](sql/02_cx_marts.sql) and [reconciliation test](tests/test_pipeline.py) |

## Independent verification

A reviewer can inspect the memo, SQL, incident reports and build evidence directly on GitHub. The linked run rebuilt the pipeline and ran pytest on Ubuntu with Python 3.12. The separate Edge smoke test exercises all five views and checks chart width before and after toggling the sidebar. These artifacts establish repository behavior on synthetic data. They do not establish employer sponsorship, use by a named retailer or live commercial outcomes. [Verified release run](https://github.com/Snipy19/ecommerce-cx-intelligence/actions/runs/52559226393) · [Test suite](tests/test_pipeline.py) · [Browser checks](tests/browser_layout.py)

## Run the dashboard

For the quickest demo, serve the checked-in static dashboard from the repository root. Open **http://localhost:8000**. Charts and browser inference use bundled assets.

```shell
python -m http.server 8000 --directory web --bind 127.0.0.1
```

For full inference, DuckDB, Streamlit and the API, use Python 3.12. On Windows PowerShell:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python src/run_pipeline.py
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m streamlit run dashboard/app.py
```

On Linux or macOS use `.venv/bin/python`. The pipeline rebuilds generated datasets, model files, reports and web assets. To explore the API, run `python -m uvicorn api:app --app-dir src` in the activated environment and open **http://localhost:8000/docs**. Run the API and static demo on separate ports if using both.

## Excel and Power BI walkthrough

Open **Warehouse Pilot** in the [Excel workbook](deliverables/voc_cx_executive_workbook.xlsx). Change the proposed spend or preventable share. At 50% preventability, the Mumbai estimate supports INR 11,524.50 in break-even spend per comparable episode. At the illustrative INR 10,000 spend, modeled net benefit is INR 1,524.50.

Download the [Power BI project bundle](deliverables/cx_powerbi_project.zip), extract it and open `CX.pbip` in Power BI Desktop. Refresh once to import the embedded, aggregated ticket snapshot. **Executive CX Overview** shows service levels, demand and cost. On **Warehouse Investigation**, select August and Mumbai Bhiwandi Hub. The daily trend and complaint mix respond to both filters. The incident evidence pack uses a narrower August 10–24 window.

### Excel workbook screenshots

**Executive Summary** shows ticket and dispute volumes, support cost, SLA, and customer satisfaction.

![Excel Executive Summary worksheet showing headline CX KPIs and weekly support metrics](docs/screenshots/excel-executive-summary.png)

**Warehouse Pilot** shows the break-even and net benefit across three prevention scenarios at a proposed spend of ₹10,000.

![Excel Warehouse Pilot worksheet showing conservative, base, and upside scenarios](docs/screenshots/excel-warehouse-pilot.png)

### Power BI report previews

These static data previews show the two report views on synthetic data. Power BI Desktop rendering remains unverified.

**Executive CX Overview** shows all-warehouse KPIs, monthly demand, and cost by contact reason.

![Power BI Executive CX Overview static data preview with KPIs and charts](powerbi/executive-preview.png)

**Warehouse Investigation** shows the August 2026 view for Mumbai Bhiwandi Hub. The shaded band marks the injected incident.

![Power BI Warehouse Investigation static data preview for Mumbai with an incident window and complaint mix](docs/screenshots/power-bi-warehouse-preview.png)

## Analyst deliverables

- [Executive workbook](deliverables/voc_cx_executive_workbook.xlsx) with cost, service, incident and action views
- [Incident evidence packs](deliverables/evidence_packs/) with assumptions and scenario explanations
- [Power BI build guide](powerbi/powerbi_build_guide.md) with import tables and DAX
- [SQL marts](sql/02_cx_marts.sql), [model evaluation](outputs/nlp_eval_metrics.json) and [alert evaluation](outputs/spike_eval_metrics.json)

All customers, policies, incidents and costs are simulated. The post-fix comparison describes programmed recovery. A live pilot would need reviewed incident labels, operational records and observed costs before making a savings claim.

## Historical operations

The [public application](https://ecommerce-cx-intelligence.vercel.app/) opens on Olist. Use Explore for state, category, seller, payment, delivery duration, Portuguese review theme, rating, retention and segment tables. Select a month, share the resulting URL, search rows or export the current table. The calculator uses editable operating assumptions.

[Historical Excel workbook](web/reports/olist-operations.xlsx) · [Power BI project](web/reports/olist-powerbi.zip) · [KPI definitions](docs/KPI_DEFINITIONS.md) · [Data dictionary](docs/DATA_DICTIONARY.md) · [Limitations](docs/DATA_LIMITATIONS.md) · [Business case](docs/BUSINESS_CASE_STUDY.md) · [Testing](docs/TESTING.md) · [Deployment](docs/DEPLOYMENT.md)

![Historical operations dashboard](web/overview.png)

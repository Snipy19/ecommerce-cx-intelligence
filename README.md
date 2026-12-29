# E-commerce CX Intelligence

**Should a marketplace operations team fund a packing-line change after a surge in wrong-item complaints?** This portfolio follows that decision from ticket text and order records to an incident alert, a cost estimate and a proposed warehouse audit. The case uses a fictional Indian marketplace with 60,000 orders and 19,162 support tickets over 180 days.

**Start with the [one-page Mumbai warehouse decision memo](docs/decision-memo.md).** During the simulated incident, wrong or missing items accounted for 60.68% of Mumbai support tickets versus 11.41% at peer warehouses. That concentration warrants inspecting scan exceptions and outbound weights. The estimated INR 23,049 in excess support cost sets a ceiling for the modeled opportunity from this episode. The cost of the fix and the preventable share determine whether a pilot pays back.

## Hiring review

| Role | Decision or skill to examine | Evidence to open |
|---|---|---|
| Business analyst or CX operations | Choose an intervention, name its owner and define a success measure with a throughput guardrail. | [Pilot recommendation](docs/decision-memo.md) and [Mumbai incident evidence](deliverables/evidence_packs/INC-001_evidence_pack.md) |
| Fashion marketplace or category analyst | Investigate a brand-level increase in size and quality complaints. Determine what evidence would justify revising the size chart or auditing a batch. | [VelvetKnot incident](deliverables/evidence_packs/INC-002_evidence_pack.md) and [brand-by-warehouse analysis](sql/02_cx_marts.sql) |
| Business technology or analytics consulting | Explain which parts of triage can be automated, how to evaluate missed incidents and how much alert review the client would inherit. | [Alert evaluation](outputs/spike_eval_metrics.json), [policy and escalation logic](src/rag_copilot.py) and [architecture](docs/architecture.md) |
| BI or data analyst | Reconcile a dashboard KPI to ticket facts and explain the effect of the denominator on a recommendation. | [Executive workbook](deliverables/voc_cx_executive_workbook.xlsx), [SQL definitions](sql/02_cx_marts.sql) and [reconciliation test](tests/test_pipeline.py) |

## Results a reviewer can verify

| Finding from this simulation | Interpretation | Evidence |
|---|---|---|
| **32.04%** seven-day order contact rate | 18,516 of 57,791 orders with complete follow-up generated at least one ticket within seven days of placement. | [Reproduce the SQL calculation](docs/architecture.md#verify-the-seven-day-contact-rate) |
| **4 of 4** incidents detected on their first day | 75 of 267 alerts matched the target scope, intent and time window. Detecting every injected incident still left substantial review work. | [Per-incident matches and alert counts](outputs/spike_eval_metrics.json) |
| **0.9343** intent macro-F1 | The Python classifier was evaluated on 5,379 later synthetic tickets. Template families recur across periods. | [Split, model comparison and class metrics](outputs/nlp_eval_metrics.json) |
| **INR 144,048** estimated excess support cost | Sum of the four matched incident estimates using simulated handling, breach and repeat-contact costs. Realized savings would require a measured intervention. | [Incident estimates](outputs/spike_eval_metrics.json) and [unit-cost assumptions](sql/02_cx_marts.sql) |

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

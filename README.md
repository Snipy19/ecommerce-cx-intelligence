# E-commerce CX Intelligence

A post-purchase analytics case study for CX, marketplace operations and business technology roles. Follow a wrong-item complaint from the support queue to a warehouse investigation, an owner and a pilot decision.

**Start with the [Mumbai warehouse decision memo](docs/decision-memo.md).** Open the executive dashboard for service levels, then select **03 Incident Spikes & RCA** to explore the evidence. The [architecture](docs/architecture.md) traces each figure back to its source.

## Results from the simulated marketplace

| Measure | Result | Interpretation |
|---|---:|---|
| Orders and tickets | 60,000 and 19,162 | 180 days, four injected incidents, seed 42 |
| Intent macro-F1 | 0.9343 | Future synthetic tickets with recurring template families |
| Incident recall | 4 of 4 | All four first matched on the simulated start date |
| Strict alert match | 28.1% of 267 alerts | Requires matching scope, intent and incident window with a two-day grace period |
| Estimated excess support cost | INR 144,048 | Four incident-specific estimates using assumed unit costs |

The broader same-intent/window match is 76.0%. Reviewing every individual alert would create considerable work. The memo proposes how to decide whether grouped alerts justify a pilot.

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

## Analyst deliverables

- [Executive workbook](deliverables/voc_cx_executive_workbook.xlsx) with cost, service, incident and action views
- [Incident evidence packs](deliverables/evidence_packs/) with assumptions and scenario explanations
- [Power BI build guide](powerbi/powerbi_build_guide.md) with import tables and DAX
- [SQL marts](sql/02_cx_marts.sql), [model evaluation](outputs/nlp_eval_metrics.json) and [alert evaluation](outputs/spike_eval_metrics.json)

All customers, policies, incidents and costs are simulated. The post-fix comparison describes programmed recovery. A live pilot would need reviewed incident labels, operational records and observed costs before making a savings claim.

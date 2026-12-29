# CX Intelligence | System architecture

The platform runs as a local batch pipeline with two interactive interfaces. The static interface can be hosted independently after export. Streamlit and FastAPI use the Python models. Start with [run_pipeline.py](../src/run_pipeline.py) to reproduce the dependency order.

[![Labeled CX Intelligence architecture overview showing the reporting, detection, and triage lanes](architecture-overview.png)](architecture-overview.png)

Each vertical lane shows a distinct workflow. DuckDB provides both analytics snapshots and enriched ticket records for the detector. The Python models provide predictions to detection and triage, while incident truth supplies the evaluation and evidence packs. The detailed dependency graph below shows how those outputs reach the browser, workbook, and Power BI report.

```mermaid
flowchart TD
    G[Seeded marketplace simulator] --> F[Orders, tickets and dimensions]
    G --> P[Policy catalog]
    G --> T[Incident truth and action tracker]
    F --> W[DuckDB joins and quality gate]
    W --> M[SQL marts and CSV snapshots]
    F --> N[Chronological NLP training]
    N --> C[Classifier artifacts]
    C --> A[Predicted intents and rolling anomaly detection]
    M --> A
    A --> E[Incident evaluation]
    T --> E
    N --> D[Drift and evaluation reports]
    C --> R[Policy retrieval and reply drafting]
    P --> R
    R --> API[FastAPI]
    R --> S[Streamlit]
    M --> S
    E --> S
    D --> S
    M --> B[Excel and Power BI exports]
    E --> B
    T --> B
    E --> I[Incident evidence packs]
    T --> I
    M --> I
    I --> X
    M --> X[Static asset export]
    E --> X
    C --> X
    P --> X
    D --> X
    X --> H[Browser dashboard and compact inference]
```

## Data contracts

| Boundary | Grain and responsibility |
|---|---|
| Simulator to warehouse | One row per order or ticket. Order, warehouse, SKU and brand keys support joins. SQL views are created first. Ten checks must pass before warehouse snapshots are exported. |
| Marts to reporting | Daily pulse includes ticket totals, breaches, resolution sums and scored CSAT counts. Period rates divide summed numerators by summed denominators. |
| Order cohorts | The seven-day view counts distinct contacted orders by placement date and warehouse. Recent orders with incomplete follow-up are excluded. Daily ticket volume per 100 orders is a separate workload measure. |
| Model to detector | Predicted intents feed rolling count baselines by platform, brand, warehouse and city tier. Evaluation matches alerts against the four injected incidents after detection. Replay includes training-period dates. |
| Detector to costing | Excess ticket volume above baseline times observed simulated unit support cost. The portfolio estimate sums the four disjoint matched scenarios. Cross-dimensional alerts can refer to the same event. |
| Policy to agent | The Python service ranks policy documents and fills a reviewed reply template. A human checks eligibility and order state before acting. Browser inference uses compact weights and may disagree with Python. |

## Operating and verification model

Run one pipeline writer at a time and publish snapshots only after a successful rebuild and test run. A failed stage can leave mixed-generation files in the local workspace. Rerun the complete pipeline before publishing. Static hosting requires only the web directory. Rebuild the ignored DuckDB file before running database tests on a fresh clone.

The tests exercise data integrity, held-out model metrics, injected incidents, draft citations, API routes, workbook contents and agreement between exported dashboard counts and ticket facts. Incident truth supplies retrospective scenario explanations. A live analyst would verify a suspected scanner, carrier or vendor issue against separate operational evidence.

## Trace a decision from source to recommendation

| Step | Mumbai example | What a reviewer can establish |
|---|---|---|
| Observe | Daily warehouse-by-intent ticket counts exceed a trailing baseline. | The detector scores predicted intents. A spike identifies a scope to investigate. [Implementation](../src/spike_detector.py) |
| Evaluate | Nineteen alerts matched the injected Mumbai incident. The first match was August 10. | The retrospective evaluator requires matching scope and intent and allows two trailing days. The 21-day lead assumes review at month end. [Evaluation record](../outputs/spike_eval_metrics.json) |
| Size | For a matched alert, positive excess ticket count above the trailing mean is multiplied by that day's average simulated support cost for the group. | The Mumbai estimate is INR 23,049. It depends on the baseline and assumed unit costs. [Cost calculation](../src/spike_detector.py) |
| Investigate | Mumbai's wrong/missing-item ticket share rose relative to the comparison warehouses. | The pack obtains the scanner explanation from the scenario definition. Operational confirmation would require lane-level scan or packing records. [Report builder](../src/build_powerbi_pack.py) |
| Decide | The memo proposes an audit, then a controlled pilot if the evidence implicates a lane. | The reported -55.21 percentage-point difference-in-differences describes programmed recovery in ticket share. The proposed pilot uses fulfilled orders as its denominator and tracks packing time. [SQL comparison](../sql/02_cx_marts.sql) · [Decision memo](decision-memo.md) |

## Verify the seven-day contact rate

The executive workload measure counts tickets opened per 100 orders placed during the reporting period. A ticket may refer to an earlier order. To answer the customer-experience question, start with **orders placed**, count each order once and allow the full seven-day follow-up window. The cohort view excludes orders placed fewer than seven days before the final observation date. [Cohort definition](../sql/02_cx_marts.sql)

After rebuilding, run this query against `data/processed/voc_warehouse.duckdb`.

```sql
SELECT
    SUM(contacted_orders) AS orders_with_contact,
    SUM(eligible_orders) AS observed_orders,
    ROUND(100.0 * SUM(contacted_orders) / SUM(eligible_orders), 2) AS contact_pct
FROM vw_order_contact_7d;
```

The verified result is **18,516 / 57,791 = 32.04%**. Summing the counts weights warehouses and dates by their eligible order volume.

## Model selection, replay and serving

| Design decision | Implementation | Consequence for review |
|---|---|---|
| Select intent model by validation macro-F1 | Train through September 25 on 11,235 tickets. Compare three classifiers on 2,548 validation tickets through October 20. Multinomial Naive Bayes ranked first at 0.9288. | The 0.9343 test result covers the subsequent 5,379 tickets. Recurring generator templates limit conclusions about unfamiliar customer language. [Evaluation](../outputs/nlp_eval_metrics.json) |
| Replay alerts on predicted categories | For each series, compare today's count with up to 28 preceding days. Use a median and median absolute deviation with a scale floor, minimum volume and lift threshold. | Incident recall uses four scenarios. Strict alert matching is 28.09%. The broader 76.03% measure also credits secondary alerts with matching intent and timing. Replay includes training dates. [Detector](../src/spike_detector.py) |
| Monitor input and prediction shifts | Compare validation and test windows across six population stability index checks. Predicted intent mix recorded a PSI of 0.1417, classified as moderate. | A change in the mix of contacts warrants investigation. Measure labeled performance separately to establish any loss in accuracy. [Drift report](../outputs/drift_report.json) |
| Serve a lightweight browser demo | The exporter selects up to 1,600 intent features and 700 each for sentiment and urgency and rounds model weights. Streamlit and FastAPI load the Python artifacts. | The published model metrics apply to the full Python models. Browser predictions can differ. [Exporter](../src/export_web_data.py) |

### One triage request

A client posts ticket text and optional order details to `/triage`. The service predicts intent, sentiment and urgency, then applies escalation rules. For example, risk terms can route a case to Trust & Safety, and low confidence can trigger manual review. Retrieval scores the twelve policy documents by TF-IDF cosine similarity and boosts the predicted intent's policy by 0.25. The service returns two ranked citations, while the predicted intent selects the reply template. An agent checks eligibility and order state before sending the draft. [Request schema and routes](../src/api.py) · [Retrieval and routing](../src/rag_copilot.py) · [Policies](../data/raw/policy_kb.json)

## Release verification

| Check | Evidence | Coverage |
|---|---|---|
| Warehouse integrity | [Quality results](../outputs/dq_checks.csv) | Ten checks include duplicate IDs, orphan ticket references, missing messages and invalid CSAT values. A failure stops snapshot export. |
| Rebuild and integration | [CI workflow](../.github/workflows/test.yml) and [pipeline tests](../tests/test_pipeline.py) | A clean Ubuntu job installs dependencies, rebuilds all eight stages and checks models, service routes, reports and exported totals. CI uses dependency ranges from the repository. |
| Browser interaction | [Edge smoke test](../tests/browser_layout.py) | A separate developer-run check measures the first chart's width with navigation open, closed and reopened, and exercises desktop and mobile navigation. |

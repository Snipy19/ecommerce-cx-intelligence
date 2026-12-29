# System architecture

The platform runs as a local batch pipeline with two interactive interfaces. The static interface can be hosted independently after export. Streamlit and FastAPI use the Python models. Start with [run_pipeline.py](../src/run_pipeline.py) to reproduce the dependency order.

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
    M --> X[Static asset export]
    B --> X
    C --> X
    P --> X
    D --> X
    X --> H[Browser dashboard and compact inference]
```

## Data contracts

| Boundary | Grain and responsibility |
|---|---|
| Simulator to warehouse | One row per order or ticket. Order, warehouse, SKU and brand keys support joins. Ten SQL checks gate downstream mart creation and export. |
| Marts to reporting | Daily pulse includes ticket totals, breaches, resolution sums and scored CSAT counts. Period rates divide summed numerators by summed denominators. |
| Order cohorts | The seven-day view counts distinct contacted orders by placement date and warehouse. Recent orders with incomplete follow-up are excluded. Daily ticket volume per 100 orders is a separate workload measure. |
| Model to detector | Predicted intents feed rolling count baselines by platform, brand, warehouse and city tier. Evaluation matches alerts against the four injected incidents after detection. Replay includes training-period dates. |
| Detector to costing | Excess ticket volume above baseline times observed simulated unit support cost. The portfolio estimate sums the four disjoint matched scenarios. Cross-dimensional alerts can refer to the same event. |
| Policy to agent | The Python service ranks policy documents and fills a reviewed reply template. A human checks eligibility and order state before acting. Browser inference uses compact weights and may disagree with Python. |

## Operating and verification model

Run one pipeline writer at a time and publish snapshots only after a successful rebuild and test run. A failed stage can leave mixed-generation files in the local workspace. Rerun the complete pipeline before publishing. Static hosting requires only the web directory. Rebuild the ignored DuckDB file before running database tests on a fresh clone.

The tests exercise data integrity, held-out model metrics, injected incidents, draft citations, API routes, workbook contents and agreement between exported dashboard counts and ticket facts. Incident truth supplies retrospective scenario explanations. A live analyst would verify a suspected scanner, carrier or vendor issue against separate operational evidence.

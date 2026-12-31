# Historical data

Olist supplied the [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The derived olist-monthly.json is distributed under the same license. Changes include grouping by purchase month, aggregating item, payment and review records per order, and calculating delivery outcomes. No raw order identifiers, review text or customer addresses are exported.

Download the source ZIP and run python src/import_olist.py PATH_TO_ZIP with the project environment. The importer checks order uniqueness, counts, merchandise value and payment totals. Months at the edges have partial coverage. Payment amounts are BRL collections, not profit. The late rate counts delivered orders with both dates where the delivery calendar date exceeds the estimated calendar date. Review averages weight review records. Historical evidence does not include support tickets, SLA breaches, causal intervention effects or warehouse operating costs. Those features belong to the separately labeled simulation.

## Rebuild the historical release

Run these from the repository root after installing requirements. Replace the archive path with the ZIP downloaded from Kaggle.

    python src/import_olist.py PATH_TO_ZIP
    python src/olist_breakdowns.py PATH_TO_ZIP
    python src/evaluate_olist_delay.py PATH_TO_ZIP
    python src/olist_reports.py

Copy outputs/olist_delay_evaluation.json to web/data/olist-delay.json after evaluation. Verify with python -m pytest -q after running the simulation pipeline.

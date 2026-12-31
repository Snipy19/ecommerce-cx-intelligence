# Olist data dictionary

The historical importer uses the Brazilian marketplace CSV files in the Kaggle archive. The source ZIP stays outside Git. Run the commands in [data sources](DATA_SOURCES.md).

| Export | Grain | Meaning |
|---|---|---|
| olist-monthly.json | Purchase month | Order, cancellation and delivery counts, merchandise, freight, payments, review-score sums and response counts |
| geography | Month and customer state | Order and eligible delivery counts, late deliveries and payments in BRL |
| categories | Month and product category | Item price sum and item count, using English translations where available |
| sellers | Month and rank band | Merchandise totals for the highest ten sellers by price sum versus other sellers |
| payments | Month and payment type | Payment value summed across split tenders |
| ratings | Month, delivery outcome and stars | Count of review records |
| themes | Month and Portuguese keyword family | Number of matching reviews and those rated one or two |
| cohorts | First delivered purchase month and active purchase month | Unique delivered buyers observed in each cell and starting cohort size |
| segments | Full snapshot | Customer count, order count, payment sum and median days since last delivered purchase |
| duration | Month | Mean, median and 90th percentile delivery duration in days |
| quality | Archive | Coverage, distinct orders, review counts and invalid time checks |
| olist-delay.json | Test period | Logistic model benchmark, calibration and threshold diagnostics |

The static reports use these aggregate exports. The individual buyer, seller and transaction keys remain local.

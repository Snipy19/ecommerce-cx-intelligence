# Portfolio presentation

## Resume bullets

- Reconciled 99,441 historical Brazilian marketplace orders and BRL 16.01 million in payment records using DuckDB, with separate order-grain aggregates to prevent join inflation.
- Evaluated purchase-time delivery risk on 25,352 later orders, achieving 0.672 ROC-AUC and 0.102 average precision against a 0.044 constant-score baseline.
- Built a support simulation covering 19,162 tickets, detected four injected incidents, and quantified the operational trade-off with 75 strict matches among 267 alerts.

## LinkedIn project description

E-commerce CX Intelligence explores what an operations team could have learned from historical Brazilian marketplace orders. I used SQL to reconcile sales and payments, evaluated delivery predictions on later orders, and built a browser dashboard for exploring the denominators behind service metrics. A separate simulation demonstrates policy-assisted support triage and the economics of a proposed warehouse pilot.

## GitHub description and topics

Historical Olist operations analytics and a separately labeled support-triage simulation built with DuckDB, Python and a static dashboard.

Topics: ecommerce, customer-experience, duckdb, business-intelligence, delivery-analytics, machine-learning, power-bi, excel, vercel.

## Interview introduction

My starting question was whether an operations manager could identify a delivery problem early enough to investigate it. I used Olist orders for historical evidence and kept the synthetic support case separate because Olist does not contain ticket queues or scanner logs. I aggregated payments and items before joining them to orders, then checked totals against the originals. The historical dashboard lets a manager inspect late arrivals and their denominator by purchase month. The prediction experiment used only information available at purchase and excluded training labels that had not matured. It improved average precision over a constant score, but a live intervention would still need a pilot. The simulation demonstrates that next decision using a warehouse audit and an editable break-even calculation.

## Five-minute demonstration

1. **0:00–1:00** Open the historical dashboard. Identify Olist attribution, historical dates and BRL.
2. **1:00–2:00** Select a month and explain eligible deliveries. Download the filtered CSV and compare its numerator and denominator with the displayed percentage.
3. **2:00–3:00** Open the delay model card. Discuss purchase-time features, the chronological holdout and the average-precision baseline.
4. **3:00–4:00** Open Support simulation. Identify the simulation disclosure and inspect the Mumbai incident.
5. **4:00–5:00** Open the Excel pilot sheet. Change the proposed spend and explain when an audit is preferable to immediate rollout.

## Technical interview questions

| Question | Answer |
|---|---|
| What is the join grain? | One row per order after independently aggregating items, payments and reviews. |
| How do you catch fan-out? | Check order uniqueness and reconcile the sum of output payments and merchandise to raw line totals. |
| Why SQL and DuckDB? | Local joins and aggregation are reproducible without a managed database. |
| How is lateness defined? | Actual delivery calendar date later than estimated date among delivered orders with both dates. |
| Why include a temporal holdout? | It approximates ranking purchases made after model training. |
| How are delayed labels handled? | Training requires both purchase and delivery before the cutoff. |
| Which features are available at scoring? | Promise horizon, purchase hour and weekend status. |
| Why report average precision? | Rare positives make ranking quality near the top important. Compare to the positive prevalence. |
| What leaves the historical importer? | Monthly counts, sums and rating totals. Raw identities and review text stay outside the public payload. |
| Why a static deployment? | The historical aggregates fit in the browser, so the demo requires no persistent Python server. |

## Business interview questions

| Question | Answer |
|---|---|
| How large is the historical population? | 99,441 orders spanning purchase months from September 2016 to October 2018. |
| How many deliveries were late? | 6,534 of 96,470 eligible delivered orders. |
| Why exclude cancellations? | A canceled order has no completed delivery outcome. |
| What does payment value represent? | Recorded payments, including split tenders. Margin would require additional cost evidence. |
| How should a manager compare months? | Start with eligible volumes and account for partial boundary months and order mix. |
| Are reviews a support queue? | Reviews record customer ratings. Ticket and escalation workflows use separate simulated data. |
| What can the delay score support? | Prioritizing a limited investigation queue after validating costs and capacity. |
| Why audit Mumbai? | Wrong and missing items were concentrated in Mumbai during an injected simulation incident. |
| What is the pilot break-even point? | At 50% preventability, half of INR 23,049 modeled excess cost, or INR 11,524.50. |
| How would you judge a live pilot? | Compare affected contacts per fulfilled order across comparable operations while monitoring packing time and actual intervention costs. |

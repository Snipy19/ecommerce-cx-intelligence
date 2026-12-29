# Power BI Desktop Build Guide (10-Minute Import)

Open [CX Operations/CX.pbip](CX%20Operations/CX.pbip) in Power BI Desktop. Choose Refresh to load the embedded synthetic snapshot. Select August and Mumbai on Warehouse Investigation to explore the incident. The following instructions cover building an additional model using the detailed CSV exports.

## 1. Load Data (`Get Data -> Text/CSV`)
Import every CSV from `powerbi/star_schema/`:
- `dim_date.csv` (Mark as Date Table on `full_date`)
- `dim_brands.csv`
- `dim_skus.csv`
- `dim_customers.csv`
- `dim_warehouses.csv`
- `dim_agents.csv`
- `fact_orders.csv`
- `fact_tickets.csv`
- `daily_spike_alerts.csv` (disconnected or joined on `alert_date` -> `dim_date[full_date]`)
- `intervention_did.csv`

## 2. Create Relationships (Model View)
All **One-to-Many (`1:*`)**, Single cross-filter direction:
- `dim_date[full_date]` -> `fact_orders[order_date]` & `fact_tickets[ticket_date]`
- `dim_brands[brand_id]` -> `fact_orders[brand_id]` & `fact_tickets[brand_id]`
- `dim_skus[sku_id]` -> `fact_orders[sku_id]` & `fact_tickets[sku_id]`
- `dim_customers[customer_id]` -> `fact_orders[customer_id]` & `fact_tickets[customer_id]`
- `dim_warehouses[warehouse_id]` -> `fact_orders[warehouse_id]` & `fact_tickets[warehouse_id]`
- `dim_agents[agent_id]` -> `fact_tickets[agent_id]`

## 3. Add Measures
Create a blank table `_Measures` and paste the formulas from `dax_measures.dax`.

## 4. Recommended 4 Pages
1. **Executive CX Pulse:** KPI cards (`Total Tickets`, `Contact Rate %`, `SLA Breach %`, `Avg CSAT`, `Dispute Exposure (INR)`), daily trend line with `Tickets 28d Rolling Avg`, Intent Pareto bar chart.
2. **Spike Alerts & RCA Matrix:** Slicers (`severity`, `dimension`, `intent_category`), Matrix of `warehouse_name × brand_name × intent_category` showing `Total Tickets` & `SLA Breach %` to isolate warehouse vs brand issues.
3. **Post-Purchase Disputes & Cohorts:** Channel × Urgency table, `city_tier × customer_segment` heatmap for `Repeat Contact 7d %`, `Negative Sentiment %` by channel.
4. **Action Tracker & Impact (DiD):** Bar chart of `intervention_did` (`treat_pre_pct` vs `treat_post_pct` and `did_impact_pp`).

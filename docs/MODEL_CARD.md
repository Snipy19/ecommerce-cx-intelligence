# Olist delivery delay risk

The experiment ranks delivered orders by late-arrival risk at purchase. Logistic regression uses promised calendar days, purchase hour and weekend status. It trains only on orders purchased and delivered before May 1, 2018. Later purchases form the holdout. Orders still in transit at the cutoff do not supply training labels. The delivered-only population excludes cancellations and missing dates.

The model achieved ROC-AUC 0.672 and average precision 0.102 on 25,352 holdout orders, compared with 0.044 average precision for a constant predictor. This supports limited historical ranking ability. Thresholds, outreach effects and contemporary-market calibration require separate validation. Run python src/evaluate_olist_delay.py PATH_TO_ZIP and inspect outputs/olist_delay_evaluation.json.

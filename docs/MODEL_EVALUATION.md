# Delivery-risk operating point

A separate February–April 2018 validation population of 17,563 orders supplied the maximum-F1 threshold. Its labels were available before May. The final model was refit on matured pre-May labels. Applied unchanged in the later period, the 0.04593 threshold flagged all but two of 25,352 orders. It found 1,115 late deliveries but generated 24,235 false positives. Recall was 1.00, precision 0.0440, and F1 0.0843. This operating point is unsuitable for a staffed alert queue. Ranking performance alone does not establish an economical threshold.

The evaluation JSON includes a five-bin reliability comparison, standardized logistic coefficients, sample counts, threshold, confusion matrix, Brier score and precision-recall baseline. Promised days had the largest absolute standardized coefficient. Coefficients describe association under this model. Population drift and the delivered-only sampling frame limit generalization.

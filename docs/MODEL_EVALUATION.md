# Delivery-risk operating point

A separate February–April 2018 validation population of 17,563 orders supplied the maximum-F1 threshold. Its labels were available before May. The final model was refit on matured pre-May labels. Applied unchanged in the later period, the 0.04593 threshold flagged all but two of 25,352 orders. It found 1,115 late deliveries but generated 24,235 false positives. Recall was 1.00, precision 0.0440, and F1 0.0843. This operating point is unsuitable for a staffed alert queue. Ranking performance alone does not establish an economical threshold.

The evaluation JSON includes a five-bin reliability comparison, standardized logistic coefficients, sample counts, threshold, confusion matrix, Brier score and precision-recall baseline. Promised days had the largest absolute standardized coefficient. Coefficients describe association under this model. Population drift and the delivered-only sampling frame limit generalization.

## Review rating proxy

Run python src/olist_reviews.py PATH_TO_ZIP. A fixed sample of 300 distinct messages of 60 or more characters yielded 298 Portuguese and two Italian language predictions. This is a sample-based language estimate. The classifier uses normalized word unigrams and bigrams from unique comments to distinguish one or two stars from four or five. Three-star ratings are excluded. The first occurrence of each normalized comment is retained to reduce train/test duplication. The split uses review answer timestamp on May 1, 2018. The 23,003 earlier comments trained a balanced logistic regression. On 8,794 later comments, macro-F1 reached 0.907 versus 0.417 for the training majority class. The target is star-rating polarity. Independent human sentiment labels are unavailable.

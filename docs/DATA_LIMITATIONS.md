# Scope and limitations

Olist covers historical Brazilian marketplace activity, with incomplete early and late months. Customer identity uses the supplied unique-customer key, which may miss activity outside the sample. Only observed cohort cells are shown. The newest cohorts have less time to return. Segment rules take the last observed purchase timestamp as reference. High-value repeat buyers have multiple delivered purchases and at least upper-quartile total spend. Remaining buyers fall into recent (60 days or less), inactive (over 180 days) and occasional groups.

Portuguese keywords are lowercased and stripped of accents. Delivery, product, packaging and service families can overlap. Star ratings are satisfaction proxies. Language identification uses a 300-comment sample. The held-out polarity evaluation uses star ratings as a proxy for sentiment. Seller groups are re-ranked within each month. Payment amounts cannot establish margins. The India simulation is a separate exercise with generated support data.

Data quality checks retain missing delivery observations in order totals. Counts of missing delivery dates and negative transit intervals are published in the quality object. The model benchmark only covers delivered orders with complete outcome information.

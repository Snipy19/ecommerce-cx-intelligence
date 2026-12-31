# Implementation progress

Development branch: feature/cx-intelligence-v2. Baseline: 7614fbc. Public baseline: https://ecommerce-cx-intelligence.vercel.app

The audit and baseline tests are complete. Historical import, historical dashboard, model evaluation, design changes, deployment and acceptance checks are pending. The original simulation remains available. Use git log --oneline main..HEAD for milestone identifiers.
4403a03 recorded the passing baseline. The Olist archive now reconciles 99,441 orders, 96,470 eligible deliveries and BRL 16,008,872.12 in payment records.
dba5939 published the historical importer. The historical default page now renders in Edge, switches themes, filters the trend and fits a 390px viewport. The prior dashboard remains at simulation.html.
cf55190 published the historical dashboard. Delivery-risk evaluation ran on 25,352 later purchases with a strictly historical training-label cutoff.
9c68742 published the delay benchmark. The historical preview reached READY on Vercel Hobby. The local mobile smoke check and aggregate regression checks cover the new entry point.
fc75448 added snapshot regression coverage. PR #1 opened; interview materials prepared from the release evidence.
Follow-up: rebuilt Olist customer, seller, category, review and geography marts from source. Regression checks reconcile sales, reviews and customer counts.
0a0756c published the historical breakdowns. Temporal validation of the delay threshold exposed 24,235 false positives on holdout; see MODEL_EVALUATION.md.
0e26abd adds calibration and operating-point diagnostics. Historical Excel and Power BI project ZIP now build directly from reconciled aggregate exports.
88d8257 published both historical reports. Edge verified nine analysis views, CSV and report downloads, persistent theme, URL restoration, reduced motion, unavailable data and widths from 320 to 1440 px.
de59d97 published the interactive dashboard. PR 2 tracks the historical analysis release, data dictionary, metric definitions and deployment checks.
3800804 documented the release. PR 2 merged at d95a528. Browser tests verified six supported evidence questions, incident and financial exports, and zero-spend ROI handling.
9ab5ede added the decision workspace. The Linux workflow now exercises the same interactions in Chromium after pytest.

First-visit guide and boxed navigation tested in Edge, including dismissal, reload, reopening and completion. Deep links skip the automatic guide.
0dc2bb4 delivered the guide. Review evaluation used 8,794 held-out comments. Only aggregate metrics are published.
3b4cf79 added the review benchmark. Verified date range, all six selectable trends and period-specific evidence in browser tests.
3e5d22d added monthly trends. PR 4 merged to main at 6127e08. Public browser checks passed. Historical Power BI refresh remains unverified after a Windows out-of-memory error.

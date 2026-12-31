# Verification

Run python src/run_pipeline.py before python -m pytest -q in a fresh environment. Historical tests use the checked-in aggregate snapshots and require no Kaggle credential.

For the browser suite install playwright with pip. On Windows run python tests/history_browser.py with Edge installed. On Linux install Chromium through python -m playwright install --with-deps chromium and set BROWSER_CHANNEL=chromium. Set CHECK_URL to the deployment root to test the remote release.

The suite checks filter changes, nine analytical views, zero matches, download nonemptiness, page reload, theme persistence, mobile widths, simulated charts, reduced motion and failed data requests. Desktop report rendering and formal assistive technology certification remain outside this automated coverage.

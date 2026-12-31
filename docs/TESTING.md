# Verification

Download [axe-core 4.10.3](https://cdn.jsdelivr.net/npm/axe-core@4.10.3/axe.min.js) to a temporary directory and run `python tests/accessibility_browser.py PATH_TO_AXE_JS` with Playwright and Edge. The runner verifies the file digest before injection. The library is never shipped to visitors.

The test checks the guide, item comparison, dark dashboard and five simulation pages against automated WCAG A and AA rules. It also checks page overflow at 320 pixels. Manual screen-reader testing and interpretation of complex charts remain separate tasks.

Run python src/run_pipeline.py before python -m pytest -q in a fresh environment. Historical tests use the checked-in aggregate snapshots and require no Kaggle credential.

For the browser suite install playwright with pip. On Windows run python tests/history_browser.py with Edge installed. On Linux install Chromium through python -m playwright install --with-deps chromium and set BROWSER_CHANNEL=chromium. Set CHECK_URL to the deployment root to test the remote release.

The suite checks filter changes, nine analytical views, zero matches, download nonemptiness, page reload, theme persistence, mobile widths, simulated charts, reduced motion and failed data requests. Desktop report rendering and formal assistive technology certification remain outside this automated coverage.

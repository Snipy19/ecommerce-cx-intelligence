# Baseline audit

The repository started at 7614fbc on main with a clean working tree. The baseline passed 11 pytest checks and loaded the Streamlit executive view through AppTest. The static production alias returned HTTP 200 and the expected dashboard branding.

| Finding | Evidence | Priority | Status |
|---|---|---|---|
| Default dataset is simulated | Seeded generator, dataset disclosure and static dashboard payload | High | Historical integration required |
| Browser startup loads model weights before showing any analysis | Parallel fetch in web/app.js init | Medium | Separate the historical entry point |
| Detector has substantial review burden | 75 strict matches across 267 simulated alerts | High | Preserve disclosed evaluation scope |
| Vercel session needs renewal | Deployment management API returned invalidToken | Operational | Public URL verified independently |
| Test dependency has a deprecation warning | FastAPI TestClient through Starlette | Low | Baseline tests pass |

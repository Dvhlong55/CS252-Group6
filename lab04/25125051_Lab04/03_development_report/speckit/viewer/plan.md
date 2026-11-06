# Implementation Plan - Route Demo Viewer

Branch `docs/lab04-25125051`. Date 2026-11-06. Specification [spec.md](spec.md).

## Summary
Build a small Streamlit entry point around the documented public routing facade. Put deterministic formatting, overlay construction and Folium geometry in a separate importable module. Preserve the existing API and keep all viewer source within its Lab04 directory.

## Technical Context
- Language Python 3.11.
- Dependencies Streamlit, Folium, streamlit-folium, existing SmartRoute package, Pytest, Pillow and Playwright for evidence.
- Storage committed base graph cache plus read-only fixture. Request state lives in Streamlit widgets.
- Testing fixture-level formatting/style tests, real graph hazard assertions, HTTP process smoke and offline browser capture.
- Target local development browser on macOS, with Linux-compatible Python and headless Chromium tooling.
- Performance goal warm route calculation and map creation below 5 seconds.
- Constraints no remote tiles, no runtime download, no routing-code modifications, up to 2 API-provided alternatives.

## Constitution Check
Public `plan_route` handles validation, vehicle access, search and verification. `default_graph` loads the immutable cached graph. `render.py` may read graph geometry, `Vehicle`, `RouteResult` and the documented `DictOverlay` simulation stub. Display styling tests compare the agreed clearance policy without calculating route weights.

The inherited strict gate fails only its historical scope audit. This is retained as SC-005/R2 acceptance debt. All baseline executable checks and thresholds passed. The separate viewer work proceeds while the gate repair branch is stopped.

## Research and decisions
The installed Spec Kit version replaced the requested `--ai` option with `--integration`. Initialization succeeded with `--integration codex --non-interactive --ignore-agent-tools --force` after the first attempt failed. The fetched revision is recorded in `../../evidence/spec_kit_first_attempt.txt`. Templates were inspected directly. The agent executes the constitution → specification → plan → tasks → implementation sequence with user-required paths and commits. This session has no slash-command dispatch interface, so the installed templates guide the phase documents. CLI scaffolding and authored documents are distinguished in the report.

The manifest lacks landmark coordinates. Use the source demonstration's Bạch Đằng origin, downstream destination and approach node. Inspect cached geometry to label them accurately. Folium with `tiles=None` and streamlit-folium's packaged component gives an interactive offline street context. Browser verification blocks external requests to test that assumption.

Use a query parameter for reproducible capture scenarios. Widget values still control the app, and comparisons call the same public API twice. Route metrics must use finite-value formatting so missing routes show an em dash and a failed verifier state instead of a misleading zero ETA.

## Project Structure

All source paths below are under `lab04/25125051_Lab04/01_source_code/route_demo_viewer/`.

```text
app.py
render.py
requirements-viewer.txt
README.md
capture_screenshots.py
tests/conftest.py
tests/test_render.py
tests/test_scenarios.py
tests/test_smoke.py
```

Spec artifacts live under `lab04/25125051_Lab04/03_development_report/speckit/viewer/`. Evidence lives under `lab04/25125051_Lab04/03_development_report/evidence/`. Browser images and captions live under `lab04/25125051_Lab04/02_screenshots/`.

## Data Model and Contracts
`make_overlay(kind, depth, departure)` returns a fresh static `DictOverlay` for the named keyed edge, or None. Reports use the supplied departure epoch, zero decay and a long simulation horizon. `format_metrics(result, vehicle)` returns labelled display strings. `hazard_style(state, vehicle)` returns a red style and dashed flag for impassability. `build_map(graph, result, vehicle, overlay, departure)` builds a Folium map using original road geometries and accepted route coordinates. These functions never mutate the graph or result.

The app calls `plan_route` with the selected coordinates/nodes, timezone-aware epoch, vehicle, model, algorithm, explicit graph, overlay and `k_alternatives=2`. Successful/degraded statuses mean the API accepted independent verification. Failure statuses retain the API explanation. Browser scenarios expose machine-readable result JSON in an expander for capture assertions.

## Verification and delivery
Write tests before render implementation and save the expected initial import failure. Run the viewer tests, then the unchanged gate again in a disposable checkout with the same routing tree. Capture both actual CLI output and real browser pages, validate their pixels, document every observation and commit source before capture. Recheck the constitution after design and after implementation. No extension hooks are configured in the isolated scaffold.

## Quickstart
From the repository root, install the main requirements and `requirements-viewer.txt` using a Python virtual environment. Run `python -m streamlit run lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py --server.headless=true --browser.gatherUsageStats=false`. The viewer README will contain the complete executable commands.

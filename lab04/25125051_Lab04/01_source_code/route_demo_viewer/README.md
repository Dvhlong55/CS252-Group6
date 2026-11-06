# Route Demo Viewer

A separate Lab04 demonstration of Nguyễn Thái Bảo's M2/M8 routing module. Hoàng Long owns the team's integrated UI. This viewer calls the documented public API and reads the committed graph cache. Flood, closure and travel-time assumptions are simulation inputs.

## Install and run

From the repository root with Python 3.11 or newer.

```bash
python3.11 -m venv .cache/lab04/venv
.cache/lab04/venv/bin/python -m pip install -r requirements.txt -e .
.cache/lab04/venv/bin/python -m pip install -r lab04/25125051_Lab04/01_source_code/route_demo_viewer/requirements-viewer.txt
.cache/lab04/venv/bin/python -m streamlit run lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py --server.headless=true --server.port=8504 --browser.gatherUsageStats=false
```

Open `http://localhost:8504`. Presets are exact OSM nodes from `benchmarks/routing/defense_demo.py`, the source of `docs/routing/evidence/demo_manifest.csv`. The manifest contains results, so the viewer labels street/demo positions from the cached graph. Manual inputs use latitude then longitude. Departure is ICT. V1 optimizes metres, while V2/V3 optimize seconds. The API may reject hazard-unaware baseline results.

The map draws cached OSM road geometry with vendored Leaflet 1.9.3 assets embedded as data URLs and displayed by streamlit-folium. No basemap tiles are requested. Red marks the simulated Bạch Đằng edge, with dashed red when it is impassable for the selected vehicle. A marker keeps the short segment visible. API-provided alternatives are grey. All values come from returned results, including runtime measured by the API.

## Verify and capture

```bash
.cache/lab04/venv/bin/python -m pytest lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests -q
.cache/lab04/venv/bin/python -m playwright install chromium
.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504
```

The capture script runs the existing CLI, reruns viewer tests, loads real browser scenarios, blocks external browser requests, checks API payloads and writes screenshots plus provenance. It expects the saved final routing gate evidence. The terminal evidence renders the actual final gate status. Regenerate S08 alone with `capture_screenshots.py --tests-only` after the routing-gate helper finishes.

Supported reproducible scenario query values are `normal`, `flood_scooter`, `flood_suv`, `closure` and `compare`. Changing sidebar controls recomputes the request. Warm performance excludes graph loading and includes API calculation plus map construction. The smoke test starts its own temporary server and cleans up the process.

## Attribution

© OpenStreetMap contributors, ODbL 1.0. Road topology is real cached OSM data. Hazard depths and traffic outcomes are simulated. Every result remains subject to the limitations documented in `docs/routing/INTEGRATION.md` and `docs/routing/DECISIONS.md`.

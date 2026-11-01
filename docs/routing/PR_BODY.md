# feat: verified Bình Thạnh graph and FIFO routing (M2/M8)
Author: Nguyễn Thái Bảo, Group 6. AI-assisted implementation; **Human review pending**.
Attribution: © OpenStreetMap contributors (ODbL); GADM 4.1 polygon; Microsoft footprint sample (CDLA-Permissive2.0).
Base: `demo` · Head: `feat/osm-routing` · Reviewer: Dvhlong55. Never target `main`.

## Problem and result
Route selection must reject forbidden water/closures and remain reproducible offline.
This corrects the pilot boundary and access tags, adds opt-in FIFO forecasts, and exposes KPI shortfalls with independent simulation evidence.
[Report, scorecard and comparisons](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/REPORT_graph_routing.md).

## Changes
- Validated polygon, clipped graph tracks and shared live/cache tag handling.
- Trip/edge safety units, three frozen truth regimes, fair dynamic I1, graph-access measurements.
- V3-TD forecast envelope, verifier, regression/safety/performance gates and offline defense demos.

## Run from repository root
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -e .
.venv/bin/python benchmarks/routing/quality_gate.py --label review
.venv/bin/python -m smartroute.routing.cli --from '10.8016,106.7110' --to '10.7950,106.7218' --vehicle SCOOTER_AUTO --model V3
.venv/bin/python benchmarks/routing/defense_demo.py
```

## Gate results
| Check | Result / evidence |
|---|---|
| Ruff / format / mypy | PASS; saved task gate logs |
| Offline tests / coverage | PASS; ≥92% overall, search/costs/verify ≥95% |
| Oracle / golden | ≥300 examples; 60 unchanged records |
| Safety | 500 snapshot + 500 TD cases; zero model-input violations |
| Performance | 200 OD per mode; snapshot p50≤50/p95≤200 ms, TD p95≤300 ms |
| Load / memory | ≤3 s / ≤500 MiB |
| Benchmark | Three families ×50 OD ×2 vehicles ×3 truth regimes; simulation |
| Scope | No new teammate/main edits; historical main diff predates this run |
[Latest numbers](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/evidence/quality_metrics.csv).

## Integration
- Long: unchanged `plan_route` / Folium / GeoJSON; [contract](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/INTEGRATION.md).
- Dũng: existing W_eff bridge; TD needs declared breakpoints; [contract](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/INTEGRATION.md).
- Đức Toàn: existing signal_delay bridge and seconds; [contract](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/INTEGRATION.md).
- Phúc: snapshot overlay or immutable ForecastOverlay; [contract](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/INTEGRATION.md).
- Duy: agreed H_SAFE vehicle clearances unchanged; [contract](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/INTEGRATION.md).
- Thanh Toàn: seeded CSV harness and truth regimes; [contract](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/INTEGRATION.md).

## Known limitations
- OSM refresh is blocked; far-east Thanh Đa roads and independent river geometry remain incomplete.
- Building centroids derive from imagery; entrances, access walks and real travel demand remain unverified.
- ETA/savings targets are NOT MET; simulation cannot establish field safety.
- TD has sticky infinity, a finite horizon and no penalty alternatives; entry safety excludes within-edge evolution.
- Historical cohorts differ; turn/lane restrictions and calibrated field data remain future work.

## Checklist
- [x] Technical gates, offline evidence and existing bridge names preserved.
- [x] Original targets, failed experiments and prior results remain visible.
- [ ] Bảo personally reviews code and rehearses the defense.
- [ ] Team lead creates `demo` if absent; then open the PR into `demo` only.

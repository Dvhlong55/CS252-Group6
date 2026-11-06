# fix(routing): refresh Thanh Đa road coverage with retained OSM evidence
Author: Nguyễn Thái Bảo, Group 6. AI-assisted implementation; **Human review pending**.
Attribution: © OpenStreetMap contributors (ODbL); GADM 4.1; Microsoft footprint sample (CDLA-Permissive2.0).
Base: `demo` · Head: `feat/osm-routing`. Never target `main`.

## Problem and result
The old graphs omitted far-east Thanh Đa roads inside the existing GADM polygon.
Nineteen fresh official OSM map API responses now support G-A 3,160 nodes/6,979 edges and G-B 9,654/21,928.
Physical road coverage improves 88.140%→95.697% (G-A) and 90.746%→97.370% (G-B), using the same fresh reference.
Far-east nodes improve 0→71/191; the coarse requested box already contained 147/221 nodes before refresh.
[Report](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/REPORT_graph_routing.md) · [Coverage/provenance](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/evidence/ROAD_COVERAGE.md).

## Changes
- Retain lossless raw responses, checksums and pre-refresh graphs/KPIs; replay through the unchanged builder without HTTP-cache fallback.
- Measure physical road unions inside GADM; keep missing roads in the denominator and count reverse edges once; add four acceptance/control tests.
- Preserve boundary, filters, routing semantics, truth parameters, thresholds and all 60 goldens; regenerate seed42 evidence and reports.
- Add Duan et al. (2025) literature discussion only: no implementation, benchmark or measured speedup; re-grade only 1.2/3.5/4.2/4.7, unchanged.

## Reproduce from repository root
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -e .
.venv/bin/python benchmarks/routing/quality_gate.py --label review
.venv/bin/python benchmarks/routing/defense_demo.py
```

## Recorded validation
| Check | Result / evidence |
|---|---|
| Ruff / format / mypy | PASS; 15 typed routing modules |
| Offline tests / coverage | 121 passed; 93.425% overall; search 97.059%, costs 97.500%, verify 95.946% |
| Golden / safety | 60 unchanged records; two 500-case sweeps, zero model-input violations |
| Engine latency, 200 pairs/mode | Snapshot p50/p95 17.509/51.030 ms; TD 80.234/182.914 ms |
| Load / peak memory | Snapshot 0.914 s/258.953 MiB; TD 0.860 s/275.250 MiB |
| Benchmark | Seed42, 50 OD/family; V3 269/300 safe; mid-trip TD 97/100 |
| Original KPIs | MAPE 11.303% and savings 8.078% (151 pairs): NOT MET; field safety unmeasured |
| Scope | No new teammate/main edits; historical main diff predates this run |
[Completed gate](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/evidence/round3_fresh_gate.txt) · [Scorecard](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/evidence/kpi_scorecard.csv).

## Integration — existing contracts unchanged
- Long: `plan_route`, Folium and GeoJSON; [contract](https://github.com/Dvhlong55/CS252-Group6/blob/feat/osm-routing/docs/routing/INTEGRATION.md).
- Dũng: W_eff bridge; TD requires declared breakpoints.
- Đức Toàn: signal_delay bridge and seconds.
- Phúc: snapshot overlay or immutable ForecastOverlay.
- Duy: agreed H_SAFE vehicle clearances.
- Thanh Toàn: seeded CSV harness and frozen truth regimes.

## Remaining limitations
- G-A/G-B still miss 11.477/12.215 km of eligible raw roads; independent river-water validation remains unresolved.
- Live map reads are not an atomic OSM snapshot; imagery centroids are not surveyed entrances or observed demand.
- Historical OD/cohorts and F3/F5 timing differ; KPI changes are not causal road-refresh gains.
- Simulation cannot establish field safety; TD retains sticky infinity, a finite horizon and no penalty alternatives.
- Entry safety excludes within-edge changes; turn/lane restrictions and field calibration remain future work.

## Human follow-up
- [ ] Bảo personally reviews the code and rehearses the defense; no completed review is claimed.
- [ ] Team lead supplies `demo` if absent; create/update only the matching feature→demo PR once available.

# feat: Bình Thạnh OSM graph and deterministic routing (M2/M8)

**Intended base:** `demo`  
**Head:** `feat/osm-routing`  
**Requested reviewer:** `Dvhlong55` (team lead)  
**Release note:** `demo` was absent on 2026-11-01. This complete body is the
explicitly authorized fallback; do not silently target `main` or merge anything.

## Problem and resulting behavior

SmartRoute needs a reproducible offline road graph and explainable routing that
cannot trade time savings for forbidden flood/closure edges. This adds M2 and M8
under `src/smartroute/routing` without changing teammate implementation folders.
The cached motorbike-aware graph contains 15,893 nodes and 35,813 directed keyed
edges; the 220-node fixture is extracted from real OSM near Hàng Xanh. The car-only
comparison graph is also committed. Both full caches are gzip-compressed with
checksums and OSM/ODbL attribution.

The public facade validates/snaps endpoints, selects V1/V2/V3, runs hand-written
heap Dijkstra/A*, independently verifies arrivals and hazards, and returns up to
two verified diverse alternatives. It provides seconds-by-component, metres,
clearance metrics, Folium coordinates and GeoJSON. A synthetic 0.32 m flood on
the demo edge causes a scooter detour while an SUV may retain the penalized edge.

## How to run

Python >=3.10; development and clean-environment audit used Python 3.11.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -e .

# Offline demo using the committed full cache:
.venv/bin/python -m smartroute.routing.cli --from '10.8016,106.7110' --to '10.7950,106.7218' --vehicle SCOOTER_AUTO --model V3

# Explicit online rebuild only; not needed for tests/demo:
.venv/bin/python -m smartroute.routing.graph_builder --build --fixture

# Quality gate:
.venv/bin/ruff check src/smartroute/routing tests/routing benchmarks/routing
.venv/bin/ruff format --check src/smartroute/routing tests/routing benchmarks/routing
.venv/bin/mypy src/smartroute/routing
.venv/bin/pytest -m 'not network' --cov=smartroute.routing --cov-report=term-missing --cov-fail-under=90 -q
.venv/bin/pytest -m perf -q

# Simulated evidence, fully offline, seed 42:
.venv/bin/python benchmarks/routing/run_benchmarks.py --seed 42
```

Full scooter/SUV commands and a two-minute script are in
`docs/routing/DEFENSE_QA_vi.md`. The runtime has no network download fallback.
The report is `docs/routing/REPORT_graph_routing.md`; rendered diagrams and raw
measurements are in `docs/routing/evidence/`.

## Public API

```python
from smartroute.routing import plan_route, Vehicle
result = plan_route(
    (10.8016, 106.7110), (10.7950, 106.7218),
    depart_at=1794479400.0,
    vehicle=Vehicle.SCOOTER_AUTO,
    cost_model="V3", algorithm="astar",
    overlay=hazard_overlay, k_alternatives=2,
)
folium_coords = result.coords             # (lat, lon)
geojson = result.to_geojson()             # [lon, lat]
payload = result.to_dict()               # deterministic; excludes observed latency
metrics = result.to_dict(include_telemetry=True)
```

Inputs accept coordinate pairs or integer OSM nodes. Departures are epoch seconds,
water depths/metres are explicit, and hard exclusion uses `math.inf`. Statuses are
OK, NO_SAFE_ROUTE, DEGRADED_DATA and INVALID_INPUT. V1 optimizes distance while
keeping ETA fields in seconds. First-call graph loading and optional alternatives
are separate from the 200-pair best-route performance target.

## Integration ownership

No teammate implementation branches existed at reconnaissance or final fetch.
The optional bridge exports are documented and tested in missing/present modes:

| Teammate | Boundary |
|---|---|
| Dũng | `smartroute_integrations.weff.W_eff(edge,data,arrival_epoch,vehicle)` → seconds + CostBreakdown |
| Đức Toàn | `smartroute_integrations.signal.signal_delay(R,G,CF)` → seconds |
| Phúc | `smartroute_integrations.overlay.overlay.get(edge,epoch)` and `is_stale(epoch)` |
| Duy | `smartroute_integrations.clearance.H_SAFE`, four agreed metre thresholds |
| Long | `plan_route`, statuses, Folium coordinates, GeoJSON; complete snippet in INTEGRATION.md |
| Thanh Toàn | explicit graph/overlay inputs, raw scenario and algorithm CSV, measured counters |

These are opt-in bridges, not fabricated claims about existing teammate APIs.
The shared AI declaration only received the requested new appendix. The rest of
this change is confined to owned routing paths and additive packaging/dependencies.

## Validation and audit

- **88 tests passed**, with the explicit network test excluded by design.
- **94.52% overall coverage**, **97.06% search**, **97.50% costs**.
- 300 Hypothesis oracle examples; 60 unchanged golden records.
- 500 random hazard/vehicle cases: 325 returned routes, **zero safety violations**.
- Full-graph 200-pair A* V3: **p50 27.58 ms, p95 80.29 ms**.
- Offline load **1.41 s**; isolated peak RSS **293.53 MiB**.
- Ruff, format and mypy pass from a fresh environment; resolved dependencies saved.
- Adversarial audit fixed malformed timestamps/geometry/signals/bridges and mixed
  OSM access tags. Forty-five full-graph car-access flags were corrected; golden
  records remained unchanged. See AUDIT_FINDINGS.md and RUBRIC_AUDIT.md.

Wall-clock values vary by run/machine; exact final observations are in
`quality_metrics.csv` and `performance.json`. The latest full benchmark regeneration
completed in approximately one minute, below the ten-minute gate.

## Measured iteration evidence (simulation)

Unsafe/no-route baseline trips are censored. Compare paired-safe savings and
completion counts; unpaired means have different denominators. Truth shares
reference speed/flood structures and is therefore not independent calibration.

| scenario | model | trips | completed | mean_sim_s | median_sim_s | saved_vs_v1_pct | paired_safe_n | mape_pct | critical | closures | distance_overhead_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | V1 | 100 | 100 | 810.208 | 805.638 | 0.000 | 100 | 32.636 | 0 | 0 | 0.000 |
| S1 | V2 | 100 | 100 | 723.470 | 690.130 | 9.642 | 100 | 18.182 | 0 | 0 | 5.311 |
| S1 | V3 | 100 | 100 | 724.141 | 690.130 | 9.568 | 100 | 11.141 | 0 | 0 | 5.090 |
| S2 | V1 | 100 | 33 | 1130.267 | 1209.776 | 0.000 | 33 | 54.135 | 137 | 0 | 0.000 |
| S2 | V2 | 100 | 42 | 1044.670 | 1101.259 | 4.867 | 31 | 44.587 | 110 | 0 | 7.973 |
| S2 | V3 | 100 | 88 | 1060.891 | 1051.404 | 5.689 | 33 | 9.863 | 0 | 0 | 13.414 |
| S3 | V1 | 100 | 18 | 576.286 | 565.453 | 0.000 | 18 | 42.331 | 121 | 89 | 0.000 |
| S3 | V2 | 100 | 29 | 686.503 | 616.238 | 1.746 | 18 | 27.555 | 102 | 67 | 8.000 |
| S3 | V3 | 100 | 97 | 786.954 | 725.031 | 5.382 | 18 | 12.520 | 0 | 0 | 18.473 |

I1 is the fastest static-library track. I3 reduces expansions; I4 amortizes setup
across fifty OD queries sharing one immutable context. Setup is explicitly shown.

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 4.417 | 12.434 | not instrumented | 96.438 | True |
| I2 Dijkstra | 34.967 | 99.625 | 8063.560 | 0 | True |
| I3 A* | 26.442 | 70.691 | 5898.580 | 0 | True |
| I4 A* compiled | 20.084 | 51.095 | 5898.580 | 142.942 | True |

Additional comparisons: car-only versus motorbike-aware graph; penalty versus Yen
on twenty OD pairs; infinity versus finite penalty; and 1,000 exploratory
uncertain-depth draws. Per-trip rows, worst ten cases per version and charts are
committed, with reproducible seeds and no real-trip claims.

## Known limitations and decisions

- V3 deployment uses a **departure snapshot** for FIFO correctness, matching the
  current milestone report. The core supports arrival-time functions; raw flood
  decay/TTL/hourly jumps are demonstrably non-FIFO. Live-overlay verification
  rechecks every edge at its estimated arrival and fails closed on new hazards.
- Named area lookups failed DNS; the user-supplied rectangle plus 400 m buffer is
  an **approximate pilot extent**, not a verified district administrative polygon.
- Speeds/clearances are design assumptions. No DEM, turn-state restrictions,
  real trip calibration, real ingestion/consensus or calibrated uncertainty model.
- I4 caches only explicit immutable contexts and is not a hidden live-feed cache.
- Alternatives prioritize diversity, not exact k-shortest order. Timing comparison
  documents the known-best-route setup advantage of the penalty method.
- Bảo's human code/comprehension review is **pending**. The AI declaration does
  not claim a review or signature the agent cannot perform.

## Acceptance checklist

- [x] Bounded OSM extraction, cached offline graph, load target, recorded area method.
- [x] Hand-written deterministic Dijkstra/A*, infinity pruning, NO_SAFE_ROUTE.
- [x] Conventional per-task history on feat/osm-routing; no main commit or merge.
- [x] TC01–TC34 covered; coverage thresholds met.
- [x] Oracle properties, golden regressions, zero-violation safety sweep.
- [x] FIFO scope and heuristic consistency tested.
- [x] Latency/load/RSS gates measured and met.
- [x] Teammate adapters/fallbacks and Long/Thanh Toàn integration documentation.
- [x] Four CT pillars with pseudocode and diagrams.
- [x] At least three measured split/debate/select comparisons.
- [x] V1→V3 and I1→I4, before/after, charts and worst-case analysis.
- [x] Mermaid diagrams rendered and visually checked.
- [x] Honest limitations, raw CSV evidence, simulation labels.
- [x] English report, Vietnamese defense/demo, AI appendix.
- [x] Offline same-flood scooter/SUV demonstration.
- [ ] Open this PR against `demo` once the team supplies that base branch.
- [ ] Human review by Bảo and team lead; no merge requested or performed.

# SmartRoute M2/M8 — Bình Thạnh

Python >=3.10 (tested on 3.11). From the repository root:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -e .
# Online, once only; normal routing must load the committed cache:
.venv/bin/python -m smartroute.routing.graph_builder --build --fixture
# Offline validation/counts:
.venv/bin/python -m smartroute.routing.graph_builder
# Optional comparison graph:
.venv/bin/python -m smartroute.routing.graph_builder --build --track G-A --output data/graphs/binh_thanh_drive.graphml.gz
```

`binh_thanh.graphml.gz` is the motorbike-aware G-B graph. Its matching metadata
records acquisition method, exact query bounds, build date, counts and SHA-256.
The plain GraphML exceeded 25 MB, so the committed graph is gzip compressed.
The small fixture is a genuine OSM subset near Hàng Xanh, centered on a mapped
signal so tests exercise actual signal tags. No synthetic street data is used.
Only the largest strongly connected component is retained. A node can still be
unreachable for a car after per-edge access restrictions; that is a valid result.

Traffic-signal nodes are preserved during OSM simplification, including signals
on degree-two road segments. Incoming edges carry their signal flag. Geometry,
parallel keys and direction remain intact. Missing maxspeed uses documented
urban defaults. Width <2.5 m or motorcar=no/private excludes cars. OSM access tags
are incomplete; the graph does not model turn restrictions, lanes or legal advice.
The original caches mark elevation `unavailable`, never fabricated as zero.
[FABDEM elevation derivatives and M5 exports](ELEVATION.md) now provide
along-edge terrain estimates in EGM2008 under `data/graphs/elevation/`.
Use these explicit enriched paths when elevation is needed; routing benchmarks
continue to use their frozen base graphs.

The committed GADM 4.1 former-district boundary replaces the original bbox.
The 400 m projected buffer excludes adjacent east-bank districts. Cached road
coverage remains incomplete in far-east Thanh Đa because Overpass refresh failed.
Use `--refresh-boundary` for explicit network acquisition, or `--from-osm-response`
with `--build` to reconstruct a cached raw response while retaining access tags.
See FIX_LOG.md and the report's limitations before interpreting coverage.

Data attribution: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The graph is derived OSM
data, redistributed with this attribution and the original ODbL terms.

## Offline quality gate

```bash
.venv/bin/ruff check src/smartroute/routing tests/routing benchmarks/routing
.venv/bin/ruff format --check src/smartroute/routing tests/routing benchmarks/routing
.venv/bin/mypy src/smartroute/routing
.venv/bin/pytest -m "not network" --cov=smartroute.routing --cov-report=term-missing --cov-fail-under=92 -q
.venv/bin/pytest -m perf -q
```

Golden regression is ten seeded car-accessible OD pairs × three models × two
vehicles. Regenerate only with `pytest tests/routing/test_regression.py::test_golden
--update-golden`, review the path/cost/distance diff, and explain it in the commit.
No baseline was updated to conceal an implementation change. Performance excludes
optional alternatives and coordinate snapping, uses 200 seeded full-graph queries,
and measures load separately; timings include best-route verification. RSS is
measured in a fresh process, avoiding pytest/coverage's own retained allocations.

## Reproduce the simulated benchmark

```bash
.venv/bin/python benchmarks/routing/run_benchmarks.py --seed 42
```

This writes per-trip CSV, summaries, ten worst cases per model, I1–I4 query and
allocation measurements, twenty-pair graph/alternative comparisons, an infinity
counterexample, a 1,000-draw exploratory uncertainty comparison and PNG charts.
The scenario trip CSV is byte-reproducible with the committed graph and seed;
wall-clock measurements are observations and naturally vary between runs.

S1 uses a clear-weather off-peak speed factor 0.9; S2 uses 0.6 for the evening
peak/rain/tide family; S3 uses 0.8 with closures and mixed vehicles. These are
explicit scenario assumptions, not measured historical traffic. The scenario
clock is relative (t0=0) and hazards are held constant so route comparisons are
controlled. Flood placement prefers Nguyễn Hữu Cảnh/Ung Văn Khiêm/Bình Quới/Thanh
Đa segments along sampled baseline paths, falling back to a sampled path edge.
Every family uses fifty seeded OD pairs and both scooter/SUV. Unsafe baselines
are censored: completed-trip means have different denominators; time savings use
only paired safe completions. Interpret safety counts before comparing means.

I1 is NetworkX static routing after flattening cheapest parallel edges. I2 is
hand-written callable Dijkstra; I3 is A*; I4 compiles immutable edge costs once
and reuses them for many OD queries. Compilation/setup is separately measured;
I4 is a batch optimization, not a hidden live-feed cache. `compile_snapshot`
rejects non-snapshot costs and cross-vehicle reuse. Recompile after any feed,
vehicle, graph or configuration change. Ordinary plan_route remains suitable
for independent requests without retaining stale compiled costs.

Run `python benchmarks/routing/quality_gate.py --label final` for the strict gate,
including per-module coverage and all evidence regeneration. `V3-TD` is opt-in;
see INTEGRATION.md for immutable forecast steps, FIFO guarantees and limitations.

Retrospective benchmark controls read round0 objects at commit 2c06742 using
local git only. Run the benchmark from a clone retaining this history; production
routing and ordinary cache loading do not depend on git or the network.

The graph-access benchmark now uses 600 independent Microsoft building centroids,
seed42, drawn from36536 valid footprints inside the GADM polygon. The former
road-corridor proxy remains only in historical archives. Reproduce acquisition
with `python -m smartroute.routing.graph_builder --refresh-origins` (explicitly
network-enabled); ordinary benchmarks read the committed260KB sample offline.
Source: [Microsoft Global ML Building Footprints](https://github.com/microsoft/GlobalMLBuildingFootprints).
The sample is redistributed with [CDLA-Permissive2.0](../../data/graphs/BUILDING_ORIGINS_LICENSE.txt).
These are imagery-derived footprints, not surveyed entrances or measured demand.

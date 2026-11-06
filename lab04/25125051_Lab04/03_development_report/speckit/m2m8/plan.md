> Reconstructed retrospectively on 2026-11-06 from the archived build/fix/Thanh Đa prompts, git history, docs/routing/PROGRESS.md, docs/routing/DECISIONS.md and docs/routing/ELEVATION.md.

# Reconstructed M2/M8 implementation plan

## Technical Context
Python package `src/smartroute/routing`, NetworkX directed multigraph, OSMnx acquisition, Shapely geometry, Rasterio FABDEM sampling, Pytest and frozen local fixtures. Reference integrations sit behind `adapters.py`.

## Constitution Check
Typed contracts preserve metre/second units. `search.py` performs deterministic expansion, `verify.py` independently traverses accepted paths, and `api.py` controls immutable request snapshots. The explicit `V3-TD` mode uses `temporal.py`. Enriched elevation outputs use separate paths from base routing graphs.

## Project Structure
- `types.py`, `config.py`, `routing_config.yaml` define contracts.
- `graph_builder.py`, `boundary.py`, `elevation.py` prepare provenance-bound data.
- `costs.py`, `adapters.py`, `stubs.py`, `temporal.py` supply costs and overlays.
- `search.py`, `optimized.py`, `alternatives.py`, `verify.py`, `api.py`, `cli.py` implement routing and public entry points.
- `tests/routing/`, `benchmarks/routing/`, `docs/routing/evidence/` hold reproducible checks.

## Historical phases and decisions
Contracts preceded search in `32bce7c` and `03eed1b`. Public integration followed in `438cf45`. Feedback corrected boundary and benchmark interpretation in `245615f`, `34e0c40`, `2bddae8`, `64e1f98`. The explicit temporal mode is `1d55b36`. Fresh retained roads are `f09036e`. Terrain sampling is `08338a9`.

## Risks and limitations
Frozen snapshot assumptions, incomplete access tags, simulated traffic and flood, gauge-datum conversion and unmeasured structure heights constrain use. The plan records these limits without revising KPI targets.

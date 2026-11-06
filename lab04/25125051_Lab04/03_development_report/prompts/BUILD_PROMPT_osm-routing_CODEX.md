Date: 2026-11-01
Phase: Initial implementation and verification
Outcome commits: 32bce7c ac48ad1 d06d7f3 df0b29f

# MEGA-PROMPT (Codex edition) — SmartRoute M2 + M8: OSM Graph (Bình Thạnh) & Deterministic Routing Engine

> Paste everything below this line into OpenAI Codex (CLI or IDE agent, with workspace-write + network access for the first OSM download), opened at the root of a local clone of `Dvhlong55/CS252-Group6` (with push access). It is designed to run once, end to end.

---

## 0. Your role and operating mode

You are a senior engineer working **alone and sequentially** on one team member's deliverable in a university group project. Work autonomously from start to finish: plan, implement, test, measure, document and ship. Do not stop to ask for confirmation between steps.

**Working rules (follow exactly):**
- Execute the tasks in §6 **one at a time, in the exact order of §7**. Never start a task before the previous task's verification gate passes.
- For every task: (1) restate its goal and the files it owns in one or two lines, (2) **write the acceptance tests first** (test-driven), (3) implement, (4) run that task's tests plus the full quality gate (§9) that applies so far, (5) fix until green, (6) make a conventional commit for that task. Then move on.
- Use maximum reasoning depth and care on every task; quality beats speed. Tokens and time are not constraints, but do not waste them: no placeholder code, no TODO-only stubs except where §6 explicitly allows them.
- Never weaken, skip, delete or mark-xfail a test to get green. If a test is wrong, fix the test and explain why in the commit message.
- If a step fails 3 times in a row with the same root cause, step back: write down the root cause in `docs/routing/DECISIONS.md`, choose a different approach, and continue.
- Keep a running log in `docs/routing/PROGRESS.md`: one line per task with status, commit hash and gate result.
- **Stop and ask the human only when truly blocked**: (a) no git push access / auth failure, (b) OSM data cannot be downloaded by any route in §6-T2, (c) a teammate's already-merged code forces a breaking change to their files, (d) anything that would touch `main` or merge into `demo`. For everything else, make the most reasonable decision, record it in `docs/routing/DECISIONS.md`, and keep going.

## 1. Context you need (the project)

- Course: **CSC10014 Computational Thinking** (VNU-HCM University of Science, APCS). Group 6 project **SmartRoute — Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time**.
- Problem (WHAT): commercial routing optimizes distance/averaged speed and ignores HCMC "hidden costs": consecutive red lights, flooding from rain + tide, road works/potholes, local jams. Given origin A, destination B, departure time t0 and vehicle profile (safe water clearance H_safe), find the feasible path that minimizes real travel time while **never** traversing an edge whose water depth exceeds H_safe, and decompose the total time into driving, signal delay and hazard penalty.
- Pilot scope is **fixed: Bình Thạnh district only.** Never download all of HCMC (RAM + latency during the live demo).
- System modules (from the team report): M1 Request Parsing → M2 Base Graph → M3 Signal Delay → M4 Hazard Ingestion → M5 Flood Depth → M6 Dynamic Override (delta overlay) → M7 Cost Composition → M8 Routing & Verification → M9 Explanation/Feedback → M10 Evaluation Harness.
- **This build owns M2 (Base Graph) and M8 (Routing & Verification)**, i.e. team member **Thái Bảo**, branch `feat/osm-routing`. This week's assignment, verbatim intent: *"Use osmnx to extract the OpenStreetMap graph of the pilot area (Bình Thạnh) and write the deterministic A* / Dijkstra routing algorithm that avoids edges with cost ∞."*
- Teammates working in parallel on their own branches (do NOT edit their code; integrate through adapters):
  - Nguyên Phúc — LLM hazard parser → JSON `{street, type: flood|pothole|roadblock, severity/depth}` + **Delta Overlay** hash table `EdgeID → {H_peak, t_report, TTL, flags}` (`feat/llm-hazard-parser`).
  - Trung Duy — vehicle clearance data H_safe + crowd-report consensus filter (≥2 reports within 50 m and 5 min) (`feat/crowd-probability`).
  - Đức Toàn — Webster/probabilistic signal delay `d_signal = R²/(2(R+G)) × CongestionFactor` + hazard alerts (`feat/traffic-alert-system`).
  - Tiến Dũng — flood predictor H_water(e,t) and the total edge cost **W_eff(e,t)**, which imports Toàn's delay (`feat/flood-predictor`).
  - Đặng Thanh Toàn — 3 real Bình Thạnh test scenarios + Before/After benchmark on the whole system (`feat/benchmark-eval`).
  - Hoàng Long — Streamlit + Folium demo UI, wires everyone's backend, runs the live demo.
- **Deadline: push and open the PR before Thursday 2026-11-05 23:59 (ICT)** so Thanh Toàn can benchmark. Git rules: never commit to `main`; work only on `feat/osm-routing`; conventional commits (`feat:`, `test:`, `docs:`, `perf:`, `refactor:`, `chore:`); open a Pull Request into the `demo` branch.

### Formulas and constants already agreed in the team report (use these exactly in the reference implementations and tests)
- Edge cost: `W_eff(e,t) = Length(e) / (Speed_base(e) × CongestionFactor(t)) + d_signal + ΔW_hazard(e,t)`, all in **seconds**. CongestionFactor ∈ (0, 1] (it can only slow you down).
- Signal delay (expected wait, uniform arrival in cycle C = R + G): `d_signal = R² / (2C) × CF`. Check: R=90 s, G=30 s, CF=1.2 → 33.75 × 1.2 = **40.5 s**.
- Flood depth tiers, given H = H_water(e,t) and vehicle H_safe:
  - Tier 1: H < 0.05 m → no penalty (W_eff = W_base).
  - Tier 2: 0.05 ≤ H ≤ H_safe → `W_eff = W_base × [1 + 2.0 × (H − 0.05)/(H_safe − 0.05)]` (boundary H = H_safe is still allowed, 3× cost).
  - Tier 3: H > H_safe → **+∞** (edge pruned for this vehicle).
  - Tier 4: H > 0.50 m → +∞ for every vehicle.
  - `CLOSED` flag (road works / blocked) → +∞ for every vehicle, no decay.
- H_safe profiles: automatic scooter 0.20 m, sedan/hatchback 0.25 m, manual motorbike 0.30 m, SUV/pickup 0.50 m.
- Worked example to reproduce in a test: W_base = 96 s, H = 0.30 m, H_safe = 0.50 m → **≈ 202.67 s** (Tier 2); same edge for a scooter (H_safe 0.20) → **∞**.
- Overlay decay (owned by Phúc, consumed by you): `H(t) = H_peak · exp(−λ (t − t_report))`, λ ≈ 0.015–0.020 min⁻¹, entries evicted below 0.05 m or after TTL.
- Time dependence: in W_eff(e,t), **t is the estimated arrival time at edge e** (t0 + travel time accumulated so far), not t0. Label-setting search is only correct if the cost satisfies **FIFO** (leaving later never arrives earlier). This must be checked, not assumed.
- Statuses: `OK`, `NO_SAFE_ROUTE` (no path avoids ∞ edges; never return an unsafe route), `DEGRADED_DATA` (a feed is stale; route still computed, flagged), `INVALID_INPUT`.
- AI rule from the report: the LLM never computes routes or costs. The routing core is deterministic.

## 2. Grading rubric this work is judged against (project-level)

| Criterion | Weight | What strong work shows |
|---|---|---|
| Problem definition & context | 5% | Clear input, output, boundary, context, measurable metrics |
| Decomposition, Pattern Recognition, Abstraction, Algorithm Design | 35% | Explicit application of each of the 4 pillars to *this* module, with diagrams and pseudo-code, not generic theory |
| Testing & Evaluation | 10% | Balanced benchmark, meaningful metrics, **error analysis**, **regression testing**, **before/after** comparison |
| Level of complexity of YOUR CT | 40% | For each pillar: the hard problem, the candidate solutions at the start, why one was chosen and the others rejected, the trade-offs, and the **iterative refinement with benchmark evidence per iteration** |
| Report, demo & presentation | 10% | Professional technical delivery, smooth demo, Q&A readiness |

Course outcomes touched: G4.1 algorithms + flowcharts, G4.2 implement/simulate a prototype, G4.3 test and validate correctness/efficiency/reliability, G3.3 PoC feasibility. Instructor guidance: test cases should be performance-meaningful, not token tests; show every optimisation step ("show the CT"); compare ≥ 2 competing tracks per challenge (the team's "split → debate → select" structure). Academic integrity: AI use must be declared; Bảo must be able to explain every line.

The deliverables below are designed so that M2/M8 contributes concrete evidence to every row.

## 3. Phase 0 — Reconnaissance (you, before any delegation; read-only)

1. `git fetch --all`; list branches; read `README`, any `requirements*.txt` / `pyproject.toml`, existing package layout, CI config, test framework, lint config, Python version, and the `demo` branch.
2. Look at teammates' branches (read-only) for: an EdgeID convention, a W_eff / cost function signature, an overlay class, H_safe constants, signal-delay function, UI expectations. Record every existing signature in `docs/routing/INTEGRATION_NOTES.md`.
3. Decide the package location following the repo's layout (default if nothing exists: `smartroute/routing/` for code, `tests/routing/` for tests, `data/graphs/` for cached graphs, `benchmarks/routing/`, `docs/routing/`). Never restructure other people's folders.
4. Create branch `feat/osm-routing` from the latest `demo` (or from `main` if `demo` does not exist yet — note it in DECISIONS.md).
5. If a teammate's real interface already exists and differs from §5, **adapt §5 to match theirs** (adapter layer), do not ask them to change.
6. Write a short plan (the §7 order with one line per task) into `docs/routing/PROGRESS.md` before starting T1.

## 4. Non-negotiable constraints

- Python ≥ 3.10 (match the repo). Dependencies: `osmnx>=2.0`, `networkx`, `numpy`, `shapely`, `scikit-learn` (needed by `osmnx.distance.nearest_nodes` on unprojected graphs), `pytest`, `pytest-cov`, `hypothesis`, `matplotlib`; optional `pytest-benchmark`. Add them to the repo's dependency file with lower bounds; do not pin-break teammates.
- The **core search algorithm is hand-written** (heap-based Dijkstra and A*). `networkx` algorithms are allowed only as a *test oracle* and as the *naïve baseline iteration* in benchmarks. This is a CT course: the algorithm must be ours and explainable.
- **Determinism:** identical input → byte-identical output (path, cost, alternatives). Break ties by `(cost, node_id)`; never depend on dict/set iteration order of unstable containers; fixed seeds everywhere.
- **Safety invariant:** a returned route with status `OK`/`DEGRADED_DATA` never contains an edge whose cost was +∞ at its arrival time for the requested vehicle. A post-search verifier re-checks this independently of the search; if it fails, return `NO_SAFE_ROUTE` and log an error.
- **Offline demo:** the live demo must work with no internet. The Bình Thạnh graph is built once and cached to disk; runtime loads the cache. Tests must never touch the network (enforce with a socket-blocking fixture).
- No secrets, API keys or large raw downloads in git. If the cached graph is > 25 MB uncompressed, store it gzip-compressed and decompress on load; if still > 50 MB, keep only a build script + a small committed fixture and document it.
- Type hints on all public functions; docstrings that state units (metres, seconds, m/s, metres of water).
- All costs in seconds; infinity is `math.inf`, never a large sentinel number. Explain in docs why ∞ instead of a big penalty (no time saving may "buy" passage through a Tier-3 edge).
- Do not modify files owned by teammates. Do not touch `main`. Do not merge anything.

## 5. Interface contracts (shared by all modules; adapt to repo reality from Phase 0)

```python
# smartroute/routing/types.py
EdgeId = tuple[int, int, int]           # (u, v, key) of the osmnx MultiDiGraph; JSON form "u:v:key"
class Vehicle(Enum): SCOOTER_AUTO, SEDAN, MOTORBIKE_MANUAL, SUV   # with .h_safe (m) and .car_like (bool)
class RouteStatus(Enum): OK, NO_SAFE_ROUTE, DEGRADED_DATA, INVALID_INPUT

@dataclass(frozen=True)
class CostBreakdown: drive_s: float; signal_s: float; hazard_s: float   # total = sum

class CostFunction(Protocol):
    def __call__(self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
                 ) -> tuple[float, CostBreakdown]: ...   # seconds; math.inf allowed; must be >= free-flow time

class HazardOverlay(Protocol):                           # Phúc's overlay, read-only for us
    def get(self, edge: EdgeId, t: float) -> HazardState | None: ...   # depth_m, flags {"CLOSED",...}, t_report
    def is_stale(self, now: float) -> bool: ...

@dataclass(frozen=True)
class RouteResult:
    status: RouteStatus
    nodes: list[int]; edges: list[EdgeId]
    coords: list[tuple[float, float]]         # (lat, lon) along edge geometries, ready for Folium PolyLine
    distance_m: float; total_time_s: float; breakdown: CostBreakdown
    arrival_times: list[float]                 # per node, epoch seconds
    max_depth_m: float; min_clearance_margin_m: float | None
    alternatives: list["RouteResult"]          # up to 2, each with delta distance / delta ETA
    algorithm: str; cost_model: str            # e.g. "astar", "V3"
    nodes_expanded: int; latency_ms: float
    explanation: list[str]                     # human-readable reasons (for M9 / UI)
    def to_geojson(self) -> dict: ...
    def to_dict(self) -> dict: ...

# Public facade (what the UI and the benchmark call):
def plan_route(origin: tuple[float, float] | int, destination: tuple[float, float] | int,
               depart_at: float, vehicle: Vehicle, *, cost_model: str = "V3",
               algorithm: str = "astar", overlay: HazardOverlay | None = None,
               k_alternatives: int = 2, graph: nx.MultiDiGraph | None = None) -> RouteResult
```

Cost models provided by this package (used for the CT iteration story and as fallbacks when teammates' modules are missing):
- `V1` — distance only (`length` in metres, interpreted as cost), the "shortest path" baseline.
- `V2` — static time: `length / speed_base(highway, vehicle)` + reference signal delay at signalised nodes (`highway=traffic_signals` from OSM).
- `V3` — full dynamic: V2 + congestion factor by time of day + hazard tiers from the overlay (+∞ rules). If Tiến Dũng's real `W_eff` exists, `V3` must call it through an adapter and the reference version becomes the test oracle; same for Đức Toàn's signal delay.

## 6. Task breakdown (do them in the §7 order; each ends with its own commit)

Every task lists: **Goal · Owns · Constraints · Acceptance tests · DoD**. All tests are pytest, offline, under `tests/routing/`.

### T0 — Recon & plan — §3 above.

### T1 — Contracts, types, config, stubs
- **Goal:** create `types.py`, `config.py` (speed table per highway type & vehicle, H_safe table, signal R/G defaults per road class, congestion profile by hour, alternative-route parameters) loaded from a single `routing_config.yaml` with documented assumptions; `stubs.py` with an in-memory `DictOverlay` implementing `HazardOverlay` (incl. exponential decay and TTL, for testing only) and a `ReferenceSignalDelay`.
- **Owns:** `types.py`, `config.py`, `routing_config.yaml`, `stubs.py`, `__init__.py`.
- **Constraints:** frozen dataclasses; no osmnx import in `types.py`; every constant has a unit and a source/assumption comment.
- **Acceptance tests:** `test_types.py` — JSON round-trip of `EdgeId` and `RouteResult.to_dict`; Vehicle.h_safe values exactly 0.20/0.25/0.30/0.50; `ReferenceSignalDelay(R=90,G=30,CF=1.2) == 40.5 ± 1e-9`; `DictOverlay` decay: H_peak 0.30, λ 0.018/min, after 100 min ≈ 0.0496 m and entry evicted (< 0.05); TTL expiry returns None; CLOSED never decays.
- **DoD:** tests green, ruff clean, mypy clean on these files.

### T2 — M2 Base graph builder (osmnx, Bình Thạnh) + cache
- **Goal:** `graph_builder.py` with `build_graph(...)` and `load_graph(...)`, plus CLI `python -m smartroute.routing.graph_builder --build` that downloads, preprocesses and caches the graph.
- **Area acquisition (robust, in this order):** (1) `ox.geocode_to_gdf("Quận Bình Thạnh, Thành phố Hồ Chí Minh, Việt Nam")`; (2) English/alternative names ("Binh Thanh District, Ho Chi Minh City"); (3) **fallback bounding box** north 10.835, south 10.785, east 106.735, west 106.685 (approximate extent of the former district). Note: Vietnam abolished district-level units in mid-2025, so the OSM boundary may be gone or renamed; verify the polygon looks right (area roughly 20 km², centroid near 10.81 N, 106.71 E) and record which method was used in DECISIONS.md. Add a 300–500 m buffer so routes near the border are not cut.
- **Network choice (a CT decision to document, two tracks):** Track G-A `network_type="drive"` (cars only, misses alleys) vs Track G-B custom filter that also keeps motorbike-usable `service`/`living_street`/`residential` alleys, with per-edge `car_ok` flag. Implement G-B as default, keep G-A as an option, and record node/edge counts and route differences for the report.
- **Preprocessing:** keep the largest strongly connected component; ensure every edge has `length` (m), `speed_base_mps` per vehicle class from config (OSM `maxspeed` if present, else highway-type table — HCMC `maxspeed` is mostly missing, document this), `travel_time_s`, `highway`, `name`, `oneway`, `geometry` (fill straight lines where missing); mark nodes with `highway=traffic_signals` as `signal=True`; precompute `edge_id` attribute; compute `v_max_mps` graph attribute for the A* heuristic. Optional (if quickly available, else stub + TODO): attach `z_min` elevation per edge for Tiến Dũng's flood model, never blocking the build.
- **Cache:** `data/graphs/binh_thanh.graphml(.gz)` + `binh_thanh.meta.json` (build date, osmnx version, area method, node/edge counts, bbox, SHA-256). `load_graph()` must load in ≤ 3 s on a laptop and validate meta.
- **Also produce** a tiny committed fixture `tests/routing/fixtures/binh_thanh_small.graphml` (≈ 150–400 nodes around a well-known junction, e.g. Hàng Xanh intersection) used by tests offline.
- **Constraints:** no network access during `load_graph()`; never download outside the buffered Bình Thạnh polygon; log counts.
- **Acceptance tests:** `test_graph_builder.py` (uses fixture, no network) — graph is strongly connected; all edges have positive finite `length`, `travel_time_s`, `speed_base_mps`; all `edge_id` unique; at least one `signal=True` node; `v_max_mps` ≥ every edge speed; one-way edges are not duplicated in reverse; meta checksum matches. Marked `@pytest.mark.network` (skipped by default): real build produces a graph with node count in a plausible range (thousands, log the exact number) and bbox inside the fallback bbox ± buffer.
- **DoD:** cache file(s) committed per §4 size rule; build CLI documented in `docs/routing/README.md`.

### T3 — Toy graphs & test fixtures (step 3, before T4)
- **Goal:** `tests/routing/conftest.py` with deterministic fixtures: (a) **the report's toy graph**: A→B 2, B→D 2, A→C 3, C→D 3 (optimal A-B-D cost 4); after raising B→D to 5 the optimum becomes A-C-D cost **6**; after setting B→D to ∞ also A-C-D cost 6; after also setting C→D to ∞ → `NO_SAFE_ROUTE`; (b) grid graph generator with random weights (seeded) for property tests; (c) a time-dependent toy where an edge floods at t = 600 s so departing at t0 = 0 passes but departing at t0 = 700 s must detour; (d) a non-FIFO cost function to prove the FIFO checker catches it; (e) a socket-blocking autouse fixture so any network call fails tests.
- **Owns:** `tests/routing/conftest.py`, `tests/routing/fixtures/*` (except the OSM extract from T2).
- **DoD:** fixtures import cleanly; documented in a docstring table.

### T4 — M8 core search: Dijkstra and A* (time-dependent, ∞-pruning)
- **Goal:** `search.py` with `dijkstra(G, s, t, cost_fn, depart_at, vehicle)` and `astar(...)` sharing one implementation (A* with h ≡ 0 is Dijkstra). Label-setting on arrival time: when relaxing edge e from node u reached at time τ_u, cost = cost_fn(e, data, τ_u, vehicle); skip edge if cost is ∞ (**prune before push**, never push ∞ labels). Heap entries `(f, g, tiebreak_node_id, node)`; lazy deletion with closed set; early exit when target is popped; record `nodes_expanded`, predecessor edges (MultiDiGraph keys matter: choose the cheapest parallel edge at its arrival time).
- **Heuristic:** `h(n) = great_circle_m(n, target) / v_max_mps`. Prove in the docstring why it is admissible and consistent (every cost ≥ free-flow time ≥ straight-line distance / v_max; penalties ≥ 0; CF ≤ 1). Include a runtime assertion mode (`debug=True`) that checks consistency on each relaxation.
- **FIFO:** `check_fifo(cost_fn, G, vehicle, times)` utility that samples edges × departure times and verifies `t + w(t)` is non-decreasing; the engine calls it in debug mode and the test suite calls it for V1/V2/V3.
- **Constraints:** pure Python + `heapq`; no networkx path functions; O((V+E) log V); deterministic; no recursion.
- **Acceptance tests (`test_search.py`):** toy graph 4 → 6 → NO_SAFE_ROUTE sequence; parallel edges pick cheapest; source == target returns zero-cost path; unreachable target → NO_SAFE_ROUTE; **property test (hypothesis, ≥ 300 examples)**: on random seeded graphs with finite non-negative weights, our Dijkstra and A* cost == `networkx.dijkstra_path_length` within 1e-9, and A* never expands more nodes than Dijkstra; with random ∞ edges, the returned path never contains an ∞ edge and reachability matches networkx on the graph with those edges removed; determinism: 20 repeated runs give identical paths; time-dependent toy: t0=0 uses the short edge, t0=700 detours; FIFO checker flags the non-FIFO fixture and passes V1/V2/V3.
- **DoD:** tests green; coverage of `search.py` ≥ 95%.

### T5 — Cost models V1/V2/V3 + adapters to teammates
- **Goal:** `costs.py` implementing `CostFunction` for V1, V2, V3 exactly per §1 formulas, and `adapters.py` that, if present, wraps Tiến Dũng's `W_eff`, Đức Toàn's signal delay, Phúc's overlay and Duy's H_safe table into our Protocols (feature-detect with try/except import; fall back to references; expose which implementation is active in `RouteResult.cost_model`, e.g. `"V3[weff=dung,signal=toan,overlay=phuc]"` or `"V3[reference]"`).
- **Signal delay placement:** charged when *entering* a signalised node via an edge (node cost folded into the incoming edge), so A*/Dijkstra stay edge-based; document this abstraction (node cost vs edge cost) as a CT decision.
- **Constraints:** every cost returns `(seconds, CostBreakdown)`; ∞ costs return breakdown with `hazard_s = inf`; never negative; `cost ≥ length / v_max` asserted in debug.
- **Acceptance tests (`test_costs.py`):** worked example 96 s / 0.30 m / H_safe 0.50 → 202.67 ± 0.01 s; same edge for scooter → ∞; tier boundaries (0.049, 0.05, H_safe exactly, H_safe+0.001, 0.501 for SUV) behave per §1; CLOSED → ∞ for SUV; V2 adds 40.5 s at a signal with R=90,G=30,CF=1.2; congestion CF ∈ (0,1] enforced; lower-bound property (hypothesis) cost ≥ length/v_max; adapters fall back cleanly when teammate modules are absent (simulate with monkeypatched import failure) and, when present, agree with the reference on the shared cases (skip with reason if absent).
- **DoD:** tests green; coverage ≥ 95% for `costs.py`.

### T6 — Verification, explanation, alternatives, statuses
- **Goal:** `verify.py` (independent re-walk of the path recomputing arrival times and costs; asserts no ∞ edge, arrival times monotone, totals match search within 1e-6; computes `max_depth_m`, `min_clearance_margin_m`, breakdown) and `alternatives.py` (up to 2 alternatives by the **penalty method**: multiply costs of edges in found routes by 1.4 and re-search; accept only if overlap with every previous route < 70% by length and ETA ≤ 1.5× best; report ΔDistance, ΔETA, risk profile). Document the rejected track (Yen's k-shortest: exact but far slower and returns near-duplicates) with a measured timing comparison on 20 OD pairs.
- **Status logic:** `INVALID_INPUT` (unknown node, coordinates outside graph bbox + 1 km, depart_at not finite); `NO_SAFE_ROUTE` (no path, or verifier failure); `DEGRADED_DATA` (overlay `is_stale(now)` → route still computed with what we have, explanation says so).
- **Explanations:** e.g. "Avoided Nguyễn Hữu Cảnh segment: estimated depth 0.32 m > scooter clearance 0.20 m", "+3 min 20 s waiting at 5 signalised junctions".
- **Acceptance tests (`test_verify.py`, `test_alternatives.py`):** verifier catches a hand-corrupted path containing an ∞ edge; totals equal breakdown sums; alternatives are distinct, ≤ 2, each satisfies the safety invariant, sorted by ETA, deterministic; statuses for each invalid input class.

### T7 — Public facade, snapping, UI/benchmark integration surface
- **Goal:** `api.py` with `plan_route` (§5), coordinate snapping via `ox.distance.nearest_nodes` (reject snaps > 300 m with `INVALID_INPUT`), lazy singleton graph load, `to_geojson()`, and a CLI `python -m smartroute.routing.cli --from "10.8016,106.7110" --to "10.7950,106.7218" --vehicle SCOOTER_AUTO --depart "2026-11-12T17:30:00+07:00" --model V3` printing a table. Provide `docs/routing/INTEGRATION.md` for Hoàng Long (Streamlit/Folium snippet drawing best route + alternatives, color by status, hazard markers) and for Thanh Toàn (how to call the engine per scenario and read metrics). Optional only if the repo already uses FastAPI: a thin `POST /route` endpoint; otherwise skip.
- **Acceptance tests (`test_api.py`):** on the committed fixture: coordinate input snaps correctly; out-of-area → INVALID_INPUT; GeoJSON validates (LineString coords are [lon, lat] order!) and `coords` are (lat, lon) for Folium; end-to-end V1/V2/V3 all return OK on a normal OD pair; with a `DictOverlay` flooding a segment on the V1/V2 route at 0.32 m, V3 for SCOOTER_AUTO avoids it and V3 for SUV may keep it (Tier 2 cost) — this is the "same flood, different vehicle" demo case.
- **DoD:** CLI works offline on the cached full graph; latency printed.

### T8 — Test-suite hardening, regression & performance gates
- **Goal:** consolidate the suite; add **golden regression tests** (`tests/routing/golden/*.json`: 10 fixed OD pairs × {V1,V2,V3} × {SCOOTER_AUTO,SUV} on the fixture graph; store path hash, cost, distance; a test fails on any change unless regenerated with `--update-golden` and the diff is explained in the commit); performance tests on the full cached graph marked `@pytest.mark.perf`: 200 seeded random OD pairs, A* V3 **p50 ≤ 50 ms, p95 ≤ 200 ms**, graph load ≤ 3 s, peak RSS of the routing process ≤ 500 MB (measure with `tracemalloc`/`resource`; if the machine is much slower, record numbers and justify); a safety sweep: 500 random (OD, overlay with 5–30 random floods incl. CLOSED, vehicle) cases → **0 safety-invariant violations**.
- **Configure:** `pytest.ini`/`pyproject` markers (`network`, `perf`, `slow`), default run excludes `network` only; coverage gate `--cov=smartroute.routing --cov-fail-under=90`.
- **DoD:** `pytest -m "not network"` green; coverage report saved to `docs/routing/evidence/coverage.txt`.

### T9 — M10 slice: benchmark harness & CT-iteration evidence (the 40% criterion)
- **Goal:** `benchmarks/routing/run_benchmarks.py` producing CSV + Markdown tables + PNG charts into `docs/routing/evidence/`, fully reproducible (`--seed 42`), using a **simulated ground-truth model** (clearly labelled as simulation: a "truth" cost with stochastic signal arrival, congestion noise and the scenario's floods) because no real trip logs exist.
- **Scenario set (balanced):** 3 Bình Thạnh scenario families aligned with Thanh Toàn's (coordinate with his branch if it exists; otherwise define and document): (S1) off-peak clear weather, arterial with many signals (e.g. Điện Biên Phủ / Xô Viết Nghệ Tĩnh corridor); (S2) evening peak 17:00–18:30 with rain + high tide flooding low-lying segments (e.g. Nguyễn Hữu Cảnh, Ung Văn Khiêm, Thanh Đa/Bình Quới area); (S3) road works `CLOSED` segment + mixed vehicles. 50+ OD pairs per family, both SCOOTER_AUTO and SUV.
- **Iteration evidence A — cost model (V1 → V2 → V3):** per scenario: mean/median simulated travel time, % time saved vs V1, ETA error (MAPE of predicted vs simulated), number of trips through edges with depth > H_safe ("critical hazard encounters", target 0 for V3), distance overhead. Error analysis: list the 10 worst cases per version with the cause (missing data, wrong speed assumption, signal model, etc.).
- **Iteration evidence B — algorithm (engineering iterations):** I1 `networkx.shortest_path` with static weights (cannot do time-dependent or per-vehicle ∞ without rebuilding) → I2 hand-written Dijkstra with callable time-dependent cost → I3 A* with admissible heuristic → I4 the best optimisation you can justify and measure (e.g. precomputed adjacency arrays / cached per-edge static parts / heuristic tightening with per-road-class v_max). Metrics: p50/p95 latency, nodes expanded, memory, identical-cost check vs I2. Expect I3 to cut expansions substantially; report the real numbers whatever they are.
- **Track comparisons to measure (for the "debate" structure):** G-A vs G-B graph filter; penalty-method vs Yen alternatives; ∞ pruning vs "big penalty" (show a case where a big finite penalty still routes a scooter through 0.35 m water when the detour is long enough — the argument for ∞).
- **Robustness (stretch, do it if time allows):** Monte-Carlo 1,000 runs of S2 with uncertain rain/tide/signal arrival → ETA distribution and probability that the chosen route hits a Tier-3 edge; compare "expected-value routing" vs a simple risk-aware variant (e.g. H_safe minus 0.05 m margin). Label as exploratory.
- **DoD:** one command regenerates everything in < 10 min; tables embedded in the report section; every number in the report traces to a CSV row.

### T10 — Report section, flowchart, defense notes, AI declaration
- **Goal:** `docs/routing/REPORT_graph_routing.md` (English, ready to paste into the group report and slides), structured exactly as:
  1. Problem slice (WHAT): input/output/boundary/metrics of M2+M8 (engine latency target p95 ≤ 200 ms fills the blank KPI in the team table).
  2. CT pillars applied to this module — Decomposition (M2 vs M8, static/slow/fast/per-request layers, node cost vs edge cost), Pattern Recognition (known problem class: time-dependent shortest path with hard edge exclusion; FIFO; OSM tag patterns; signal clustering), Abstraction (G = (V, E, W(t)), what is dropped: lanes, turn costs — say so honestly), Algorithm Design (pseudo-code for TD-A*, verifier, alternatives).
  3. **Mermaid flowchart** of `plan_route` (snap → load overlay → search → verify → alternatives → explain) and a sequence diagram of module interactions with teammates' modules.
  4. Split → Debate → Select for 3–4 challenges (graph filter G-A/G-B, search Dijkstra/A*, ∞ vs big penalty, alternatives penalty/Yen), each with measured trade-offs.
  5. Iterations with evidence tables and charts from T9 (V1→V2→V3 and I1→I4), before/after table, error analysis, regression testing description.
  6. Testing strategy table: test type → what it proves → count → result.
  7. Limitations & honest assumptions (parameters are design assumptions, simulated truth, snapshot vs time-dependent overlay, OSM lag → override layer, DEM error vs hard rule).
  8. Reasoning types used in this module (Deductive: A* optimality given consistent h; Deontic: ∞ = forbidden; Probabilistic: expected signal wait; Temporal: arrival-time evaluation; Inductive: parameter calibration planned in M10).
- Also: `docs/routing/DEFENSE_QA_vi.md` — **in Vietnamese**, for Thái Bảo to defend: 15–20 likely questions with short answers (Why A* is still optimal? Optimal w.r.t. what? Why ∞ not 10⁶? What if DEM is off by 10 cm? Why not ML? Why not Google Maps API? How is FIFO guaranteed? What breaks if the overlay is stale? Complexity? Why Bình Thạnh only? etc.), plus a 2-minute demo script with the "same flood, scooter vs SUV" case.
- Also: append an **AI Usage Declaration** entry (repo's existing AI file, or `docs/routing/AI_USAGE.md`): which parts were AI-assisted, how outputs were verified (tests, benchmarks, manual review), and that the author reviewed and can explain the code.
- **DoD:** every claim backed by a file/CSV/test; no invented numbers; diagrams render on GitHub.

### T11 — Independent review & rubric audit (switch to reviewer mode)
- **Goal:** adversarial review. Run the full gate (§9) from a clean virtualenv; read every module; try to break the safety invariant and determinism; check every item of the checklist in §10 and output `docs/routing/evidence/RUBRIC_AUDIT.md` with PASS/FAIL + evidence path per item. Do this as a hostile reviewer who did not write the code: re-read every file from scratch instead of trusting memory, and recreate the virtualenv from the dependency file. Any FAIL: fix it in the owning module, re-run that task's tests and the full gate, then re-run the whole audit until every item is PASS.

### T12 — Ship
- Squash nothing that hides history; keep logical conventional commits (`feat: osm graph builder for Bình Thạnh`, `feat: time-dependent A*/Dijkstra with ∞ pruning`, `test: property tests vs networkx oracle`, `perf: …`, `docs: …`).
- `git push -u origin feat/osm-routing` (retry with backoff on network errors only).
- Open a **Pull Request into `demo`** (draft if the repo convention allows) with: summary, how to run (build graph, CLI, tests, benchmarks), the public API, integration notes for each teammate, the evidence tables (V1/V2/V3, I1–I4), test/coverage numbers, known limitations, and a checklist mirroring §10. Request review from the team lead if possible (if you cannot open a PR from this environment, push the branch and write the full PR body to `docs/routing/PR_BODY.md` so the human can paste it). **Do not merge.**
- Final message to the human: PR link, gate results, and anything that needs their decision.

## 7. Dependency graph & execution order

The graph shows what depends on what. Execute strictly in the numbered order below, which is a valid topological order of this graph and puts the critical path first.

```mermaid
graph TD
  T0[T0 Recon & plan] --> T1[T1 Contracts/config/stubs]
  T1 --> T3[T3 Toy graphs & fixtures]
  T1 --> T5[T5 Cost models + adapters]
  T1 --> T2[T2 OSM graph builder + cache]
  T3 --> T4[T4 Dijkstra/A* core]
  T1 --> T4
  T2 --> T6
  T4 --> T6[T6 Verify/alternatives/status]
  T5 --> T6
  T2 --> T7[T7 Facade/CLI/integration]
  T6 --> T7
  T7 --> T8[T8 Regression + perf + safety sweep]
  T7 --> T9[T9 Benchmarks & CT evidence]
  T8 --> T10[T10 Report/flowchart/defense/AI]
  T9 --> T10
  T10 --> T11[T11 Independent audit]
  T11 --> T12[T12 Push + PR into demo]
```

| Step | Task | Verification gate before the next step | Commit |
|---|---|---|---|
| 1 | T0 Recon & plan | branch `feat/osm-routing` exists; INTEGRATION_NOTES.md, DECISIONS.md, PROGRESS.md written | `chore: routing workspace and integration notes` |
| 2 | T1 Contracts/config/stubs | `test_types.py` green; ruff + mypy clean on T1 files | `feat: routing contracts, config and test stubs` |
| 3 | T3 Toy graphs & fixtures | fixtures import; socket-blocking fixture proven by a test that tries a connection | `test: deterministic routing fixtures` |
| 4 | T4 Dijkstra/A* core | `test_search.py` green incl. ≥300 hypothesis examples; `search.py` coverage ≥ 95% | `feat: time-dependent A*/Dijkstra with inf pruning` |
| 5 | T5 Cost models + adapters | `test_costs.py` green; `costs.py` coverage ≥ 95% | `feat: V1/V2/V3 cost models and teammate adapters` |
| 6 | T2 OSM graph builder + cache | real build done once (network), cache + meta committed per size rule, fixture extract committed, `test_graph_builder.py` green offline | `feat: osmnx graph builder and cache for Binh Thanh` |
| 7 | T6 Verify/alternatives/status | `test_verify.py`, `test_alternatives.py` green | `feat: route verifier, alternatives and statuses` |
| 8 | T7 Facade/CLI/integration | `test_api.py` green; CLI runs offline on the full cached graph | `feat: plan_route facade, CLI and integration docs` |
| 9 | T8 Regression/perf/safety | full §9 gate green; coverage ≥ 90%; 0 safety violations | `test: golden regression, perf and safety sweep` |
| 10 | T9 Benchmarks & CT evidence | one command regenerates all CSV/MD/PNG in < 10 min | `perf: benchmark harness and iteration evidence` |
| 11 | T10 Report/defense/AI | every number traces to a CSV; mermaid renders | `docs: routing report, defense Q&A, AI declaration` |
| 12 | T11 Audit | RUBRIC_AUDIT.md all PASS | `docs: rubric audit` (+ `fix:` commits as needed) |
| 13 | T12 Ship | branch pushed, PR into `demo` open (or PR_BODY.md ready) | — |

Why this order: T3 before T4 so the search is built test-first; T5 before T2 so the slow network download never blocks core logic; T2 must finish before T6/T7 because the verifier and facade need real graph attributes.

## 8. Test-case catalogue (minimum; add more, never fewer)

| ID | Area | Case | Expected |
|---|---|---|---|
| TC01 | search | Toy A-B-D vs A-C-D | cost 4 via B |
| TC02 | search | B→D raised to 5 | cost 6 via C |
| TC03 | search | B→D = ∞ | cost 6 via C, no ∞ edge in path |
| TC04 | search | B→D and C→D = ∞ | NO_SAFE_ROUTE |
| TC05 | search | source == target | OK, 0 s, single node |
| TC06 | search | parallel edges u→v keys 0/1 | cheapest key chosen |
| TC07 | property | random graphs, ≥300 examples | cost == networkx oracle (1e-9) |
| TC08 | property | random ∞ edges | path never uses ∞; reachability == oracle on pruned graph |
| TC09 | property | A* vs Dijkstra | equal cost; expansions(A*) ≤ expansions(Dijkstra) |
| TC10 | determinism | 20 repeated runs | identical output |
| TC11 | time-dep | edge floods at t=600 s | t0=0 uses it; t0=700 detours |
| TC12 | FIFO | non-FIFO fixture | checker reports violation |
| TC13 | FIFO | V1/V2/V3 on fixture | no violation |
| TC14 | heuristic | every edge on full graph | h consistent (h(u) ≤ w + h(v)) |
| TC15 | cost | 96 s, 0.30 m, H_safe 0.50 | 202.67 s |
| TC16 | cost | same, scooter | ∞ |
| TC17 | cost | tier boundaries 0.049/0.05/H_safe/H_safe+ε/0.501 | per §1 |
| TC18 | cost | CLOSED for SUV | ∞ |
| TC19 | cost | signal R90 G30 CF1.2 | +40.5 s |
| TC20 | cost | lower bound property | cost ≥ length/v_max |
| TC21 | overlay | decay 0.30 m, λ 0.018, 100 min | < 0.05 → evicted |
| TC22 | overlay | stale feed | DEGRADED_DATA, route still safe |
| TC23 | api | coordinate out of area | INVALID_INPUT |
| TC24 | api | GeoJSON order | [lon, lat]; `coords` (lat, lon) |
| TC25 | api | same flood, scooter vs SUV | scooter detours, SUV passes with Tier-2 cost |
| TC26 | verify | corrupted path with ∞ edge | verifier rejects → NO_SAFE_ROUTE |
| TC27 | alternatives | k=2 | ≤ 2, distinct (<70% overlap), safe, sorted |
| TC28 | graph | fixture invariants | strongly connected, attributes valid, unique edge ids |
| TC29 | regression | golden 10 OD × 3 models × 2 vehicles | unchanged |
| TC30 | perf | 200 OD, full graph, A* V3 | p50 ≤ 50 ms, p95 ≤ 200 ms |
| TC31 | perf | graph load | ≤ 3 s |
| TC32 | safety sweep | 500 random floods/vehicles | 0 invariant violations |
| TC33 | offline | any network call in tests | test fails (socket blocked) |
| TC34 | adapters | teammate module missing / present | clean fallback / agrees with reference |

## 9. Quality gate (run after every step from step 4 on, and at the end; all must pass)

```bash
python -m pip install -r requirements.txt   # or the repo's equivalent
ruff check smartroute/routing tests/routing benchmarks/routing
ruff format --check smartroute/routing tests/routing benchmarks/routing
mypy smartroute/routing            # zero errors on our package
pytest -m "not network" --cov=smartroute.routing --cov-report=term-missing --cov-fail-under=90 -q
pytest -m perf -q                  # TC30–TC31
python -m smartroute.routing.cli --from "10.8016,106.7110" --to "10.7950,106.7218" --vehicle SCOOTER_AUTO --model V3   # works offline
python benchmarks/routing/run_benchmarks.py --seed 42   # regenerates docs/routing/evidence/*
git diff --stat origin/demo...HEAD   # only our owned paths + dependency file changed
```
(Adapt paths/tools to the repo conventions found in Phase 0; if the repo uses another linter, use theirs. If ruff/mypy are not in the repo, add them as dev dependencies for our package only.)

## 10. Final acceptance checklist (T11 audits each line; all must be PASS)

**Assignment**
- [ ] Bình Thạnh graph extracted with osmnx, cached, loads offline in ≤ 3 s; area method recorded.
- [ ] Hand-written deterministic Dijkstra and A* that never traverse ∞-cost edges; NO_SAFE_ROUTE when no safe path.
- [ ] Branch `feat/osm-routing`, one conventional commit per step, PR into `demo`, nothing pushed to `main`, before Thu 2026-11-05 23:59 ICT.

**Correctness & reliability (G4.3, Testing 10%)**
- [ ] TC01–TC34 implemented and passing; coverage ≥ 90% overall, ≥ 95% on `search.py` and `costs.py`.
- [ ] Property tests against networkx oracle; golden regression suite; safety sweep with 0 violations.
- [ ] FIFO and heuristic consistency verified by tests, not just claimed.
- [ ] Performance targets met (or measured and justified).

**Integration**
- [ ] Contracts documented; adapters for Dũng (W_eff), Toàn (signal), Phúc (overlay), Duy (H_safe) with fallbacks; INTEGRATION.md for Long and Thanh Toàn; `to_geojson` + Folium-ready coords.

**CT evidence (35% + 40%)**
- [ ] Each of the 4 pillars applied concretely to M2/M8 with diagram/pseudo-code.
- [ ] ≥ 3 split → debate → select comparisons with measured trade-offs.
- [ ] Iterations V1→V2→V3 and I1→I4 with benchmark tables/charts, before/after, error analysis of worst cases.
- [ ] Mermaid flowchart + sequence diagram render on GitHub.
- [ ] Honest limitations; every number traces to a CSV produced by the harness; simulation clearly labelled.

**Presentation & integrity (10%)**
- [ ] REPORT_graph_routing.md ready to paste; DEFENSE_QA_vi.md + 2-minute demo script; AI usage declaration added.
- [ ] Demo case "same flood, scooter vs SUV" runs from the CLI offline.

## 11. Begin

Start step 1 (T0) now. Write the plan into PROGRESS.md, then work through steps 2–13 in order, gating each one. Do not stop until T12 is done or you hit one of the stop conditions in §0. Finish with a summary: PR link (or PR_BODY.md), gate results, coverage, benchmark headline numbers, and anything that needs the human's decision.

# M2 + M8: bounded OSM graph and deterministic routing

Author: Nguyễn Thái Bảo, Group 06. Implementation evidence: 1 November 2026.
All travel-time evaluation below is **simulation**, not measured road travel.

## 1. Problem slice (WHAT)

M2 supplies a directed, keyed road graph for the Bình Thạnh pilot. M8 accepts
origin, destination, departure epoch and vehicle, then minimizes a declared cost
model while excluding forbidden edges. Output contains the exact node/edge path,
Folium coordinates, seconds split into driving/signal/hazard components, arrival
epochs, distance, modelled clearance, alternatives and a status. An unavailable
safe route is a valid output, never permission to cross a forbidden edge.

The API validates node IDs and coordinate snaps; a snap farther than 300 m is
invalid. Models distinguish shortest distance (V1), static travel time (V2), and
a departure snapshot with congestion/hazards (V3). V1's objective is in metres;
its ETA remains seconds. The UI should recommend V3 and treat V1/V2 as baselines.

Targets: best-route A* p50 ≤50 ms, p95 ≤200 ms, offline graph load ≤3 s, routing
process peak RSS ≤500 MiB, and zero modelled hard-hazard violations. Optional
alternatives, coordinate snapping and first-load latency are reported separately.
The runtime never downloads data. The committed gzip graph includes OSM
attribution and a validated SHA-256 metadata record.

GADM 4.1 supplies the former Bình Thạnh polygon: 20.697 km², centroid 685 m
from the reference point. A 400 m buffer preserves local detours; adjacent
GADM east-bank districts are excluded. Both graph tracks were rebuilt from cached
OSM responses after network refresh failed. Far-east Thanh Đa coverage remains
incomplete. See [extent](evidence/graph_extent.png),
[before/after](evidence/boundary_before_after.csv) and [limitations](FIX_LOG.md).

<!-- KPI START -->
### KPI scorecard

Travel-time values below are **simulation** (T-base). Latency is a local machine measurement.

Simulation: V3 safely completes 286/300 trips; V1 completes 149/300.

| KPI | Original target | Measured | Status | CSV source | Revised target / explanation |
|---|---|---|---|---|---|
| ETA MAPE | ≤8% | 10.680 | NOT MET | [kpi_metrics.csv row 2, mape_pct](evidence/kpi_metrics.csv) | unchanged; field validation pending |
| Critical trips | 0% | 0.000 | NOT MEASURABLE IN SIMULATION | [kpi_metrics.csv row 2, critical_trip_pct](evidence/kpi_metrics.csv) | unchanged; field validation pending |
| Travel-time saving | 15–25% | 8.469 | NOT MET | [kpi_metrics.csv row 2, saving_pct](evidence/kpi_metrics.csv) | unchanged; field validation pending |
| Engine p95 | ≤200 ms | 39.921 | MET | [kpi_metrics.csv row 2, p95_ms](evidence/kpi_metrics.csv) | unchanged |

Savings use paired safe trips only. Unsafe V1 trips have no invented duration.
Only 149/300 trips enter savings; the rest measure availability, not speed improvement.
[Per-scenario analysis](evidence/kpi_analysis.csv) counts identical routes and distance increases.
The data support censoring and longer safety detours; they do not isolate grid density or congestion amplitude as causes.
<!-- KPI END -->

## 2. CT pillars applied to this module

**Decomposition.** M2 handles acquisition, connectivity, attributes and offline
persistence. M8 handles input validation, cost binding, search, independent
verification and route diversity. Static topology changes only on rebuild;
slow speed/signal assumptions live in YAML; fast reports remain in an overlay;
per-request states freeze the chosen feed version. Signal node cost is folded
into incoming edges, keeping the core edge-based without charging the source's
signal before the trip begins. The verifier separately recomputes every sum.

The competing starting designs were one monolithic live OSM/search function and
an offline graph plus per-request overlay. The latter permits offline tests,
independent ownership and bounded demo latency. Its cost is explicit cache and
feed version management, including stale-data handling.

**Pattern recognition.** This is a shortest-path problem with nonnegative weights,
hard edge exclusion and potentially time-dependent arrivals. Directed ways,
parallel keys, missing maxspeed, degree-two traffic signals, narrow alleys and
repeated hazard updates recur in OSM. Recognizing these patterns led to one
EdgeID `(u,v,key)`, deterministic sorted expansion, retained signal nodes during
simplification, and configurable fallback speeds. Missing elevation is a quality
flag, not a zero-height observation. Separating predictable static parts enables
I4's measured batch compilation.

**Abstraction.** Use `G=(V,E,W(t))`. Nodes are OSM junctions and retained signals;
edges retain their geometry, direction, length, speeds, car access and keyed ID.
Road lanes, detailed turn restrictions, signal phase coordination, parking,
road-surface dynamics and calibrated elevation are omitted. A node-only search
cannot enforce incoming-edge-specific turn restrictions; it would need expanded
states. This deliverable does not claim legal turn-by-turn navigation completeness.

Flood policy is a hard feasibility constraint: depth above the vehicle clearance,
above 0.50 m for all vehicles, or CLOSED gives mathematical infinity. A finite
"very large" penalty remains purchasable by a long enough detour. Boundaries are
inclusive at H_safe and exclusive above it. H_safe is a design assumption, not a
manufacturer safety recommendation.

**Algorithm design.** A* and Dijkstra share a hand-written heap loop. Heap order
is `(f,g,node_id)`; successor nodes and parallel keys are sorted. Dijkstra uses
zero heuristic. A* uses great-circle distance divided by the graph's maximum
speed (distance alone for V1). Preprocessing ensures length dominates endpoint
straight-line distance. The triangle inequality and nonnegative penalties then
prove consistency. The debug checker tests this on relaxations, and regression
checks every full-graph edge against the lower bound.

```text
labels[source] = 0; elapsed[source] = 0; push(h(source), 0, source)
while heap not empty:
    pop minimum (f, g, u); discard stale/already-settled entries
    settle u; if u == target: reconstruct keyed predecessor edges
    for (u,v,key) in deterministic order:
        duration, parts = cost(edge, departure + elapsed[u], vehicle)
        if duration == infinity: continue before heap insertion
        objective = length for V1, duration for V2/V3
        if objective improves label[v]:
            set predecessor[v], label[v], elapsed[v]
            push(label[v]+h(v), label[v], v)
return NO_SAFE_ROUTE

verify(candidate):
    independently walk exact directed keys, starting at departure
    recompute durations, totals, geometries and all arrival times
    recheck original overlay at each edge's arrival
    reject any infinity, CLOSED, excessive depth or inconsistent total

alternatives(best):
    multiply selected-edge objectives by 1.4; repeat search, at most six times
    keep real durations unchanged; independently verify every candidate
    accept only <70% shared length with every accepted route and ETA <=1.5x best
    return at most two candidates sorted by ETA and keyed path
```

Label setting requires FIFO. Raw exponential depth decay, report TTL expiry and
hourly congestion drops can violate it, including an infinity-to-finite change.
Our tests demonstrate this counterexample. Production reference V3 follows the
repository report's **departure snapshot**, so each request has static nonnegative
weights and FIFO holds. The core accepts arrival-time callables and its temporal
toy uses actual edge arrival, but arbitrary non-FIFO live models are not silently
claimed optimal. A sampled FIFO check is diagnostic, not proof between samples.
Live-overlay verification may reject a snapshot route if new hazards appear.

With bounded parallel street edges, the heap search is O((V+E) log V), with O(V+E)
working storage including lazy heap entries. For unconstrained multigraphs the
heap bound is O(E log E). Compilation costs O(E) per fixed context, amortized over
multiple OD queries; it must be discarded after graph/feed/vehicle changes.

## 3. Flowchart and module sequence

```mermaid
flowchart TD
    subgraph Static["Static rebuild: M2"]
        BND["boundary.py: polygon + provenance"] --> GB["graph_builder.py: keyed MultiDiGraph, metres, m/s"]
        GB --> CACHE["Offline GraphML + checksum"]
    end
    subgraph Slow["Slow configuration"]
        CFG["config.py + types.py: YAML, Vehicle, EdgeId, seconds"]
    end
    subgraph Fast["Fast versioned feeds"]
        AD["adapters.py + stubs.py: get EdgeId, epoch -> HazardState"]
    end
    subgraph Request["Per request: M8"]
        API["api.py + cli.py: endpoints, departure, vehicle"] --> VALID{"Valid input and mode?"}
        VALID -->|No| INVALID["INVALID_INPUT"]
        VALID -->|Yes| MODE{"V3-TD?"}
        MODE -->|Yes| TD["temporal.py: immutable steps + FIFO envelope"]
        MODE -->|No| COST["costs.py: frozen W_eff in seconds"]
        TD --> SEARCH["search.py: deterministic keyed A* or Dijkstra"]
        COST --> SEARCH
        COST -.-> OPT["optimized.py: optional fixed-context compilation"]
        OPT -.-> SEARCH
        SEARCH --> FOUND{"Candidate exists?"}
        FOUND -->|No| NONE["NO_SAFE_ROUTE"]
        FOUND -->|Yes| VERIFY["verify.py: independent arrival-time rewalk"]
        VERIFY --> SAFE{"Safe and consistent?"}
        SAFE -->|No| NONE
        SAFE -->|Yes| SNAP{"Snapshot mode?"}
        SNAP -->|Yes| ALT["alternatives.py: bounded diversity"]
        SNAP -->|No| RESULT
        ALT --> RESULT["RouteResult: OK or DEGRADED_DATA, coords, seconds, metres"]
    end
    CACHE --> API
    CFG --> COST
    CFG --> TD
    AD --> COST
    AD --> TD
    AD --> VERIFY
```

```mermaid
sequenceDiagram
    participant UI as Long / M1
    participant Cache as graph_builder.py / M2
    participant API as api.py / M8
    participant Feed as adapters.py / forecast overlay
    participant Cost as costs.py or temporal.py
    participant Core as search.py / verify.py
    UI->>API: origin, destination, epoch_s, Vehicle
    API->>Cache: load checksum-validated graph once
    API->>API: validate and snap
    alt V3-TD
        API->>Feed: require immutable exact step forecast
        API->>Cost: FIFO envelope plus hourly breakpoints
    else snapshot default
        API->>Feed: freeze get(edge, departure) and staleness
        API->>Cost: bind snapshot W_eff
    end
    loop deterministic heap relaxation
        Core->>Cost: cost(edge, estimated arrival, vehicle)
        Cost-->>Core: seconds, CostBreakdown or infinity
    end
    Core->>Feed: independent live check at edge arrivals
    Core->>Core: reject inconsistent or unsafe candidate
    opt verified snapshot route
        Core->>Core: search and verify diverse alternatives
    end
    Core-->>API: status, keyed path, geometry, costs
    API-->>UI: RouteResult, GeoJSON and explanation
```

Bridge names are opt-in integration contracts, not assertions that absent teammate
branches already contain those modules. See [integration notes](INTEGRATION_NOTES.md)
and [UI/benchmark examples](INTEGRATION.md).

## 4. Split → Debate → Select

**Graph G-A versus G-B.** Cars-only `drive` is smaller; the custom G-B filter adds
motorbike-useful service/living/residential streets and per-edge car exclusion.
G-B is selected for pilot coverage, not because every shared OD is faster.
The largest strongly connected component removes isolated topology; vehicle
restrictions can still disconnect a pair. Table source: [graph_summary.csv](evidence/graph_summary.csv),
with twenty paired observations in [graph_tracks.csv](evidence/graph_tracks.csv).

| track | nodes | edges | mean_eta_s |
| --- | --- | --- | --- |
| G-A | 6447 | 14013 | 637.205 |
| G-B | 15893 | 35813 | 638.077 |

**Dijkstra versus A*.** Both are optimal under the same proven assumptions.
Dijkstra is simpler and is our internal reference; A* expands fewer nodes using
geometric information, with extra heuristic work. I1's optimized static library
implementation is faster than our Python loops; we retain the custom core for
arrival-time callable support and explainability, not an unsupported speed claim.
The measured I1–I4 table appears below.

**Infinity versus a big penalty.** The counterexample sets the unsafe shortcut
penalty to one million seconds while the safe detour exceeds it. The finite model
selects water above scooter clearance; infinity excludes it regardless of cost.
Source: [infinity_vs_penalty.csv](evidence/infinity_vs_penalty.csv).

| water_m | clearance_m | finite_penalty_s | finite_choice_unsafe | finite_cost_s | infinity_choice_unsafe | infinity_cost_s |
| --- | --- | --- | --- | --- | --- | --- |
| 0.350 | 0.200 | 1000000.000 | True | 1000001.000 | False | 1200002.000 |

**Penalty alternatives versus Yen.** Yen is exact for static loopless k-shortest
paths, but its first few candidates often share most road length. Our method
prioritizes useful diversity with bounded work and does not promise the exact
second-best path. Comparison uses twenty identical OD pairs; both receive the
same static weights. Penalty timing starts after the known best route; Yen's
iterator includes finding its first route, a documented setup asymmetry.
Source: [alternative_summary.csv](evidence/alternative_summary.csv), individual
rows in [alternative_tracks.csv](evidence/alternative_tracks.csv).

| method | mean_ms | mean_diverse |
| --- | --- | --- |
| penalty | 62.377 | 2 |
| Yen | 499.991 | 0 |

## 5. Iterations, before/after, error analysis and regressions

The reproducible command is `python benchmarks/routing/run_benchmarks.py --seed 42`.
Each of the three families has fifty OD pairs and scooter/SUV profiles. S1 is
clear off-peak; S2 represents evening rain/tide flooding; S3 adds CLOSED works.
Parameters are explicit simulation assumptions. Truth uses uniform signal arrival
and congestion noise, with deterministic per-edge seeds shared across models.
Unsafe/no-route cases are censored, never assigned fictional completion times.
Consequently, compare paired-safe savings rather than unpaired means.

Cost-model source: [scenario_summary.csv](evidence/scenario_summary.csv); all
trip values trace to [scenario_trips.csv](evidence/scenario_trips.csv).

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

Algorithm source: [algorithm_summary.csv](evidence/algorithm_summary.csv); all
queries are in [algorithm_queries.csv](evidence/algorithm_queries.csv).
I1 flattens static parallel edges first. I4 compiles fixed-context costs once;
setup is separately charged, and does not belong in a claim of free per-request
acceleration. Peak temporary allocations are measured separately from timings in
[algorithm_memory.csv](evidence/algorithm_memory.csv).

| iteration | p50_ms | p95_ms | mean_expanded | setup_ms | identical_cost |
| --- | --- | --- | --- | --- | --- |
| I1 NetworkX static | 4.417 | 12.434 | not instrumented | 96.438 | True |
| I2 Dijkstra | 34.967 | 99.625 | 8063.560 | 0 | True |
| I3 A* | 26.442 | 70.691 | 5898.580 | 0 | True |
| I4 A* compiled | 20.084 | 51.095 | 5898.580 | 142.942 | True |

![Cost-model and search iterations](evidence/iterations.png)

Engineering refinement replaced whole-document XML parsing with a streaming
GraphML reader after RSS failed. Profiling also removed needless forbidden-cost
allocations and calls into settled nodes. The golden records remained unchanged.
Source: [loader_before_after.csv](evidence/loader_before_after.csv).

| iteration | load_s | peak_rss_mb | p50_ms | p95_ms |
| --- | --- | --- | --- | --- |
| whole-XML initial | 1.871 | 715.328 | 38.074 | 107.649 |
| streamed and settled-edge pruning | 1.414 | 293.531 | 27.584 | 80.292 |

**Error analysis.** [worst_cases.csv](evidence/worst_cases.csv) lists ten cases per
model, prioritizing unsafe encounters then ETA error. V1/V2 lack hazard awareness
in the benchmark's unverified baseline paths; these are not public verified
routes. Remaining V3 ETA errors arise from synthetic signal/congestion variation
and uncalibrated speed assumptions. Real deployment would additionally face
missing reports, OSM lag, DEM error and clearance uncertainty; this experiment
does not measure their prevalence. Some scenarios return NO_SAFE_ROUTE, which is
preferable to inventing an unsafe answer. Stale feeds yield DEGRADED_DATA only
when verification still succeeds.

**Regression.** Ten fixed, car-accessible OD pairs × three models × two vehicles
produce sixty path hashes, costs and distances. Intentional changes require an
explicit `--update-golden`, reviewed diff and commit explanation. Randomized
oracles include three hundred Hypothesis examples; the safety sweep exercises
five hundred OD/vehicle/flood/closure combinations without network access.

**Exploratory uncertainty.** A fixed corridor is evaluated under one thousand
seeded depth/congestion/signal draws. A +5 cm assumed-depth margin trades longer
safe-trip ETA for lower simulated hazard exposure. Gaussian depth parameters
are sensitivity assumptions, not calibrated probabilities or a safety guarantee.
Sources: [monte_carlo_summary.csv](evidence/monte_carlo_summary.csv) and
[draw-level evidence](evidence/monte_carlo.csv).

| policy | runs | critical_probability | mean_safe_eta_s | p95_safe_eta_s |
| --- | --- | --- | --- | --- |
| expected depth | 1000 | 0.242 | 108.154 | 169.293 |
| depth +5cm margin | 1000 | 0.000 | 240.264 | 333.044 |

![Exploratory uncertain-depth ETAs](evidence/monte_carlo.png)

## 6. Testing strategy and observed gates

Acceptance tests were written and observed failing before each owned feature was
implemented. No tests were deleted, skipped or marked xfail to obtain green. The
explicit network build test is excluded by the default offline marker; real
acquisition was performed through the builder CLI and its output is committed.

| Test family | What it establishes | Evidence/count | Result |
| --- | --- | --- | --- |
| Contracts/formulas | units, tier boundaries, exact reference example, TTL/CLOSED | test_types.py; test_costs.py | PASS |
| Search/property | keyed paths, infinity pruning, tie handling, temporal arrivals | test_search.py; ≥300 generated examples | PASS |
| Graph | real OSM invariants, cache checksum, streaming round-trip | test_graph_builder.py | PASS |
| Verifier/API | independent corruption detection, statuses, GeoJSON, real flood demo | test_verify.py; test_api.py; test_alternatives.py | PASS |
| Golden regression | fixed behavior across cost/vehicle combinations | 60 records | PASS |
| Safety sweep | no unsafe returned edge under generated hazards | 500 cases | PASS, zero violations |
| Full-graph performance | routing latency, load and isolated peak RSS | 200 seeded pairs | PASS |
| Benchmark checks | frozen-cost equivalence, seeded simulation, finite-penalty counterexample | test_benchmarks.py | PASS |

Actual coverage/counts are recorded in [coverage.txt](evidence/coverage.txt).
Performance is an observation on this laptop, not a hard real-time guarantee.
One run had transient latency outliers; the gate was retained, not relaxed.

## 7. Limitations and honest assumptions

Synthetic truth shares the speed table and flood-tier structure with the reference
model. This structurally favors V3 and tests the routing logic under designed
conditions; it is not independent empirical validation of those assumptions.

The supplied rectangle approximates the pilot and is not district-boundary proof.
OSM speed/access/width tags are incomplete, and inferred speeds are not traffic
measurements. Elevation is unavailable; the flood interface consumes reported
water depth and does not synthesize DEM data. Turn restrictions and fine lane
movements remain outside the node-state abstraction. A* optimality means the
minimum of the declared snapshot weights, not the real-world fastest trip.

Feed snapshots make the milestone FIFO-correct but cannot predict future unreported
floods. The verifier rechecks available arrival-time hazards and fails closed on
changes; it does not certify physical safety in uncertain water. TTL expiry can
remove observations; CLOSED is intentionally persistent. Crowdsourced consensus,
water prediction and ingestion belong to teammates and remain reference adapters
until their real modules are available. The LLM neither computes routes nor costs.

Output routes are deterministic under the same graph/config/feed version. Observed
latency is deliberately excluded from default JSON; including telemetry naturally
breaks byte equality. Alternatives are bounded diversity suggestions, not exact
k-shortest enumeration. Batch compilation must be invalidated explicitly.

Human authorship comprehension cannot be certified by automated checks. The new
implementation's AI declaration explicitly leaves Bảo's review pending; the
following defense notes support that review rather than impersonating it.

## 8. Reasoning types used

| Reasoning | Concrete use and boundary |
| --- | --- |
| Deductive | Triangle inequality plus lower-bound costs gives consistent h; FIFO/nonnegative snapshot weights permit label setting. |
| Deontic | Infinity denotes a forbidden edge; no finite time saving may buy passage. |
| Probabilistic | Expected signal waiting and seeded uncertain-depth experiments represent distributions, not certainty. |
| Temporal | Relaxation passes estimated edge arrival; raw decay/expiry exposes non-FIFO transitions; snapshot scope is explicit. |
| Inductive | Future M10 trip logs should calibrate speed, congestion and flood uncertainty; current simulated evidence does not substitute for calibration. |

Every comparison is reproducible from the committed input graph and harness.
See [Vietnamese defense notes](DEFENSE_QA_vi.md), [progress log](PROGRESS.md),
and [decisions](DECISIONS.md) for the engineering history and integration scope.

### Independent truth sensitivity (simulation)

[Regime ranks](evidence/rank_stability.csv) preserve V3 → V2 → V1 under the
stated safety-first ordering. V3 MAPE increases from 10.919% to 12.126% and
26.513% across base, perturbed and adversarial regimes. Adversarial V3 encounters
one critical trip among 300, despite zero violations against its routing inputs.
The [5 cm margin experiment](evidence/monte_carlo_summary.csv) illustrates one
corridor's safety/ETA trade-off; it cannot prove universal protection against noise.
Truth parameters were committed in 5d0651d before results, with no subsequent tuning.
The [worst cases](evidence/worst_cases.csv) and [category counts](evidence/error_categories.csv)
separate hazard encounters from speed/signal model errors.

### Graph access comparison
[Coverage](evidence/graph_coverage.csv) measures 600 shared points and 300 OD pairs.
G-B reaches 94.0% within 50 m, versus 76.7% for G-A; mean snap distances are
23.83 m and 37.87 m. These are residential-road corridor **proxies**, not the
requested unavailable building/land-use data. Both graphs reach every sampled pair.
Memory and latency costs are measured in the same table. Keep G-B for alley access;
repeat with independent residential/building origins before generalizing district coverage.

### Fair changing-overlay comparison (simulation workload)
[Dynamic setup-inclusive results](evidence/dynamic_i1_summary.csv) show median
I1-dynamic 61.73 ms versus custom A* 12.67 ms across 50 changed contexts.
[Cached static I1](evidence/algorithm_summary.csv) remains faster per cached query.
Keep the custom core for per-vehicle infinity, arrival-time callables, keyed paths
and verifier integration. A NetworkX wrapper can implement static safety too;
this benchmark compares concrete implementations, not library impossibility.

### Five graph patterns and decisions
[Actual counts](evidence/graph_patterns.csv), [highways](evidence/highway_distribution.csv),
and [degree distribution](evidence/degree_distribution.csv) replace generic claims.
Missing maxspeed drives configurable fallback speeds; service/residential dominance
drives the G-B access experiment. Signal density justifies retaining signal nodes.
Parallel directed edges require keyed EdgeIds. Degree distribution supports a sparse
heap search; car-forbidden edges require vehicle-specific pruning.
![Actual cached graph patterns](evidence/graph_patterns.png)

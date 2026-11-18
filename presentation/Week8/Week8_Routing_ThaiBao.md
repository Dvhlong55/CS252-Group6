# SmartRoute — Week 8 MVP: Routing Engine (M2/M8)
Author: Thái Bảo · Branch: feat/osm-routing-week8 · Date: 18/11/2026

## 1. Project Analysis (routing slice) and Computational Thinking

SmartRoute finds a minimum-cost road route in Bình Thạnh while excluding water deeper than the vehicle's modelled clearance, `H_safe`. My M2/M8 contribution supplies the offline graph, search, independent verification and bounded fallback for the CSC10014 Computational Thinking project, CS252 Group 6.

| Contract | Routing interpretation |
|---|---|
| Inputs | Origin/destination coordinates or OSM nodes; departure epoch; vehicle tier; hazard overlay. |
| Outputs | Status, directed keyed edges, road geometry, distance, ETA, cost explanation and processing latency. |
| Objective | Minimize effective seconds among permitted paths; the distance-only baseline minimizes metres. |
| Constraints | Vehicle access, flood clearance, valid input, continuous geometry and interactive latency. |
| Week 8 acceptance | Graph load plus first route below 1 s; road continuity; fallback on graph failure; explain algorithm choices. Pavement remains unverified. |

Source: [task_week8.md, Thái Bảo](../../task_week8.md), [api.py:plan_route](../../src/smartroute/routing/api.py).

**Decomposition.** Split the request into snap → snapshot overlay → cost → search → verify → fallback when the engine is unusable. The boundaries are `api._snap/plan_route`, `costs.ReferenceCost`, `search.astar`, `verify.verify_route` and `fallback.fallback_route`. This makes a corrupted graph distinguishable from a valid refusal to enter dangerous water.

**Pattern recognition.** Every edge uses the same depth-versus-clearance rule, rather than street-specific exceptions. Repeated OSM road classes share a speed table: primary defaults to 40 km/h and residential to 25 km/h, capped by recognized `maxspeed`. [costs.py:speed_mps, flood_cost](../../src/smartroute/routing/costs.py), [configuration](../../src/smartroute/routing/routing_config.yaml).

**Abstraction.** Represent roads as directed multigraph `G=(V,E,W(e,t))`, retaining `(u,v,key)` for parallel edges. Flood reports form a delta overlay, so updating water does not rebuild topology. Tier 1 is the structural cutoff that excludes forbidden edges; Tier 2 compares elastic costs in seconds. **Implementation correction:** the [Week 7 slide](../Week7/main.tex) writes `H >= H_safe`; [costs.py:flood_cost](../../src/smartroute/routing/costs.py) actually blocks `H > min(H_safe, 0.50 m)` and permits equality. `CLOSED` also blocks traversal; this report describes that implemented policy.

**Algorithm design.** A* prioritizes `g+h`, with great-circle distance divided by maximum graph speed as the time lower bound. Today's comparison gives the same optimum on 160 queries while expanding 429,299 nodes against Dijkstra's 730,204: 41.21% fewer. The core supports FIFO time-dependent costs, but the demo uses a departure snapshot followed by arrival-time hazard verification. RL would require validated training data and separate safety/optimality evidence; the project keeps [“AI boundary: 0% pathfinding”](../../docs/routing/week8/QA_routing.md), with deterministic decisions that teammates can trace.

The iteration story is I1 static NetworkX → I2 dynamic callable Dijkstra → I3 A* → I4 compiled A*. I3 is labelled “Time-Dependent A*” in the slide, although that particular benchmark freezes costs. I4 performs constant-time edge-table lookup, including precomputed signal contributions; [optimized.py:compile_snapshot](../../src/smartroute/routing/optimized.py) compiles the whole cost. The historical 12.758/28.454 ms p50/p95 comes from 50 fixed-context queries, with 35.507 ms compilation reported separately, and was **not re-measured today**. Its [manifest](../../docs/routing/evidence/benchmark_manifest.json) has the same G-B checksum, but its workload and timer differ from the demo API. Sources: [algorithm_summary.csv](../../docs/routing/evidence/algorithm_summary.csv), [run_benchmarks.py:algorithm_tracks](../../benchmarks/routing/run_benchmarks.py).

## 2. Feature Specification (routing features)

The implemented backend either returns a verified candidate, preserves a safety refusal, or identifies a fallback result. The following acceptance checks describe this branch; they do not imply that the UI already handles every status.

| ID | Feature | Description and expected behaviour / acceptance check |
|---|---|---|
| R1 | Offline graph and A* | Validate cached GraphML, snap endpoints and return the best verified route. Load plus first route <1 s; no download. |
| R2 | Vehicle safety gate | Scooter 0.20 m, sedan 0.25 m, manual motorbike 0.30 m, SUV 0.50 m. Block excessive depth, invalid depth, closures and car-forbidden edges. |
| R3 | Arrival-time flood check | Demo V3 freezes search costs at departure, then rechecks the original overlay at edge entry. Optional V3-TD requires an immutable forecast and FIFO envelope. |
| R4 | Independent verification | Rewalk exact edges; check node order, existence, times and totals; construct oriented geometry. Reject inconsistent or unsafe candidates. |
| R5 | Honest refusal | All exits flooded → `NO_SAFE_ROUTE`, empty coordinates, no unsafe fallback. |
| R6 | Bounded recovery | Unusable graph/node/result → OSRM matrix → live OSRM with approximately 2 s deadline → `ROUTING_UNAVAILABLE` if unsuccessful. Live reachability was not tested today. |
| R7 | UI JSON contract | Expose `status`, `engine`, `latency_ms`; fallback adds `flood_zone_avoided`. Unavailable times use JSON `null`, not Infinity. |
| R8 | Reroute explanation | `is_rerouted` distinguishes a qualifying flood detour from an ordinary route; a refusal is never a reroute. |

How it works — R1: [graph_builder.py:load_graph](../../src/smartroute/routing/graph_builder.py), [api.py:default_graph, plan_route](../../src/smartroute/routing/api.py). The loader validates checksum and metadata before routing.

How it works — R2: [types.py:Vehicle.h_safe](../../src/smartroute/routing/types.py), [costs.py:ReferenceCost.__call__, flood_cost](../../src/smartroute/routing/costs.py). Clearances are design profiles, not manufacturer safety certifications.

How it works — R3: [api.py:plan_route](../../src/smartroute/routing/api.py), [temporal.py:FIFOEnvelopeCost.__call__](../../src/smartroute/routing/temporal.py), [verify.py:verify_route](../../src/smartroute/routing/verify.py). Raw decay is not assumed FIFO.

How it works — R4: [verify.py:verify_route](../../src/smartroute/routing/verify.py), [fallback.py:is_continuous](../../src/smartroute/routing/fallback.py). Topological and geometric checks serve different purposes.

How it works — R5: [search.py:_search](../../src/smartroute/routing/search.py), [fallback.py:astar_usable](../../src/smartroute/routing/fallback.py). Infinity is skipped before enqueueing; genuine refusal remains usable as an answer.

How it works — R6: [fallback.py:fallback_route, fetch_osrm_live](../../src/smartroute/routing/fallback.py). A bounded worker prevents repeated abandoned live requests accumulating.

How it works — R7: [server.py:SmartRouteHandler.handle_route_api](../../server.py), [types.py:RouteResult.to_dict](../../src/smartroute/routing/types.py). `flood_zone_avoided` is absent from normal A* responses; clients must handle optional fields.

How it works — R8: [server.py:SmartRouteHandler.handle_route_api](../../server.py). A* checks whether the same-time dry route would use flooded edges when the vehicle is blocked and a route exists; fallback uses avoidance and stored reroute metadata.

## 3. System Design (graph + routing)

This graph slice fits Trung Duy's separation of data, input/consensus, overlay, core logic and presentation. The tested bindings are `signal=toan,clearance=duy`, with Phúc's overlay passed directly; Dũng's optional `W_eff` bridge is not loaded, so this report does not claim a pothole penalty in demo routing.

```mermaid
flowchart TD
    B["Saved OSM and boundary"] --> G["Validated offline graph"]
    Q["Endpoints, vehicle, departure"] --> S["Validate and snap"]
    G --> S
    D["Delta overlay and adapters"] --> C["Snapshot cost or FIFO forecast"]
    S --> C
    C --> A["A*: hard gate and finite costs"]
    A --> V["Independent verification"]
    V -->|"Route or honest NO_SAFE_ROUTE"| J["JSON status and geometry"]
    G -->|"Graph failure"| F["Precomputed OSRM matrix"]
    V -->|"Unusable result"| F
    F -->|"Available"| J
    F -->|"Missing"| L["Live OSRM with deadline"]
    L -->|"Fallback or ROUTING_UNAVAILABLE"| J
    J --> U["UI: inspect status before drawing"]
```

| Module | Responsibility | Key function |
|---|---|---|
| [boundary.py](../../src/smartroute/routing/boundary.py) | Committed pilot polygon and buffered acquisition mask | `load_boundary` |
| [graph_builder.py](../../src/smartroute/routing/graph_builder.py) | Directed graph, access/speed attributes, validated cache | `preprocess`, `load_graph` |
| [api.py](../../src/smartroute/routing/api.py) | Snapping, request context and orchestration | `_snap`, `plan_route` |
| [adapters.py](../../src/smartroute/routing/adapters.py) | Explicit teammate contracts and reference defaults | `load_integrations` |
| [costs.py](../../src/smartroute/routing/costs.py) | Clearance gate and nonnegative seconds | `ReferenceCost.__call__` |
| [search.py](../../src/smartroute/routing/search.py) | Heap search and keyed predecessor path | `_search`, `astar`, `dijkstra` |
| [verify.py](../../src/smartroute/routing/verify.py) | Independent traversal and geometry | `verify_route` |
| [temporal.py](../../src/smartroute/routing/temporal.py) | Optional forecast envelope | `FIFOEnvelopeCost.__call__` |
| [fallback.py](../../src/smartroute/routing/fallback.py) | Recovery and geometry checks | `astar_usable`, `fallback_route` |
| [server.py](../../server.py) | HTTP response and demo scenario | `SmartRouteHandler.handle_route_api` |

**D1 — Use G-B for the demo.** It retains motorbike service/alley connectivity: 9,654 nodes/21,928 edges, versus G-A's 3,160/6,979. The trade-off is more processing and access review; cars still obey `car_ok`. How it works: [graph_builder.py:preprocess](../../src/smartroute/routing/graph_builder.py), [api.py:default_graph](../../src/smartroute/routing/api.py); [graph_cut.json](../../docs/routing/week8/graph_cut.json) explains G-A's real flood cut.

**D2 — Overlay rather than topology rebuild.** Request snapshots stabilize comparisons while later hazard checks can reject a now-unsafe candidate. Copying states costs time and cannot predict unseen changes. How it works: [api.py:plan_route](../../src/smartroute/routing/api.py), [verify.py:verify_route](../../src/smartroute/routing/verify.py).

**D3 — Infinity rather than a large penalty.** A finite penalty could still win against a long detour; infinity removes that trade-off. Availability is sacrificed when all permitted paths disappear. How it works: [costs.py:flood_cost](../../src/smartroute/routing/costs.py), [search.py:_search](../../src/smartroute/routing/search.py), [fallback.py:astar_usable](../../src/smartroute/routing/fallback.py).

**D4 — Warm server and no demo alternatives.** Cache the graph and warm search before accepting requests; `k_alternatives=0` keeps the latency budget focused on one verified route. Users temporarily lose alternative choices. How it works: [api.py:default_graph, plan_route](../../src/smartroute/routing/api.py); [server.py:SmartRouteHandler.handle_route_api](../../server.py), with warm-up in module initialization.

**D5 — Recovery with explicit uncertainty.** OSRM improves availability but has no SmartRoute depth overlay. Flooded live fallback is `DEGRADED_DATA`; precomputed fallback may be `SAFE` or `REROUTED`, and becomes degraded when a blocked vehicle lacks demonstrated avoidance. The UI must identify fallback engines even when status is not degraded. How it works: [fallback.py:fallback_route](../../src/smartroute/routing/fallback.py), [server.py:SmartRouteHandler.handle_route_api](../../server.py).

**D6 — Preserve cost-model assumptions.** Current V3 uses `drive=length/(speed*CF)` and applies its flood multiplier to `drive+signal`; broader teammate architecture formulas describe integration intent. This gives an inspectable model but does not establish calibrated ETA. How it works: [costs.py:ReferenceCost.__call__](../../src/smartroute/routing/costs.py), [adapters.py:load_integrations](../../src/smartroute/routing/adapters.py).

Architecture wording was checked against `origin/feat/crowd-probability:docs/reports/SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md`, alongside the traffic-alert Section 1 and hazard-parser Section 2 documents. Current code and measured graph counts take precedence over older cross-team summaries.

## 4. MVP Feature Selection (MoSCoW, routing)

Safety gates and explicit failure behaviour are non-negotiable MVP requirements. Fallback supports demo stability; additional UI and routing options are scheduled within the remaining course time budget.

| Feature | Priority | Delivery | Rationale |
|---|---|---|---|
| R1 offline load and A* | Must | Week 8 implemented/tested | Stable local routing. |
| R2–R5 gate, overlay check, verification, refusal | Must | Week 8 implemented/tested | Safety before route availability. |
| R6 fallback chain | Must | Week 8 implemented; live reachability pending | Bounded recovery; matrix works offline. |
| R7 response contract | Must | Week 8 backend tested | UI needs explicit outcomes. |
| R8 reroute flag | Should | Week 8 implemented/tested | Explain why a route changes. |
| UI status/engine/fallback warnings | Should | Week 10 integration; rehearse before demo | [Patch handed to Long](../../docs/routing/week8/ui_status_patch.diff), not applied here. |
| Actual UI `depart_at` | Should | Week 10 | Selected clock currently changes scenario only. |
| Alternatives with latency budget | Should | Week 10 UI integration | Snapshot library support exists; demo disables it. |
| Preserve OSM `surface` during rebuild | Could | Week 10 | Make paving evidence assessable. |
| Review flagged access edges | Could | Week 10 | Resolve permission uncertainty. |
| Live OSRM reachability and nearest-node index cache | Could | Week 10 | Improve fallback evidence and snapping cost. |
| RL, whole-HCMC coverage, real sensor feed | Won't | Outside this course scope | Unvalidated data and implementation effort exceed scope. |

## 5. Testing: plan, cases, results

Today's local run passed all requested routing gates at code commit `02cd76f`, without source changes. Road-access review remains failed/open and pavement remains unverified; neither is hidden by the routing PASS results.

The plan covers several layers. Unit tests check boundaries, costs, access, serialization and failures; property tests compare search against an oracle and verify lower bounds. Golden-route regression checks preserve keyed routes and deterministic output. The proof exercises the real graphs and demo combinations; HTTP smoke checks the response contract, while fault probes deliberately inject engine failures.

Fresh logs and copied JSON are outside the repository at `${TMPDIR:-/tmp}/week8_report_runs/`: `pytest.txt`, `proof.txt`, `routing_proof.json`, `smoke.txt`, `server_smoke.json`, and `geometry_audit.json`. Repository evidence links refer to **committed earlier evidence**, not today's uncommitted raw outputs. The appendix commands reproduce the main runs.

| ID | What | Method/command | Expected | Today's result | Result |
|---|---|---|---|---|---|
| T1 | Offline load + first route | `week8_routing_proof.py` | <1 s | G-B 0.938 + 0.050 = 0.988 s; G-A 0.300 + 0.010 = 0.310 s | PASS |
| T2 | A* latency | Same proof; 160 calls per graph | All <1 s; report p50/p95 | G-B 36.490/101.912 ms; maximum 147.504 ms | PASS |
| T3 | Continuity and OSM edges | Proof adjacency/node checks and `max_gap_m` | Connected directed edges; gap ≤300 m | All 160 G-B and 148 returned G-A routes pass; max 179.698 m | PASS |
| T4 | Low-clearance safety | Proof simulated flood combinations | No forbidden flood edges | 60 combinations per graph, 0 violations in each | PASS |
| T5 | Every exit flooded | Proof; simulated 0.60 m on outgoing edges | Empty `NO_SAFE_ROUTE`; no fallback | All 4 tiers on both graphs preserve refusal | PASS |
| T6 | Graph unavailable | Proof bypasses A*; precomputed matrix | Complete fallback, no low-clearance demo-zone crossing | 160/160; 0 crossings, 0 unavailable, 0 synthetic straight lines | PASS |
| T7 | A* versus Dijkstra | Paired proof calls | Same optimum | 160/160; 429,299 versus 730,204 expansions, 41.21% fewer | PASS |
| T8 | HTTP and injected faults | `week8_server_smoke.py` | Normal/fallback matrices and probes pass | 80 normal, max 158.700 ms; 80 forced fallback, max 2.382 ms; 8 fault probes PASS | PASS |
| T9 | Full routing suite | `pytest -q tests/routing -p no:cacheprovider` | No failures | 437 passed, 0 failed, 1 deselected, 56.13 s | PASS |

T9 deselects the network-marked test by repository configuration; no failure rerun was needed. T8 used real loopback HTTP, not the script's direct-handler transport fallback; fault probes themselves invoke handlers directly with mocks. Both server subprocesses stopped and `lsof -i :5599` found no remaining connection/listener. Injected live responses test handling, not internet reachability.

The proof records G-B `160 OK`; G-A records `148 OK + 12 NO_SAFE_ROUTE`. Its G-A timing sample includes those refusals. The 179.698 m maximum is spacing between consecutive geometry vertices, not a disconnected route: an additional local audit matched that pair inside stored edge `(12313165811,10118771791,0)` on both graphs. The topology checks remain necessary; a distance threshold alone cannot prove adjacency. See [proof:run_offline](../../scripts/week8_routing_proof.py), [fallback.py:max_gap_m](../../src/smartroute/routing/fallback.py), [verify.py:verify_route](../../src/smartroute/routing/verify.py).

| Measurement | Queries | Load s | Load + first s | p50 ms | p95 ms | Max ms |
|---|---:|---:|---:|---:|---:|---:|
| G-B A*, today | 160 | 0.938 | 0.988 | 36.490 | 101.912 | 147.504 |
| G-B A*, committed reference | 160 | 0.793 | 0.829 | 30.349 | 83.864 | 121.890 |
| G-A A*, today | 160 | 0.300 | 0.310 | 14.003 | 28.237 | 71.818 |
| G-B Dijkstra, today | 160 | Shared graph | Shared graph | 46.613 | 94.850 | 130.707 |

Committed reference: [routing_proof.json](../../docs/routing/week8/routing_proof.json) at the tested commit; its rounded headline is **30.3/83.9 ms**. Today's **36.5/101.9 ms** is slower, although the required gates still pass. A* expands fewer nodes and has lower median latency here, but its p95 exceeds Dijkstra's; fewer expansions do not guarantee lower wall time.

**Measurement method.** This MacBook used Python **3.12.16**, sequential pytest → proof → smoke, with no overlapping routing timing processes started by this task. The proof uses one warm-up per graph, then one call per combination: 4 origins × 5 destinations × 4 vehicle tiers × dry/flood = 160. Both scenarios replay `2026-11-16T17:30:00+07:00`; the run itself is dated 18/11/2026. `perf_counter` covers snap, snapshot, search and verification with `k_alternatives=0`; p50 is median and p95 nearest rank. Imports/startup are excluded and filesystem caches were not flushed. Dijkstra follows each G-B A* call; these laptop observations are not hard real-time guarantees.

## 6. Known limitations and Week 10 plan

The backend evidence supports the declared local scenarios, not a real-world safety certificate. The outstanding work concerns data quality, UI handling and the gap between snapshot behaviour and broader integration plans.

- **Simulated flood:** 32 cm is injected demo data, not a measured street depth; clearance and decay are model assumptions.
- **Pavement unknown:** 0/21,928 G-B and 0/6,979 G-A edges have `surface`; motor-road classes do not prove paving.
- **Access review FAIL/open:** 2 used G-B edges are `service=driveway`; no claim that every returned segment is public. [Committed road audit](../../docs/routing/week8/routing_proof.md).
- **Fallback uncertainty:** OSRM lacks depth and uses a demo-circle vertex check, not continuous segment intersection or a city flood map. Prior [matrix repair](../../docs/routing/week8/flood_repair.json) removed known crossings; public live OSRM was not called today.
- **UI integration:** This branch's UI does not yet reliably enforce refusal/degraded statuses; Long has the [status patch](../../docs/routing/week8/ui_status_patch.diff) and [handoff notes](../../docs/routing/week8/NOTE_FOR_LONG.md). It must not display embedded or straight-line substitutes after refusal.
- **Startup:** Cold-process imports took **2.110 s today**, versus roughly 1.4–1.5 s in earlier [rehearsal logs](../../docs/routing/week8/STATE.md). Normal HTTP readiness took 2.910 s; keep the server warm. Load-plus-first-route passes with little headroom.

Week 10 actions: (1) integrate and visually rehearse status handling; (2) pass actual departure time and versioned forecasts; (3) replay cached raw OSM retaining `surface` and review flagged access; (4) profile snapping and alternatives under an explicit latency budget; (5) separately test live fallback and complete the declared hazard-cost bridge. Preserve the safety gate throughout.

## 7. Technical Q&A (defence preparation)

These answers describe the tested branch and distinguish implementation from slide shorthand. They update the [Week 8 Q&A](../../docs/routing/week8/QA_routing.md) and [earlier defence notes](../../docs/routing/DEFENSE_QA_vi.md); Bảo should rehearse them against the referenced functions.

**1. Why A* instead of plain Dijkstra?**

A* directs exploration toward the destination using an admissible geometric lower bound. [search.py:_search](../../src/smartroute/routing/search.py) supplies both algorithms, with zero heuristic for Dijkstra. Today's 160 comparisons agree on optimum, with 41.21% fewer A* expansions; the latency table also honestly shows Dijkstra's lower p95.

**2. Why not reinforcement learning?**

There is no validated RL training set or trained routing policy in this delivery. A learned policy would need separate optimality and safety evidence, while [api.py:plan_route](../../src/smartroute/routing/api.py) already exposes deterministic, explainable decisions. The project's “AI boundary: 0% pathfinding” assigns language understanding to AI and graph search to explicit algorithms.

**3. Why is the heuristic admissible with changing costs?**

[search.py:_search](../../src/smartroute/routing/search.py) uses `h=great_circle/v_max`; both loaded graphs actually store **13.888889 m/s = 50 km/h**, not a hard-coded 60 km/h. [graph_builder.py:preprocess](../../src/smartroute/routing/graph_builder.py) makes edge lengths dominate endpoint distance, and [costs.py:ReferenceCost.__call__](../../src/smartroute/routing/costs.py) preserves the free-flow lower bound with nonnegative penalties. Triangle inequality then gives consistency. FIFO is a separate requirement: the snapshot satisfies it, and [temporal.py:FIFOEnvelopeCost](../../src/smartroute/routing/temporal.py) enforces it for declared forecasts; arbitrary decay does not automatically qualify.

**4. What if every surrounding road is flooded?**

Infinite edges are skipped before heap insertion in [search.py:_search](../../src/smartroute/routing/search.py). With no feasible path, the result is `NO_SAFE_ROUTE`, and [fallback.py:astar_usable](../../src/smartroute/routing/fallback.py) preserves that answer. Today's 0.60 m simulated exit-closure probe returned empty refusals for every vehicle tier on both graphs.

**5. Does the hard gate guarantee zero hydrolock?**

It guarantees exclusion of modelled excessive entry depth, not real-world engine survival. [costs.py:flood_cost](../../src/smartroute/routing/costs.py) applies the gate and [verify.py:verify_route](../../src/smartroute/routing/verify.py) independently rechecks live entry-time depth and closures. Today's 60 low-clearance flood combinations per graph had zero violations, but unknown depth errors and changes during edge traversal remain outside that claim.

**6. What if the graph breaks during the demo?**

[server.py:SmartRouteHandler.handle_route_api](../../server.py) catches unusable graph results and exceptions, then calls the OSRM fallback chain. Today's offline matrix supplied all 160 combinations, while live fallback has an approximately 2 s wall-clock budget in [fallback.py:fetch_osrm_live](../../src/smartroute/routing/fallback.py). If both fail, the handler returns `ROUTING_UNAVAILABLE` and empty coordinates.

**7. Why label OSRM fallback `DEGRADED_DATA`?**

OSRM has no SmartRoute water-depth overlay, so a road geometry cannot certify clearance safety. [server.py:SmartRouteHandler.handle_route_api](../../server.py) marks flooded live fallback degraded even when its demo-circle avoidance flag is true. It does not mark every cached result degraded: today's matrix smoke returned 74 `SAFE` and 6 `REROUTED`, so the UI must also inspect `engine`.

**8. Why use G-B rather than G-A?**

G-B preserves service/alley connections suitable for motorbikes, with car restrictions still checked. Today's outcomes were 160 OK on G-B versus 148 OK and 12 safe refusals on G-A. The committed [graph_cut.json](../../docs/routing/week8/graph_cut.json) identifies a three-edge flooded cut into a seven-node destination region and demonstrates a scooter connection on G-B; it does not claim that cars may use that alley or that every physical approach is flooded.

**9. Why does the slide say approximately 12.8 ms?**

That number comes from [run_benchmarks.py:algorithm_tracks](../../benchmarks/routing/run_benchmarks.py), using a compiled fixed context for repeated node-to-node queries. Its timer excludes coordinate snapping, API snapshot construction, verification and compilation setup, unlike today's API measurement. The committed graph checksum matches G-B, but the setup is different; 12.758/28.454 ms was not re-measured and is not today's demo latency.

**10. How is flood evaluated at arrival time?**

Search passes `depart_at + elapsed` to its cost callable in [search.py:_search](../../src/smartroute/routing/search.py). Default V3 deliberately resolves search hazards at departure, then [verify.py:verify_route](../../src/smartroute/routing/verify.py) queries the original overlay at each predicted edge entry. Optional V3-TD instead uses arrival-dependent forecast envelopes; the demo handler's selected clock only chooses dry/flood and still uses server time for departure.

**11. What is the complexity here?**

With bounded parallel road edges and constant-time snapshot costs, heap A* has worst-case `O((V+E) log V)` search time. Here G-B has `V=9,654`, `E=21,928`; a useful heuristic reduces explored nodes without changing that worst case. [search.py:_search](../../src/smartroute/routing/search.py) uses lazy heap entries, so the unrestricted multigraph bound is `O(E log E)`; forecast breakpoint work and API preparation add separate costs.

**12. How do you verify continuous routes?**

[verify.py:verify_route](../../src/smartroute/routing/verify.py) checks each directed edge against adjacent nodes and orients stored geometry along traversal. The proof also checks edge-chain connectivity and consecutive coordinate spacing. Today's 179.698 m maximum was confirmed inside one stored edge geometry segment, not a jump between disconnected edges; neither this nor OSM road class establishes pavement quality.

**13. What is the 32 cm flood, and how would real data enter?**

It is a simulated depth inserted by the server/proof on selected Nguyễn Gia Trí/D5 edges. Verified reports from Phúc/Duy can enter through [delta_overlay.py:InMemoryDeltaOverlay.get](../../src/smartroute/hazard_parser/delta_overlay.py), while [adapters.py:load_integrations](../../src/smartroute/routing/adapters.py) defines Dũng's `W_eff` and Đức Toàn's Webster interfaces. Today's signal and clearance bridges are loaded, but the demo still constructs its own simulated overlay and does not load the `W_eff` bridge.

**14. What must the presenter avoid claiming?**

Do not describe the sub-second load-plus-route result as sub-second process startup: today's imports alone took 2.110 s. Do not claim all routes are paved/public, all fallback statuses are degraded, or equality at clearance is forbidden. [server.py:SmartRouteHandler.handle_route_api](../../server.py), [costs.py:flood_cost](../../src/smartroute/routing/costs.py) and the open road-audit findings establish those limits.

## Appendix: how to reproduce (commands)

Tested code: **`02cd76f972e5b4793721bb8313ede8f39710e726`** (`git rev-parse --short HEAD` before this report commit: `02cd76f`). Run from the repository root, using the existing venv; no package installation or public service calls are needed.

```sh
cd /Users/bao/Documents/ChatGPT/CS252/CS252-Group6
PY=/Users/bao/Documents/ChatGPT/CS252/CS252-Group6-demo/.venv/bin/python
export PYTHONPATH=$PWD/src
export MPLCONFIGDIR=${TMPDIR:-/tmp}/mpl
RUNS=${TMPDIR:-/tmp}/week8_report_runs
mkdir -p "$RUNS"
export PYTHONDONTWRITEBYTECODE=1
export HYPOTHESIS_STORAGE_DIRECTORY="$RUNS/hypothesis"
set -o pipefail
"$PY" -V
git rev-parse --short HEAD

# N1: full offline suite; preserve exit status and read its summary.
"$PY" -m pytest -q tests/routing -p no:cacheprovider 2>&1 | tee "$RUNS/pytest.txt"

# N2: only after N1 finishes; do not add --live.
"$PY" -u scripts/week8_routing_proof.py 2>&1 | tee "$RUNS/proof.txt"
cp docs/routing/week8/routing_proof.json "$RUNS/routing_proof.json"
cp docs/routing/week8/routing_proof.md "$RUNS/routing_proof.md"

# N3: only after N2 finishes; starts/stops its own port-5599 servers.
"$PY" -u scripts/week8_server_smoke.py 2>&1 | tee "$RUNS/smoke.txt"
cp docs/routing/week8/server_smoke.json "$RUNS/server_smoke.json"
lsof -i :5599
```

No `lsof` output is expected after successful cleanup. These tests rewrite tracked evidence: save a pre-run Git baseline, copy fresh results outside the repository, then restore only files changed by these runs. This delivery commits only this Markdown report; the earlier evidence files, source and teammates' modules remain unchanged.

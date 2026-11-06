# Task Breakdown: Module M4 (LLM Hazard Parser) & M6 (Dynamic Delta Overlay)

- [x] T01: Define standardized domain models and Pydantic schemas in `src/smartroute/hazard_parser/models.py` (`ParsedHazardReport`, `HazardState`, `HazardType`, `SeverityLevel`, `GeoPoint`). `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T02: Build high-precision Vietnamese vernacular depth lookup table (LUT) and regex extraction engine in `src/smartroute/hazard_parser/llm_extractor.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T03: Implement multi-provider cloud LLM client with automatic fallback for zero-crash offline execution in `src/smartroute/hazard_parser/llm_extractor.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T04: Implement Bình Thạnh local street dictionary, accent removal, and fallback coordinate resolution in `src/smartroute/hazard_parser/street_resolver.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T05: Construct Spatial Hazard Matcher with equirectangular perpendicular segment projection in `src/smartroute/hazard_parser/spatial_matcher.py`. `lab04/25125070_Lab04/01_source_code` `f956513`
- [x] T06: Implement Name-Guided Disambiguation scoring algorithm to penalize alleys (-25m) and favor arterial avenues (+60m) in `src/smartroute/hazard_parser/spatial_matcher.py`. `lab04/25125070_Lab04/01_source_code` `f956513`
- [x] T07: Implement Spatio-temporal Quorum Consensus Filter ($N \ge 2$, $R \le 50$m, $\Delta t \le 300$s) and official authority bypass in `src/smartroute/hazard_parser/consensus_adapter.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T08: Construct thread-safe `InMemoryDeltaOverlay` concurrent hash table supporting $O(1)$ read probes in `src/smartroute/hazard_parser/delta_overlay.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T09: Implement physical exponential recession dynamics $H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$ with progressive road unlocking in `src/smartroute/hazard_parser/delta_overlay.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T10: Implement Environmental Safety Hold rule triggered by river stage $\ge 1.60$m or rain rate $\ge 15.0$ mm/h in `src/smartroute/hazard_parser/delta_overlay.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T11: Implement true memory eviction garbage collection `purge_stale(now)` in `src/smartroute/hazard_parser/delta_overlay.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T12: Implement snapshot isolation overlay generator `create_snapshot_overlay(t0)` to strictly guarantee FIFO Dijkstra optimality in `src/smartroute/hazard_parser/delta_overlay.py`. `lab04/25125070_Lab04/01_source_code` `efe4855`
- [x] T13: Align `overlay.get(edge, t)` contract with optional timestamp parameter for seamless parameter flexibility with Bảo's router in `src/smartroute/hazard_parser/delta_overlay.py`. `lab04/25125070_Lab04/01_source_code` `9563fba`
- [x] T14: Implement `PhysicsFloodLoader` to ingest Dũng's M5 hydrological simulation snapshot (`edge_depths.json`) as ground truth in `src/smartroute/hazard_parser/delta_overlay.py`. `lab04/25125070_Lab04/01_source_code` `5feecb3`
- [x] T15: Build end-to-end 6-phase simulation demonstration runner validating full system behavior in `src/smartroute/hazard_parser/demo.py`. `lab04/25125070_Lab04/01_source_code` `5feecb3`
- [x] T16: Implement standalone Hazard Viewer CLI and unit tests in `lab04/25125070_Lab04/01_source_code/hazard_viewer/`. `lab04/25125070_Lab04/01_source_code` `5feecb3`

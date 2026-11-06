# Feature Scope: Module M4 (LLM Hazard Parser) & Module M6 (Dynamic Delta Overlay)

**Student:** Lê Quang Nguyên Phúc (MSSV: 25125070)  
**Course:** CSC10014 Computational Thinking (CS252), Group 06, HCMUS APCS  
**Sprint Task Allocation:** Commit `878a5c6` (Sprint Task Assignment for Code and Demo Week)  
**Assigned Feature:** *“Module M4: LLM Hazard Parser (Vietnamese citizen report extraction, geocoding & consensus filtering) & Module M6: Ephemeral Delta Overlay Subsystem (O(1) in-memory dynamic hash table with exponential decay and environmental safety hold).”*

---

## 1. Architectural Purpose and System Boundary

SmartRoute operates on a multi-tiered architecture to route commuters around unpredictable flash floods and infrastructure disruptions in Bình Thạnh District, Ho Chi Minh City:
* **The Problem:** Static OpenStreetMap (OSM) graphs cannot re-serialize on the fly when rain ponding or high tides submerge key arteries (e.g., Nguyễn Hữu Cảnh, Ung Văn Khiêm). Graph re-generation takes tens of seconds and breaks real-time guarantees.
* **The Solution (M4 & M6):** A decoupled, zero-copy Layer 3 Delta Overlay subsystem. Raw citizen reports from social media/crowdsourcing are processed through an NLP information extraction engine, snapped to topological graph edges via Name-Guided Disambiguation, clustered via spatio-temporal consensus, and superimposed onto the static road graph as $O(1)$ ephemeral cost overlays.

```
+-------------------------------------------------------------------------------+
|                        SmartRoute End-to-End Pipeline                         |
+-------------------------------------------------------------------------------+
|  [Citizen Reports (FB/Zalo)]              [Hydrological Sensors (M5)]         |
|              │                                         │                      |
|              ▼                                         ▼                      |
|  [M4: LLM Hazard Parser]               [M5: Physics Hydrology Snapshot]       |
|    - Few-shot Vietnamese NLP                           │                      |
|    - Idiomatic LUT & Depth parsing                     │                      |
|    - Canonical Street Geocoding                        │                      |
|              │                                         │                      |
|              ▼                                         │                      |
|  [M4: Spatial Hazard Matcher]                          │                      |
|    - Name-Guided Alley Disambiguation                  │                      |
|              │                                         │                      |
|              ▼                                         │                      |
|  [M4: Consensus Adapter]                               │                      |
|    - Spatio-temporal Quorum (N >= 2)                   │                      |
|    - Official Bulletin Bypass                          │                      |
|              │                                         │                      |
|              ▼                                         ▼                      |
|  +─────────────────────────────────────────────────────────────────────────+  |
|  |                  M6: In-Memory Dynamic Delta Overlay                    |  |
|  |   - Thread-safe Concurrent Hash Table (< 5µs lookup)                    |  |
|  |   - Physical Exponential Decay: H(t) = H_peak * exp(-lambda * dt)       |  |
|  |   - Environmental Safety Hold (Phu An Gauge >= 1.60m, Rain >= 15mm/h)   |  |
|  |   - Dynamic Vehicle Clearance & Closure Unlocking (> 0.50m threshold)   |  |
|  |   - Snapshot Isolation (FIFO Dijkstra Guarantee)                        |  |
|  |   - True Memory Eviction (purge_stale garbage collection)               |  |
|  +─────────────────────────────────────────────────────────────────────────+  |
|                                      │                                        |
|                                      ▼                                        |
|                       [M8: Routing Engine (Thái Bảo)]                         |
|                   .get(edge, t) -> HazardState | None                         |
|                   .is_stale(now) -> bool                                      |
+-------------------------------------------------------------------------------+
```

---

## 2. Inventory of Feature Files

The following 17 source and test files define the complete boundary of the feature:

| File Path | Component | Description |
|---|---|---|
| `src/smartroute/hazard_parser/__init__.py` | Facade & Exports | Public interface exporting models, extractors, overlay, and loaders |
| `src/smartroute/hazard_parser/models.py` | Domain DTOs | Pydantic data schemas, `ParsedHazardReport`, `HazardState`, enums |
| `src/smartroute/hazard_parser/llm_extractor.py` | NLP Extraction | Few-shot LLM & regex engine, depth LUT (*"lút bánh xe"*, *"50 phân"*) |
| `src/smartroute/hazard_parser/street_resolver.py` | Local Geocoding | Normalized accent removal and Bình Thạnh street coordinates dictionary |
| `src/smartroute/hazard_parser/spatial_matcher.py` | Spatial Snapping | Coordinate-to-edge projection with Name-Guided Alley Disambiguation |
| `src/smartroute/hazard_parser/consensus_adapter.py` | Quorum Filter | Spatio-temporal clustering ($N \ge 2$, $R \le 50$m, $\Delta t \le 5$ min) |
| `src/smartroute/hazard_parser/delta_overlay.py` | Dynamic Overlay | Thread-safe hash table, exponential decay, Safety Hold, PhysicsLoader |
| `src/smartroute/hazard_parser/demo.py` | Demonstration | 6-phase end-to-end simulation runner validating full system behavior |
| `tests/hazard_parser/__init__.py` | Test Package | Test initialization marker |
| `tests/hazard_parser/test_models.py` | Unit Tests | Validation of dataclasses, enums, confidence scoring, serialization |
| `tests/hazard_parser/test_llm_extractor.py` | Unit Tests | Vietnamese idioms, depth extraction, severity scoring, batch parsing |
| `tests/hazard_parser/test_street_resolver.py` | Unit Tests | Canonical name resolution, diacritic normalization, coordinate fallback |
| `tests/hazard_parser/test_spatial_matcher.py` | Unit Tests | Great-circle math, segment distance, alley penalty vs street bonus |
| `tests/hazard_parser/test_consensus_adapter.py` | Unit Tests | Quorum thresholds, clustering distance, official bulletin bypass |
| `tests/hazard_parser/test_delta_overlay.py` | Unit Tests | Exponential decay, safety hold trigger, thread safety, SUV clearance |
| `tests/hazard_parser/test_integration_bridges.py`| Contract Tests | Protocol compliance check with Bảo's M8 Routing Engine |
| `tests/hazard_parser/test_physics_flood_loader.py`| Integration Tests| Bootstrapping M5 hydrological ground truth into Delta Overlay |

---

## 3. Interfaces and Cross-Module Contracts

1. **Protocol Compliance with M8 (Bảo - Routing Engine):**
   * `.get(edge: tuple[int, int, int], t: float | None = None) -> HazardState | None`: $O(1)$ concurrent hash table probe returning decayed water depth and passability flags without mutating table state.
   * `.is_stale(now: float) -> bool`: Verifies whether overlay data is older than the configured staleness threshold (900s).
   * `.create_snapshot_overlay(t0: float) -> InMemoryDeltaOverlay`: Freezes hazards at departure time $t_0$ ($\lambda = 0$), guaranteeing First-In-First-Out (FIFO) subpath optimality during Dijkstra expansion.

2. **Integration with M5 (Dũng - Flood Predictor):**
   * `PhysicsFloodLoader.load_from_m5_snapshot(snapshot_path, overlay, graph_edge_map, t_snapshot)`: Reads Dũng's immutable hydrological simulation output (`edge_depths.json`) and populates the overlay as Ground Truth before citizen reports arrive, eliminating the Cold-Start problem.

3. **Integration with M3 (Toàn - Traffic Alert System):**
   * Dict-like hash map interface allowing `check_route_proximity_alerts()` to query upcoming edges for early warnings.

# SECTION 5: TESTING & VERIFICATION PLAN AND EMPIRICAL RESULTS
## SmartRoute: Flood-Aware Dynamic Routing & Hazard Warning System (Bình Thạnh Pilot)

> **Course:** CS252 — Computational Thinking | **Group:** 06 (APCS)  
> **Authors:** Đỗ Viết Hoàng Long (`25125024`), Nguyễn Thái Bảo (`25125051`), Đặng Thanh Toàn  
> **Verified Branch:** `demo_fix` (Updated Post-Presentation, November 21, 2026)

---

## 1. Multi-Layer Testing Strategy

| Level | Test Scope & Target Modules | Execution Method | Status |
| :--- | :--- | :--- | :---: |
| **L1 — Unit Tests** | M1 ($P7$ Consensus), M3 (Webster & Proximity), M4 (138-Vehicle Profiler & NLP Parser), M5 (Hydrology `calculate_h_water`, Tide, Forecast), M6 (Delta Overlay), M8 ($A^*$ Costs & Search) | `pytest tests/` (Python 3.14) | **PASSED (686+ tests)** |
| **L2 — Routing Engine Suite** | Graph loader checksums, $A^*$ optimality vs. Dijkstra, FIFO time-dependent consistency, dynamic overlay $I_1$ equivalence, safety pruning | `pytest tests/routing/` | **PASSED (39/39 core + 437 full suite)** |
| **L3 — HTTP Replay & Quorum Integration** | End-to-end HTTP replay through `/api/parse_hazard`, `/api/consensus`, and `/api/route`: quorum $K=2$ verification, automatic $A^*$ detour, departure flood blocking low-clearance vehicles while permitting SUVs | `pytest tests/test_suite/test_verified_flood_routing.py` | **PASSED (3/3 replay scenarios)** |
| **L4 — Full-Graph $A^*$ Matrix** | All 9 primary landmarks ($9 \times 8 = 72$ directed pairs) $\times$ 2 vehicle classes (Scooter $20\,\text{cm}$ / Car) across the 9,654-node / 21,928-edge Bình Thạnh graph with all 5 FABDEM hydrological flood zones active | Automated $A^*$ matrix runner | **PASSED (144/144 routes, 0 failures)** |
| **L5 — Hydrological Date/Time & UI DOM Audit** | Multi-date tidal/DEM forecast verification (`2026-11-21`, `2026-11-22`, `2026-11-28`), DOM ID integrity, UTF-8 integrity, Google Maps place comboboxes, minimalist Flood Overview modal | Automated script & browser verification | **PASSED (0 DOM/UTF-8 errors)** |

---

## 2. Empirical Verification Results

### 2.1. Core Routing & End-to-End Verified Flood Replay (`Python 3.14` with `osmnx`, `shapely`, `pyproj`)
After normalizing cross-platform `.graphml` line-ending (`LF`/`CRLF`) SHA-256 verification in `src/smartroute/routing/graph_builder.py`:
- **`tests/test_suite/test_verified_flood_routing.py` — `3 / 3 PASSED`:**
  1. `test_reroute_after_quorum`: Submits a first crowd report (`"Ở đây ngập 40 cm"`) $\to$ remains unverified ($K=1$, route unchanged). Submits a corroborating second report (`"Chỗ tôi bị lụt 40 cm"`) $\to$ reaches quorum ($K=2$, `verified = True`, `depth_cm = 40`), and `/api/route` dynamically detours outside the $80\,\text{m}$ flooded perimeter via `astar_offline`. After TTL expiration, the route automatically restores to the dry baseline.
  2. `test_flood_at_departure_blocks_only_vehicles_over_limit`: A verified $40\,\text{cm}$ flood directly at the origin returns `NO_SAFE_ROUTE` (`coords = []`) for a $20\,\text{cm}$ scooter, while allowing a $50\,\text{cm}$ SUV (`status = "OK"`) to depart safely.
  3. `test_fallback_rejects_crossing_between_vertices`: Confirms that fallback routes intersecting a verified flood disk between segment vertices are strictly rejected.
- **`tests/routing/` Core Verification — `39 / 39 PASSED` (`9.08 s`):**
  - `test_api.py`, `test_graph_builder.py`, `test_regression.py`, `test_dynamic_i1.py`, `test_truth.py` all pass 100%.

### 2.2. Full 9,654-Node / 21,928-Edge Graph $A^*$ Verification (144/144 Landmark Pairs + 5 FABDEM Flood Basins)
- Embedded the complete Bình Thạnh road network (`data/graph_compact.json`: **9,654 nodes, 21,928 directed edges** with 6-decimal curved `LINESTRING` intermediate geometry `mid_pts` and `car_ok` access flags).
- Executed $A^*$ pathfinding across all **144 combinations** ($72$ origin-destination pairs $\times$ Scooter $20\,\text{cm}$ vs. Sedan/SUV) with all **5 real FABDEM low-elevation flood zones** active simultaneously:
  - **Success Rate:** **144 / 144 (100% PASS, 0 FAIL)**.
  - **Safety Violations ($H_{\text{water}} > H_{\text{safe}}$):** **0 / 144 (0%)**.
  - **One-Way Topology Compliance:** Verified that one-way segments (such as Eastbound Ung Văn Khiêm at `10.8080, 106.7180`) strictly follow legal OSM traffic direction without cutting across buildings.

### 2.3. Hydrological Date + Time Model Verification (`compute_hydrology_snapshot` & `calculate_h_water`)
Verified Module M5's `calculate_h_water` across multiple dates and times combining Phú An tidal harmonics, NASA/FABDEM V1-2 road elevation ($z_{\text{FABDEM}}$, Hòn Dấu datum offset $\Delta = -0.89\,\text{m}$), and rainfall:

| Date | Time | Phú An Tide ($H_{\text{tide}}$) | Alarm Level | Rainfall ($R_{\text{mm}}$) | Active Flood Basins | Ung Văn Khiêm Depth ($z_{\text{eff}}=1.40\,\text{m}$) | Nguyễn Hữu Cảnh Depth ($z_{\text{eff}}=1.37\,\text{m}$) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `2026-11-21` | `17:30` | **`1.72 m`** | Alarm III ($\ge 1.60\,\text{m}$) | `35.0 mm` | **5 / 5** | **`33 cm`** | **`36 cm`** |
| `2026-11-22` | `18:00` | **`1.66 m`** | Alarm III ($\ge 1.60\,\text{m}$) | `34.6 mm` | **5 / 5** | **`27 cm`** | **`30 cm`** |
| `2026-11-28` | `17:30` | **`1.24 m`** | Safe ($< 1.40\,\text{m}$) | `0.0 mm` | **0 / 5** | **`0 cm` (Dry)** | **`0 cm` (Dry)** |
| `2026-11-21` | `10:00` | **`0.01 m`** | Safe ($< 1.40\,\text{m}$) | `0.0 mm` | **0 / 5** | **`0 cm` (Dry)** | **`0 cm` (Dry)** |

### 2.4. NLP Hazard Parser & Edge-Case Verification (`/api/parse_hazard`)
| Raw Vietnamese User Input | Extracted Output | Verification Result |
| :--- | :--- | :--- |
| `"Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe"` | `Nguyễn Gia Trí` • `FLOOD` • `30 cm` | **PASS** (Colloquial depth mapped to $30\,\text{cm}$) |
| `"Đoạn D2 Nguyễn Gia Trí ngập 30m"` | `Nguyễn Gia Trí (D2)` • `FLOOD` • `30 cm` | **PASS** (`30m` speech-to-text typo normalized to $30\,\text{cm}$; `"D2"` not misparsed as $200\,\text{cm}$) |
| `"Chỗ tôi ngập 100m"` | `Vị trí hiện tại của bạn` • `FLOOD` • `100 cm` | **PASS** (Pinned to live user GPS coordinates `userGPS.lat, userGPS.lon`) |
| `"Trời mưa to quá"` | `ignored: True`, `verified: False` | **PASS** (Spam / non-hazard weather complaint rejected; nothing pinned on map) |

### 2.5. Controlled Benchmark Evaluation (`SC1`–`SC3` & $A^*$ vs. Dijkstra)
- **$A^*$ vs. Dijkstra (160 queries on full graph):** Both find identical optimal paths (160/160), while $A^*$ expands **429,299 nodes** compared to Dijkstra's **730,204 nodes** (**41.21% reduction in search space**), with median latency $p_{50} = 36.49\,\text{ms}$ ($p_{95} = 101.91\,\text{ms}$).
- **Controlled Scenarios (`SC1` Dry, `SC2` $32\,\text{cm}$ Tide, `SC3` $30\,\text{cm}$ Flood):** Baseline routing without flood awareness drives low-clearance scooters through 10 submerged edges (engine stall/hydrolock), whereas SmartRoute achieves **0% unsafe flood crossings** across all tested vehicle tiers.

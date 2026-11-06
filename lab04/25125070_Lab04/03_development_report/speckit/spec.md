# Specification: Module M4 (LLM Hazard Parser) & M6 (Dynamic Delta Overlay)

## 1. User Stories

### User Story 1 (Citizen Commuter Reporting)
**As a** commuter traveling through Bình Thạnh District,  
**I want** to report localized street flooding using informal Vietnamese prose (e.g., *"Đường Nguyễn Hữu Cảnh đoạn qua The Manor ngập lút bánh xe, xe máy chết máy hàng loạt"*),  
**So that** the navigation system can accurately interpret the hazard type, water depth, and location without requiring manual GPS pin-dropping.

#### Acceptance Scenario 1.1: Idiomatic Depth Interpretation
* **Given** a citizen report stating *"nước ngập nửa bánh xe đoạn D2"*,
* **When** parsed through `LLMHazardParser`,
* **Then** the extracted hazard type is `FLOOD`, estimated depth is exactly `0.30 m`, severity is `HIGH`, and confidence is $\ge 0.85$.

#### Acceptance Scenario 1.2: Hard Obstacle Detection
* **Given** a citizen report stating *"Xô Viết Nghệ Tĩnh đoạn ngã tư Hàng Xanh đang dựng lô cốt rào chắn"*,
* **When** parsed through `LLMHazardParser`,
* **Then** the extracted hazard type is `CONSTRUCTION`, severity is `MEDIUM`, and the `CLOSED` flag is assigned.

---

### User Story 2 (Name-Guided Spatial Snapping)
**As a** system operator,  
**I want** inaccurate or drifted GPS coordinates to snap to the intended arterial avenue rather than an adjacent parallel alleyway,  
**So that** the router marks the actual flooded avenue impassable instead of closing a benign side alley.

#### Acceptance Scenario 2.1: Alley Penalty vs Arterial Bonus
* **Given** a report with coordinates 5 metres from *"Hẻm 48 Nguyễn Hữu Cảnh"* and 12 metres from the main *"Nguyễn Hữu Cảnh"* avenue, and `street_name="Nguyễn Hữu Cảnh"`,
* **When** evaluated by `SpatialHazardMatcher.find_nearest_edge()`,
* **Then** the matcher applies a $-25$m penalty to the alley and a $+60$m bonus to the avenue, successfully snapping the report to the main avenue edge `(1, 2, 0)`.

---

### User Story 3 (Dynamic Overlay and Physical Decay)
**As a** routing engine (Module M8),  
**I want** to query active road hazards at query timestamp $t$ via an $O(1)$ interface,  
**So that** flood depths decay naturally according to physical exponential laws while respecting safety hold during active storms.

#### Acceptance Scenario 3.1: Exponential Recession
* **Given** an initial flood depth of $0.55$m at $t_0$,
* **When** queried at $t = t_0 + 1800$s (30 minutes) with decay rate $\lambda = 0.0003$/s,
* **Then** the evaluated depth is $0.55 \cdot e^{-0.0003 \cdot 1800} \approx 0.320$m, and the `CLOSED` flag is dynamically removed to allow high-clearance SUVs to pass.

#### Acceptance Scenario 3.2: Automated Environmental Safety Hold
* **Given** active river flooding and Phú An river gauge telemetry at $1.65$m ($\ge 1.60$m Warning Level 3),
* **When** `evaluate_environmental_triggers()` is called,
* **Then** `safety_hold` becomes `True`, freezing $\lambda = 0$, ensuring water depth does not decay during the active storm surge.

---

### User Story 4 (M5 Hydrological Ground Truth Bootstrapping)
**As an** automated routing coordinator,  
**I want** to populate the Delta Overlay directly from Dũng's M5 hydrological simulation snapshot (`edge_depths.json`),  
**So that** the routing system possesses an accurate flood map immediately upon startup, completely resolving the Cold-Start problem.

#### Acceptance Scenario 4.1: Batch Ingestion of M5 Snapshot
* **Given** an M5 snapshot file containing valid edge depths $\ge 0.05$m,
* **When** `PhysicsFloodLoader.load_from_m5_snapshot()` is executed,
* **Then** all valid physical flood depths are committed into `InMemoryDeltaOverlay`, and edge hazards below $0.05$m are ignored.

---

## 2. Functional Requirements

* **FR-01 (Dual-Mode Extraction):** Support dual-mode extraction (Multi-provider LLM API + High-precision deterministic rule-based fallback with idiomatic LUT).
* **FR-02 (Canonical Geocoding):** Maintain an offline dictionary of all 18 major arterial corridors in Bình Thạnh with diacritic normalization and coordinate centers.
* **FR-03 (Equirectangular Projection):** Calculate point-to-segment perpendicular distance in meters using midpoint equirectangular projection.
* **FR-04 (Name-Guided Disambiguation):** Apply effective score $S = d - B_{\text{name}}$ favoring exact street name matches over closer side alleys.
* **FR-05 (Spatio-Temporal Consensus):** Require $N \ge 2$ correlated reports within radius $\le 50$m and rolling window $\le 300$s for citizen reports.
* **FR-06 (Official Broadcast Bypass):** Commit municipal alerts immediately ($P = 0.99$) without waiting for community quorum.
* **FR-07 (Exponential Decay):** Evaluate water depth dynamically: $H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$.
* **FR-08 (Safety Hold):** Automatically freeze decay ($\lambda = 0$) when Phú An tide gauge $\ge 1.60$m or rain rate $\ge 15.0$ mm/h.
* **FR-09 (Dynamic Unlocking):** Automatically drop `CLOSED` flag when water recedes to $\le 0.50$m while retaining non-flood closures.
* **FR-10 (True Memory Eviction):** Provide explicit `purge_stale(now)` garbage collection removing expired and dissipated records ($< 0.05$m).

---

## 3. Success Criteria

* **SC-01:** Sub-5-microsecond ($< 5\mu\text{s}$) concurrent read lookup latency for `overlay.get(edge, t)`.
* **SC-02:** 100% resolution rate for Bình Thạnh arterial corridors without external geocoding network requests.
* **SC-03:** Accurate alley penalty preventing mis-snapping when GPS error is within 15 meters of an alley.
* **SC-04:** Zero memory growth over 24-hour simulation runs through deterministic stale purging.
* **SC-05:** 100% test pass rate across all 52 unit, contract, and integration tests with zero regression.

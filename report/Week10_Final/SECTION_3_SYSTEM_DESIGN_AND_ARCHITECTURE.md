# SECTION 3: SYSTEM DESIGN & ARCHITECTURE
## SmartRoute: Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time

> **Course:** CS252 - Computational Thinking (Academic Year 2026 - 2027)  
> **Institution:** Faculty of Information Technology, VNUHCM - University of Science (HCMUS)  
> **Authors:** Phạm Trung Duy (ID: `25125010`) & Nguyễn Thái Bảo (ID: `25125051`)  
> **Sub-system Focus:** Module M1 (P7 Spatiotemporal Consensus Filter), Module M4 (Vehicle Clearance Profiler), Module M6 (In-Memory Delta Hazard Overlay), and Module M2 (Graph Engine & Dynamic $A^*$ Router)  
> **Target Release:** Week 08 Pre-Presentation Dossier (`Group06.zip`)

---

## 1. System Overview & Layered Architectural Pattern

SmartRoute adopts the Course Reference Layered Architecture, enforcing clean boundaries, high cohesion, and loose coupling between sub-systems. Rather than treating an urban road network as a static graph with uniform traversing costs, SmartRoute dynamically synthesizes:
1. **Physical Ground Truth (Layer 1 - Data Layer):** Hydrological models (GEE GSMaP / IMERG rainfall + Phú An tidal harmonic reconstruction + FABDEM road elevation).
2. **Citizen Telemetry & Incident Consensus (Layer 2 - Input Understanding & Consensus Layer):** Unstructured crowdsourced incident reports filtered via spatiotemporal consensus ($P7$) and authoritative municipal bulletins.
3. **Transient Delta State (Layer 3 - Dynamic Overlay Layer):** An in-memory, highly mutable cache reflecting transient puddles, street flooding, potholes, and construction obstacles without mutating the underlying OpenStreetMap (OSM) graph.
4. **Physical Vehicle Constraints & Multi-Criteria Graph Engine (Layer 4 - Core Logic Layer):** Dynamic $A^*$ routing governed by vehicle water-clearance thresholds ($H_{\text{safe}}$), road water depth ($H_{\text{water}}$), Webster signal delays, and pothole hazard penalties.
5. **Interactive UI & Live Audio-Visual Driving Simulation (Layer 5 - Presentation Layer):** Responsive Leaflet visualizer featuring 138-vehicle search autocomplete, live crowd incident submission, and proximity TTS warnings.

```
┌────────────────────────────────────────────────────────────────────────┐
│            PRESENTATION LAYER (Web UI & Simulation Engine)            │
│    smartroute_demo.html  │  app.py  │  Leaflet Map  │  TTS Voice Alert  │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ User Query / Hazard Input
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│                     INPUT UNDERSTANDING LAYER                          │
│   LLM Hazard Parser (Phúc)  │  Vietnamese Regex Fallback Engine        │
│   Input: Raw text -> Output: ParsedHazardReport(street, depth, coords) │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ Parsed Incident Candidate
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│                  P7 SPATIOTEMPORAL CONSENSUS FILTER                    │
│   Crowd Consensus Filter (Duy)                                         │
│   - Haversine Spatial Radius <= 50m   │ Rolling Window <= 300s (5m)    │
│   - Multi-source Quorum K >= 2        │ Authority Bypass (P = 0.99)    │
│   - Aggregated Independent Probability: P = 1 - PROD(1 - p_i)          │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ Verified Incident Event
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│                IN-MEMORY FAST-DYNAMIC DELTA OVERLAY                    │
│   Delta Overlay Hash-Map (Phúc & Duy)                                  │
│   - Fast in-memory state: Keyed by OSM Edge ID (u, v, k)               │
│   - Exponential Submergence Decay: H(t) = H_peak * exp(-lambda * dt)   │
│   - Automated Environmental Safety Hold (Tide Level >= 1.60m)          │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ Active Hazard Delta Map
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│                CORE LOGIC & MULTI-CRITERIA ROUTING                     │
│   Dynamic A* Router (Bảo)  │  Vehicle Clearance Engine H_safe (Duy)    │
│   - Vehicle Database: 138 models, Levenshtein fuzzy match, 4 tiers     │
│   - Safety Pruning: Cost(e) = Infinity if H_water > H_safe             │
│   - Water Drag Penalty: BaseCost * (1 + alpha * H_water)               │
│   - Traffic Signal Delay: Webster equilibrium at major junctions (Toàn)│
│   - Road Topography: Offline Binh Thanh OSMnx graphml (11k+ nodes)     │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. End-to-End Data Flow Pipeline

The end-to-end traversal of a report and a route query proceeds through six decoupled phases:

```
[Citizen Report] ──► [LLM/Regex Parser] ──► [P7 Quorum Filter] ──► [Delta Overlay]
                                                                        │
[Commuter Query] ──► [Vehicle Profiler] ──► [Dynamic A* Engine] ◄───────┘
                                                    │
                                                    ▼
                                           [Safe Route on UI]
```

### Step 1: Input Normalization & Entity Extraction (M6 — Le Quang Nguyen Phuc)
- Commuter or bystander submits a raw Vietnamese status (e.g., *"Nguyễn Gia Trí trước cổng HUTECH ngập gần nửa bánh xe máy"*).
- The LLM Parser (with instant offline Regex fallback) normalizes the text into structured tokens:
  $$\text{Text} \longrightarrow \langle \text{Street: "Nguyễn Gia Trí"}, \text{Depth: } 0.40\text{ m}, \text{Type: FLOOD}, \text{Coords: } (10.80350, 106.71520), \text{Conf: } 0.80 \rangle$$

### Step 2: Spatiotemporal Consensus Validation (M1 — Pham Trung Duy)
- The candidate report is intercepted by `CrowdConsensusFilter`.
- If `is_official_bulletin == True` (police, flood management dispatch):
  - Bypasses crowd quorum immediately with $P = 0.99$ and commits to the map.
- If citizen-generated:
  - Scans `pending_reports` within spatial threshold $r \le 50\text{ m}$ (Haversine formula) and temporal window $\Delta t \le 300\text{ s}$ ($5\text{ minutes}$).
  - If matching reports count $K < 2$:
    - Preserves report in `pending_reports` pool; marks `is_verified = False`. The route engine ignores this unverified noise to prevent false rerouting.
  - If corroborating reports $K \ge 2$:
    - Computes aggregated independent probability: $P_{\text{consensus}} = 1 - \prod_{i=1}^n (1 - p_i)$.
    - Computes conservative weighted depth: $\hat{D} = \max\left(\frac{\sum w_i d_i}{\sum w_i}, \max_i(d_i)\right)$.
    - Marks `is_verified = True` and commits to `DeltaOverlay`.

### Step 3: Fast-Dynamic Delta Overlay Registration (M6 — Phuc & Duy)
- The verified hazard is committed into an in-memory hash table keyed by OSM `edge_id`.
- Graph topology is **not modified**, ensuring $O(1)$ lookup without expensive graph rebuilds.
- Supports progressive decay $H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$ ($\lambda \approx 0.035\text{ min}^{-1}$) and environmental safety hold when tide gauge at Phú An $\ge 1.60\text{ m}$.

### Step 4: Vehicle Clearance Profiling ($H_{\text{safe}}$) (M4 — Pham Trung Duy)
- Commuter selects or searches for their vehicle (e.g., "Honda Vision", "Toyota Fortuner").
- `VehicleDatabase` executes exact and Levenshtein fuzzy string matching across **138 popular vehicle models** in Vietnam to extract mechanical parameters:
  - Ground clearance ($h_{\text{ground}}$ in mm).
  - Air intake / exhaust height ($h_{\text{intake}}$ in mm).
  - Derived safe wading clearance threshold $H_{\text{safe}} \in [0.20, 0.50]\text{ m}$.
- Unlisted vehicles are gracefully mapped to category baseline tiers (`SCOOTER_AUTO`: $0.20\text{ m}$, `SEDAN`: $0.25\text{ m}$, `MOTORBIKE_MANUAL`: $0.30\text{ m}$, `SUV`: $0.50\text{ m}$) and dispatched to `unlisted_vehicles_queue.json` for asynchronous self-learning.

### Step 5: Dynamic $A^*$ Multi-Criteria Pathfinding (M2 — Nguyen Thai Bao & Pham Tien Dung)
- Given origin $S$ and destination $D$, the $A^*$ algorithm evaluates cost function $W(e, t)$ for candidate edge $e$:
  $$W(e, t) = \begin{cases} +\infty & \text{if } H_{\text{water}}(e, t) > H_{\text{safe}} \quad \text{(Catastrophic Pruning)} \\ \text{Time}_{\text{travel}}(e) \cdot \left(1 + \alpha \frac{H_{\text{water}}(e, t)}{H_{\text{safe}}}\right) + d_{\text{Webster}}(e) + P_{\text{hazard}} & \text{otherwise} \end{cases}$$
- Where $d_{\text{Webster}}$ is the deterministic signal delay modeled by Tran Duc Toan, and $P_{\text{hazard}}$ accounts for pothole or construction friction.

---

## 3. Module Boundaries, Data Contracts & API Schemas

### 3.1. Data Contract: LLM Parser $\rightarrow$ Consensus Filter (`M6` $\rightarrow$ `M1`)

```python
@dataclass
class HazardReport:
    street: str                         # Extracted street name (e.g. "Nguyễn Gia Trí")
    depth_m: float = 0.0                # Water depth in metres (0.0 to 1.5m)
    severity: str = "medium"            # "low" | "medium" | "high" | "critical"
    timestamp: float = 0.0              # POSIX epoch timestamp in seconds
    latitude: float | None = None       # WGS-84 Latitude
    longitude: float | None = None      # WGS-84 Longitude
    confidence: float = 0.80            # Extractor confidence [0.0, 1.0]
    is_official_bulletin: bool = False  # True if source is verified authority
    verified: bool = False              # Output from consensus filter
    consensus_probability: float = 0.0  # Output from consensus filter
    edge_ids: list[Any] = field(default_factory=list) # Matched OSM edge IDs
```

### 3.2. Interface: P7 Spatiotemporal Consensus Filter

```python
class CrowdConsensusFilter:
    def __init__(
        self,
        quorum_count: int = 2,
        max_distance_m: float = 50.0,
        max_time_window_s: float = 300.0,
    ) -> None: ...

    def evaluate(
        self,
        candidate_obj: HazardReport | dict,
        history_objs: list[HazardReport | dict],
    ) -> tuple[bool, float, float]:
        """
        Returns:
            - is_verified (bool): True if quorum/authority conditions are satisfied.
            - consensus_probability (float): Combined confidence score in [0.0, 0.99].
            - aggregated_depth_m (float): Safe conservative flood depth in metres.
        """
```

### 3.3. Interface: Vehicle Clearance Profiler (`M4`)

```python
@dataclass(frozen=True)
class VehicleProfile:
    brand: str
    model: str
    tier: str                           # "SCOOTER_AUTO" | "SEDAN" | "MOTORBIKE_MANUAL" | "SUV"
    h_safe_m: float                     # Safe water limit (e.g. 0.20m for Honda Vision)
    ground_clearance_mm: int
    air_intake_mm: int
    is_custom: bool = False

class VehicleDatabase:
    def get(self, query: str) -> VehicleProfile | None: ...
    def search_fuzzy(self, query: str, limit: int = 5) -> list[VehicleProfile]: ...
    def match_or_fallback(self, query: str, default_tier: str = "SCOOTER_AUTO") -> VehicleProfile: ...
```

---

## 4. Computational Thinking (CT) Principles Applied to System Design

| CT Pillar | Concrete Implementation in SmartRoute System Design |
| :--- | :--- |
| **1. Decomposition** | • Separates raw unstructured NLP parsing from incident verification.<br>• Decouples transient flood anomalies (Delta Overlay) from static road topography.<br>• Isolates mechanical clearance thresholds ($H_{\text{safe}}$) from pathfinding algorithms.<br>• Separates offline road graphs from online dynamic telemetry updates. |
| **2. Pattern Recognition** | • **Vehicle Clearance Patterns:** Grouping 138 vehicle models into 4 distinct mechanical tiers based on intake location and ground clearance.<br>• **Urban Flood Clusters:** Recognizing that flash flooding in Bình Thạnh manifests as localized depressions within a $50\text{m}$ diameter.<br>• **Temporal Decay Patterns:** Modeling flood dissipation as an exponential decay function calibrated with real-time tidal gauge triggers. |
| **3. Abstraction** | • Representing diverse mechanical vehicle complexities as a single scalar parameter $H_{\text{safe}}$.<br>• Modeling road edges as abstract impedance tuples: $\langle \text{length}, \text{speed}, H_{\text{water}}, \text{delay}_{\text{signal}} \rangle$.<br>• Encapsulating noisy citizen streams into clean, validated spatial event points. |
| **4. Algorithm Design** | • **Haversine Distance Metric:** Metric spatial clustering over spherical WGS-84 coordinates.<br>• **Probabilistic Quorum Consensus:** Multi-source independent event union: $P = 1 - \prod (1 - p_i)$.<br>• **Dynamic Cost $A^*$ Search:** Multi-criteria cost optimization with heuristic pruning on prohibitive flood links. |

---

## 5. Security, Robustness & Sybil Attack Defense

1. **Defense against False Incident Injection (Sybil & Spam Attacks):**
   - A malicious actor attempting to manufacture a fake flood to redirect traffic cannot succeed with a single post.
   - The system enforces a spatiotemporal quorum requiring $K \ge 2$ independent corroborating reports separated in source identity, occurring within $50\text{ m}$ and $300\text{ s}$.
   - Repeated submissions from the same IP/client token within the time window are aggregated into a single observation, preventing quorum inflation.
2. **Authoritative Override Safeguard:**
   - Certified dispatches from the Traffic Police or Flood Drainage Management Board carry `is_official_bulletin = True`, immediately establishing $P = 0.99$ to counter malicious citizen claims.
3. **Graceful Fallbacks & Offline Capability:**
   - If internet connectivity drops, the system falls back to regex-based entity extraction ($<0.01\text{s}$) and precomputed offline OSMnx graphs.
   - If the vehicle is unlisted, Levenshtein fuzzy matching falls back gracefully to user-chosen baseline tiers.
4. **Memory Hygiene & Non-Destructive State:**
   - The core road graph remains completely immutable. Transient incidents exist only in RAM (`InMemoryDeltaOverlay`) and self-evict after $120\text{ minutes}$, eliminating state contamination.

---

## 6. Implementation & Test Verification Summary

The architectural components owned by Duy (Module M1 & M4) and integrated with Phuc (M6) and Bao (M2) have been verified with $100\%$ pass rates:

- **Unit Test Suite:** 14 automated unit tests in `tests/crowd_consensus/`:
  - `test_filter.py`: Haversine distance accuracy, temporal window expiry, quorum threshold validation, authoritative bulletin bypass, multi-source probability aggregation.
  - `test_clearance.py`: 138-model indexing, Levenshtein fuzzy matching, user profile persistence, custom vehicle overrides, outbox queue recording.
- **Execution Benchmark:** Entire test suite runs in **$0.036\text{ seconds}$** offline without external network or API dependencies.
- **Integration Test:** Live demo verification in `smartroute.hazard_parser.demo` and `server.py` confirms zero runtime regressions.

---

## 7. Graph Engine & Routing Design Decisions (M2/M8 — Nguyễn Thái Bảo)

The routing engine connects `signal=toan` and `clearance=duy` with Phuc's `InMemoryDeltaOverlay` through explicit typed adapters (`src/smartroute/routing/adapters.py`):

| Design Decision | Rationale & Trade-off |
| :--- | :--- |
| **D1 — Use Graph G-B for Demo** | Retains motorbike service/alley connectivity (**9,654 nodes / 21,928 edges** vs G-A's 3,160 / 6,979) while enforcing `car_ok` for cars. Trade-off: larger graph requires access-edge review (`service=driveway`). |
| **D2 — Overlay vs Topology Rebuild** | Request snapshots stabilize search comparisons while arrival-time verification rejects newly unsafe paths, avoiding 15–30 s OSMnx rebuilds. |
| **D3 — Infinity vs Large Finite Penalty** | A finite penalty can still be beaten by a long detour; `math.inf` structurally guarantees zero hydrolock risk (sacrificing availability via `NO_SAFE_ROUTE` when all paths flood). |
| **D4 — Warm Server & Focused Latency** | Pre-load and warm up the graph at server startup; set `k_alternatives=0` on live pathfinding to focus the latency budget on one verified route. |
| **D5 — Recovery with Explicit Uncertainty** | OSRM fallback improves availability when graph fails, but lacks SmartRoute's edge depth overlay; flooded live fallback is explicitly flagged `DEGRADED_DATA`. |
| **D6 — Hard Cutoff Policy Precision** | Implementation note: `costs.py:flood_cost` strictly blocks `H > min(H_safe, 0.50 m)` (permitting boundary equality) plus `CLOSED` flags. |

# Implementation Plan: Module M4 (LLM Hazard Parser) & M6 (Dynamic Delta Overlay)

## 1. Technical Architecture & Domain Layering

The implementation adopts a cleanly decoupled 4-layer architecture:
1. **Extraction Layer (`llm_extractor.py`):** Converts raw unstructured strings into standardized `ParsedHazardReport` objects. Implements few-shot prompt construction for LLMs and an offline deterministic fallback utilizing a Lookup Table (LUT) of Vietnamese vernacular depth expressions (*"ngập nửa bánh xe"*, *"lút pô"*, *"xâm xấp"*).
2. **Spatial Topology Layer (`street_resolver.py`, `spatial_matcher.py`):** Translates text street names and GPS coordinates into directed graph edges `(u, v, key)`. Computes segment distances via local equirectangular metric projection. Enforces Name-Guided Disambiguation to penalize alley edges.
3. **Consensus Layer (`consensus_adapter.py`):** Buffers incoming reports in an ephemeral correlation pool. Calculates great-circle Haversine distances to cluster reports within $\Delta t \le 300$s and $R \le 50$m. Evaluates joint probability $P = 1 - (1 - p_1)(1 - p_2)$ upon achieving quorum ($N \ge 2$).
4. **State & Storage Layer (`delta_overlay.py`):** An in-memory concurrent hash table protected by re-entrant read/write locks (`threading.RLock`). Implements the physical exponential recession formula $H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$, environmental Safety Hold triggers, snapshot isolation, and M5 snapshot batch bootstrapping (`PhysicsFloodLoader`).

---

## 2. Core Mathematical Formulations

### 2.1 Perpendicular Point-to-Segment Metric Distance
Given GPS point $P(\phi_p, \lambda_p)$ and road segment $AB$ with endpoints $A(\phi_a, \lambda_a)$ and $B(\phi_b, \lambda_b)$, coordinates are projected to a local metric plane centered on the segment midpoint $\phi_{\text{mid}} = \frac{\phi_a + \phi_b + \phi_p}{3}$:
$$x = \lambda \cdot \frac{\pi}{180} R_{\text{earth}} \cos(\phi_{\text{mid}}), \quad y = \phi \cdot \frac{\pi}{180} R_{\text{earth}}$$
Projection fraction $t$ of $P$ onto vector $\vec{V} = B - A$:
$$t = \frac{(P - A) \cdot \vec{V}}{\|\vec{V}\|^2}, \quad t_{\text{clamped}} = \max(0, \min(1, t))$$
The perpendicular distance is $d = \|P - (A + t_{\text{clamped}} \vec{V})\|$.

### 2.2 Name-Guided Disambiguation Scoring
$$S_{\text{effective}} = d - B_{\text{name}}$$
Where $B_{\text{name}} = +60$m for exact street name match, $+50$m for substring match on main roads, and $-25$m penalty for alleyways (*"hẻm"*, *"ngõ"*). The edge with the lowest effective score $S_{\text{effective}}$ is selected.

### 2.3 Physical Exponential Recession with Safety Hold
$$H(t) = H_{\text{peak}} \cdot \exp(-\lambda_{\text{effective}} \cdot (t - t_{\text{report}}))$$
$$\lambda_{\text{effective}} = \begin{cases} 0.0 & \text{if Safety Hold active (River stage } \ge 1.60\text{m or Rain } \ge 15.0\text{mm/h)} \\ \lambda_0 & \text{otherwise (default } \lambda_0 = 0.0003\text{/s } \approx 0.018\text{/min)} \end{cases}$$

---

## 3. Concurrency and Thread Safety Model

* `InMemoryDeltaOverlay` uses re-entrant lock `self._lock = threading.RLock()`.
* Read operations (`get()`, `get_by_street()`) acquire re-entrant locks, evaluate dynamic decay on copies of the dataclass, and return without mutating the underlying hash table.
* Mutation operations (`add_hazard()`, `register_hazard()`, `purge_stale()`) acquire exclusive write locks before modifying `_edge_table` and `_expiry_table`.
* Snapshot generation (`create_snapshot_overlay(t0)`) freezes active entries at departure timestamp $t_0$ into a new detached overlay instance with $\lambda = 0$, guaranteeing thread-isolated subpath evaluations.

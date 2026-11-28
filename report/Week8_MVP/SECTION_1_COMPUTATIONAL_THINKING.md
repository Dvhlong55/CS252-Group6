# SECTION 1: PROJECT ANALYSIS & COMPUTATIONAL THINKING
## Problem Formulation & The Four Pillars of Computational Thinking in Dynamic Edge Cost $W(e, t, H_{\text{safe}})$

> **Project:** SmartRoute — Flood-Aware Dynamic Routing & Hazard Warning System (Bình Thạnh District, HCMC)  
> **Course:** CS252 — Computational Thinking | **Group:** 06 (APCS Program)  
> **Authors:** Trần Đức Toàn (`25125091`) & Phạm Tiến Dũng (`25125024`)  
> **Deliverable:** Week 08 Post-Presentation Dossier (`Group06.zip`)

---

## 1. Problem Analysis & Mathematical Formulation

### 1.1. Real-World Urban Context in Bình Thạnh District
Bình Thạnh District is a low-lying riverside urban area bordered by the Saigon River, Nhiêu Lộc – Thị Nghè Canal, and Thanh Đa Peninsula. During semi-diurnal spring high tides measured at **Phú An Hydrological Station** combined with heavy tropical convective rainfall, key commuter arteries — including **Ung Văn Khiêm, Nguyễn Hữu Cảnh, Nguyễn Gia Trí (D2), Đường D5, Ngô Tất Tố, and Bình Quới** — regularly experience street-level water depths of $20\,\text{cm}$ to $45\,\text{cm}$.

Conventional navigation apps (Google Maps, Apple Maps, Grab) optimize solely for static distance or average traffic speed and fail on three critical fronts:
1. **Catastrophic Vehicle Hydrolock / Engine Stall:** Motorbikes represent over $85\%$ of traffic in Ho Chi Minh City. Automatic scooters (e.g., Honda Vision, Lead, Air Blade) have an air-intake / exhaust clearance of only $H_{\text{safe}} \approx 0.20\,\text{m}$ ($20\,\text{cm}$). Routing a scooter through a $32\,\text{cm}$ flood causes immediate engine failure, whereas a high-clearance SUV ($H_{\text{safe}} = 0.50\,\text{m}$) can traverse the same segment safely.
2. **Gauge Level vs. Road Elevation Gap:** Public hydrological bulletins report river water level (e.g., $1.72\,\text{m}$ at Phú An Station), which does not tell commuters how many centimeters of water sit on a specific street unless combined with **Digital Elevation Model (DEM)** road surface height ($z_{\text{road}}$) and local storm-drain capacity.
3. **Intersection Signal Waiting Delays & Unstructured Citizen Reports:** Major junctions such as **Ngã tư Hàng Xanh**, **D2 – D5**, and **Đinh Bộ Lĩnh** impose $30\text{–}45\,\text{s}$ red-light delays, while real-time citizen flood reports arrive as noisy, colloquial Vietnamese text (*"ngập nửa bánh xe"*, *"lút bô"*).

### 1.2. Mathematical Problem Formulation
The road network of Bình Thạnh District is modeled as a directed multigraph:
$$\mathcal{G} = (\mathcal{V}, \mathcal{E}), \quad |\mathcal{V}| = 9,654 \text{ nodes}, \quad |\mathcal{E}| = 21,928 \text{ directed edges}$$
Each directed edge $e = (u, v, k) \in \mathcal{E}$ carries static physical attributes: geometric length $L(e) > 0$ ($\text{m}$), free-flow speed $v_{\text{base}}(e)$ ($\text{m/s}$), minimum FABDEM V1-2 terrain elevation $z_{\text{road}}(e)$ ($\text{m}$), and vehicle access flag $\text{car\_ok}(e) \in \{0, 1\}$.

Given a commuter query $Q = \left(s,\, d,\, t_0,\, H_{\text{safe}}\right)$ where $s, d \in \mathcal{V}$ are the origin and destination nodes, $t_0$ is the departure date and time, and $H_{\text{safe}}$ is the vehicle's safe wading clearance threshold ($0.20\,\text{m}$ for scooters, $0.25\,\text{m}$ for sedans, $0.30\,\text{m}$ for manual motorbikes, $0.50\,\text{m}$ for SUVs, or custom user-defined clearance), the objective is to find an optimal path $\mathcal{P}^* = (e_1, e_2, \dots, e_m)$ minimizing total effective travel time subject to strict hydrological safety constraints:

$$\mathcal{P}^* = \arg\min_{\mathcal{P} \in \mathbb{P}_{s \to d}} \sum_{i=1}^m W\left(e_i,\, t_i,\, H_{\text{safe}}\right)$$

Subject to the hard safety invariant:
$$H_{\text{water}}\left(e_i,\, t_i\right) \le \min\left(H_{\text{safe}},\, H_{\text{universal}}\right), \quad \forall e_i \in \mathcal{P}^*$$
where $H_{\text{universal}} = 0.50\,\text{m}$. If every feasible path from $s$ to $d$ violates this constraint (including when the origin or destination itself is submerged beyond $H_{\text{safe}}$), the solver deterministically returns `NO_SAFE_ROUTE`.

---

## 2. Application of the Four Computational Thinking Pillars

### 2.1. Pillar 1: Decomposition — Multi-Component Dynamic Edge Cost & Layered Pipeline
We decompose the complex urban navigation problem into a **5-layer system architecture** and decompose the dynamic traversal cost $W(e, t, H_{\text{safe}})$ of each road segment $e$ into independent physical components:

$$W\left(e,\, t,\, H_{\text{safe}}\right) = \begin{cases}
+\infty & \text{if } H_{\text{water}}(e, t) > H_{\text{safe}} \quad \text{(Tier 3: Safety Pruning)} \\[6pt]
T_{\text{drive}}\bigl(e, t, H_{\text{water}}\bigr) + E\bigl[\text{Delay}_{\text{Webster}}(v, t)\bigr] + P_{\text{incident}}(e, t) & \text{if } H_{\text{water}}(e, t) \le H_{\text{safe}} \quad \text{(Tier 1 \& 2: Passable)}
\end{cases}$$

1. **Hydrological Water Depth Component ($H_{\text{water}}$ — Module M5):**
   Combines Phú An tidal level $H_{\text{tide}}(t)$, Hòn Dấu datum offset $\Delta_{\text{datum}} = -0.89\,\text{m}$, FABDEM road elevation $z_{\text{road}}(e)$, and rainfall $R_{\text{mm}}(t)$ over duration $\Delta t$ against drainage capacity $C_{\text{drain}}$:
   $$H_{\text{water}}(e, t) = I_{\text{basin}} \cdot \max\bigl(0,\, H_{\text{tide}}(t) + \Delta_{\text{datum}} - z_{\text{road}}(e)\bigr) + \frac{\max\bigl(0,\, R_{\text{mm}}(t) - C_{\text{drain}} \cdot \Delta t\bigr)}{1000}$$
2. **Hydrodynamic Speed Degradation Component ($T_{\text{drive}}$ — Module M5 & M8):**
   When $0.05\,\text{m} \le H_{\text{water}}(e, t) \le H_{\text{safe}}$, water drag reduces effective vehicle speed linearly up to a $3\times$ slowdown near the clearance limit:
   $$v_{\text{eff}}(e, t) = \frac{v_{\text{base}}(e) \cdot \beta_{\text{congestion}}(t)}{\Phi_{\text{water}}(H_{\text{water}})}, \qquad \Phi_{\text{water}}(H) = 1 + 2.0 \cdot \frac{H - 0.05}{H_{\text{safe}} - 0.05}$$
3. **Intersection Signal Delay Component ($E[\text{Delay}_{\text{Webster}}]$ — Module M3):**
   Models expected red-light queuing delay at signalized intersections using F.V. Webster's equilibrium formula:
   $$E[\text{Delay}_{\text{Webster}}(v, t)] = \frac{R_v^2}{2(R_v + G_v)} \cdot \text{CongestionFactor}(t)$$
   calibrated for key Bình Thạnh junctions (**Ngã tư Hàng Xanh**: $C=90\,\text{s}, R=60\,\text{s} \implies 45.0\,\text{s}$; **Giao lộ D2 – D5**: $30.0\,\text{s}$; **Đinh Bộ Lĩnh**: $40.0\,\text{s}$).

---

### 2.2. Pillar 2: Pattern Recognition — Spatiotemporal & Domain Patterns ($P_1$–$P_7$)
We identified seven recurring real-world patterns in Bình Thạnh traffic and hydrology:
- **$P_1$ (Semi-Diurnal & Spring-Neap Tidal Periodicity):** Saigon River tides at Phú An follow a semi-diurnal cycle ($T \approx 12.42\,\text{h}$) modulated by a $14.765$-day lunar spring-neap envelope (peaking around the 1st and 15th lunar days between `16:00–19:15`, e.g., $1.72\,\text{m}$ on Nov 21, 2026 vs. $1.24\,\text{m}$ on neap-tide days).
- **$P_2$ (Topographic Depression Basins):** FABDEM V1-2 elevation analysis across 21,928 edges reveals persistent low-elevation basins (**Nguyễn Hữu Cảnh** $z_{\text{min}} = 0.00\text{–}0.95\,\text{m}$, **Rạch Xuyên Tâm** $1.85\,\text{m}$, **Ung Văn Khiêm** $1.92\,\text{m}$, **Nguyễn Xí** $1.95\,\text{m}$, **Ngô Tất Tố** $2.06\,\text{m}$, **Bình Quới** $2.14\,\text{m}$), whereas elevated ridges (**Bạch Đằng** $4.80\,\text{m}$, **Lê Quang Định** $8.03\,\text{m}$) remain dry.
- **$P_3$ (Vietnamese Colloquial Depth Expressions):** Citizens rarely report exact millimeters; they use consistent body/vehicle benchmarks (*"mắt cá"* $\approx 10\,\text{cm}$, *"nửa bánh xe"* $\approx 30\,\text{cm}$, *"lút bô"* $\approx 35\,\text{cm}$, *"lút yên"* $\approx 50\,\text{cm}$).
- **$P_4$ (Vehicle Category Clearance Tiers):** Across 138 vehicle models in Vietnam, safe wading depth clusters into four mechanical tiers: Automatic Scooters ($20\,\text{cm}$), Sedans ($25\,\text{cm}$), Manual Motorbikes ($30\,\text{cm}$), and SUVs/Pickups ($45\text{–}50\,\text{cm}$).
- **$P_7$ (Spatiotemporal Clustering of Authentic Reports):** Real flood events generate multiple independent reports within a $50\,\text{m}$ radius inside a $300\,\text{s}$ window ($K \ge 2$), whereas spam or isolated false reports fail to achieve spatial quorum.

---

### 2.3. Pillar 3: Abstraction — Immutable Base Graph + Ephemeral Delta Overlay
- **Graph & Segment Abstraction:** The physical city is abstracted into a directed multigraph $\mathcal{G} = (\mathcal{V}, \mathcal{E})$ with 6-decimal curved `LINESTRING` geometry and 75 named street segments (*Start / Middle / End* — *Đoạn đầu / giữa / cuối*).
- **Decoupled State Abstraction (`InMemoryDeltaOverlay`):** Instead of mutating or rebuilding the 21,928-edge OSM graph when a flood report arrives (which takes $15\text{–}30\,\text{s}$), transient hazards are abstracted into an $\mathcal{O}(1)$ hash table keyed by `edge_id` with exponential time decay:
  $$H(e, t) = H_{\text{peak}}(e) \cdot e^{-\lambda (t - t_{\text{report}})}$$
- **Vehicle Profile Abstraction:** Complex mechanical specifications across 138 vehicles are abstracted into `(tier, h_safe_m, car_ok)`, allowing any newly released vehicle to be added in one line by selecting its category tier.

---

### 2.4. Pillar 4: Algorithm Design — Admissible Dynamic $A^*$ & 3-Layer Fallback Chain
1. **Dynamic $A^*$ with Admissible Great-Circle Heuristic:**
   - Uses binary min-heap priority queue ordering nodes by $f(u) = g(u) + h(u)$, where:
     $$h(u) = \frac{d_{\text{Haversine}}(u, d)}{v_{\max}}$$
   - Because $v_{\max}$ is the strict upper bound on road speed across $\mathcal{G}$ and flood/signal penalties are strictly non-negative, $h(u)$ never overestimates the true travel time ($h(u) \le h^*(u)$), guaranteeing $100\%$ optimal paths while reducing node expansions by **41.21%** compared to Dijkstra ($429,299$ vs. $730,204$ nodes across 160 benchmark queries).
2. **Two-Tier Safety Gating & Graceful Degradation:**
   - **Hard Safety Gate:** Edges with $H_{\text{water}}(e, t) > \min(H_{\text{safe}}, 0.50\,\text{m})$ are pruned ($W = +\infty$). If the origin or destination is submerged beyond $H_{\text{safe}}$, navigation locks and returns `NO_SAFE_ROUTE`.
   - **3-Layer Resilient Routing Chain:** Live Server OSMnx $A^*$ (`astar_offline`) $\longrightarrow$ Embedded Full-Graph Client $A^*$ (`runClientAStar` on 9,654 nodes / 21,928 curved edges) $\longrightarrow$ Verified Precomputed Matrix (`precomputed_routes.json`), ensuring $0\%$ crash rate even in completely offline environments.

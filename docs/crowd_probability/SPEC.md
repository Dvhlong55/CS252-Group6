# Feature Specification: Vehicle Clearance Profiler & Crowd Consensus Filter

> **Module:** M1 (Input Understanding / Hazard Consensus) & M4 (Physical Constraints / Clearance Profiling)  
> **Course:** CS252 - Computational Thinking | Group 06  
> **Author:** Phạm Trung Duy (Student ID: `25125010`)  
> **Branch:** `feat/crowd-probability`  
> **Target Branch:** `origin/demo`  

---

## 1. Executive Summary

Urban navigation during tropical rainstorms and tidal floods in Ho Chi Minh City suffers from two critical failure modes:
1. **Clearance Obliviousness:** Standard routing engines (Google Maps, OSRM) treat a road segment identically for all vehicles. In reality, a 25 cm flood is easily passable for an SUV ($H_{\text{safe}} = 0.50\text{ m}$) but causes engine stall (hydrolock) for an automatic scooter ($H_{\text{safe}} = 0.20\text{ m}$) or sedan ($H_{\text{safe}} = 0.25\text{ m}$).
2. **Crowd Report Hallucinations / Noise:** Unverified single citizen reports often represent isolated puddles, outdated warnings, or malicious reports that cause catastrophic routing detours.

This module delivers:
- **Vehicle Clearance Profiler ($H_{\text{safe}}$):** Indexed catalog of **138 vehicle models** across 5 categories in Vietnam with exact/fuzzy search, local user profile persistence (`user_profile.json`), and self-learning outbox queue (`unlisted_vehicles_queue.json`) for unlisted vehicles.
- **P7 Spatiotemporal Consensus Filter:** Quorum verification ($\ge 2$ reports within $r \le 50\text{ m}$ and $\Delta t \le 300\text{ s}$), joint independent probability calculation ($P = 1 - \prod (1 - p_i)$), and official municipal authority bypass.

---

## 2. Technical Contracts & Architecture

```
[Raw Citizen Reports / LLM Parser (Phuc)]
                    |
                    v
   +------------------------------------+
   |   CrowdConsensusFilter (P7)        |
   |   - Haversine <= 50m               |
   |   - Window <= 300s (5 min)         |
   |   - Quorum >= 2 (or Official=True) |
   +------------------------------------+
          |                     |
     (Rejected /           (Verified)
      Pending Pool)             |
                                v
               [In-Memory Delta Overlay (Phuc)]
                                |
                                v
     [A* / Dijkstra Dynamic Router (Bao)] <--- Vehicle Clearance Profiler (Duy)
         Edge Pruning: Water > H_safe           H_SAFE: dict[str, float]
```

### 2.1. Consensus Filter Mathematics (Principle P7)

Given candidate report $c = (\text{lat}_c, \text{lon}_c, t_c, p_c)$ and historical pool $H = \{r_1, r_2, \dots, r_m\}$:
1. **Official Bulletin Bypass:**
   $$\text{If } c.\text{is\_official} = \text{True} \implies \text{Verified} = \text{True}, \quad P = 0.99$$
2. **Spatial-Temporal Clustering:**
   $$\text{Match}(c, r) \iff d_{\text{Haversine}}(c, r) \le 50\text{ m} \quad \land \quad |t_c - t_r| \le 300\text{ s}$$
3. **Multi-Source Corroboration:**
   $$P_{\text{consensus}} = \min\left(0.99, 1 - \prod_{r \in \mathcal{M}} (1 - \min(0.95, p_r))\right)$$
   Where $|\mathcal{M}| \ge 2$. If $|\mathcal{M}| < 2$, $c$ remains pending ($P_{\text{attenuated}} = 0.5 \cdot p_c < 0.50$).

### 2.2. Vehicle Clearance Catalog & Tiers

| Tier | Agreed Standard | Description | Key Examples in Catalog |
| :--- | :--- | :--- | :--- |
| **`SCOOTER_AUTO`** | $H_{\text{safe}} = 0.20\text{ m}$ | Low air-intake scooters | Honda Vision, Lead, Air Blade, Vespa Sprint |
| **`SEDAN`** | $H_{\text{safe}} = 0.25\text{ m}$ | Low-slung passenger cars | Toyota Vios, Camry, Hyundai Accent, Honda City |
| **`MOTORBIKE_MANUAL`** | $H_{\text{safe}} = 0.30\text{ m}$ | Underbones & high-exhaust motorbikes | Honda Wave Alpha, Winner X, Yamaha Exciter |
| **`SUV`** | $H_{\text{safe}} = 0.50\text{ m}$ | High-clearance SUVs & 4x4 pickups | Ford Ranger, Toyota Fortuner, Everest |

---

## 3. Interfaces & Exports

### 3.1. External Bridge: `smartroute_integrations.clearance`
Exported to `src/smartroute/routing/adapters.py` (Bao):
- `H_SAFE: dict[str, float]` containing the four invariant profiles.
- `get_vehicle_clearance(query: str, fallback_tier: str, custom_h_safe_m: float | None) -> VehicleProfile`

### 3.2. Compatibility Adapter: `MockDuyConsensusFilter`
Drop-in replacement for Phuc's mock in `src/smartroute/hazard_parser/consensus_adapter.py`:
- `evaluate(candidate, history) -> tuple[bool, float]`

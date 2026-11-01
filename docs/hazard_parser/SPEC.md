# Feature Specification: LLM Hazard Parser & In-Memory Delta Overlay (Module M4/M6)

**Owner:** Lê Quang Nguyên Phúc (MSSV: 25125070)  
**Project:** SmartRoute — Dynamic Hazard Routing Engine (Bình Thạnh Pilot)  
**Branch:** `feat/llm-hazard-parser`  
**Target:** Lab04 - From Spec to Code: Phased Vibe-coding with AI  

---

## 1. Executive Summary & Purpose

In urban Ho Chi Minh City (pilot area: Bình Thạnh District), road conditions fluctuate rapidly due to unannounced construction barriers (*lô cốt*), sudden high-slack tidal inundation along canal corridors (e.g., Kênh Thị Nghè, Rạch Xuyên Tâm), and heavy localized rainfall. 

Traditional navigation platforms fail to capture these micro-hazards because:
1. Municipal camera scraping (CCTV) is bandwidth-heavy ($>50\text{ MB/min}$) and rate-limited.
2. Commuter reports on social media and chat groups are unstructured, informal Vietnamese text (e.g., *"Đường Nguyễn Hữu Cảnh ngập sâu lút nửa bánh xe, xe ga đừng qua"*).
3. Rebuilding the full road graph upon every incident freezes active routing queries for 15–30 seconds.

**This feature solves the problem in two tightly integrated components:**
1. **LLM Hazard Parser (`M4`):** Converts raw unstructured Vietnamese citizen reports into a validated, deterministic JSON schema (`ParsedHazardReport`).
2. **In-Memory Delta Overlay (`M6`):** Stores validated hazards in an ephemeral, thread-safe hash map with exponential decay ($H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$), Safety Hold, and $O(1)$ lookups during routing edge relaxation.

---

## 2. User Stories & Journey

### User Story 1 (Commuter Reporting Incident)
> *As a daily commuter in Bình Thạnh,*  
> *I want to report localized street flooding or road damage in natural Vietnamese (e.g., "Ung Văn Khiêm ngập tầm 35cm gần D2"),*  
> *So that the system accurately recognizes the location, hazard type, and water depth without requiring me to fill out tedious forms while driving.*

### User Story 2 (Downstream Routing Engine - Teammate Bảo)
> *As teammate Bảo's routing search engine (M2/M8),*  
> *I want to query an edge's hazard state `overlay.get((u, v, key), t)` in $O(1)$ time with sub-microsecond latency,*  
> *So that I can penalize or prune unsafe edges dynamically during Dijkstra/A\* relaxation without rebuilding the base OSM graph.*

### User Story 3 (Noise Filter Integration - Teammate Duy)
> *As teammate Duy's probability consensus module (P7),*  
> *I want a standardized intermediate object contract from Phúc's parser,*  
> *So that I can verify spatiotemporal clustering ($N \ge 2$ reports within 50 m / 5 min) before hazards are committed to the live overlay.*

```mermaid
journey
    title Commuter Hazard Ingestion Journey
    section Report Generation
      Witness flood on Nguyễn Hữu Cảnh: 5: Commuter
      Submit text: "Nguyễn Hữu Cảnh ngập 40cm chết máy": 5: Commuter
    section Parsing & Validation
      LLM extracts {street: "Nguyễn Hữu Cảnh", depth: 0.40, type: "flood"}: 5: Phúc (LLM Parser)
      Street resolved to Bình Thạnh coordinates & edges: 5: Street Resolver
      Spatial clustering filter validates consensus: 5: Duy (Probability)
    section Graph Overlay & Routing
      Delta Overlay records edge hazard state: 5: Phúc (Delta Overlay)
      Routing engine evaluates edge with W_eff = inf (Scooter): 5: Bảo (Router)
      Commuter rerouted away from dangerous flood: 5: Commuter
```

---

## 3. System Architecture & Diagrams

### 3.1 Use Case Diagram

```mermaid
usecaseDiagram
    actor Commuter as "Commuter / Traffic News Feed"
    actor Duy as "Trung Duy (Probability Filter)"
    actor Router as "Bảo / Long (Routing & UI)"

    package "Phúc's Feature: LLM Hazard Parser & Delta Overlay" {
        usecase UC1 as "Parse Unstructured Report to JSON"
        usecase UC2 as "Normalize Street Name (Bình Thạnh Pilot)"
        usecase UC3 as "Buffer Intermediate Report for Consensus"
        usecase UC4 as "Register Verified Hazard in Delta Overlay"
        usecase UC5 as "Evaluate Dynamic Decay & Safety Hold"
        usecase UC6 as "Provide O(1) Edge Hazard Lookup"
    }

    Commuter --> UC1
    UC1 --> UC2
    UC2 --> UC3
    UC3 --> Duy
    Duy --> UC4 : "Consensus Verified"
    UC4 --> UC5
    Router --> UC6 : "overlay.get(edge, t)"
```

### 3.2 Sequence Diagram (End-to-End Ingestion & Query)

```mermaid
sequenceDiagram
    autonumber
    actor User as Commuter / News
    participant LLM as LLM Hazard Parser (M4)
    participant Res as Street Resolver (Bình Thạnh)
    participant Duy as Duy's Consensus Filter (P7)
    participant Overlay as In-Memory Delta Overlay (M6)
    participant Router as Bảo's A*/Dijkstra Router (M8)

    User->>LLM: Raw text: "Đinh Bộ Lĩnh trước bến xe ngập 30cm"
    LLM->>LLM: Extract {street, type, depth_m, severity}
    LLM->>Res: Resolve "Đinh Bộ Lĩnh trước bến xe"
    Res-->>LLM: Normalized street & candidate edge IDs
    LLM->>Duy: Forward ParsedHazardReport (verified=False)
    Note over Duy: Checks quorum: N >= 2 reports / 50m / 5min
    Duy->>Overlay: commit_hazard(verified_report)
    Overlay->>Overlay: Store {H_peak: 0.30, t_report, TTL, lambda}
    
    Note over Router: User queries route from Landmark to Hàng Xanh
    Router->>Overlay: overlay.get((u, v, key), t_arrival)
    Overlay->>Overlay: Compute H(t) = H_peak * exp(-lambda * delta_t)
    Overlay-->>Router: Return HazardState(depth_m=0.30, flags={'FLOOD'})
    Router->>Router: Prune edge for Scooter (0.30m > 0.20m)
```

### 3.3 State Machine Diagram (Hazard Lifecycle & Progressive Decay)

```mermaid
stateDiagram-v2
    [*] --> Ingested: Raw Text Parsed
    Ingested --> PendingVerification: Awaiting Consensus
    PendingVerification --> Quarantined: Isolated Ping (Timeout / No consensus)
    Quarantined --> [*]: Purged
    
    PendingVerification --> ActiveHazard: Consensus Verified (N >= 2)
    
    state ActiveHazard {
        [*] --> SafetyHoldActive: Tide >= 1.60m or Rain > 15mm/h
        SafetyHoldActive --> ExponentialDecaying: Storm eases / Tide ebbs
        ExponentialDecaying --> SafetyHoldActive: Rain spikes again
        ExponentialDecaying --> PartiallyReopened: H(t) < 0.30m (Bike unlocks)
        PartiallyReopened --> MostlyReopened: H(t) < 0.25m (Sedan unlocks)
        MostlyReopened --> BaselinePassable: H(t) < 0.20m (Scooter unlocks)
    }

    ActiveHazard --> Expired: Depth < 0.05m (Tier 1 Dry) OR t > TTL
    Expired --> [*]: Evicted from In-Memory Hash Map
```

---

## 4. Intermediate Object Contract (Phúc ↔ Duy ↔ Bảo)

To guarantee zero integration friction with teammates Trung Duy (Probability noise filter) and Thái Bảo (Routing engine):

### 4.1 Schema: `ParsedHazardReport` (Phúc $\to$ Duy)
```json
{
  "report_id": "rep_bt_20261101_001",
  "street_name": "Nguyễn Hữu Cảnh",
  "hazard_type": "flood",
  "depth_m": 0.35,
  "severity": "CRITICAL",
  "location_desc": "Gần hầm Landmark 81, P. 22, Bình Thạnh",
  "coordinates": [10.7952, 106.7218],
  "timestamp": 1794479400.0,
  "confidence": 0.95,
  "raw_text": "Nguyễn Hữu Cảnh gần Landmark ngập sâu tầm 35cm, nước chưa rút",
  "verified": false
}
```

### 4.2 Schema: `HazardState` (Phúc $\to$ Bảo / Long)
```python
@dataclass(frozen=True)
class HazardState:
    depth_m: float = 0.0
    flags: frozenset[str] = frozenset()
    t_report: float = 0.0
```
Exported via `smartroute_integrations.overlay.overlay`:
- `.get(edge: tuple[int, int, int], t: float) -> HazardState | None`
- `.is_stale(now: float) -> bool`

---

## 5. Functional & Non-Functional Requirements

### Functional Requirements
- **FR-01 (Multi-Engine LLM Extraction):** Support extraction via Gemini API / OpenAI API / LiteLLM, with an automatic deterministic Rule-Based NLP fallback ensuring 100% test reliability in offline environments.
- **FR-02 (Hazard Classification):** Accurately detect 4 hazard categories: `flood` (ngập nước), `pothole` (ổ gà/sụt lún), `construction` (lô cốt/rào chắn), `accident` (tai nạn).
- **FR-03 (Bình Thạnh Pilot Resolution):** Resolve colloquial and abbreviated Bình Thạnh street names (e.g., *"NHC"*, *"D2"*, *"XVNT"*, *"chợ Bà Chiểu"*) into normalized street names and bounding coordinates.
- **FR-04 (Exponential Decay Simulation):** Compute water depth at query time via $H(t) = H_{\text{peak}} \cdot e^{-\lambda(t - t_{\text{report}})}$ over 90–120 minutes.
- **FR-05 (Safety Hold Override):** Lock $\lambda = 0$ when river stage exceeds Warning Level 3 or rainfall exceeds 15 mm/h.
- **FR-06 (Self-Cleaning TTL Eviction):** Automatically purge stale hazards when $H(t) < 0.05\,\text{m}$ or $t > t_{\text{report}} + \text{TTL}$.

### Non-Functional Requirements
- **NFR-01 (Hash Lookup Latency):** $O(1)$ query time with $\le 5\,\mu\text{s}$ per edge lookup in Python.
- **NFR-02 (Memory Efficiency):** Memory footprint $< 2\,\text{MB}$ for 2,000 active hazard entries.
- **NFR-03 (Thread Safety):** Thread-safe concurrent read/write operations using atomic dictionary updates and R/W thread locks.
- **NFR-04 (Offline Zero-Crash Fallback):** Module must execute all tests and demonstrations completely offline without active internet or third-party API dependencies.

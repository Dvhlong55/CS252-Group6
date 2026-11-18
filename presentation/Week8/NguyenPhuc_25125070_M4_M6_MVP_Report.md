# Technical Report: M4 & M6 Modules (Week 8 MVP)
**Project:** SmartRoute — Binh Thanh District Dynamic Hazard Routing Pilot  
**Author:** Lê Quang Nguyên Phúc (MSSV: 25125070)  
**Group:** CS252 - Group 06  
**Git Branch:** `feat/llm-hazard-parser` (Commit: `6c94f3d`)  
**Date:** Week 8 (MVP Pre-Presentation)

---

## 1. Project Analysis (Problem Analysis & Computational Thinking)

### 1.1 Problem Statement
Commuters in Binh Thanh District face hyper-local, rapidly changing hazards:
- **Micro-hazards:** Tidal flooding (Kênh Thị Nghè), unannounced construction (*lô cốt*), and potholes (*ổ gà*).
- **Data Bottleneck:** Official CCTV feeds are bandwidth-heavy (>50 MB/min) and rate-limited.
- **Unstructured Input:** Community reports are colloquial Vietnamese (e.g., *"ngập gần nửa bánh xe"*).
- **Computational Constraint:** Rebuilding the full OSMnx road graph for every report takes 15–30 seconds, which freezes the routing engine.

### 1.2 Requirements
- **Functional:** Parse Vietnamese text into structured JSON; filter spam; integrate with P7 consensus filter; store hazards in an ephemeral overlay with exponential decay; provide $O(1)$ edge lookup for the router.
- **Non-Functional:** Offline fallback latency $< 0.2$ s; zero-crash guarantee during unstable Wi-Fi; thread-safe concurrent access.

### 1.3 Application of Computational Thinking
1.  **Decomposition:** The pipeline is split into four decoupled stages:
    - **Text Extraction:** `LLMHazardParser` converts raw text to structured data.
    - **Geo-Normalization:** `BinhThanhStreetResolver` maps landmarks to coordinates.
    - **Spatiotemporal Quorum:** `ConsensusBridge` mediates with P7 filter.
    - **Dynamic State Storage:** `InMemoryDeltaOverlay` manages hazard lifecycles.
2.  **Pattern Recognition:** Mapping Vietnamese colloquialisms to metric values:
    - *"nửa bánh xe"* $\rightarrow$ 0.30 m
    - *"lút bô"* $\rightarrow$ 0.35 m
    - *"đầu gối"* $\rightarrow$ 0.45 m
    - *"lút bánh"* $\rightarrow$ 0.50 m
3.  **Abstraction:** Standardized intermediate contracts (e.g., `ParsedHazardReport` dataclass) ensure the router never interacts with raw text or complex graph logic.
4.  **Algorithmic Thinking:** 
    - **Exponential Decay:** $H(t) = H_{\text{peak}} \cdot e^{-\lambda (t - t_{\text{report}})}$ (default $\lambda = 0.0003\,\text{s}^{-1}$).
    - **Safety Hold:** $\lambda = 0$ (no recession) if environmental triggers (Phú An tide $\ge 1.60\,\text{m}$ or rain $\ge 15\,\text{mm/h}$) are active.

---

## 2. Feature Specification

### 2.1 LLM & Regex Hazard Parser (M4)
- **Function:** `parse_hazard_input(text, use_llm=False)`
- **Dual-Mode:** 
    - **Live LLM:** Uses Gemini-2.5-flash (2.0s timeout) for complex phrasing.
    - **Offline Fallback:** Deterministic Regex/NLP engine for instant ($< 0.2$ s) processing.
- **Spam Rejection:** Automatically flags reports lacking a Binh Thanh street or hazard keyword as `is_valid=False`.

### 2.2 Binh Thạnh Street & Landmark Resolver (M4)
- **Normalization:** `BinhThanhStreetResolver` handles abbreviations and landmarks:
    - *"D2"* / *"trước HUTECH"* $\rightarrow$ **Nguyễn Gia Trí**
    - *"NHC"* / *"The Manor"* $\rightarrow$ **Nguyễn Hữu Cảnh**
    - *"Hàng Xanh"* $\rightarrow$ **Xô Viết Nghệ Tĩnh**
- **Spatial Matching:** `SpatialHazardMatcher` snaps GPS points to the nearest OSM edges using Haversine distance and point-to-segment projection.

### 2.3 In-Memory Delta Overlay (M6)
- **$O(1)$ Lookup:** Thread-safe hash-map (`overlay.get(edge, time)`) avoids graph rebuilding.
- **Physics Integration:** `PhysicsFloodLoader` bootstraps the overlay using M5 hydrological ground truth.
- **Lifecycle Management:** 
    - **Progressive Re-opening:** `CLOSED` flags are removed when depth $\le 0.50$ m.
    - **Memory Eviction:** `purge_stale()` removes hazards when depth $< 0.05$ m.

### 2.4 Consensus Adapter
- **Bridge:** `ConsensusBridge` connects the parser to Duy’s P7 filter ($N \ge 2$ reports within 50m/5min) before committing to the overlay.

---

## 3. System Design

### 3.1 Pipeline Architecture
The following diagram illustrates the data flow from user input to the routing engine:

```mermaid
graph TD
    A[User Text Input] --> B{parse_hazard_input}
    B -->|Offline Regex / LLM| C[Structured JSON]
    C --> D[BinhThanhStreetResolver]
    D --> E[P7 Consensus Filter]
    E -->|Verified| F[InMemoryDeltaOverlay]
    G[M5 Physics Data] -->|Bootstrap| F
    F -->|O(1) Edge Weight| H[A*/Dijkstra Router]
    
    subgraph "M4: Hazard Ingestion"
    B
    C
    D
    end
    
    subgraph "M6: State Management"
    F
    G
    end
```

### 3.2 Key Design Decisions
1.  **Layer 3 Overlay:** Keeping the base OSM graph read-only in RAM and using a hash-map overlay prevents the 15–30s latency of graph rebuilding.
2.  **Offline-First Parser:** The system defaults to Regex to ensure the Room I61 demo remains functional even if Wi-Fi fails.
3.  **Causal Enforcement:** Queries for time $t < t_{\text{report}}$ return `None`, preventing "future" data from leaking into past states.

---

## 4. MVP Feature Selection (MoSCoW)

| Category | Feature | Rationale |
| :--- | :--- | :--- |
| **Must-Have** | Intermediate JSON API, Offline Fallback ($<0.2$s), Binh Thanh Landmark Mapping, Spam Rejection, $O(1)$ Overlay. | Essential for the live demo and resilience against unstable classroom Wi-Fi. |
| **Should-Have** | Live Gemini/OpenAI integration, `SpatialHazardMatcher` edge snapping, M5 Physics bootstrap. | Adds "intelligence" and ground-truth accuracy; implemented but needs UI polish. |
| **Could-Have** | Social media scraper (VOV/Zalo), Dynamic synonym learning. | Enhances data volume; planned for Week 10. |
| **Won't-Have** | Full HCMC graph, CCTV CV depth estimation. | Out of scope for the Binh Thanh pilot. |

---

## 5. Testing & Validation

### 5.1 Test Results
- **Command:** `python -m pytest CS252-Group6/tests/hazard_parser -v`
- **Result:** **58 passed in 0.89s**
- **Coverage:** Includes `test_llm_extractor`, `test_street_resolver`, `test_delta_overlay`, and `test_week08_offline_fallback_speed_under_200ms`.

### 5.2 Verified Demo Sentences (Week 8)
| Input Text | Resolved Street | Hazard | Depth | Status |
| :--- | :--- | :--- | :--- | :--- |
| *"Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe"* | Nguyễn Gia Trí | FLOOD | 30 cm | **Valid** |
| *"Ung Văn Khiêm có ổ gà to ở làn xe máy"* | Ung Văn Khiêm | POTHOLE | 0 cm | **Valid** |
| *"Trời mưa to quá"* | None | NONE | 0 cm | **Ignored** |

---

## 6. Technical Q&A Cheat Sheet

**Q1: How does the system handle colloquial Vietnamese like "nửa bánh xe"?**  
**A:** The `LLMHazardParser` uses a mapping dictionary in the offline engine and a few-shot prompt in the LLM mode to translate specific idioms into metric depths (e.g., "nửa bánh xe" = 0.3m).

**Q2: Why use an "Overlay" instead of updating the road graph directly?**  
**A:** Updating the OSMnx graph requires re-calculating edge geometries and spatial indexes, taking 15–30 seconds. The `InMemoryDeltaOverlay` is a hash-map that provides $O(1)$ lookup, allowing the router to check for hazards in microseconds without freezing.

**Q3: What happens if the classroom Wi-Fi fails during the demo?**  
**A:** The system has a hard-coded 2.0s timeout for LLM calls. If it fails, it automatically switches to the Offline Regex engine, which processes the text in $< 5$ ms locally.

**Q4: How do you prevent "false drying" reports during high tide?**  
**A:** We use a **Safety Hold** mechanism. If the environmental data (M5) shows the tide is $\ge 1.60$ m, the exponential decay constant $\lambda$ is set to 0, meaning the water level in the system won't drop until the tide recedes.

**Q5: How is spam filtered?**  
**A:** The parser requires both a recognized Binh Thanh street (or landmark) and a hazard keyword. General weather chatter like "Trời mưa" is assigned `hazard_type="NONE"` and `is_valid=False`, preventing it from reaching the routing engine.
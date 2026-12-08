# SMARTROUTE WEEK 09 — SLIDE ARCHITECTURE & DEFENSE RATIONALE
## STANDARDIZED ACCORDING TO PROFESSOR FEEDBACK & COMPUTATIONAL THINKING PIPELINE

- **Course:** CS252 - Computational Thinking (APCS Program, HCMUS)
- **Team Leader:** Đỗ Viết Hoàng Long (`25125024`)
- **Group:** Group 06 — SmartRoute (Bình Thạnh Pilot)
- **Compiled PDF:** [`main.pdf`](main.pdf) (8 cards / slides compiled with `pdflatex`)
- **Source Code:** [`main.tex`](main.tex)

---

## 1. REVISIONS STRICTLY SATISFYING PROFESSOR FEEDBACK

### Feedback Item 1: Natural Language Problem Framing (3–4 Lines)
- **Requirement:** Describe user input, system core logic, and user output in human language using the instructor's template (*"Our project allows the user to enter/upload/submit A, B, C, ..., and our system will do X, Y, Z, ... and display L, M, N, ... to the user."*).
- **Implemented on Slide 1:**
  > *"Our project allows the commuter to enter or speak their origin, destination, departure time, and vehicle model (or report flood incidents hands-free), and our system will ingest real-time tidal harmonics, NASA DEM road elevations, crowd reports, and signal delays, solve a risk-constrained optimal path, and display the optimal turn-by-turn route, ETA decomposition, and flood hazard warnings to the user."*

### Feedback Item 2: Concrete Sample Input $\to$ Sample Output
- **Requirement:** Include a specific real-world input example and its corresponding output.
- **Implemented on Slide 1:**
  - **Sample Input:** Origin: Hàng Xanh `(10.8016, 106.7115)`, Dest: Landmark 81 `(10.7950, 106.7218)`, Time: `2026-11-21 17:30:00`, Vehicle: Honda Vision ($H_{safe} = 20\text{ cm}$). Live conditions: Phú An Tide $1.72\text{ m}$, Rain $45\text{ mm/h}$, Nguyễn Hữu Cảnh flooded $35\text{ cm}$.
  - **Sample Output:** Safe Route $P^*$ via Điện Biên Phủ $\to$ Nguyễn Văn Thương $\to$ Landmark 81; $\text{ETA} = 14.8\text{ min}$ ($T_{transit} = 10.2\text{ min} + T_{signal} = 4.6\text{ min}$); Max water depth on path: $6.2\text{ cm} < H_{safe}$ (successfully avoiding $35\text{ cm}$ flood on NHC).

### Feedback Item 3: Retitling & Input/Output Catalog with Formal Data Types
- **Requirement:** Place Slide 1 and a new slide under the title *"Abstraction of Problem Definition into Formal Specification"*, detailing all Inputs and Outputs with their corresponding mathematical domains and programming data types.
- **Implemented on Slide 1 & Slide 2:**
  - Slide 1: Subtitle *Human-Language Framing, Sample I/O & Constrained Optimization Objective*.
  - Slide 2: Full tabular specification of 9 inputs and 9 outputs with mathematical notation ($\mathbb{R}^2$, $\mathbb{T}$, $\mathcal{P}_{A \to B}(G)$) and concrete types (`tuple[float, float]`, `datetime / ISO-8601`, `MultiDiGraph`, `GeoJSON LineString`, `list[int] Node IDs`).

### Feedback Item 4: Pattern Recognition $\to$ Solution Linkage & Decomposition Links
- **Requirement:** For each Pattern, explain how it is applied to the solution. Clearly highlight which patterns directly give rise to **Problem Decomposition**.
- **Implemented on Slide 3 & Slide 4:**
  - **Pattern 1 (Semi-diurnal tidal periodicity):** Fourier harmonic regression ($M_2, S_2, K_1, O_1$) $\to$ **Module M5 (Hydrology Prediction)**.
  - **Pattern 2 (Stationary queue delay vs. Rolling hydrodynamic drag):** Webster model ($V=0$) vs. viscous damping curve ($V>0$) $\to$ **EXPLICITLY DICTATES DECOMPOSITION of $T_{travel} = T_{transit} + T_{signal}$ into 2 decoupled sub-problems**.
  - **Pattern 3 (Spatiotemporal clustering of crowd reports):** $P7$ consensus ($R \le 150\text{ m}, \Delta t \le 45\text{ min}$) $\to$ **EXPLICITLY DICTATES DECOMPOSITION between Static OSM Graph in immutable RAM and Ephemeral Delta Overlay hashmap $\Delta G(t)$**.
  - **Pattern 4 (Departure-time sensitivity):** Astronomical tidal peak windows $\to$ Temporal sliding window search over $[t_0, t_0 + \Delta T]$ to locate optimal golden departure time $t^*$.
  - **Pattern 5 (Peninsular bottleneck chokepoints):** Isolated Thanh Đa peninsula (9% `NO_SAFE_ROUTE`) $\to$ Multi-Modal Hub Transfers ($V_{hub}$ Park-and-Ride).

### Feedback Item 5: Increasing Thinking Difficulty & Advanced Patterns
- **Implemented on Slide 4, Slide 7 & System Code:**
  - Departure-Time Optimization (Sliding Window Golden Hour Advisor).
  - Multi-Modal Transit Hub Rerouting ($V_{hub}$).
  - Dynamic Re-routing & Point of No Return Sudden Flood alerts.

---

## 2. WEEK 9 IMPLEMENTATION UPGRADES IN CODEBASE

1. **AI Natural Language Assistant (`/api/parse_query` & `#aiQueryInput`):**
   - Natural language query bar with regex/LLM fallback.
   - Extracts Origin, Destination, Departure Time, and Vehicle, displaying Guardrails confidence.
2. **Departure-Time Golden Window Advisor (`/api/departure_advisor` & `#departureAdvisorModal`):**
   - Evaluates ETA and flood levels across a 2-hour window (+0, +15, +30, +45, +60, +90 min).
   - Generates visual CSS bar chart showing optimal departure time saving up to 14 minutes.
3. **RSS Flood News Ingestion (`/api/rss_flood_news` & `#rssNewsModal`):**
   - Scans verified articles from Tuổi Trẻ, VnExpress, Thanh Niên in Bình Thạnh.
   - One-click injection into the live Delta Overlay.
4. **Point of No Return & Sudden Flash Rain Simulation (`#btnInjectRain`):**
   - Injects sudden 38 cm flood during navigation.
   - Triggers Vietnamese TTS audio warning and automatically calculates an emergency escape route before the critical intersection.

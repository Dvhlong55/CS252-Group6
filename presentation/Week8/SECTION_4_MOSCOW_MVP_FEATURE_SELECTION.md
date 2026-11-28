# SECTION 4: MVP FEATURE SELECTION (MoSCoW PRIORITIZATION) & ROADMAP
## SmartRoute: Flood-Aware Dynamic Routing & Hazard Warning System (Bình Thạnh Pilot)

> **Course:** CS252 — Computational Thinking | **Group:** 06 (APCS)  
> **Lead Author:** Đỗ Viết Hoàng Long (Student ID: `25125024` — Team Leader)  
> **Deliverable:** Week 08 Post-Presentation Dossier (`Group06.zip`)

---

## 1. MoSCoW Prioritization Methodology

Within the CS252 Computational Thinking framework, the **Minimum Viable Product (MVP)** demonstrated in Room I61 (Week 08) prioritizes **technical feasibility**, **end-to-end reliability (zero failure under offline/degraded network conditions)**, and a clear demonstration of the **four Computational Thinking pillars** applied to urban flood navigation in Bình Thạnh District, Ho Chi Minh City.

Group 06 applies the **MoSCoW method (Must-Have, Should-Have, Could-Have, Won't-Have)** to establish a rigorous engineering boundary between:
1. **Week 08 MVP Scope (Implemented & Verified):** Core end-to-end features connecting hydrological flood estimation, crowdsourced NLP hazard reporting, spatiotemporal consensus, vehicle clearance profiling, and dynamic $A^*$ flood-avoidance routing.
2. **Week 10 Final Release Scope (Scale & Refinement):** City-wide expansion, automated live gauge telemetry ingestion, and OSM road surface enrichment.

---

## 2. MoSCoW Feature Prioritization Matrix (Updated Post-Presentation)

| ID | Feature Name & Description | MoSCoW Category | Target Milestone | Current Status (Post-Demo) | Engineering Rationale |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **F1** | **Dual-Mode Vietnamese Hazard NLP Parser (Cloud LLM + Offline Regex Fallback)** | **Must-Have** | **Week 08 (MVP)** | **Completed** (`< 1.5 ms` offline) | Crowdsourced reports are essential for real-time street hazards; deterministic offline Regex guarantees instant parsing (`< 2 ms`) and spam rejection (`"Trời mưa to quá"` $\to$ ignored) even without Internet. |
| **F2** | **Spatiotemporal Crowd Consensus Filter ($P7$)** | **Must-Have** | **Week 08 (MVP)** | **Completed** (Quorum $K \ge 2$) | Prevents fake or noisy reports from corrupting routes by enforcing Haversine radius $r \le 50\,\text{m}$, time window $\Delta t \le 300\,\text{s}$, and quorum $K \ge 2$ (with official authority bypass $P = 0.99$). |
| **F3** | **In-Memory Ephemeral Delta Overlay & Exponential Decay** | **Must-Have** | **Week 08 (MVP)** | **Completed** ($\mathcal{O}(1)$ lookup) | Avoids expensive $15\text{–}30\,\text{s}$ OSMnx graph rebuilds by storing transient flood depths in an $\mathcal{O}(1)$ hash overlay ($\le 5\,\mu\text{s}$) with exponential recession $H(t) = H_{\text{peak}} e^{-\lambda \Delta t}$. |
| **F4** | **138-Model Vehicle Clearance Profiler ($H_{\text{safe}}$) & Custom Vehicle Self-Learning** | **Must-Have** | **Week 08 (MVP)** | **Completed** (138 models + `+` bar) | Personalizes flood safety: a low-clearance scooter (`Honda Vision`, $H_{\text{safe}} = 20\,\text{cm}$) is automatically rerouted around a $32\,\text{cm}$ flood, whereas a high-clearance SUV (`Fortuner`, $50\,\text{cm}$) passes safely. Includes 1-row new vehicle addition (`Tên xe` + `Loại xe` auto-clearance). |
| **F5** | **Dynamic $A^*$ Flood-Aware Routing on Full 21,928-Edge Graph & 3-Layer Fallback** | **Must-Have** | **Week 08 (MVP)** | **Completed** (9,654 nodes / 21,928 edges) | Evaluates dynamic edge cost $W(e, t, H_{\text{safe}})$, prunes submerged edges ($H_{\text{water}} > H_{\text{safe}} \implies +\infty$), respects one-way street topology, and embeds full curved road geometry offline. |
| **F6** | **Google Maps-Style Place Search & 75 Multi-Segment Streets (*Start / Middle / End*)** | **Must-Have** | **Week 08 (Post-Demo)** | **Completed** (84 indexed locations) | Directly addresses instructor feedback: users type directly inside Origin/Destination fields to search 25 major Bình Thạnh streets disambiguated into *Start / Middle / End* segments (*Đoạn đầu / giữa / cuối*). |
| **F7** | **Multi-Day Date + Time Hydrological Flood Predictor (Phú An Tide + NASA FABDEM + Rain)** | **Should-Have** | **Week 08 (Post-Demo)** | **Completed** (`/api/hydrology`) | Directly addresses instructor feedback: combines selected **Date + Time** with Phú An semi-diurnal/spring-neap tidal harmonics, NASA/FABDEM V1-2 road elevation ($z_e$), and rainfall via Module M5's `calculate_h_water`. |
| **F8** | **Real-Time Flood Overview List & District Map Mode (`🌊` Modal)** | **Should-Have** | **Week 08 (Post-Demo)** | **Completed** (5 basins + crowd pins) | Allows non-routing users to inspect all active flood zones across the district in real time via a clean, zero-jargon list and map overview. |
| **F9** | **Webster Traffic Signal Delay & Proactive Proximity Web Speech TTS Voice/Haptic Alerts** | **Should-Have** | **Week 08 (MVP)** | **Completed** (Audio TTS + Vibration) | Accounts for intersection signal wait times ($+27.1\text{–}45.0\,\text{s}$ at Hàng Xanh / D2) and speaks Vietnamese voice warnings when the vehicle approaches within $150\,\text{m}$ of any active flood zone. |
| **F10** | **Live External Hydrological API Polling & OSM Surface Tag Enrichment (`surface=asphalt`)** | **Could-Have** | **Week 10 (Final)** | *Planned for Week 10* | Automating live background cron ingestion from KTTV Nam Bộ bulletins / Open-Meteo APIs and enriching missing OSM `surface` tags across all 21,928 edges. |
| **F11** | **City-Wide Expansion Across All 22 Districts of Ho Chi Minh City** | **Won't-Have** | **Post-Course (v1.0)** | *Out of MVP Scope* | The pilot focuses deeply on the Bình Thạnh flood hotspot (9,654 nodes, 21,928 edges); scaling city-wide (>500,000 edges) requires Contraction Hierarchies and distributed tile servers. |
| **F12** | **Motorbike Accelerometer Pothole Detection & Dedicated Hardware IoT Sensors** | **Won't-Have** | **Deprioritized** | *Removed per Feedback* | Per instructor feedback during the Room I61 Q&A, phone vibration sensors on motorbikes suffer from high false-positive noise; removed `Ổ gà` from UI to maintain a sharp focus on urban flooding. |

---

## 3. Rationale for Post-Presentation Scope Adjustments

1. **Immediate Promotion of F6, F7, and F8 into the Working MVP (`demo_fix`):**
   - During the Q&A session, the instructor highlighted three high-impact usability and physical-modeling gaps: (a) typing street names with *Start/Middle/End* segment disambiguation, (b) selecting a **future Date + Time** tied to river tide + DEM road elevation rather than only time-of-day, and (c) viewing a clean list of all flooded locations without technical clutter.
   - Because Module M5 (`src/flood_predictor/water_depth.py`) and the FABDEM V1-2 elevation dataset (`data/graphs/elevation/binh_thanh.graphml.gz`) were already built in the repository, the team wired them directly into `server.py` and `smartroute_demo.html` immediately after the presentation.
2. **Removal of Pothole UI Chip (`F12` $\to$ Won't-Have):**
   - Following the instructor's recommendation, the pothole category chip was removed from the reporting modal so the user experience focuses on flood depth, roadblocks, and traffic congestion.

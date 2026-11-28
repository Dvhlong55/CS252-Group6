# PROJECT MVP — POST-PRESENTATION DOSSIER (WEEK 08)
## SMARTROUTE: FLOOD-AWARE DYNAMIC ROUTING & HAZARD WARNING SYSTEM (BÌNH THẠNH PILOT)

> **Course:** CS252 — Computational Thinking (Academic Year 2026 – 2027)  
> **Institution:** Faculty of Information Technology — VNUHCM - University of Science (HCMUS)  
> **Group:** Group 06 (APCS Program)  
> **Live Demo Session:** 13:30 – 15:30, Saturday, November 21, 2026 — **Room I61**  
> **GitHub Repository:** [https://github.com/Dvhlong55/CS252-Group6](https://github.com/Dvhlong55/CS252-Group6)  
> **Active Branch (Post-Presentation MVP):** [`demo_fix`](https://github.com/Dvhlong55/CS252-Group6/tree/demo_fix)

---

## 1. TEAM ROSTER & TECHNICAL CONTRIBUTIONS (GROUP 06)

| No. | Full Name | Student ID | Technical Ownership & Role | Documentation Ownership | Git Branch |
| :---: | :--- | :---: | :--- | :--- | :--- |
| 1 | **Đỗ Viết Hoàng Long** | `25125024` | **Team Leader**, End-to-End Pipeline (`src/main.py`), Interactive Leaflet Apple Maps UI & Live Demo | **Section 4: MoSCoW MVP**, **Section 5: Testing** & **Post-Presentation Report** | `feat/streamlit-demo`, `demo`, `demo_fix` |
| 2 | **Trần Đức Toàn** | `25125091` | Module M3 (Webster Signal Delay & Proximity Web Speech TTS Voice/Haptic Alerts) | **Section 1: Project Analysis & CT** | `feat/traffic-alert-system` |
| 3 | **Phạm Tiến Dũng** | `25125024` | Module M5 (Hydrological Flood Depth Model $H_{\text{water}}$: Phú An Tide + FABDEM Road Elevation + Rainfall) | **Section 1: Project Analysis (Co-author)** | `feat/flood-predictor` |
| 4 | **Lê Quang Nguyên Phúc** | `25125070` | Module M4 (Dual-Mode LLM Hazard Parser & Offline Regex Fallback) & M6 (In-Memory Delta Overlay) | **Section 2: Feature Specification** | `feat/llm-hazard-parser` |
| 5 | **Phạm Trung Duy** | `25125010` | Module M1 ($P7$ Spatiotemporal Crowd Consensus Filter) & M4 (138-Model Vehicle Clearance Profiler + Custom Vehicle Self-Learning) | **Section 3: System Design & Architecture** | `feat/crowd-probability` |
| 6 | **Nguyễn Thái Bảo** | `25125051` | Module M2 (9,654-Node / 21,928-Edge OSM Graph) & M8 (Dynamic $A^*$ Router & 3-Layer Fallback Chain) | **Section 3 (Graph Engine) & Section 5 (Routing Verification)** | `feat/osm-routing-week8` |

---

## 2. DOSSIER STRUCTURE & DELIVERABLES

This Post-Presentation submission package (`Group06.zip`) contains the complete, updated documentation and working MVP deliverables required by the course assessment guidelines:

1. **[POST_PRESENTATION_CHANGES.md](POST_PRESENTATION_CHANGES.md)** *(New Post-Demo Summary)*
   - Summarizes the feedback and suggestions received from the instructor and TAs during the Room I61 live demonstration and Q&A session.
   - Details all immediate technical upgrades and UI/UX refinements implemented on `demo_fix` following the presentation.
   - Outlines the roadmap for the Final Presentation (Week 10).

2. **[SECTION_1_COMPUTATIONAL_THINKING.md](SECTION_1_COMPUTATIONAL_THINKING.md) — Project Analysis & Computational Thinking**
   - Formal problem formulation for tidal and rain-induced urban flooding in Bình Thạnh District.
   - Application of the four Computational Thinking pillars (*Decomposition, Pattern Recognition, Abstraction, Algorithm Design*) to the dynamic edge weight function $W(e, t, H_{\text{safe}})$.

3. **[SECTION_2_FEATURE_SPEC.md](SECTION_2_FEATURE_SPEC.md) — Feature Specification**
   - Comprehensive specification of the application's core user-facing and system features (`F1`–`F10`).
   - Dual-Mode NLP hazard extraction (`parse_hazard_input`) and $O(1)$ In-Memory Ephemeral Delta Overlay.

4. **[SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md](SECTION_3_SYSTEM_DESIGN_AND_ARCHITECTURE.md) — System Design & Architecture**
   - 5-Layer system architecture (Data, Input Understanding, Consensus & Dynamic Overlay, Core Routing Logic, Presentation).
   - Spatiotemporal consensus filter ($P7$: $r \le 50\,\text{m}, \Delta t \le 300\,\text{s}, K \ge 2$) and exponential flood decay $H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$.

5. **[SECTION_4_MOSCOW_MVP_FEATURE_SELECTION.md](SECTION_4_MOSCOW_MVP_FEATURE_SELECTION.md) — MVP Feature Selection (MoSCoW Prioritization)**
   - Feature prioritization across *Must-Have, Should-Have, Could-Have, and Won't-Have* categories with engineering rationale for Week 08 MVP vs. Week 10 Final release.

6. **[SECTION_5_TESTING_VERIFICATION_PLAN.md](SECTION_5_TESTING_VERIFICATION_PLAN.md) — Testing & Verification Results**
   - Updated empirical test results: **686+ unit/module tests passed**, **39/39 core routing tests passed**, **3/3 end-to-end HTTP verified flood routing tests passed**, and **144/144 landmark-pair $A^*$ routes verified** across the 9,654-node / 21,928-edge Bình Thạnh road graph.

7. **Working MVP Code Deliverables (Included in Archive & Repository):**
   - `smartroute_demo.html`: Standalone & server-connected interactive web application with embedded 9,654-node / 21,928-edge Bình Thạnh road network.
   - `server.py`: Integrated Python HTTP backend connecting all 7 pipeline modules (`/api/route`, `/api/hydrology`, `/api/parse_hazard`, `/api/consensus`, `/api/vehicles`).
   - `main.py`: End-to-end command-line verification pipeline.

---

## 3. QUICK START & DEMO EXECUTION

### 1. Run the Live Integrated Web Server:
```bash
python server.py
```
Then open **`http://localhost:5500/`** in your browser (or open `smartroute_demo.html` directly for zero-dependency offline execution).

### 2. Run the End-to-End CLI Pipeline:
```bash
python src/main.py --hazard "Đoạn D2 Nguyễn Gia Trí trước cổng HUTECH ngập nửa bánh xe ~30cm" --veh "Honda Vision" --time "17:30"
```

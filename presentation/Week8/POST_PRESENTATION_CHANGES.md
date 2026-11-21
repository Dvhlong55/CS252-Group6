# POST-PRESENTATION REPORT: FEEDBACK, REVISIONS & MVP UPDATES
## SMARTROUTE — GROUP 06 (CS252 — WEEK 08 POST-PRESENTATION SUBMISSION)

> **Demo Session:** 13:30 – 15:30, Saturday, November 21, 2026 — Room I61  
> **Updated Code Branch:** `demo_fix` (Synchronized and verified post-presentation)

---

## 1. FEEDBACK & SUGGESTIONS RECEIVED DURING THE PRESENTATION

During the live demonstration and Q&A session in Room I61, the instructor and teaching assistants provided seven constructive critiques and suggestions:

1. **Hands-Free & Traffic-Safe Incident Reporting While Driving:**
   - Commuters riding motorbikes cannot safely or legally type long descriptions on their phones while driving.
   - The reporting workflow must prioritize **hands-free voice input or ultra-fast single/double-tap triggers** (e.g., when stopped at a red light or via quick hardware/screen gestures).
2. **Handling Newly Released or Unlisted Vehicle Models:**
   - Everyday users do not measure their vehicle's ground clearance or air-intake height with a ruler.
   - When a user enters a new vehicle model not yet in the 138-vehicle catalog (e.g., a newly released EV or scooter), the interface should allow them to simply **enter the vehicle name and select its category tier** (Scooter, Manual Motorbike, Sedan, SUV/Pickup) to automatically infer a safe default clearance threshold ($H_{\text{safe}}$), while logging the model for future database expansion.
3. **Direct Google Maps-Style Search & Segment Disambiguation for Long Streets:**
   - Origin and destination fields should allow users to **type and search directly inside the departure/arrival boxes** (like Google Maps) rather than only picking from a small static list.
   - Furthermore, long urban arteries (such as Bình Quới, Điện Biên Phủ, Xô Viết Nghệ Tĩnh, or Phạm Thế Hiển) span several kilometers; the search index must disambiguate segments (**Start / Middle / End of street** — *Đoạn đầu / Đoạn giữa / Đoạn cuối*) so the router knows which exact section of the road the user intends to visit.
4. **Future Date + Time Selection Connected to Hydrological Data (Tide Station + NASA DEM + Rainfall):**
   - Selecting only a time of day (`17:30`) without a **Date (`YYYY-MM-DD`)** is insufficient for forecasting tomorrow's commute or a future date.
   - Raw river gauge readings from hydrological stations (e.g., `1.72 m` at Phú An Station) indicate river water level relative to gauge datum, not water depth above the asphalt. The system must combine **river tide level ($H_{\text{tide}}$)**, **road surface elevation from NASA/FABDEM digital elevation models ($z_{\text{road}}$)**, and **rainfall accumulation ($R_{\text{mm}}$)** to compute actual street-level water depth ($H_{\text{water}}$ in cm).
5. **City/District-Wide Flood Overview List & Map Mode (For Non-Routing Users):**
   - Users who do not need turn-by-turn navigation still want to inspect a **live list and map overview of all currently flooded streets** at the selected date and time, presented cleanly without overwhelming technical jargon.
6. **Proactive Proximity Audio/Voice Alerts During Navigation:**
   - While driving along a route, the app should proactively announce upcoming flood hazards via voice synthesis (TTS) and haptic vibration before the vehicle enters the flooded perimeter.
7. **Refining Hazard Categories (Removing Noisy Pothole Sensor Scope):**
   - Accelerometer-based pothole detection on motorbikes is prone to false positives from normal road vibration. The team was advised to remove or deprioritize pothole reporting in the UI and focus cleanly on the core value proposition: **flooding, roadblocks, and traffic congestion**.

---

## 2. SUMMARY OF CHANGES & UPGRADES IMPLEMENTED POST-PRESENTATION (`demo_fix`)

Immediately following the Room I61 session, Group 06 implemented and verified the following upgrades directly in the MVP (`server.py`, `build_ui.py`, `smartroute_demo.html`):

| Feedback Area | Pre-Demo State | Post-Presentation Upgrade Implemented (`demo_fix`) |
| :--- | :--- | :--- |
| **1. Google Maps-Style Search & 75 Street Segments** *(Feedback #3)* | Fixed 9-landmark `<select>` dropdowns without direct text typing or street-segment disambiguation. | Replaced static dropdowns with **direct type-to-search comboboxes** inside the Origin and Destination boxes (`#originSearchBox`, `#destSearchBox`), indexed with **84 locations** (9 core landmarks + **75 real OSM street segments** split into *Start / Middle / End* across 25 major Bình Thạnh arteries). |
| **2. Date + Time Picker Wired to Hydrological Model ($H_{\text{water}}$)** *(Feedback #4)* | Only time-of-day input (`17:30`); flood depth was fixed at `32 cm` during `16:00–19:15`. | Added a streamlined **Clock (Live/Now) button + Date picker (`#departureDateInput`) + Time picker (`#departureTimeInput`)** wired to Module M5's `calculate_h_water` (`/api/hydrology` & `/api/route`), combining Phú An semi-diurnal/spring-neap tidal harmonics, NASA/FABDEM V1-2 road elevation (`z_fabdem_m`), and rainfall into real-time street water depth (`cm`). |
| **3. Minimalist Real-Time Flood Overview List & Map** *(Feedback #5)* | Floods were only visible along the active route; no overview list for non-routing users. | Added the **`🌊` Flood Overview button & live count badge** in the top bar opening a **minimalist, zero-jargon Flood List Modal (`#floodOverviewModal`)** and rendering all 5 low-elevation hydrological basins + crowd-reported floods on the map in real time as the user changes Date/Time. |
| **4. Custom Vehicle Entry &Hands-Free Voice FAB** *(Feedback #1, #2)* | Unlisted vehicles required manual clearance knowledge; `+ Thêm` button took extra width. | Streamlined the **"Thêm xe mới"** bar (`Tên xe` + `Loại xe` tier auto-inferring default `cm` + compact `+` button) backed by the self-learning queue; circular Mic FAB supports **1-tap modal / 2-tap instant voice recording**, `"chỗ tôi"` GPS pinning, and spam rejection. |
| **5. Proactive TTS Proximity Alerts & Hazard Scope Cleanup** *(Feedback #6, #7)* | Proximity check only monitored 1 hardcoded point within `60 m`; Pothole chip cluttered the report modal. | Removed the `Ổ gà` (Pothole) chip from the hazard modal; expanded `startDriveSimulation()` to monitor **all active hydrological and crowd flood zones** within a `150 m` approach perimeter with Vietnamese Web Speech API TTS + vibration alerts. |
| **6. Full Graph $A^*$ Fallback & Cross-Platform Test Fixes** | `ROUTING_UNAVAILABLE` on new landmark pairs when `osmnx` was absent; Windows `CRLF` SHA-256 mismatch on `.graphml` fixture. | Connected seamless client-side $A^*$ fallback on the embedded **9,654-node / 21,928-edge curved-geometry graph**, synchronized `85 m` avoidance radius, locked navigation when origin/destination is submerged above $H_{\text{safe}}$, and normalized `.graphml` LF checksums (`39/39` routing tests, `3/3` HTTP replay tests, `144/144` $A^*$ routes PASS). |

---

## 3. CLARIFICATIONS & REVISIONS TO DOCUMENTATION

- **Section 1 (Computational Thinking) & Section 3 (System Design):** Clarified the physical datum conversion ($\Delta_{\text{datum}} = -0.89\,\text{m}$ from Hòn Dấu river gauge datum to local FABDEM road elevation $z_e$) in Module M5's water depth equation:
  $$H_{\text{water}}(e, t) = I_{\text{basin}} \cdot \max\bigl(0,\, H_{\text{tide}}(t) + \Delta_{\text{datum}} - z_{\text{road}}(e)\bigr) + \frac{\max\bigl(0,\, R_{\text{mm}}(t) - C_{\text{drain}} \cdot \Delta t\bigr)}{1000}$$
- **Section 2 (Feature Specification) & Section 4 (MoSCoW):** Promoted **Multi-Day Hydrological Forecasting (`F9`)** and **District-Wide Flood Watch Overview (`F10`)** from Week 10 candidates into working post-presentation MVP features, while moving Pothole Accelerometer Detection (`F12`) to *Won't-Have* per instructor feedback.
- **Section 5 (Testing & Verification):** Updated test metrics to reflect full verification on the 9,654-node / 21,928-edge graph (`686+` unit tests, `39/39` routing tests, `3/3` verified flood HTTP replay tests, and `144/144` landmark-pair $A^*$ routes passing).

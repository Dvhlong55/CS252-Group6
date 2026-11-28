# SECTION 2: FEATURE SPECIFICATION
## Application Features, Dual-Mode NLP Hazard Parser (M4) & In-Memory Delta Overlay (M6)

> **Project:** SmartRoute — Flood-Aware Dynamic Routing & Hazard Warning System (Bình Thạnh District, HCMC)  
> **Course:** CS252 — Computational Thinking | **Group:** 06 (APCS Program)  
> **Lead Author:** Lê Quang Nguyên Phúc (`25125070`) & Đỗ Viết Hoàng Long (`25125024`)  
> **Deliverable:** Week 08 Post-Presentation Dossier (`Group06.zip`)

---

## 1. Complete Catalog of SmartRoute Application Features

If asked during evaluation *"What are the features of the SmartRoute application?"*, the system delivers **9 integrated user-facing and algorithmic features**:

1. **F1 — Google Maps-Style Direct Place Search & Multi-Segment Street Disambiguation (*Start / Middle / End*):**
   - Users type directly inside the **Origin (`Điểm xuất phát`)** and **Destination (`Điểm đến`)** search boxes to filter across **84 indexed locations** in Bình Thạnh District (9 major landmarks + **75 street segments** divided into *Start / Middle / End* — *Đoạn đầu / Đoạn giữa / Đoạn cuối* across 25 long urban arteries such as Bình Quới, Điện Biên Phủ, Xô Viết Nghệ Tĩnh, Ung Văn Khiêm, Nguyễn Hữu Cảnh, Phạm Văn Đồng, etc.).
2. **F2 — Multi-Day Date + Time Flood Forecasting Connected to Hydrological Data (Phú An Tide + NASA FABDEM + Rainfall):**
   - Includes a one-tap **Live Clock (Now)** button, **Date Picker (`YYYY-MM-DD`)**, and **Time Picker (`HH:MM`)** wired to Module M5's `calculate_h_water` model (`/api/hydrology` & `/api/route`).
   - Dynamically computes street-level flood depth ($H_{\text{water}}$ in cm) for today, tomorrow, or any future date by combining Phú An semi-diurnal/spring-neap tidal harmonics, NASA/FABDEM V1-2 road surface elevation ($z_{\text{road}}$), and rainfall accumulation.
3. **F3 — Vehicle Clearance Personalization ($H_{\text{safe}}$) Across 138 Models + 1-Click Custom Vehicle Addition:**
   - Built-in catalog of **138 popular vehicles in Vietnam** across 4 mechanical clearance tiers: Automatic Scooters ($20\,\text{cm}$), Sedans ($25\,\text{cm}$), Manual Motorbikes ($30\,\text{cm}$), and SUVs/Pickups ($45\text{–}50\,\text{cm}$).
   - Includes a compact **"Thêm xe mới"** bar (`Tên xe` + `Loại xe` category + `cm` + `+` button) that automatically infers default safe clearance from the selected vehicle category when the user does not know exact millimeter specs, and logs unlisted models for self-learning.
4. **F4 — Dynamic $A^*$ Flood-Aware Pathfinding on Full 9,654-Node / 21,928-Edge Graph:**
   - Computes optimal flood-free routes in $< 35\,\text{ms}$ across the real 9,654-node / 21,928-edge Bình Thạnh road network with 6-decimal curved road geometry and strict one-way street compliance.
   - Displays side-by-side **Apple Maps-style route callout badges** (*Safe Detour Route* in blue vs. *Flooded Direct Route* in red) and automatically locks navigation (`NO_SAFE_ROUTE`) when the origin or destination is submerged beyond the vehicle's clearance.
5. **F5 — Real-Time District Flood Overview List & Map Mode (`🌊` Button):**
   - Users who do not need navigation can tap the **`🌊` Flood Overview button** in the top header to view a clean, zero-jargon list of all currently flooded streets (`Tên đường` + `Ngập X cm`) and pan/zoom across all active flood zones on the map in real time.
6. **F6 — Hands-Free Voice & Text Crowd Hazard Reporting (Dual-Mode LLM + Offline Regex NLP):**
   - Circular floating microphone button (`#fabReportBtn`): **1 tap** opens the streamlined reporting modal; **2 taps (double-click)** starts instant hands-free Web Speech API voice recording.
   - Extracts `{street, hazard_type, depth_cm, lat, lon}` from natural Vietnamese speech/text (supporting colloquial phrases like *"ngập nửa bánh xe"*, *"lút bô"*, speech typos like *"30m"* $\to 30\,\text{cm}$, and live GPS pinning via *"chỗ tôi / ở đây"*), while automatically rejecting non-hazard spam (*"Trời mưa to quá"* $\to$ `ignored: True`).
7. **F7 — Spatiotemporal Crowd Consensus Filter ($P7$ Quorum Verification):**
   - Filters citizen reports within a $50\,\text{m}$ Haversine radius and $300\,\text{s}$ rolling window, requiring a corroborating quorum of $K \ge 2$ reports (or official bulletin authority bypass $P = 0.99$) before committing verified hazards to the shared server routing overlay.
8. **F8 — In-Memory Ephemeral Delta Overlay with Exponential Recession:**
   - Stores active flood hazards in an $\mathcal{O}(1)$ hash overlay ($\le 5\,\mu\text{s}$ lookup) without mutating the base graph, modeling natural water recession $H(t) = H_{\text{peak}} \cdot e^{-\lambda \Delta t}$ and environmental safety hold when Phú An tide $\ge 1.60\,\text{m}$.
9. **F9 — Interactive Turn-by-Turn Driving Simulation with Proactive TTS Voice & Haptic Alerts:**
   - Animates a rotating **Apple Maps navigation puck** along the selected route and automatically triggers **Vietnamese voice warnings (Web Speech API TTS)**, device vibration, and a visual alert banner when approaching within $150\,\text{m}$ of any active flood zone.

---

## 2. Detailed Specification of Module M4 (Dual-Mode NLP Hazard Parser)

### 2.1. Intermediate API Contract (`parse_hazard_input`)
```python
def parse_hazard_input(
    text: str,
    *,
    use_llm: bool = False,
    parser: LLMHazardParser | None = None,
) -> dict[str, Any]:
```

#### Valid Hazard Report Output (`is_valid = True`):
```json
{
  "street": "Nguyễn Gia Trí",
  "depth_cm": 30,
  "hazard_type": "FLOOD",
  "lat": 10.8035,
  "lon": 106.7152,
  "depth_m": 0.30,
  "severity": "HIGH",
  "confidence": 0.95,
  "is_valid": true,
  "ignored": false
}
```

#### Spam / Non-Hazard Input Output (`is_valid = False`):
```json
{
  "street": null,
  "depth_cm": 0,
  "hazard_type": "NONE",
  "lat": null,
  "lon": null,
  "confidence": 0.0,
  "is_valid": false,
  "ignored": true
}
```

### 2.2. Dual-Mode Execution & Colloquial Depth Mapping
1. **Cloud LLM Mode (`use_llm=True`):** Invokes Gemini 1.5 Flash / GPT-4o-mini with strict JSON schema enforcement and a `2.0 s` timeout.
2. **Deterministic Offline Regex Fallback (`< 1.5 ms`):** Normalizes Vietnamese diacritics, resolves 25+ Bình Thạnh streets/landmarks and live GPS self-references (*"chỗ tôi"*, *"ở đây"*, *"vị trí hiện tại"*), normalizes speech-to-text unit typos (`30m` $\to 30\,\text{cm}$ when value $> 2.0$), and maps Vietnamese colloquial depth benchmarks:
   - *"mắt cá"*, *"xâm xấp"* $\longrightarrow 10\,\text{cm}$ ($0.10\,\text{m}$)
   - *"nửa bánh xe"*, *"nửa bánh"* $\longrightarrow 30\,\text{cm}$ ($0.30\,\text{m}$)
   - *"lút bô"*, *"ngập ống xả"* $\longrightarrow 35\,\text{cm}$ ($0.35\,\text{m}$)
   - *"lút yên"*, *"ngập sâu"* $\longrightarrow 40\text{–}50\,\text{cm}$ ($0.40\text{–}0.50\,\text{m}$)

---

## 3. Detailed Specification of Module M6 (`InMemoryDeltaOverlay`)

- **Complexity:** $\mathcal{O}(1)$ insertion and $\mathcal{O}(1)$ per-edge lookup during $A^*$ expansion ($\le 5\,\mu\text{s}$), keeping the base 21,928-edge OSM graph strictly immutable.
- **Exponential Recession & Tidal Safety Hold:**
  $$H(e, t) = \begin{cases} H_{\text{peak}}(e) & \text{if } H_{\text{tide, Phú An}}(t) \ge 1.60\,\text{m} \text{ (Safety Hold)} \\ H_{\text{peak}}(e) \cdot e^{-\lambda (t - t_{\text{report}})} & \text{otherwise} \end{cases}$$
  When $H(e, t)$ decays below $0.05\,\text{m}$ or exceeds TTL ($7,200\,\text{s}$), the overlay entry is automatically evicted.

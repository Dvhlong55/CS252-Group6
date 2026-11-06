# SmartRoute: Traffic Signal Delay Modeling & Proximity Hazard Alerts

> **Author:** Trần Đức Toàn (25125091) · Group 06 · CSC10014 Computational Thinking  
> **Topic:** Module M3 (Intersection Signal Delay) & Proximity Hazard Alert System  
> **Status:** Code complete, 20/20 unit tests passing offline.

---

## 1. Executive Summary & Problem Formulation

### 1.1 Technical Context & Urban Blind Spots
Commercial navigation platforms (e.g., Google Maps) smooth intersection delays into averaged link speeds. While effective for continuous highway corridors, this velocity smoothing breaks down in dense metropolitan grids like Ho Chi Minh City:
* **Micro-Delay Accumulation:** Encountering 4–5 consecutive 60–90s red lights on arterial roads (Điện Biên Phủ, Xô Viết Nghệ Tĩnh) introduces an unmodeled delay of 3–5 minutes (25%–40% ETA error).
* **Ground Hazards vs. Device Speed:** Passive GPS telemetry cannot detect why vehicles crawl. When heavy rain and tides submerge streets under 20–30 cm of water, high-clearance SUVs crawl through slowly, whereas low-clearance scooters and sedans risk fatal engine hydro-lock stalls.

### 1.2 Target Deliverables & Boundaries
1. **Module M3 (Signal Delay):** A computationally lightweight ($\mathcal{O}(1)$), probabilistic expected wait model $d_{\text{signal}}(v, t_0)$ integrated into edge routing weights.
2. **Proximity Alert System:** A real-time geodetic look-ahead scanner that enforces Deontic safety rules ($H_{\text{water}}$ vs. $H_{\text{safe}}$) and triggers multi-modal warnings (`popup`, `sound`, `vibration`, `reroute_suggested`).

---

## 2. Four Computational Thinking Pillars

### 2.1 Decomposition
The system decomposes transit impedance into independent spatial and temporal axes:
* **Edge Cost vs. Node Cost:** Transit duration along a link ($W_{\text{base}}$) is isolated from discrete signal wait times at the entering/exiting junction ($d_{\text{signal}}$).
* **Hazard Severity Tiers:** Rather than binary pass/block, obstacles are decomposed into 3 operational tiers:
  * Minor surface defects (potholes, construction).
  * Manageable water with hydrodynamic drag ($0.05\text{m} \le H_{\text{water}} \le H_{\text{safe}}$).
  * Unpassable physical barriers ($H_{\text{water}} > H_{\text{safe}}$ or `CLOSED`).

### 2.2 Pattern Recognition
* **Arterial Signal Cycles (P5):** Arterial corridors in Bình Thạnh exhibit fixed cycle lengths ($C = 120\text{s}$, with $R=90\text{s}, G=30\text{s}$), whereas secondary streets run shorter cycles ($C = 70\text{s} - 100\text{s}$).
* **Rush-Hour Queue Backlog:** During peak hours (07:00–08:59 and 17:00–18:59), intersection queues exceed single-cycle discharge capacity, requiring a multiplicative congestion factor ($CF = 1.2 - 1.5$).
* **Spatial Horizon:** Commuters require at least $100\text{m}$ (or $10 - 15\text{s}$ at $30\text{km/h}$) of advance notice to safely decelerate or prepare for a detour.

### 2.3 Abstraction
* **Intersection Abstraction:** Intersections are abstracted as stochastic delay points characterized by red/green ratios and time-of-day multipliers:
  $$d_{\text{signal}}(v, t_0) = \frac{R_v^2}{2(R_v + G_v)} \times \text{CongestionFactor}(t_0)$$
* **Deontic Abstraction:** Road passability is governed by vehicle clearance thresholds:
  * Scooter: $H_{\text{safe}} = 0.20\text{m}$
  * Sedan: $H_{\text{safe}} = 0.25\text{m}$
  * Manual Bike: $H_{\text{safe}} = 0.30\text{m}$
  * SUV: $H_{\text{safe}} = 0.50\text{m}$

### 2.4 Algorithm Design
* **Webster Uniform Delay Formula (1958):** Computes expected wait time under random uniform arrivals over cycle $C = R + G$.
* **Great-Circle Haversine Scanner:** Scans upcoming edges on the active path within a $100\text{m}$ look-ahead horizon.
* **Priority Escalation:** In case of multiple hazards within the horizon, highest severity takes precedence: `CRITICAL` > `WARNING` > `INFO`.

---

## 3. Application of the Six Modes of Reasoning

| Mode | Application in Signals & Alerts | Status in Code |
|---|---|---|
| **Deductive** | Strictly inferring route passability: If $H_{\text{water}} > H_{\text{safe}} \implies \text{Level} = \text{CRITICAL}, \Delta W = +\infty, \text{reroute} = \text{True}$. | Complete, verified in unit tests. |
| **Probabilistic** | Modeling signal waiting time as the expected value $E[\text{wait}] = \frac{R^2}{2(R+G)}$ under uniform arrival distributions. | Complete, verified in `test_webster_signal.py`. |
| **Deontic** | Distinguishing soft time preferences from hard moral/safety obligations: No time savings can justify traversing a Tier-3 submerged street. | Complete, enforced in `evaluate_edge_hazard()`. |
| **Spatial & Temporal** | Haversine distance tracking along upcoming edges within $100\text{m}$ look-ahead horizon, combined with hourly congestion factors $CF(t)$. | Complete, verified in `test_traffic_alert.py`. |
| **Abductive** | Inferring traffic slowdown causes: severe congestion on low-elevation canal corridors during peak tide is attributed to flooding rather than normal peak jam. | Design framework, mapped to Module M4/M5. |
| **Inductive** | Estimating saturation degree $X$ and cycle ratios $(R, G)$ from empirical field observations across Bình Thạnh. | Calibration parameters defined as design baseline. |

---

## 4. Module M3: Traffic Signal Delay Modeling (3 CT Iterations)

To fulfill Criterion 4 of the course evaluation (40% weight on the complexity and iterative depth of Computational Thinking), the signal delay model was evolved across three formal iterations:

### 4.1 Iteration Walkthrough

* **Iteration 1 (V1 Baseline — Flat Heuristic):**
  * *Hypothesis:* Every signalized node adds a flat wait penalty (e.g., $15.0\text{s}$ or $0\text{s}$ like Google Maps).
  * *Limitation:* Major arterial roads with 90s red lights accumulate severe negative ETA drift (underestimating travel time by up to 4 minutes).
* **Iteration 2 (V2 — Probabilistic Webster Uniform Arrival):**
  * *Hypothesis:* Arrival times $t_a$ are uniformly distributed over cycle length $C = R + G$.
  * *Mathematical Derivation:*
    * Probability of encountering red: $P(\text{Red}) = \frac{R}{R + G}$.
    * Average waiting time if stopped: $E[\text{wait} \mid \text{Red}] = \frac{R}{2}$.
    * Unconditional expected wait:
      $$E[\text{Delay}] = P(\text{Red}) \times E[\text{wait} \mid \text{Red}] = \frac{R^2}{2(R + G)}$$
  * *Validation:* On a primary corridor ($R=90\text{s}, G=30\text{s}$), $E[\text{Delay}] = \frac{8100}{240} = 33.75\text{s}$.
  * *Limitation:* Underestimates delays during rush hours when traffic queues cannot clear in a single cycle.
* **Iteration 3 (V3 — Context-Aware Dynamic Webster with Saturation):**
  * *Hypothesis:* Scale the uniform delay by a time-of-day Congestion Factor $CF(t_0) \ge 1.0$, or explicit saturation degree $X = \frac{q}{s}$:
    $$d_{\text{signal}}(R, G, CF) = \frac{R^2}{2(R + G)} \times CF(t_0)$$
    $$\text{where } CF = \frac{1}{1 - \frac{G}{R+G} X}$$
  * *Default Highway Profiles (Bình Thạnh):*
    * `primary`: $R=90\text{s}, G=30\text{s} \implies$ Base wait $33.75\text{s}$.
    * `secondary`: $R=60\text{s}, G=40\text{s} \implies$ Base wait $18.00\text{s}$.
    * `tertiary`: $R=40\text{s}, G=30\text{s} \implies$ Base wait $11.43\text{s}$.
    * `default`: $R=45\text{s}, G=35\text{s} \implies$ Base wait $12.66\text{s}$.

### 4.2 Quantitative Comparison (Bình Thạnh Corridors)

| Intersection Corridor | Cycle $(R, G)$ | V1 Flat | V2 Webster | V3 Peak ($CF=1.2$) | V3 Heavy Peak ($CF=1.5$) | Commercial ETA Error |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Hàng Xanh Roundabout** (Primary) | $90\text{s}, 30\text{s}$ | $15.0\text{s}$ | $33.75\text{s}$ | **$40.50\text{s}$** | **$50.63\text{s}$** | Underestimated by $35.6\text{s}$ |
| **Bạch Đằng – Đinh Bộ Lĩnh** | $90\text{s}, 30\text{s}$ | $15.0\text{s}$ | $33.75\text{s}$ | **$40.50\text{s}$** | **$50.63\text{s}$** | Underestimated by $35.6\text{s}$ |
| **Phan Văn Trị – Nơ Trang Long** | $60\text{s}, 40\text{s}$ | $15.0\text{s}$ | $18.00\text{s}$ | **$21.60\text{s}$** | **$27.00\text{s}$** | Underestimated by $12.0\text{s}$ |
| **Corridor of 5 Major Signals** | – | $75.0\text{s}$ | $168.75\text{s}$ | **$202.50\text{s}$ (3.4m)** | **$253.13\text{s}$ (4.2m)** | **Underestimated by 3.8 mins!** |

### 4.3 Engineering Trade-Off: Track S-A vs. Track S-B
* **Track S-A (Deterministic SPaT):** Requires tracking the exact second of arrival $(t_a - \phi_v) \pmod C$. Highly fragile: a 10s micro-delay (e.g. slow truck) invalidates all downstream light predictions. Furthermore, manual traffic police overrides break cycle math during rush hours.
* **Track S-B (Probabilistic Expected Value - Selected):** $\mathcal{O}(1)$ computation, highly resilient to micro-variations and manual police overrides, and reliably eliminates the 3–5 minute macro ETA drift.

---

## 5. Proximity Hazard Alert System & Deontic Rules

### 5.1 Deontic Decision Logic
The alert scanner continuously compares localized water depths $H_{\text{water}}$ against vehicle clearance $H_{\text{safe}}$:

```text
Level = CRITICAL (Forbidden - F):
    Triggered when: H_water > H_safe OR "CLOSED" in flags
    Action: Halt transit, trigger Failover Reroute
    Modalities: POPUP + SOUND + VIBRATION

Level = WARNING (Permitted with Impedance - P):
    Triggered when: 0.05m <= H_water <= H_safe
    Action: Slow down, keep steady throttle, hydrodynamic drag penalty applied
    Modalities: POPUP + SOUND

Level = INFO (Informational):
    Triggered when: "POTHOLE" in flags OR "CONSTRUCTION" in flags
    Action: Caution banner
    Modalities: POPUP
```

### 5.2 Multi-Vehicle Response to a 30cm Flood

| Vehicle Type | Clearance $H_{\text{safe}}$ | Water Depth | Deontic Status | Margin | Alert Level | Reroute Triggered? |
|---|---|---|---|---|---|:---:|
| **Automatic Scooter** | $0.20\text{m}$ (20 cm) | $0.30\text{m}$ | **Forbidden** | $-10\text{cm}$ (Deficit) | **CRITICAL** | **YES** |
| **Sedan** | $0.25\text{m}$ (25 cm) | $0.30\text{m}$ | **Forbidden** | $-5\text{cm}$ (Deficit) | **CRITICAL** | **YES** |
| **Manual Motorbike** | $0.30\text{m}$ (30 cm) | $0.30\text{m}$ | **Permitted** | $0\text{cm}$ (Boundary) | **WARNING** | NO |
| **Compact SUV** | $0.50\text{m}$ (50 cm) | $0.30\text{m}$ | **Permitted** | $+20\text{cm}$ (Safe) | **WARNING** | NO |

---

## 6. Design Artifacts (Mermaid)

### 6.1 Proximity Scan & Alert Trigger Pipeline
```mermaid
sequenceDiagram
    autonumber
    actor User as Commuter / GPS Probe
    participant UI as Streamlit UI (Hoàng Long)
    participant Scanner as Alert Scanner (Đức Toàn)
    participant Deontic as Deontic Evaluator (Đức Toàn)
    participant Overlay as Delta Overlay (Phúc & Duy)
    participant Router as Routing Engine (Thái Bảo)

    User->>UI: Emit current GPS coordinates (lat, lon)
    UI->>Scanner: check_route_proximity_alerts(coords, route_edges)
    Scanner->>Overlay: Query active hazards on upcoming edges (< 100m)
    Overlay-->>Scanner: Return HazardState (depth, flags)

    alt Hazard within 100m
        Scanner->>Deontic: evaluate_edge_hazard(depth, vehicle.H_safe, flags)
        alt Depth > H_safe OR Road is CLOSED
            Deontic-->>Scanner: CRITICAL Alert (Reroute = True)
            Scanner->>Router: Request Failover Alternative Path
            Router-->>Scanner: Alternative trajectory
            Scanner-->>UI: AlertPayload(CRITICAL, [popup, sound, vibe], reroute=True)
            UI->>User: Audio alarm, device vibration, red reroute dialog
        else 0.05m <= Depth <= H_safe
            Deontic-->>Scanner: WARNING Alert (Margin, reroute = False)
            Scanner-->>UI: AlertPayload(WARNING, [popup, sound], message="Ngập nhẹ")
            UI->>User: Audio chime, yellow caution badge
        else Pothole / Road Work
            Deontic-->>Scanner: INFO Alert (modalities = [popup])
            Scanner-->>UI: AlertPayload(INFO, message="Mặt đường xấu")
            UI->>User: Visual toast notification
        end
    else Clear route
        Scanner-->>UI: AlertPayload(triggered = False)
    end
```

### 6.2 Deontic Safety State Transitions
```mermaid
stateDiagram-v2
    [*] --> FreeFlow: Water < 0.05m
    FreeFlow --> HydrodynamicDrag: 0.05m <= Water <= H_safe
    note right of HydrodynamicDrag
        [P - Permitted]
        Transit allowed with hydrodynamic drag
        Alert: WARNING (chime + popup)
    end note
    HydrodynamicDrag --> ImpassableBarrier: Water > H_safe
    note right of ImpassableBarrier
        [F - Prohibited]
        Infinite impedance (+inf)
        Alert: CRITICAL (alarm + vibration + reroute)
    end note
    FreeFlow --> ImpassableBarrier: CLOSED barricade
    ImpassableBarrier --> HydrodynamicDrag: Drainage decay (recession)
    HydrodynamicDrag --> FreeFlow: Fully drained (< 0.05m)
    ImpassableBarrier --> [*]: Trip End
```

---

## 7. Quality Gate & Offline Unit Verification

All modules are covered by 20 deterministic unit tests:

```bash
$env:PYTHONPATH="src"
.venv/bin/python -m unittest discover -s tests/routing -p "test_webster_signal.py"
.venv/bin/python -m unittest discover -s tests/routing -p "test_traffic_alert.py"
```

### Test Coverage Summary:
* `test_webster_signal.py` (11 tests):
  * `test_v1_baseline_constant_delay`: Flat heuristic correctness and negative input rejection.
  * `test_v2_probabilistic_webster_uniform`: Exact mathematical verification of $\frac{R^2}{2(R+G)}$.
  * `test_v3_context_aware_dynamic_congestion`: Hourly congestion factor scaling.
  * `test_v3_with_explicit_saturation_degree`: Queue saturation calculation.
  * `test_negative_or_zero_values`, `test_invalid_congestion_factor`, `test_non_finite_inputs`: Comprehensive defensive input validation.
  * `test_load_integrations_discovers_toan`: Verifies automatic plug-in into Thái Bảo's routing adapter.
  * `test_reference_cost_executes_with_toan_signal`: Full integration test inside `ReferenceCost`.
* `test_traffic_alert.py` (9 tests):
  * `test_zero_distance_same_point`, `test_known_distance_binh_thanh`: Geodetic Haversine precision.
  * `test_deontic_flood_tiers_across_vehicle_classes`: Validates Deontic outcomes for Scooter, Sedan, Manual Bike, and SUV under identical flood depths.
  * `test_road_closure_overrides_vehicle_clearance`: Verifies that `CLOSED` flags block SUVs.
  * `test_pothole_triggers_info_alert`: Validates non-flood road defect handling.
  * `test_clean_route_returns_no_trigger`, `test_hazard_beyond_lookahead_is_ignored`: Verifies boundary spatial thresholds ($100\text{m}$).
  * `test_priority_resolution_critical_wins_over_info`: Verifies that CRITICAL flood alerts override closer INFO potholes.

---

## 8. Technical Defense Q&A (Hỏi Đáp Phản Biện Bảo Vệ)

### Câu hỏi 1: Tại sao nhóm không dùng mô hình dự đoán chính xác từng giây đèn xanh/đỏ (Track S-A / SPaT)?
**Trả lời:**  
Tại TP.HCM, dữ liệu thời gian thực SPaT chưa mở API công khai. Hơn nữa, mô hình SPaT cực kỳ mong manh: chỉ cần xe bị kẹt 10 giây sau một chiếc xe rác hoặc xe buýt, mốc thời gian $t_a$ sẽ bị lệch, khiến toàn bộ chuỗi tính toán pha xanh/đỏ phía sau bị sai lệch hoàn toàn. Đặc biệt vào giờ cao điểm, CSGT thường xuyên ngắt tự động để điều khiển thủ công. Do đó, áp dụng nguyên lý **Abstraction** để chuyển đèn đỏ thành **kỳ vọng toán học Webster (Track S-B)** là giải pháp bền vững, ổn định và kháng nhiễu thực tế vượt trội.

### Câu hỏi 2: Tại sao khi ngập vượt quá $H_{\text{safe}}$, hệ thống lại gán chi phí là $+\infty$ thay vì một số phạt rất lớn (ví dụ $+10.000\text{s}$)?
**Trả lời:**  
Đây là sự áp dụng triệt để của **Deontic Logic (Logic về nghĩa vụ và cấm đoán)**. Trong tối ưu hóa đồ thị, nếu gán một mức phạt hữu hạn lớn, khi tuyến đường vòng quá dài, thuật toán vẫn có thể chọn đi qua vũng ngập sâu nếu tổng chi phí đường vòng lớn hơn mức phạt. Tuy nhiên, việc thủy kích gây hỏng động cơ xe là rủi ro bất khả kháng mang tính chất nhị phân (chết máy hoặc không), không thể đánh đổi bằng thời gian. Do đó, chi phí bắt buộc phải là $+\infty$ để nhánh tìm kiếm $A^*/\text{Dijkstra}$ cắt tỉa hoàn toàn cạnh đó khỏi không gian nghiệm.

### Câu hỏi 3: Hệ thống xử lý thế nào khi người dùng dừng xe hoặc di chuyển rất chậm trước chướng ngại vật?
**Trả lời:**  
Trong module cảnh báo, vận tốc tính toán được áp dụng ngưỡng bảo vệ $\text{speed} = \max(v_{\text{current}}, 1.0\text{ m/s})$. Điều này ngăn chặn hoàn toàn lỗi chia cho 0 (`ZeroDivisionError`) khi xe dừng đèn đỏ, đồng thời đảm bảo thời gian ước tính tiếp cận sự cố luôn hữu hạn và có ý nghĩa đối với người lái.

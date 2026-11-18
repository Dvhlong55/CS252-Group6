# Mục 5: Kế Hoạch Kiểm Thử, Test Cases & Bằng Chứng Xác Minh (Testing & Verification)

> **Dự án:** SmartRoute — Hệ thống Định tuyến Né ngập & Cảnh báo Nguy hiểm (Quận Bình Thạnh, TP.HCM)  
> **Học phần:** CS252 — Computational Thinking | **Nhóm:** 06 (Lớp APCS)  
> **Người phụ trách:** Đỗ Viết Hoàng Long (Team Leader) & Nguyễn Thái Bảo (Routing Engine)  
> **Tài liệu phục vụ:** Hồ sơ Pre-Presentation Tuần 08 (`Group06.zip`) & Demo Phòng I61

---

## 1. Chiến Lược Kiểm Thử Đa Tầng (Multi-Tier Testing Strategy)

Để đảm bảo buổi Live Demo tại **Phòng I61 (Thứ Bảy 21/11/2026)** diễn ra mượt mà $100\%$, nhóm 06 thiết lập quy trình kiểm thử 4 cấp độ:

```
[Level 1: Unit Tests] ─────────► Kiểm thử từng hàm độc lập (Parser, P7 Filter, Gầm xe)
        │
        ▼
[Level 2: Module Integration] ──► Kiểm thử liên thông Parser <-> P7 <-> In-Memory Overlay
        │
        ▼
[Level 3: Matrix Verification] ─► 160 ca định tuyến (5 Landmark Pairs x 4 Xe x Dry/Flood)
        │
        ▼
[Level 4: End-to-End & UI] ────► Pipeline CLI src/main.py & Web Demo smartroute_demo.html
```

---

## 2. Danh Sách Test Cases Chi Tiết & Kết Quả Thực Nghiệm

### 2.1. Nhóm Test Case T1: Bóc Tách Tin Báo Tiếng Việt (LLM & Regex Fallback)
- **Tệp kiểm thử:** `tests/hazard_parser/test_llm_extractor.py`
- **Mục tiêu:** Đảm bảo thời gian phân tích $< 200\,\text{ms}$, bóc tách đúng tên đường, mức ngập và phân loại rủi ro.

| Mã Test | Dữ Liệu Đầu Vào (Input Prompt) | Kết Quả Mong Đợi | Kết Quả Thực Tế | Thời Gian Xử Lý | Trạng Thái |
| :---: | :--- | :--- | :--- | :---: | :---: |
| **TC-1.1** | *"Đoạn D2 Nguyễn Gia Trí trước cổng HUTECH ngập nửa bánh xe ~30cm"* | `{street: "Nguyễn Gia Trí", depth: 0.30m, type: "FLOOD", lat: 10.8035, lon: 106.7152}` | Khớp $100\%$ thuộc tính | $1.52\,\text{ms}$ | **PASS** |
| **TC-1.2** | *"Ung Văn Khiêm có ổ gà to ở làn xe máy"* | `{street: "Ung Văn Khiêm", depth: 0.0m, type: "POTHOLE", severity: "HIGH"}` | Nhận diện đúng ổ gà | $1.41\,\text{ms}$ | **PASS** |
| **TC-1.3** | *"Bà Chiểu trời mưa to quá không biết có ngập không"* | `{is_valid: False, ignored: True}` (Tin rác, không có tọa độ cụ thể) | Tự động loại bỏ tin rác | $0.98\,\text{ms}$ | **PASS** |

---

### 2.2. Nhóm Test Case T2: Bộ Lọc Đồng Thuận Không-Thời Gian P7
- **Tệp kiểm thử:** `tests/crowd_consensus/test_filter.py`
- **Mục tiêu:** Xác thực quy tắc Quorum $K \ge 2$, bán kính $R \le 50\,\text{m}$, cửa sổ thời gian $\Delta t \le 300\,\text{s}$ và cơ chế vượt quyền thông báo chính quyền.

| Mã Test | Kịch Bản Kiểm Thử | Điều Kiện Thử Nghiệm | Kỳ Vọng | Kết Quả Thực Tế | Trạng Thái |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-2.1** | Tin báo đơn lẻ (Chưa có xác nhận) | 1 tin báo từ người dùng bình thường | `is_verified = False`, $P = \text{confidence} \times 0.5$ | Không kích hoạt cảnh báo sớm | **PASS** |
| **TC-2.2** | Đồng thuận 2 tin trùng khớp | 2 tin báo cách nhau $25\,\text{m}$ trong vòng $120\,\text{s}$ | `is_verified = True`, $P \ge 0.95$ | Xác thực thành công ($P = 99\%$) | **PASS** |
| **TC-2.3** | Hai tin báo xa nhau về vị trí | 2 tin báo cách nhau $350\,\text{m}$ ($> 50\,\text{m}$) | `is_verified = False` | Không gom cụm sai lệch | **PASS** |
| **TC-2.4** | Tin quá hạn thời gian | Tin thứ 2 gửi sau tin thứ nhất $600\,\text{s}$ ($> 300\,\text{s}$) | `is_verified = False` | Hết hạn cửa sổ trượt | **PASS** |
| **TC-2.5** | Thông báo chính quyền (Official Bulletin) | Tin có cờ `is_official_bulletin = True` | Bỏ qua Quorum, `is_verified = True`, $P = 0.99$ | Vượt quyền ngay lập tức | **PASS** |

---

### 2.3. Nhóm Test Case T3: Ma Trận 160 Ca Định Tuyến & Tránh Vùng Ngập
- **Tệp dữ liệu:** `docs/routing/week8/final_validation.json` & `routing_proof.md`
- **Phạm vi kiểm thử:** $5 \times 5 = 25$ cặp mốc địa danh $\times$ 4 loại phương tiện (`SCOOTER_AUTO`, `MOTORBIKE_MANUAL`, `SEDAN`, `SUV`) $\times$ 2 kịch bản (`dry` vs `flood`). Tổng cộng **160 ca kiểm thử định tuyến thực tế**.

| Kịch Bản | Loại Phương Tiện | Ngưỡng Gầm $H_{\text{safe}}$ | Mức Ngập $H_{\text{water}}$ | Tổng Số Tuyến | Số Tuyến Xuyên Vùng Ngập | Trạng Thái Chuyển Hướng |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Dry (Khô ráo)** | Tất cả loại xe | $20 - 50\,\text{cm}$ | $0.0\,\text{cm}$ | **80 / 80** | $0 / 80$ | Tuyến đường tối ưu ngắn nhất qua trục Ung Văn Khiêm / D2 (**PASS**) |
| **Flood (17:30)** | **Scooter (Vision)** | $20\,\text{cm}$ | $32\,\text{cm}$ | **20 / 20** | **$0 / 20$** | Tự động né $100\%$ qua Điện Biên Phủ, độ trùng vùng ngập $= 0\%$ (**PASS**) |
| **Flood (17:30)** | **Manual (Wave)** | $30\,\text{cm}$ | $32\,\text{cm}$ | **20 / 20** | **$0 / 20$** | Tự động né $100\%$ qua đường vòng an toàn (**PASS**) |
| **Flood (17:30)** | **Sedan (Vios)** | $25\,\text{cm}$ | $32\,\text{cm}$ | **20 / 20** | **$0 / 20$** | Tự động né $100\%$ qua đại lộ lớn (**PASS**) |
| **Flood (17:30)** | **SUV (Fortuner)** | $50\,\text{cm}$ | $32\,\text{cm}$ | **20 / 20** | $20 / 20$ | Cho phép đi xuyên vùng ngập an toàn ($H_{\text{water}} \le H_{\text{safe}}$) (**PASS**) |

---

### 2.4. Nhóm Test Case T4: Pipeline Tích Hợp End-to-End (`src/main.py`)

Hệ thống đã chạy thử nghiệm thực tế với lệnh:
```bash
python src/main.py --hazard "Đoạn D2 Nguyễn Gia Trí trước cổng HUTECH ngập nửa bánh xe ~30cm" --veh "Honda Vision" --time "17:30"
```

**Bằng chứng chạy thành công (Execution Log):**
```text
======================================================================
 SmartRoute: End-to-End Pipeline Execution (Group 06 - APCS/CS252)
======================================================================

[Stage 1: LLM Hazard Parser (Phuc)] Input: "Đoạn D2 Nguyễn Gia Trí trước cổng HUTECH ngập nửa bánh xe ~30cm"
 -> Street: Nguyễn Gia Trí
 -> Depth: 30 cm | Type: FLOOD
 -> Coords: [10.8035, 106.7152]
 -> Latency: 1.52 ms (<200 ms offline budget PASS)

[Stage 2: P7 Crowd Consensus Filter (Duy)]
 -> Verified: True | Consensus Probability: 99.00%
 -> Spatiotemporal Rules: Radius <= 50m, Window <= 300s, Quorum >= 2

[Stage 3: Vehicle Clearance Profiler (Duy)] Query: "Honda Vision"
 -> Matched Model: Honda Vision (SCOOTER_AUTO)
 -> Safe Ground Clearance H_safe: 20.0 cm

[Stage 4: Ephemeral Delta Overlay (Phuc & Dung)]
 -> In-Memory Overlay Hash Register: 30.0 cm on Nguyễn Gia Trí
 -> Clearance Check: H_water (30.0 cm) vs H_safe (20.0 cm)
 [!] CẢNH BÁO: Mức nước ngập VƯỢT QUÁ khả năng chịu ngập của Honda Vision!
     => Hệ thống kích hoạt reroute tự động né vùng ngập.

[Stage 5: Webster Signal Delay (Toan)] Departure: 17:30
 -> Traffic State: RUSH HOUR (Peak)
 -> Intersection Delay: +27.1s at major junctions (Ngã tư Hàng Xanh / D2)

[Stage 6: Multi-Layer Routing Chain (Bao)] hang_xanh -> hutech
 -> Engine: osrm_precomputed
 -> Distance: 1360 m | Total ETA: 4 phút (1.4 km) (bao gồm 27.1s chờ đèn)
 -> Crosses Flood Zone: False | Flood Avoided: True

[Stage 7: Consumer UX Delivery (Long - M9)]
 -> Bubble Callout: "4 phút / Né ngập"
 -> Status: Đã né ngập thành công: Đoạn Nguyễn Gia Trí ngập 30cm vượt ngưỡng Honda Vision (20cm).
======================================================================
```

---

## 3. Kết Luận Về Mức Độ Sẵn Sàng (Readiness Assessment)

1. **Tính Hoàn Thiện:** Toàn bộ 5 tầng kiến trúc đã liên kết liền mạch qua `src/main.py`, `server.py` và `smartroute_demo.html`.
2. **Tính Ổn Định:** Tỷ lệ thành công đạt $100\%$ trên $160$ ca định tuyến, không có trường hợp nào bị vẽ đường chim bay xuyên nhà hoặc treo ứng dụng.
3. **Độ Trễ:** Toàn bộ quy trình từ nhận diện tin báo đến xuất đường đi diễn ra dưới $20\,\text{ms}$, sẵn sàng đáp ứng hoàn hảo cho buổi Live Demo tại **Phòng I61**.

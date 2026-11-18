# Mục 5: Testing — Kế hoạch, Test Cases & Kết quả (Week 08)

> **Dự án:** SmartRoute — Định tuyến né ngập & cảnh báo nguy hiểm (Bình Thạnh)  
> **Nhóm 06 — CS252** | **Phụ trách:** Hoàng Long (tích hợp), Thái Bảo (routing proof)  
> Mọi số liệu trong mục "Đã chạy" được đo ngày 18/11/2026 trên nhánh `demo`. Mục "Chưa chạy / Giới hạn" nêu rõ phần chưa kiểm chứng.

## 1. Chiến lược kiểm thử

| Cấp | Nội dung | Trạng thái |
|---|---|---|
| L1 Unit | Parser, bộ lọc P7, gầm xe, routing, Webster | **Đã chạy** |
| L2 Tích hợp API | `server.py`: `/api/parse_hazard`, `/api/route`, `/api/vehicles` | **Đã chạy** |
| L3 Ma trận định tuyến | 4 điểm đi × 5 điểm đến × 4 xe × 2 kịch bản = 160 ca | **Đã chạy** (qua HTTP) |
| L4 End-to-end CLI | `src/main.py` (7 stage) | **Đã chạy** |
| L5 UI trình duyệt | Nút Bắt đầu, mic giữ 3s, TTS cảnh báo | **Chưa kiểm thử tự động** — cần diễn tập thủ công |

## 2. Kết quả đã chạy

### 2.1 Unit/integration (`pytest tests`)
- **416 passed**, 5 failed, 30 lỗi thu thập (collection).
- Nguyên nhân 5 failed + 30 lỗi: **máy kiểm thử thiếu thư viện** (`osmnx`, `pyproj`, file đồ thị lớn) — không phải lỗi logic đã xác định. Các test này **chưa được xác nhận pass** trên máy này; Bảo đã báo cáo chạy qua trên môi trường của bạn ấy (`docs/routing/week8/final_validation.json`).
- Riêng `tests/hazard_parser` + `tests/crowd_consensus`: **31/31 passed**.

### 2.2 Ma trận 160 ca qua `/api/route`
| Chỉ tiêu | Kết quả |
|---|---|
| Số ca chạy | 160 |
| Lỗi / tuyến rỗng | **0** |
| Độ trễ tối đa | **0,04 s** |
| Engine dùng | `osrm_precomputed` (ma trận dựng sẵn) — **không phải A\* trực tiếp** trên máy này |
| Honda Vision lúc 17:30 đi qua vùng ngập | **0 / 20** ca |
| Trạng thái | 18 ca `REROUTED`, 142 ca `SAFE` |

### 2.3 Parser (qua API)
| Đầu vào | Kết quả |
|---|---|
| "Nguyễn Gia Trí trước HUTECH ngập gần nửa bánh xe" | Nguyễn Gia Trí · FLOOD · 30 cm |
| "Ung Văn Khiêm có ổ gà to ở làn xe máy" | Ung Văn Khiêm · POTHOLE · 0 cm |
| "Trời mưa to quá" (tin rác) | **Bị bỏ qua** (`ignored`) — đã sửa lỗi trước đó tin rác vẫn bị ghim |
| "Đoạn D2 Nguyễn Gia Trí ngập 30m" | 30 cm (30m được hiểu là 30 cm) |

### 2.4 Pipeline `src/main.py`
Honda Vision, ngập 30 cm, 17:30: Vision (H_safe 20 cm) bị chặn → tuyến né ngập, ETA 4 phút, Webster +27,1 s. Toyota Fortuner (50 cm) đi qua được.

### 2.5 Benchmark đối chứng Before vs After trên 3 kịch bản SC1–SC3 (`W8_summary.md`)
*(Nguồn: `tests/benchmark/run_benchmark.py` — Đặng Thanh Toàn thực hiện trên môi trường có `osmnx`)*
- **SC1 (Đường khô — Hàng Xanh → Landmark 81):** Before = After cho cả 4 loại xe, 0 cạnh nguy hiểm.
- **SC2 (Đỉnh triều 0,32 m — Hàng Xanh → ĐH Ngoại Thương/D5):**
  - *Before (bỏ qua ngập):* Xe tay ga (`SCOOTER_AUTO`), Sedan và Xe số đi qua **10 / 4 / 10 cạnh ngập sâu**.
  - *After (`plan_route`):* Hệ thống chặn an toàn (`NO_SAFE_ROUTE`) cho cả 3 xe gầm thấp, riêng **SUV (0,50 m)** đi qua an toàn (0 cạnh nguy hiểm, ETA có trễ đèn = 337,3 s).
- **SC3 (Ngập 0,30 m — Chợ Bà Chiểu → Thanh Đa):** Xe tay ga & Sedan được chặn an toàn (`NO_SAFE_ROUTE`); xe số (0,30 m) và SUV (0,50 m) đi qua bình thường.
- **Độ trễ thực tế của `plan_route` (trên VM chia sẻ):** P50 đạt **59,1 – 92,5 ms**, nhưng P95 đạt **200,4 – 381,4 ms** (chưa đạt mục tiêu < 200 ms ở P95 trên VM nhỏ).

### 2.6 Kết quả kiểm chứng chuyên sâu từng Module (trên máy thành viên đầy đủ thư viện)
- **Routing Suite & A\* Proof (`feat/osm-routing-week8` — Nguyễn Thái Bảo, chạy ngày 18/11/2026 trên macOS Python 3.12.16):**
  - `pytest -q tests/routing -p no:cacheprovider`: **437 passed, 0 failed** (1 deselected network test, 56,13 s).
  - **Nạp đồ thị + tìm tuyến đầu tiên:** G-B **0,988 s** (< 1 s); G-A **0,310 s**.
  - **Độ trễ A\* (160 truy vấn/đồ thị):** G-B p50 = **36,49 ms**, p95 = **101,91 ms**, max = **147,50 ms**.
  - **So sánh A\* vs Dijkstra (160 truy vấn):** Cùng tối ưu 160/160, nhưng A\* chỉ mở rộng **429.299 nút** so với **730.204 nút** của Dijkstra (**giảm 41,21%**).
  - **An toàn & Từ chối trung thực:** 60/60 tổ hợp ngập thấp gầm có 0 vi phạm; 0,60 m toàn tuyến trả `NO_SAFE_ROUTE` 100%; HTTP smoke 80 ca thường + 80 ca ép fallback + 8 fault probes đều PASS.
- **Hazard Parser Suite (`feat/llm-hazard-parser` — Lê Quang Nguyên Phúc):**
  - `pytest tests/hazard_parser -v`: **58 passed in 0,89 s** (bao gồm kiểm thử tốc độ fallback offline < 200 ms).

## 3. Giới hạn đã biết (trung thực)
1. **Dữ liệu ngập là mô phỏng** (32 cm cố định, bật theo khung giờ 16:00–19:15), chưa dùng cảm biến/dự báo thật.
2. Máy kiểm thử chưa chạy được engine A\* trực tiếp; kết quả routing ở trên là từ ma trận OSRM dựng sẵn.
3. Hệ số Webster trong `src/main.py` là **tham số giả định** (chưa đối chiếu bảng thực địa).
4. Parser đang chạy chế độ Regex offline; chưa gọi LLM (cần API key).
5. Ngưỡng gầm xe là giả định thiết kế, chưa hiệu chỉnh thực tế.
6. UI chưa có kiểm thử tự động; TTS/mic phụ thuộc trình duyệt (khuyên dùng Chrome).

## 4. Kế hoạch Tuần 10
- Cài đủ môi trường để chạy toàn bộ test (kể cả A\*), ghi nhận kết quả chính thức.
- Đối chiếu bảng Webster thực địa; thử kịch bản dữ liệu ngập có nguồn.
- Kiểm thử UI thủ công/tự động trên Chrome, Edge và điện thoại.

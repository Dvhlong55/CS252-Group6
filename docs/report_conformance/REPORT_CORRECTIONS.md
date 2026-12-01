# Danh sách sửa chữ cho báo cáo cuối kỳ (document.pdf, 30/11/2026)

Những chỗ dưới đây là báo cáo sai, cũ hoặc chưa có căn cứ. Code **không** bị chỉnh để khớp các con số này; mỗi dòng ghi câu cần thay và nguồn số liệu trong repo (nhánh `fix/report-conformance`).

Nguồn dùng chung:
- **T1** = `tests/evaluation_results/w10/T1_latency.md` (= `docs/routing/evidence/algorithm_summary.csv`, 200 cặp OD, seed 42).
- **T1b** = `tests/evaluation_results/w10/T1b_report_latency.md` (đo lại sau khi thêm bảng D_base, 200 cặp, seed 42, lấy min của 3 lần).
- **T2** = `tests/evaluation_results/w10/T2_model_evolution_S2.md` (= `docs/routing/evidence/scenario_summary.csv`, S2, 100 chuyến, T-base).
- **T4b** = `tests/evaluation_results/w10/T4b_departure_window.md` (QĐ17, 64 truy vấn qua FastAPI).
- **T5** = `tests/evaluation_results/w10/T5_vhub_rescue.md` (QĐ18, cùng hazard S2/S3 seed 42).

---

## 1. Số liệu sai hoặc cũ

| # | Vị trí | Đang ghi | Sửa thành | Nguồn |
|---|---|---|---|---|
| 1 | 2.3 KPI dòng 1; 5.1 dòng TD-A* + Memoization; QĐ2 bước 5 | "p50 = 12.76 ms, p95 = 28.45 ms" | "TD-A*: p50 = 25.0 ms, p95 = 53.7 ms; A* trên snapshot biên dịch sẵn (I4): p50 = 22.2 ms, p95 = 46.9 ms" | T1 |
| 2 | 2.3 KPI dòng 1, cột "Phương pháp" | "cải thiện từ 19.69 ms p50 của Dijkstra baseline" | "so với Dijkstra dừng sớm: p50 = 32.3 ms, p95 = 78.1 ms" | T1 |
| 3 | 2.3 KPI dòng 1, mục tiêu | Ngầm hiểu là đã đạt "p50, p95 < 50 ms" | "p50 đạt (< 50 ms) với cả 3 cấu hình; p95 < 50 ms chỉ đạt với snapshot biên dịch sẵn (46.9 ms). TD-A* thường: p95 = 53.7 ms; khi lớp phủ đổi ở mọi truy vấn, p95 > 50 ms với mọi phương pháp" | T1 (dòng dynamic) |
| 4 | QĐ1 bước 3 và 5; bảng 5.1 | "5,011 đỉnh, 19.69 ms" / "3,760 đỉnh … 16.01 ms" / "cắt tỉa khoảng 25%" | "5,084 đỉnh, p50 32.3 ms" / "3,830 đỉnh, p50 25.0 ms" / "cắt tỉa 24.7% số đỉnh duyệt" | T1 |
| 5 | QĐ2 bước 1, 3, 5 | "16.01 ms" → "12.76 ms", "mức giảm 3.25 ms" do memoization | Xem mục 2.1 bên dưới: phần giảm 25.0 → 22.2 ms ở T1 đến từ biên dịch toàn bộ chi phí cạnh (`compile_snapshot`), không phải từ bảng D_base. Đo riêng bảng D_base (T1b) không thấy cải thiện đo được | T1, T1b |
| 6 | 2.3 KPI dòng 2; QĐ3C (V2) | "Giảm từ 67% (V1) và 56% (V2)"; "ghi nhận 56% lượt mô phỏng vi phạm" | "Giảm từ 64% (V1) và 52% (V2)"; "ghi nhận 52% lượt" | T2 cột hydrolock_risk_pct |
| 7 | 2.3 KPI dòng 3; QĐ6 bước 3 và 5; bảng 5.1 | "11.59%"; "52.88% (V1)"; "46%–53% (V2)" | "11.75% (≈ 11.8%)"; "53.3% (V1)"; "45.9% (V2) ở chế độ sự thật T-base, 45.9%–53.2% qua 3 chế độ" | T2; `scenario_summary.csv` |
| 8 | 2.3 KPI dòng 3, ghi chú | "nhờ bóc tách T_transit + T_signal" | Thêm: "MAPE đo trên thời gian di chuyển **mô phỏng** (seed 42), không phải dữ liệu thực địa; ở chế độ sự thật T-adversarial V3 = 25.7%" | T2 |
| 9 | 2.3 KPI dòng 4; QĐ18 bước 1 và 6; bảng 5.2B | "∼9% ca NO_SAFE_ROUTE", "Từ ∼91% hoàn thành" | "S3: V3 hoàn thành 76/100 chuyến, 24% NO_SAFE_ROUTE (S2: 85/100, 15%)". Bảng 5.2B: "S3: 76% → 78% sau khi bật V_hub (cứu 2/24 chuyến); S2: 85% → 91% (6/15)". Lý do S3 cứu ít: S3 có cạnh CLOSED chặn mọi phương tiện, gồm cả chặng 2 | `scenario_summary.csv`, T5 |
| 10 | 2.3 KPI dòng 5 | "Overlay < 1 ms; Regex Fallback 0.2 s" | "Cập nhật overlay (copy-on-write, ~600 cạnh): p50 0.006 ms, p95 0.008 ms; tra cứu 1.6 µs; snapshot ~89 KiB. Regex fallback: p50 0.14 ms, tối đa 0.95 ms (100 câu) — nhanh hơn nhiều mức 0.2 s đặt ra; LLM có timeout 2 s rồi chuyển sang regex" | `benchmarks/routing/report_micro.py` |
| 11 | 5.1 hàng V1/V2/V3 | 67% / 56% / 0% và 52.88% / 46%–53% / 11.59% | 64% / 52% / 0% và 53.3% / 45.9% / 11.75%; thêm cột "NO_SAFE_ROUTE": 6% / 6% / 15% | T2 |
| 12 | 1.1 ví dụ (a)–(c); QĐ17 bước 1 | "26 phút", "23 phút", "17:30 … 16 phút, đến 17:46, sớm hơn 10 phút"; "55 phút … 22 phút" | Ghi rõ "(số minh họa, không phải kết quả đo)". Kết quả đo (T4b): trong 64 truy vấn demo, mốc đến sớm nhất luôn là "đi ngay"; lợi ích đo được là thời gian lăn bánh ngắn hơn trung bình 4.93 phút nếu chọn mốc có ETA nhỏ nhất | T4b |

## 2. Mô tả không đúng với code

**Ghi chú T1b:** đo lại cùng máy sau khi sửa: Dijkstra p50 27.5 / p95 48.9 ms, 4,940 đỉnh; TD-A* p50 25.1 / p95 53.3 ms, 4,100 đỉnh (cắt tỉa 17%); TD-A* + D_base p50 25.3 / p95 53.9 / p99 58.5 ms. Bộ cặp OD của T1b (lõi liên thông xe tay ga) khác T1 (lõi ô tô), nên dùng T1 cho bảng chính và T1b cho QĐ2.

**2.1 QĐ2 (Memoization).** Code hiện có đúng bảng băm `D_base[v]` theo node_id, tính một lần mỗi đồ thị và tra O(1) (`routing/costs.py: signal_delay_table`, dùng trong `plan_route`). Nhưng phép đo cho thấy phần này gần như không đổi độ trễ (T1b: TD-A* p50 25.1 ms, có bảng 25.3 ms; số đỉnh duyệt như nhau), vì công thức R²/2C rẻ. Đề xuất thay câu cuối bước 5 bằng:
> "Bảng D_base[v] loại bỏ việc đọc thẻ nút và tính lại R²/(2(R+G)) trong vòng lặp; trên Bình Thạnh phần chi phí này không đo được (T1b). Mức giảm 25.0 → 22.2 ms p50 (p95 53.7 → 46.9 ms) ở bảng T1 đến từ việc biên dịch sẵn toàn bộ chi phí cạnh cho một snapshot (I4, `compile_snapshot`)."
Và bỏ dòng "[Điền dòng tóm tắt cProfile lý giải mức giảm 3.25 ms]" ở 5.1.

**2.2 QĐ8.** Code nay dùng T_signal = D_base[v] / C_queue(t_arr), C_queue ∈ [0.4, 1] có hồ sơ riêng (`routing_config.yaml: queue`). Thêm sau câu "khuếch đại lên 2.5×": "(C_queue,min = 0.4 lấy cùng mốc giờ cao điểm với C_edge; đây là giả định thiết kế, chưa hiệu chuẩn bằng đếm hàng chờ thực tế)". Ở 5.3 thêm C_queue(t) vào danh sách giả định cần hiệu chuẩn.

**2.3 QĐ10 (nhược điểm) và 5.3 gạch đầu dòng 2.** Báo cáo nói v1 "chưa mô hình hóa trực tiếp sự suy giảm của C_drain theo H_tide hay động lực rút nước của R_total". Code đã có cả hai: C_drain hiệu dụng giảm theo mực triều (`flood_predictor/water_depth.py: effective_drainage_capacity_mm_h`, chế độ `tide_rain_regime`/`tide_rain_smooth`) và mô hình tích nước có trạng thái, rút theo C_drain (`simulate_ponding_state`, chế độ `b1_stateful`). Sửa thành: "Phiên bản hiện tại đã giảm C_drain theo H_tide và mô phỏng tích tụ/rút nước theo bước 15 phút; các tham số của hai cơ chế này vẫn chưa hiệu chuẩn thực địa."

**2.4 QĐ4 (cảnh báo đẩy theo tuyến quen thuộc).** Chưa có tính năng lưu tuyến quen thuộc và đẩy cảnh báo opt-in; UI chỉ lưu "địa điểm gần đây" trong localStorage. Sửa Quy trình 1 thành: "hiển thị bảng tin sự cố, lớp phủ bản đồ và cảnh báo tiệm cận khi đang dẫn đường; cảnh báo đẩy theo tuyến quen thuộc (lưu cục bộ, opt-in) là hướng phát triển."

**2.5 QĐ15.** Thêm con số đã cài: "vùng kích hoạt: d_rem ≤ 100 m hoặc τ_arr ≤ 30 s (giả định thiết kế)".

**2.6 QĐ12.** Thêm: "cảnh báo hầm chui chỉ bật khi lượng mưa ≥ 15 mm/h (cùng ngưỡng safety hold của overlay) hoặc khi không có dữ liệu mưa".

**2.7 QĐ17.** Code chọn mốc "đến sớm nhất" (t0 + ETA) và trả thêm mốc "lăn bánh ngắn nhất"; mỗi mốc có t_arrival, ETA, số điểm ngập (đoạn liên tiếp có H ≥ 0.05 m). Bổ sung câu này ở bước 5 để khớp.

**2.8 QĐ16.** Báo cáo nói LLM luôn là bước 1. Code: LLM (Gemini `responseMimeType=application/json` hoặc OpenAI `json_object`) chỉ chạy khi máy chủ bật mạng và có khóa API; nếu không, dùng regex ngay. Thêm câu: "Khi không có khóa API hoặc mất mạng, hệ thống dùng thẳng Regex Fallback."

**2.9 Mục 2.1 bảng đầu vào.** `vehicle_class ∈ {scooter, sedan, manual_moto, suv}` → trong code là `{SCOOTER_AUTO, SEDAN, MOTORBIKE_MANUAL, SUV}` (bộ phân tích vẫn nhận cách viết của báo cáo). Có thể giữ chữ trong báo cáo, thêm "(tên trong code: …)".

**2.10 Mục 5.4, Hoàng Long.** "dựng giao diện web tương tác (Streamlit + Folium)": giao diện chính là một trang HTML/Leaflet do FastAPI phục vụ (`smartroute_demo.html`, `src/smartroute/web/app.py`); `app.py` (Streamlit) chỉ nhúng lại trang đó. Đề xuất: "dựng giao diện web (FastAPI + Leaflet, có bản nhúng Streamlit)".

## 3. Các chỗ "[Điền …]" — điền được ngay

| Vị trí | Điền |
|---|---|
| 5.1 "[Điền CPU/RAM]" | Apple Silicon (arm64), 36 GiB RAM, Python 3.11 (máy đo T1b; máy đo T1 không ghi trong evidence) |
| 5.1 "[Điền số cặp OD]" | 200 cặp OD cho độ trễ (seed 42); 50 cặp × 2 xe = 100 chuyến mỗi kịch bản S1–S3 |
| 5.1 "[Điền số vòng lặp]" | T1b: mỗi cặp chạy 3 lần, lấy min; T1: xem `docs/routing/evidence/benchmark_manifest.json` |
| 5.1 "p99 = [Điền ms]" | 58.5 ms (TD-A* + D_base, T1b); Dijkstra 50.3 ms |
| 5.1 "[Điền dòng tóm tắt cProfile…]" | Bỏ, thay bằng câu ở mục 2.1 |
| 5.2B QĐ17 | "Quét 9 mốc: p50 ≈ 0.25 s, p95 ≈ 1.9 s mỗi truy vấn (gồm thủy văn); thời gian lăn bánh giảm trung bình 4.93 phút nếu chọn mốc ETA nhỏ nhất; mốc đến sớm nhất là đi ngay ở 64/64 truy vấn demo; số điểm ngập trên tuyến được chọn = 0 ở mọi truy vấn" (T4b) |
| 5.2B QĐ18 | "S3: 76% → 78%; S2: 85% → 91%" (T5) |
| 5.2B QĐ16 | Độ trễ Regex Fallback đo được ≈ 0.14 ms p50. "Tỷ lệ khớp lược đồ Guardrails" chưa có tập câu có nhãn: ghi "chưa đánh giá" thay vì để trống |

## 4. Chỗ không điền được bằng dữ liệu trong repo

**5.2A (Google Maps, 7 trục × 3 khung giờ).** `data/gmaps_ground_truth/gmaps_trips.csv` chỉ có 2 dòng và không có ảnh đi kèm. Số liệu Google duy nhất có kiểm chứng là đợt audit 30/11 (`audit_2026-11-30/GMAPS_COMPARISON.md`): 56 cặp so được, xe hơi, chế độ "đi ngay", MAPE 23.07% (trung vị sai số 17.7%), chia theo dải cự ly chứ không theo trục đường hay khung giờ (07:45/12:15/17:45 đều 0 cặp). Hai lựa chọn: (a) thay bảng 7 trục bằng bảng theo dải cự ly của audit và ghi rõ là xe hơi, đi ngay; (b) giữ bảng nhưng ghi "chưa thu thập" và chuyển sang 5.3. Không nên điền số giả vào bảng 7 trục.

## 5. Giữ nguyên (đã kiểm và khớp)

Đồ thị 9,654 đỉnh / 21,928 cạnh; 4 ngưỡng H_safe; Φ_water (ngưỡng 0.05 m, hệ số 2.0); C_edge ∈ [0.4, 1]; α ∈ [0.20, 1] với 3 chế độ 0.30/0.60/0.85; tối đa 2 tuyến phụ, Overlap < 70%, ETA ≤ 1.5×; UTide M2/S2/K1/O1, ≥ 30 ngày, khoảng hở ≤ 3 h; công thức H_water; K ≥ 2, 50 m, 300 s, Noisy-OR, τ_conf = 0.80, p_official = 0.99; δ = 15 phút, ∆T = 120 phút, 9 mốc; 5 điểm V_hub.

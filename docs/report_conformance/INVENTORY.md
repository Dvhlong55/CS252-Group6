# Đối chiếu báo cáo cuối kỳ (document.pdf, 30/11/2026) với code — bảng sai khác

Nhánh: `fix/report-conformance` (tách từ `demo_fix` @ 7454c97, đã có α và V_hub).
Cách đọc: mỗi dòng là một khẳng định trong báo cáo → bằng chứng trong code (file:dòng tại 7454c97) → kết luận.
Cột "Hướng xử lý": **CODE** = sửa code cho khớp báo cáo; **BC** = báo cáo sai/không có căn cứ, sửa chữ (xem `REPORT_CORRECTIONS.md`); **OK** = đã khớp.

## A. Ký hiệu chung & hàm chi phí W_eff

| # | Khẳng định trong báo cáo | Bằng chứng | Kết luận | Hướng xử lý |
|---|---|---|---|---|
| A1 | H_water ≥ H_safe ⇒ W_eff = +∞ | `routing/costs.py:63` (`>=`), `routing/verify.py:39` (`>=`), `routing/browser.js:77` (`>=`) | Lõi định tuyến khớp | OK |
| A2 | Mọi nơi khác dùng cùng ranh giới ≥ (cảnh báo, advisor, UI) | `web/services.py:589,1439,1598,2042,2050,2051,2066,2571,2583,2626,2681,2758,2826,3150,3157,3183`; `server.py:950,1667,1679,1713,1737,1793,1832,2709`; `alerts/proximity.py:107`; `flood_predictor/safety_buffer.py:527,742,751`; `build_ui.py:2789,4107` đều dùng `>` | Lệch: độ sâu đúng bằng H_safe bị coi là "đi được" | CODE |
| A3 | C_edge(t) ∈ [0.4, 1.0] theo khung giờ | `routing/config.py:47` Gaussian, `min_speed_factor: 0.4` (`routing_config.yaml:15`) | Khớp | OK |
| A4 | C_queue(t) ∈ [0.4, 1.0], hệ số riêng cho nút giao, T_signal = D_base[v] / C_queue(t_arr) | `routing/costs.py:95-112` dùng hằng `signal_cf = congestion_multiplier = 1.2` (`routing_config.yaml:10`), không phụ thuộc giờ | Lệch: không có C_queue(t) | CODE |
| A5 | α ∈ [0.20, 1], W_eff = α·T + (1−α)·RiskPenalty, 3 chế độ 0.30/0.60/0.85 | `routing/costs.py:226-268`, `routing/api.py:279-281` | Có trong thư viện | OK |
| A6 | Người dùng chọn α "trên giao diện" hoặc qua câu tự nhiên | Không endpoint nào nhận `alpha`: `web/app.py:733` (/api/v1/route), `web/app.py:1312` (/api/route), `services.plan_route_for_mode` / `plan_integrated_route` không truyền alpha; UI không có lựa chọn chế độ | Lệch | CODE |
| A7 | Bất biến I1 trên mô hình | `verify.py:110-115` kiểm tra lại từng cạnh | Khớp | OK |

## B. Mục 2.1 – Đầu vào/đầu ra

| # | Khẳng định | Bằng chứng | Kết luận | Hướng |
|---|---|---|---|---|
| B1 | Đồ thị 9,654 đỉnh, 21,928 cạnh | `data/graphs/binh_thanh.meta.json` (nodes 9654, edges 21928) | Khớp | OK |
| B2 | vehicle_class → H_safe {0.20, 0.25 (sedan), 0.30 (xe số), 0.50 (SUV)} | Định tuyến khớp (`routing_config.yaml:3-6`); nhưng bộ phân tích câu `hazard_parser/query_parser.py:18-23` dùng MANUAL_MOTO 0.25, SEDAN 0.30, SUV_PICKUP 0.45 và tên lớp khác enum định tuyến | Lệch ở M1 | CODE |
| B3 | JSON truy vấn {origin, destination, departure_time, vehicle_class, alpha} | `query_parser.py:322-331` trả `vehicle` (không có `vehicle_class`) | Lệch tên trường | CODE |
| B4 | Đầu ra 1: status ∈ {OK, DEGRADED_DATA, NO_SAFE_ROUTE} + `reason_codes` | `routing/types.py:46-50` có status, `RouteResult` (`types.py:95-117`) không có `reason_codes` | Lệch | CODE |
| B5 | Đầu ra 2: bóc tách T_transit + T_signal, H_max, dải màu theo 3 chế độ α | breakdown có (`types.py:54-59`), `max_depth_m` có; không có trường chế độ α / dải màu | Lệch một phần | CODE |
| B6 | Đầu ra 3: ≤ 2 tuyến phụ, Overlap < 70%, ETA ≤ 1.5×, ∆Distance, ∆ETA | `routing/alternatives.py:54-117`, config `alternatives` | Khớp | OK |
| B7 | Đầu ra 4: DepartureSlot (t0, t_arrival, ETA, n_flood), 9 mốc δ=15' trong 2 giờ; MultiModalRoute 2 chặng | API advisor (`services.py:1889`, `2977`) không có t_arrival/n_flood, cho phép 15–240' và bước 5–60'; `plan_departures`/`plan_multimodal` không được endpoint nào gọi | Lệch | CODE |
| B8 | Đầu ra 5: AlertPayload {level, channels, distance_m, time_to_hazard_s, message} | `alerts/proximity.py:35-50` dùng `modalities`, `message_vi`, không có `to_dict` theo lược đồ | Lệch tên trường | CODE |

## C. Mục 2.3 & Mục 5 – số liệu

Nguồn có thể tái lập trong repo: `docs/routing/evidence/scenario_summary.csv` (seed 42, 100 chuyến/kịch bản, T-base), `docs/routing/evidence/algorithm_summary.csv`, `performance_summary.csv`.

| # | Báo cáo ghi | Bằng chứng | Kết luận | Hướng |
|---|---|---|---|---|
| C1 | MAPE V3 (S2) = 11.59% | scenario_summary S2/T-base/V3 = **11.75%** (85 chuyến hoàn thành) | Số cũ | BC |
| C2 | MAPE V1 = 52.88%, V2 46–53% | S2 V1 = **53.28%**, V2 = **45.89%** (dải V2 qua 3 chế độ sự thật: 45.89–53.16) | Số cũ | BC |
| C3 | Vi phạm H_safe V1 67%, V2 56% | `critical_trips` S2 V1 = **64**, V2 = **52** /100 | Số cũ | BC |
| C4 | S3: ~9% NO_SAFE_ROUTE, ~91% hoàn thành | S3/T-base/V3: 76 OK, **24 NO_SAFE_ROUTE** (S2 V3: 15) | Sai | BC |
| C5 | p50/p95 19.69 / 16.01 / 12.76 / 28.45 ms; 5,011 / 3,760 đỉnh | Khớp bảng I1→I4 trên slide tuần 10 (`presentation/Week10/main.tex:445-447`), nhưng bảng benchmark đang lưu (`algorithm_summary.csv`) là 32.29 / 25.04 / 22.25 ms p50, p95 46.86 ms, 5,083.78 / 3,830.44 đỉnh | Không tái lập được từ evidence hiện có | BC (đo lại, xem REPORT_CORRECTIONS) |
| C6 | KPI p95 < 50 ms đạt | `performance_summary.csv`: V3 p95 = **51.03 ms** (200 cặp, kèm tuyến phụ) | Chưa đạt ở cấu hình đầy đủ | BC |
| C7 | Bảng Google Maps 7 trục, mục 5.2A còn "[...]" | `data/gmaps_ground_truth/gmaps_trips.csv` chỉ 2 dòng; audit 30/11 có 56 cặp so được, MAPE 23.07% (xe hơi, "đi ngay", theo dải cự ly, không theo trục/khung giờ) | Không đủ dữ liệu cho bảng như thiết kế | BC |
| C8 | Mục 5.1/5.2B còn "[Điền …]" | — | Chỗ trống | BC (điền bằng số đo mới) |

## D. Từng quyết định thiết kế

| QĐ | Khẳng định | Bằng chứng | Kết luận | Hướng |
|---|---|---|---|---|
| 1 | TD-A*, h(u) = α·d_hav/V_max, đánh giá tại t_arr | `routing/search.py:86-101` (heuristic_scale = α), `api.py:290` | Khớp | OK |
| 2 | Bảng băm D_base[v] theo node_id, tính một lần khi nạp đồ thị, tra O(1) | Không có bảng D_base; `costs.signal_delay_s` (`costs.py:95-112`) tính R²/2C ở mỗi lần relax từ thuộc tính cạnh; `optimized.compile_snapshot` chỉ dùng trong benchmark (`benchmarks/routing/run_benchmarks.py:462`), `plan_route` không dùng | Lệch | CODE |
| 3A/3B | Tách H_safe khỏi H_water; 4 hằng số | `routing_config.yaml:2-6`, `types.Vehicle` | Khớp (trừ B2) | OK |
| 3C | Cắt cứng, bỏ qua không đẩy +∞ | `search.py:172-173` | Khớp | OK |
| 4 | Penalty-method, k = 2, verify_route | `alternatives.py` | Khớp | OK |
| 4 | Cảnh báo theo tuyến quen thuộc lưu local, opt-in | UI chỉ lưu "địa điểm gần đây" (`build_ui.py:1686-1739`), không có đăng ký cảnh báo đẩy theo tuyến | Chưa làm | BC (ghi là hướng phát triển) |
| 5 | 3 chế độ, RiskPenalty = 0 khi H < 0.05 | `costs.py:230-245` | Khớp thư viện; chưa nối UI (A6) | CODE (A6) |
| 6 | T_travel = T_transit + T_signal(v, t + T_transit) | `costs.py:183` cộng tín hiệu nhưng không phụ thuộc thời điểm đến nút | Lệch theo A4 | CODE |
| 7A | Φ_water từng khúc, hệ số 2.0, ngưỡng 0.05 | `costs.py:56-72` | Khớp | OK |
| 7B | V_real = V_base·C_edge/Φ | `costs.py:170-178` | Khớp | OK |
| 8 | T_signal = R²/(2(R+G)) · 1/C_queue(t_arr); peak ×2.5 | Hằng 1.2 (A4); `signals/webster.py:33-41` có bảng giờ 1.00–1.50 nhưng router không đọc | Lệch; ×2.5 là giả định chưa hiệu chuẩn | CODE + BC |
| 9 | UTide 4 sóng M2, S2, K1, O1, ≥ 30 ngày, khoảng hở ≤ 3 h | `flood_predictor/harmonic_tide.py:22,29,30` | Khớp | OK |
| 10 | H = I·max(0, H_tide + offset − z) + max(0, R − C_drain·∆t)·ratio/1000 | `flood_predictor/water_depth.py:470-472` khớp; code còn có C_drain phụ thuộc triều và mô hình ứ đọng/rút (`water_depth.py:144-260`) | Code làm nhiều hơn báo cáo nói | BC (báo cáo nói "chưa mô hình hóa" là sai) |
| 11 | Thiếu dữ liệu ⇒ DEGRADED_DATA + reason_codes, không coi là khô | M5 có `reason_codes` (`water_depth.py:474-477`) nhưng `services.plan_route_for_mode` luôn tạo `SnapshotOverlay(..., False)` (`services.py:1440`, `2627`) kể cả khi `weather_meta` = UNAVAILABLE/STALE ⇒ trả OK với H = 0 (fail-open) | Lệch nghiêm trọng | CODE |
| 12 | tunnel ∨ layer<0; loại building_passage, culvert; chỉ cảnh báo khi mưa lớn | `underpass/graph_source.py:60-76` gán cả building_passage và culvert là cảnh báo; cảnh báo luôn hiện, không phụ thuộc mưa | Lệch | CODE |
| 13 | Overlay snapshot copy-on-write + hoán đổi tham chiếu nguyên tử; chỉ dọn theo TTL khi dữ liệu OK; H = max(H_model, H_overlay) | `hazard_parser/delta_overlay.py:166-175` ghi đè tại chỗ dưới khóa; `delta_overlay.py:299` hết TTL là xóa kể cả khi đang "safety hold"/thiếu dữ liệu; hợp nhất max có ở `services.py` | Lệch 2/3 ý | CODE |
| 14 | Cụm K ≥ 2 từ tài khoản phân biệt, d ≤ 50 m, ∆t ≤ 300 s, Noisy-OR, chỉ ghi khi P ≥ τ_conf = 0.80; chính thống 0.99 | `crowd_consensus/filter.py:185` mặc định không bắt buộc tài khoản phân biệt; `filter.py:242` xác nhận chỉ theo số lượng, không so τ_conf; `web/app.py:1470,1533` truyền `require_distinct_reporters=False` ở luồng prod | Lệch | CODE |
| 15 | INFO < 0.05 m; WARNING 0.05 ≤ H < H_safe; CRITICAL H ≥ H_safe hoặc CLOSED; kích hoạt theo τ_arr hoặc d_rem ≤ 100 m | `proximity.py:107` dùng `>`; `proximity.py:180,206` chỉ xét cự ly 100 m, không có ngưỡng thời gian; tên trường (B8) | Lệch | CODE |
| 16 | LLM (JSON mime) + Regex fallback + Guardrails; α ∈ [0.20, 1] | `query_parser.py:303-304` `_try_llm_parse` luôn trả None (không có LLM cho truy vấn tuyến); `query_parser.py:207-213` kẹp α vào [0, 1]; mặc định 0.5 (`:16`); ánh xạ ngược nghĩa: "né ngập" → 0.95, "nhanh nhất" → 0.20 (`:406-432`) trong khi QĐ5 định nghĩa α lớn = ưu tiên thời gian | Lệch nghiêm trọng | CODE |
| 16 | Lược đồ tin sự cố {street_name, estimated_depth_cm, severity, source_type} | `hazard_parser/models.py:164-181` có `depth_m`, không có `estimated_depth_cm`, `source_type` | Lệch tên trường | CODE |
| 17 | Quét 9 mốc (k = 0..8, δ = 15', ∆T = 120'), xuất t_arrival, ETA, số điểm ngập; chọn đến sớm nhất hoặc lăn bánh ngắn nhất | `routing/departures.py` đúng nhưng không được gọi; API advisor (`services.py:1889-2096`, `2977-3213`) cho 15–240' và bước 5–60', xếp hạng theo ETA trong xe, không có t_arrival/n_flood; bộ dự phòng trong UI dùng 6 mốc 0–90' (`build_ui.py:4003`) | Lệch | CODE |
| 18 | Khi NO_SAFE_ROUTE: thử mọi V_hub, chặng 1 theo H_safe người dùng, chặng 2 xe gầm cao, tổng chi phí nhỏ nhất | `routing/multimodal.py` đúng nhưng không endpoint/UI nào gọi | Lệch | CODE |
| 18 | Point of No Return: t_qua ≥ t_vượt − t_buffer | `safety_buffer.py` có buffer, nhưng ngưỡng "vượt" dùng `>` (A2) | Lệch ranh giới | CODE |
| 18 | "~9% bị cô lập trong S3" | C4 | Sai số liệu | BC |

## E. Nội dung chỉ có thể sửa ở báo cáo

Xem `REPORT_CORRECTIONS.md` (số liệu C1–C8, QĐ8 ×2.5 là giả định, QĐ10 mô tả thiếu, QĐ4 tuyến quen thuộc, Google Maps, phân công).

## F. Trạng thái sau khi sửa (nhánh `fix/report-conformance`)

Mọi dòng "CODE" ở trên đã được sửa, mỗi QĐ có test riêng:
`tests/routing/test_report_conformance_core.py` (QĐ2, 5, 6, 8, 11) và
`tests/test_suite/test_report_conformance_modules.py` (QĐ5, 11–18, API).

Phát hiện thêm trong lúc sửa (cũng đã sửa):
- API `/api/route` và `/api/v1/route` chỉ xin **1** tuyến phụ (`k_alternatives=int(want_alt)`), báo cáo nói tối đa 2. Nay là 2 và trả mảng `alternatives`.
- Advisor gắn nhãn "DANGER_FLOOD" cho cả mốc có tuyến đã kiểm chứng an toàn (I1). Nay tuyến đã kiểm chứng chỉ là SAFE hoặc REROUTED.
- `build_ui.py` cũ hơn `smartroute_demo.html` đang chạy (thiếu nút đổi chiều, đăng nhập…): build lại sẽ mất tính năng. Vì vậy các sửa UI được vá thẳng vào `smartroute_demo.html` **và** vào `build_ui.py` cho đồng bộ. Cần đồng bộ lại `build_ui.py` với HTML trước lần build sau.
- `server.py` (máy chủ cũ, Railway không dùng) chỉ được sửa ranh giới ≥; chưa có α/V_hub.

Ngoài phạm vi báo cáo, chưa sửa (audit 30/11): `race` (mất bản ghi khi 2 luồng cùng ghi hàng đợi xe chưa có trong danh mục), `proof` (seg_39 không snap được), `datum` (mốc Phú An chưa xác nhận là Hòn Dấu).

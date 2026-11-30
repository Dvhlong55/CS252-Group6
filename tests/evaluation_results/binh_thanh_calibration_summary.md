# Kết quả hiệu chỉnh độ sâu ngập quận Bình Thạnh (B0 v3 → B1 v4)

Báo cáo tóm tắt kết quả thực thi đầy đủ 4 bước trong [ke_hoach_hieu_chinh_do_ngap_binh_thanh.md](../../docs/architecture/ke_hoach_hieu_chinh_do_ngap_binh_thanh.md).

## 1. Dữ liệu mốc & phép đo 15 phút (Bước 1)

- **Mốc B0 (v3, `burst_factor = 4.0`)**: lưu nguyên trạng tại [`binh_thanh_b0_baseline.json`](binh_thanh_b0_baseline.json) và chuỗi 15 phút tại [`binh_thanh_b0_15min.json`](binh_thanh_b0_15min.json).
- **Nhãn quan sát đã chuẩn hóa** trong [`binh_thanh_storm_inputs.json`](binh_thanh_storm_inputs.json): bổ sung `event_id`, `infrastructure_era` (`pre_2021_upgrade` / `current`), `spatial_precision`, `evidence_tier`, khoảng độ sâu `[depth_min_cm, depth_max_cm]` và **cặp nhãn The Manor (20/5/2020)**:
  - `bt_20200520_nhc_manor_midday`: 20–30 cm lúc trưa (11–13 giờ, đoạn ~300 m bán kính 180 m quanh node OSM 3166144992, hạ tầng trước nâng cấp 2021).
  - `bt_20200520_nhc_manor_dry_14h`: 0 cm lúc 14 giờ (xác nhận đường đã khô).
- **Gộp hai chiều mặt đường**: [`replay_binh_thanh_storms.py`](../benchmark/replay_binh_thanh_storms.py) gộp các cạnh có cùng hình học vô hướng thành một quan sát vật lý (ví dụ Nguyễn Gia Trí: 34 → 18 đoạn; Nơ Trang Long: 195 → 106 đoạn; Bình Quới: 204 → 107 đoạn).

## 2. Kết quả thí nghiệm tách từng đầu vào (Bước 2)

Tất cả số liệu chi tiết được lưu trong [`binh_thanh_calibration_experiments.json`](binh_thanh_calibration_experiments.json) (sinh lại bằng `python -X utf8 tests/benchmark/calibrate_binh_thanh_depth.py`).

### 2.1. Đầu vào mưa (nguyên nhân chính gây bỏ sót)

| Cấu hình mưa (`open-meteo`) | Sai số trạm đo MAE (5 trận, mm) | Tổng mưa 25/11/2018 (trạm 364,5 mm) | Tổng mưa 10/9/2026 IFS (trạm 137 mm) | B0 sai số trung vị (cm) | B1 sai số trung vị (cm) | Tỷ lệ phát hiện ngập B1 (max ≥ 5 cm) |
|---|---:|---:|---:|---:|---:|---:|
| Mưa lưới gốc (1×) | 147,7 | 111,5 | 40,2 | 21,67 | 21,67 | 33,3% |
| Tuyến tính 3× | 93,7 | 334,5 | 120,6 | 21,67 | 21,21 | 38,9% |
| `smooth_convective` (`burst=2,0`, tối đa 4×) | 90,3 | 360,1 | 132,1 | 21,67 | 20,24 | 38,9% |
| `smooth_convective` (`burst=2,5`, tối đa 5×) | 100,0 | 428,7 | 158,0 | 21,67 | 19,03 | 44,4% |
| **`smooth_convective` (`burst=3,0`, tối đa 6×)** | **112,0** | **497,2** | **183,9** | 21,67 | **17,93** | **61,1%** |
| Hiện tại v3 (`burst=4,0`, tối đa 8×) | 135,2 | 634,3 | 226,8 | 21,67 | 18,89 | 61,1% |

- **Nguyên nhân bỏ sót ca Ung Văn Khiêm (10/9/2026) và The Manor (20/5/2020):**
  - `2026-09-10_best_match` chỉ ghi 10,8 mm (so với trạm Thanh Đa ~137 mm); `2020-05-20_ecmwf_ifs` chỉ ghi 3,5 mm trong 11–14 giờ; `2020-08-06_ecmwf_ifs` chỉ ghi 3,9 mm (trạm 199,5 mm). Không thể sửa các ca mất mưa lưới chỉ bằng tham số thủy văn; cần nguồn mưa trạm/radar/nowcasting.
  - Ngược lại, `2026-09-10_IFS 00 UTC` (bản dự báo phát lúc 07 giờ sáng, trước ngập 10 tiếng) **có dự báo mưa lớn lúc 15–16 giờ** (18,6 + 9,0 mm gốc). B0 bỏ sót hoàn toàn (0 cm lúc 17–20 giờ) vì quên nước đọng sau 1 giờ, trong khi **B1 giữ nước đọng và tái hiện đúng ngập giờ tan tầm**.
  - Kiểm tra trạm Thanh Đa 8/10/2024 (116 mm/1 giờ) trên Nguyễn Gia Trí (18 đoạn vật lý): B0 cho trung vị 20,82 cm, p90 42,94 cm, cực đại 47,57 cm.

### 2.2. Đầu vào triều & cập nhật số đọc trạm Phú An

- **Bình Quới 30/9/2026 (107 đoạn vật lý, offset +0,89 m):**
  - Triều điều hòa lúc 19 giờ = `1,299 m` → cực đại `4,93 cm` (0 đoạn ≥ 5 cm; 19:30 đạt `1,348 m` → `9,77 cm`).
  - Thay bằng đỉnh Phú An công bố `1,56 m` (chênh `+0,261 m`) → cực đại `31,00 cm` (31 đoạn vật lý ≥ 5 cm).
  - Nếu có số đọc trước đó 6 giờ phản ánh độ lệch `+0,261 m`, `with_tide_residual_anchor(decay=18h)` đưa mực triều 19 giờ lên `1,486 m` → cực đại `23,61 cm` (27 đoạn ≥ 5 cm).
- **Đối chiếu hồi cứu với bản tin Phú An.** Mỗi lần dự báo giả lập dùng số đọc đã công bố ít nhất một giờ trước mốc cần kiểm tra. Sai số trước và sau khi neo được tính trên cùng các thời điểm. Phép thử dùng mô hình triều hiệu chỉnh sau các trận. Số đọc, giờ phát hành và nguồn nằm trong [bảng cực trị Phú An](../fixtures/binh_thanh_phu_an_extrema.csv).
  - Năm 2022 có 25 cực trị sau thời điểm kết thúc hiệu chỉnh. Trên 12 đỉnh triều, MAE gốc là 13,33 cm. Neo theo đỉnh cùng pha gần nhất cho MAE 12,57 cm với thời gian suy giảm 18 giờ và 12,27 cm với 24 giờ.
  - Trong 12 cực trị cuối tháng 10 và đầu tháng 11/2026, chỉ 6 mốc có số đọc trước đó đã công bố kịp, gồm 3 đỉnh triều. Trên 3 đỉnh này, MAE gốc là 14,68 cm, sau khi neo cùng pha là 14,45 cm (18 giờ) và 14,39 cm (24 giờ). Số đỉnh có thể so sánh còn ít để chọn quy tắc vận hành.

### 2.3. Nước đọng B0 vs B1 và kiểm tra rút nước tại The Manor

- Chạy B1 (bước 15 phút, khởi động 3 giờ) so với B1 dùng toàn bộ lịch sử mưa có sẵn: hai chế độ cho kết quả trùng khớp trên 10/12 lượt, chỉ khác mạnh ở trận mưa bão kéo dài 25/11/2018 (v3 `burst=4,0`: B1-3h cực đại 160,1 cm; B1-full lên tới 240,1 cm do mưa nhân 8× tích lũy suốt ngày).
- **Bài kiểm tra rút nước The Manor (20/5/2020 — kịch bản giả định 80 mm mưa trong khoảng 11–12 giờ, kiểm tra lúc 12 giờ và 14 giờ):**
  - Lúc 12 giờ: trung vị `18,43 cm`, cực đại `28,09 cm`. Cực đại nằm trong dải quan sát 20–30 cm, còn trung vị thấp hơn cận dưới 1,57 cm.
  - Lúc 14 giờ (sau khi tạnh mưa 2 giờ, triều dâng lên `1,367 m`):
    - `recession_scale = 0,25`: còn `14,07 / 21,43 cm` (**thất bại** nhãn khô 14 giờ).
    - `recession_scale = 0,50`: còn `9,70 / 14,78 cm` (**thất bại** nhãn khô 14 giờ).
    - `recession_scale = 0,75`: còn `5,33 / 8,12 cm` (**thất bại** ngưỡng < 5 cm).
    - **`recession_scale = 1,00`**: còn **`0,96 / 1,47 cm`** (thấp hơn ngưỡng 5 cm trên toàn đoạn khảo sát).

## 3. Hiệu chỉnh tối thiểu & đánh giá chéo bỏ từng trận (Bước 3 & 4)

| Mô hình | Sai số trung bình theo trận — trung vị (cm) | Sai số — p90 (cm) | Sai số — cực đại (cm) | Tập sản phẩm mưa dự báo — trung vị (cm) | Phát hiện ngập (9 trận, max ≥ 5 cm) | Bỏ sót (< 5 cm ở ≥ 20 cm) | Báo ngập nhầm (≥ 5 cm ở khô) | 10/9 IFS Ung Văn Khiêm (cm, thực ~25) | 25/11/2018 NHC (med/max cm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `B0_baseline` (v3, `burst=4,0`) | 21,67 | 21,67 | 21,67 | 25,00 | 55,6% | 4 | 0 | 0,0 / 0,0 | 43,0 / 104,0 |
| `B1_default_rec1.0` (`burst=4,0`) | 18,89 | 21,70 | 29,33 | 16,67 | 61,1% | 3 | 0 | 33,3 / 96,0 | 74,6 / 160,1 |
| **`B1_rec1.0_burst3.0` (v4 — ĐÃ CHỌN)** | **17,93** | **18,96** | **24,09** | **13,79** | **61,1%** | **3** | **0** | **22,4 / 64,6** | **59,2 / 122,3** |
| `B1_rec0.50_burst3.0` | 17,51 | 19,59 | 25,29 | 12,54 | 61,1% | 3 | 0* | 24,9 / 71,8 | 59,2 / 122,3 |
| `B1_rec1.0_scale0.75` (`burst=4,0`) | 17,50 | 19,61 | 25,33 | 12,51 | 61,1% | 3 | 0 | 25,0 / 72,0 | 60,6 / 125,2 |

*\*Ghi chú: `recession_scale ≤ 0,75` không phát sinh báo nhầm trên chuỗi Open-Meteo ngày 20/5/2020 chỉ vì Open-Meteo bị mất mưa ngày đó, nhưng thất bại trong kiểm tra rút nước The Manor lúc 14 giờ với kịch bản mưa giả định 80 mm/giờ.*

- **Đánh giá chéo bỏ từng trận (LOEO CV):** trên 3 trận có nhãn độ sâu bằng số, trung bình sai số của cấu hình được chọn riêng trong từng lượt là `19,50 cm` so với mốc B0 `21,67 cm`; riêng tập dữ liệu **sản phẩm mưa dự báo** (`best_match` + `IFS 00 UTC`), `B1_rec1.0_burst3.0` giảm sai số trung vị từ `25,00 cm` xuống `13,79 cm` (Ung Văn Khiêm 10/9/2026 IFS 00 UTC: trung vị `22,42 cm`, p75 `24,93 cm`, sai số trung vị `2,58 cm`).
- **Quyết định triển khai (mô hình đơn giản nhất đạt kết quả tốt):**
  1. Chuyển [`configs/areas/binh_thanh_m2.json`](../../configs/areas/binh_thanh_m2.json) sang `parameter_version = "binh-thanh-b1-phu-an-offset-089-drain-v4"` với `hydrology_mode = "b1_stateful"`, `b1_warmup_hours = 3.0`, `b1_step_minutes = 15`, `b1_recession_scale = 1.0`, và hạ `rain_bias_correction.burst_factor` từ `4.0` xuống `3.0`.
  2. Giữ nguyên `drainage_capacity_mm_h = 27.5`, `use_edge_runoff_ratio = true`, và `tide_to_road_offset_m = 0.89`.
  3. Truyền đồng bộ `b1_recession_scale` (cùng `b1_warmup_hours`, `b1_step_minutes`) qua cả nhánh dự báo từng đoạn (`evaluate_compiled_edge`) lẫn nhánh tính hàng loạt vector hóa (`evaluate_all_depths_vectorized`, `predict_edges_at`, `build_forecast_overlay`, `FloodHazardOverlay`), đồng thời tối ưu bộ nhớ đệm và tính toán theo lô cho B1 (`forcing_history_steps_many` và giải nén `drainage_model` ngoài vòng lặp trong `simulate_ponding_state`) cho phép kiểm tra ngưỡng 250 ms trong bài test cảnh báo trên một tuyến Bình Thạnh.

## Chạy lại các kết quả

Chạy từ thư mục gốc. Lệnh đầu in bản tóm tắt B0 v3. Ba lệnh tiếp theo tạo lại tệp độ sâu theo đoạn đường; lệnh cuối chạy các thí nghiệm và đánh giá chéo.

```powershell
python -X utf8 tests/benchmark/replay_binh_thanh_storms.py
python -X utf8 tests/benchmark/replay_binh_thanh_storms.py --mode b0 --rain-profile v3 --export-15min tests/evaluation_results/binh_thanh_b0_15min.json
python -X utf8 tests/benchmark/replay_binh_thanh_storms.py --mode b1 --rain-profile v3 --export-15min tests/evaluation_results/binh_thanh_b1_15min.json
python -X utf8 tests/benchmark/replay_binh_thanh_storms.py --mode b1 --rain-profile v4 --export-15min tests/evaluation_results/binh_thanh_b1_v4_15min.json
python -X utf8 tests/benchmark/calibrate_binh_thanh_depth.py
```

Các bảng trên dùng 9 ngày lịch sử, gồm 3 trận có nhãn độ sâu định lượng. Sai số được tính so với dải độ sâu ghi nhận trong cửa sổ quan sát. Bộ [20 ngày bổ sung](binh_thanh_storm_extension.json) và [các điểm ngập DataSuds](binh_thanh_datasuds_observations.geojson) được lưu riêng để đối chiếu về sau. Tệp GeoJSON ghi nguồn, giấy phép và độ chính xác vị trí. Mô hình triều dùng trong toàn bộ bài chạy là bản tái dựng hồi cứu.

# M5 — thiết kế dự báo H_telemetry theo cạnh

Giao diện truy vấn M5 nhận **`edge_id` và thời điểm `t0`**, trả **`H_telemetry(edge_id, t0)` bằng mét**. `EdgeTelemetryEstimator` cấu hình trước nguồn đường M2, cấu hình vùng, nguồn mưa/triều và chế độ lịch sử/dự báo. Tọa độ được ánh xạ sang ID ở module riêng `smartroute.routing.edge_lookup` trước khi gọi M5. Báo cáo hiện trường, TTL đóng đường, ngưỡng xe và chi phí `W_hazard` thuộc các module sau M5.

## Quy tắc thời gian

| Đại lượng | Chính sách ban đầu ở Bình Thạnh |
|---|---|
| Thời điểm phát hành `as_of` | Dự báo chỉ dùng bản mưa có thời gian lưu và bản tin triều có giờ phát hành không muộn hơn `as_of`. Với PDF lưu trữ, dùng giờ phát hành in trên PDF làm đại diện cho lúc khả dụng. |
| Độ xa dự báo `valid_at − as_of` | Nhận từ 0 đến **6 giờ**, gồm đúng mốc 6 giờ. Quá giới hạn trả `FORECAST_HORIZON_EXCEEDED`. Tái dựng lịch sử có chế độ riêng. |
| Tuổi của dữ liệu tại `as_of` | Bản mưa đã lưu tối đa **6 giờ**, bản tin triều tối đa **36 giờ**. Tuổi bản mưa tính từ lúc nhận bản API, không phải giờ khởi tạo mô hình. |
| Cửa sổ tích lũy mưa `Δt` | **1 giờ trước `t0`** làm baseline. `--rain-window-hours 3` hoặc `6` dùng để so sánh. Tổng mưa theo lượng chồng lấn trên các khoảng giờ. Phần giờ lẻ giả định mưa đều trong giờ, thiếu một đoạn thì tổng mưa chưa xác định. |
| Nội suy triều tại `t0` | Dùng đúng giá trị nếu trùng cực trị. Nếu ở giữa, cần hai cực trị khác loại kẹp `t0` trong tối đa **12 giờ**. Với dự báo, hai điểm lấy từ cùng bản tin được chọn. Không ngoại suy. |

6 giờ là giới hạn vận hành thử nghiệm, chưa phải khoảng đã chứng minh tối ưu. M5 giữ bảng xem trước mưa và triều 24 giờ, gắn `within_telemetry_horizon` cho từng giờ để người dùng phân biệt dữ liệu nguồn và phạm vi mà M5 chấp nhận tính độ sâu dự báo. Các tham số nằm trong cấu hình vùng.

Ví dụ, phát hành lúc 08:00 và tính cho 13:00 có độ xa dự báo 5 giờ. Với `Δt=1h`, mô hình dùng mưa từ 12:00 đến 13:00 và mực triều tại 13:00. Open-Meteo gắn tổng mưa của một giờ vào mốc cuối giờ. [Forecast API, định nghĩa biến theo giờ](https://open-meteo.com/en/docs#hourly-parameter-definition)

## Công thức và luồng xử lý

Mỗi cạnh có thể đi qua nhiều ô mưa. Với phần cạnh `p` trong ô `z`, M5 tính

```text
H_tide(p,t0)      = I_basin(e) × max(0, H_PhuAn(t0) + offset − elevation(e))
H_rain(p,t0)      = max(0, P_z(t0 − Δt, t0] − C_drain(p) × Δt) / 1000
H_telemetry(e,t0) = max_p (H_tide(p,t0) + H_rain(p,t0))
```

`P_z` là lượng mưa tính bằng mm, `C_drain` bằng mm/h và `Δt` bằng giờ. Chỉ trả độ sâu toàn cạnh khi toàn bộ phần cạnh trong ranh giới và đủ dữ liệu. Hai thành phần trả về thuộc cùng phần cạnh có tổng lớn nhất. Nếu nhiều phần bằng nhau, giữ phần đầu tiên theo thứ tự mapping ổn định.

Tái dựng lịch sử dùng mưa Open-Meteo Archive tại điểm đại diện từng ô và các cực trị Phú An thực đo. Dự báo dùng bản mưa đã lưu tại một điểm đại diện cho vùng và bản tin Phú An phát hành trước `as_of`. Mưa của ngày quá khứ không được dùng giả làm bản dự báo lúc đó. Khi cần backtest, có thể dùng bản dự báo đã lưu hoặc bản chạy có thời gian khả dụng được kiểm chứng. Giờ khởi tạo trong Single Runs khác giờ bản dự báo có thể tải. [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api)

Trong cấu hình thử nghiệm hiện tại, FABDEM là cao độ địa hình ước tính, offset Phú An → EGM2008 là **+0,89 m** xấp xỉ, khả năng thoát nước mặc định 0 mm/h và mặt nạ liên thông triều mặc định bật. Vì vậy kết quả có trạng thái `UNCALIBRATED`. `--require-matching-tide-datum` tắt kịch bản offset. Cạnh thiếu cao độ, thiếu mưa, thiếu triều cần dùng, cắt ranh giới hoặc vượt giới hạn dự báo trả `null` cùng lý do. `0.0` là kết quả mô hình khi đủ dữ liệu.

## Giao diện

`EdgeLookup.nearest(latitude, longitude)` trả cạnh gần nhất theo hình học đường, ID chuẩn `u:v:key`, phiên bản graph và khoảng cách tính bằng mét. Giới hạn mặc định là 300 m; vượt giới hạn thì báo lỗi. Nếu nhiều cạnh cùng khoảng cách, chọn ID nhỏ nhất theo thứ tự số và trả cả `candidate_edge_ids`; tọa độ đơn lẻ không chứng minh chiều đi hoặc tầng đường. Dùng cùng graph đã bổ sung cao độ với `M2RoadProvider`, và ghép bằng `graph_version + edge_id`.

```python
# m5 đã được cấu hình một lần với RoadProvider, config và nguồn mưa/triều.
h_telemetry_m = m5.h_telemetry(edge_id, t0)
details = m5.estimate(edge_id, t0)
```

Hai phương thức thuộc [`EdgeTelemetryEstimator`](../../src/flood_predictor/telemetry.py). `t0` là ISO 8601 có múi giờ hoặc `datetime` có múi giờ, được chuẩn hóa UTC và giữ nguyên phút/giây trong `valid_at`; không làm tròn về giờ. `.h_telemetry(...)` trả số hoặc `None` khi thiếu dữ liệu, còn `.estimate(...)` trả bản ghi với trạng thái/lý do. ID không có trong bộ đường báo lỗi. Chế độ dự báo vẫn cần cấu hình `run_issued_at` (`as_of`) để giới hạn dữ liệu được phép dùng. Xem [ví dụ khởi tạo](../../src/flood_predictor/AREA_GUIDE.md).

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --mode forecast --rain-source open-meteo --edge-id "<u:v:key>" --as-of "<ISO có múi giờ>" --t0 "<ISO có múi giờ>" --phu-an-csv "<phu_an_forecast.csv>" --rain-forecast "<bản mưa JSON đã lưu>"
```

Thêm `--edge-id` để trả JSON trực tiếp và không xuất snapshot toàn vùng. `--t0`, `--at` và `--valid-at` là các tên tương đương cho thời điểm cần tính. Trong Python, `run_area(..., edge_id=... )["telemetry"]` vẫn trả cùng bản ghi. Các trường chính gồm `edge_id`, `graph_version`, `valid_at`, `as_of` với dự báo, `h_telemetry_m`, `tidal_depth_m`, `rain_ponding_m`, `governing_zone_id`, `rain_window_hours`, `data_status`, `reason_codes` và thông tin về giới hạn dự báo. `h_water_m` giữ làm tên tương thích cho các snapshot và bản đồ cũ. Chế độ truy vấn trực tiếp trả mã 2 nếu không có độ sâu.

Với nhiều cạnh tại cùng thời điểm, xuất một snapshot rồi tra theo `snapshot_path + edge_id`. Khi truyền thêm `t0` cho `lookup_edge_depth(...)` hoặc `--t0` cùng `--snapshot`, hệ thống kiểm thời điểm đó khớp `valid_at` của snapshot sau chuẩn hóa UTC; không dùng snapshot cũ để trả lời thời điểm khác. Snapshot dự báo và kịch bản offset giữ `routing_ready=false`.

## Kiểm chứng để chọn cửa sổ và độ xa dự báo

1. Kiểm tra biên 6 giờ, bản mưa/bản tin quá cũ, phiên bản phát hành sau `as_of`, giờ lẻ, khe trống triều, dữ liệu thiếu và cạnh cắt ranh giới.
2. Chạy song song `Δt=1/3/6h` trên cùng tập đợt mưa/triều. So độ nhạy bằng cùng tham số đầu vào. Để chọn cấu hình chính thức, cần hiệu chỉnh tham số thoát nước cùng cửa sổ mưa vì mô hình hiện không giữ trạng thái nước tồn đọng giữa các lần gọi.
3. Dùng nhãn ngập độc lập có giờ và vị trí, giữ nguyên cả đợt trong một tập. So sai số độ sâu, bỏ sót/cảnh báo nhầm và độ phủ dữ liệu giữa các nhóm độ xa dự báo 0–2h, trên 2–4h, trên 4–6h. Chỉ mở rộng phạm vi sau khi nhóm giờ xa hơn đạt tiêu chí nghiệm thu. Một ngày tái dựng lịch sử chỉ kiểm tra công thức và độ nhạy, chưa đánh giá được sai số theo độ xa dự báo.

Đã kiểm tra độ nhạy trên toàn Bình Thạnh ngày 01/10/2026. Ở các mốc 06:00, 16:00 và 20:00, ba cửa sổ 1/3/6 giờ đều cho cùng số cạnh đạt từ 5 cm tại từng mốc (lần lượt 1.313, 88, 1.248), dù lượng mưa tích lũy thay đổi. Ví dụ lúc 20:00, giá trị lớn nhất trong các ô tăng từ 0,5 mm với cửa sổ 1 giờ lên 8,9 mm với cửa sổ 6 giờ. Phép thử chưa có nhãn ngập độc lập để so độ chính xác giữa ba cửa sổ.

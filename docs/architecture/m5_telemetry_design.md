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

Trong cấu hình thử nghiệm hiện tại (`configs/areas/binh_thanh_m2.json`), FABDEM là cao độ địa hình ước tính, offset Phú An → EGM2008 là **+0,89 m** xấp xỉ, cửa sổ mưa `rain_window_hours = 1` và khả năng thoát nước động $C_{\text{drain}}$ (`drainage_model: tide_rain_regime`) thay đổi theo 3 chế độ thực tế:

| Điều kiện thực tế | $C_{\text{drain}}$ hiệu dụng áp dụng | Ghi chú |
|---|---|---|
| Triều thấp ($H_{\text{PhuAn}} \le 1,32\text{ m}$), mưa thường ($\le 70\text{ mm/h}$) | **`27,5 mm/h`** (dải `25–30 mm/h`) | Cống thông thoáng; đường cao ráo không đọng nước, rút 15–30 phút sau tạnh mưa. |
| Mưa vượt tần suất thiết kế ($> 70\text{–}80\text{ mm/h}$, triều thấp) | Bão hòa tuyến tính xuống **`22,5 mm/h`** (dải `20–25 mm/h`) | Quá tải miệng thu nước; rút trong 30 phút – 1,5 giờ. |
| Mưa lớn kết hợp triều cường ($H_{\text{PhuAn}} > 1,32\text{ m}$) | Giảm mạnh từ **`10,0 mm/h`** (tại `1,32 m`) về **`0,0 mm/h`** (tại $\ge 1,60\text{ m}$ — BĐ III) | Cửa xả bị triều chèn / đóng van ngăn triều; phần trào ngược tính ở số hạng $H_{\text{tide}}$. |

Kết quả vẫn gắn trạng thái `UNCALIBRATED` do chưa hiệu chỉnh theo đo đạc thực địa. `--require-matching-tide-datum` tắt kịch bản offset. Cạnh thiếu cao độ, thiếu mưa, thiếu triều cần dùng, cắt ranh giới hoặc vượt giới hạn dự báo trả `null` cùng lý do. `0.0` là kết quả mô hình khi đủ dữ liệu.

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

## API dự báo tương lai cho Departure-Time Optimization (`FutureFloodForecaster`)

Để đáp ứng yêu cầu tối ưu giờ khởi hành qua nhiều mốc $t_0 \in [t_{\text{now}}, t_{\text{now}} + \Delta T]$ (mục tiêu độ trễ $< 100\text{ ms}$ trên toàn đồ thị Bình Thạnh M2 gồm 21.928 cạnh), module [`src/flood_predictor/future_forecast.py`](../../src/flood_predictor/future_forecast.py) biên dịch sẵn tham số cạnh và nạp trước nguồn mưa + triều theo mốc `as_of` một lần duy nhất. Nhánh `mode="forecast"` của `EdgeTelemetryEstimator` cũng dùng chung engine này để giữ nguyên 100% tương thích ngược.

### Bảng Inputs / Outputs & Data Types (Abstraction — Formal Specification)

| Thành phần | Tên tham số / Trường | Kiểu dữ liệu (Python) | Ý nghĩa & Ràng buộc |
|---|---|---|---|
| **Input** | `area_id` | `str` | Mã khu vực cấu hình (mặc định `"binh_thanh"`, sẵn sàng mở rộng `"hcmc"`, `"thu_duc"`... qua `configs/areas/<area_id>_m2.json`). |
| **Input** | `edge_id` | `str \| tuple[int, int, int]` | Định danh cạnh OSM dạng `"u:v:key"` hoặc `(u, v, key)` của `smartroute.routing`. |
| **Input** | `timestamp` | `datetime \| str \| int \| float` | Thời điểm cần dự báo $t$: `datetime`/ISO 8601 có múi giờ, hoặc Unix epoch giây (UTC). Phải thỏa $t \ge \text{as\_of}$. |
| **Input** | `as_of` | `datetime \| str \| int \| float` | Mốc thời điểm phát hành dự báo ($\le t_{\text{now}}$). |
| **Input** | `horizon_minutes`, `step_minutes` | `int`, `int` | Cửa sổ tối ưu giờ khởi hành (mặc định `120` phút, bước nhảy `15` phút → 9 mốc $t_0$). |
| **Input** | `no_data_policy` | `Literal["ignore", "block"]` | Chính sách khi xuất `ForecastOverlay`: `"ignore"` (mặc định, không chặn cầu/hầm thiếu cao độ) hoặc `"block"` (đánh dấu `CLOSED`). |
| **Output (`EdgeWaterForecast`)** | `h_water_m` | `float \| None` | Độ sâu ngập dự báo tại cạnh (m). `None` = `NO_DATA`, `0.0` = tính ra khô. |
| **Output (`EdgeWaterForecast`)** | `tidal_depth_m`, `rain_ponding_m` | `float \| None` | Thành phần ngập do thủy triều và nước mưa vượt tiêu thoát (m). |
| **Output (`EdgeWaterForecast`)** | `tide_level_m`, `rainfall_mm` | `float \| None` | Mực triều Phú An (m) và lượng mưa tích lũy trong `rain_window_hours` (mm). |
| **Output (`EdgeWaterForecast`)** | `valid_at`, `as_of` | `datetime` (UTC) | Mốc thời gian hợp lệ và mốc phát hành chuẩn hóa UTC. |
| **Output (`EdgeWaterForecast`)** | `forecast_lead_hours` | `float` | Độ xa dự báo $(t - \text{as\_of})$ tính bằng giờ. |
| **Output (`EdgeWaterForecast`)** | `data_status`, `model_status` | `str`, `str` | `"AVAILABLE" \| "NO_DATA"` và `"UNCALIBRATED"` (dự báo thật) hoặc `"SCENARIO"` (kịch bản mưa `rain_series`). |
| **Output (`EdgeWaterForecast`)** | `reason_codes` | `tuple[str, ...]` | Mã lý do tường minh khi `NO_DATA` (`FORECAST_HORIZON_EXCEEDED`, `STALE_RAIN_FORECAST`, `MISSING_ROAD_ELEVATION_M`, `OUTSIDE_AREA`...). |
| **Output (`ForecastOverlayBundle`)** | `overlay` | `smartroute.routing.temporal.ForecastOverlay` | Overlay bậc thang bất biến, truyền trực tiếp vào `plan_route(..., cost_model="V3-TD", overlay=bundle.overlay)`. |

### Ví dụ tích hợp với `smartroute.routing` (Nguyễn Thái Bảo)

```python
from datetime import datetime, timezone
from src.flood_predictor import FutureFloodForecaster
from smartroute.routing import plan_route
from smartroute.routing.types import Vehicle

# 1) Khởi tạo 1 lần theo tham số area_id (mặc định "binh_thanh"; sau này mở rộng toàn TP.HCM
#    chỉ cần truyền area_id="hcmc" sau khi thêm configs/areas/hcmc_m2.json và export M2).
forecaster = FutureFloodForecaster.for_area_live(
    area_id="binh_thanh",
    provider="open-meteo",
    cache_ttl_minutes=30,
    preload_area=True,
)
# Dùng FutureFloodForecaster.for_area("binh_thanh", as_of=..., rain_forecasts=[...]) cho replay offline.
# Khi server chạy lâu, gọi định kỳ để làm mới mưa mà KHÔNG load lại đồ thị:
# forecaster.refresh_rain_forecast(cache_ttl_minutes=30)

# 2) Truy vấn đơn cạnh theo (edge_id, timestamp) hoặc chuỗi 9 mốc trong 2 giờ
depth_m = forecaster.h_water("366367285:366416151:0", "2026-11-26T10:30:00+00:00")
curve = forecaster.predict_window(
    (366367285, 366416151, 0),
    start="2026-11-26T09:00:00+00:00",
    horizon_minutes=120,
    step_minutes=15,
)

# 3) Đóng gói ForecastOverlay cho toàn đồ thị để chạy V3 / V3-TD
bundle = forecaster.build_forecast_overlay(
    start="2026-11-26T09:00:00+00:00",
    horizon_minutes=120,
    step_minutes=15,
)
depart_epoch = datetime(2026, 11, 26, 9, 0, tzinfo=timezone.utc).timestamp()
route = plan_route(
    (10.8016, 106.7115),
    (10.8080, 106.7180),
    depart_epoch,
    Vehicle.SCOOTER_AUTO,
    cost_model="V3-TD",
    overlay=bundle.overlay,
)
```

## Tốc độ dâng nước ($\frac{dH}{dt}$), Safety Buffer & Point of No Return (`safety_buffer.py`)

Để phục vụ trực tiếp bài toán cảnh báo **Point of No Return** của Trần Đức Toàn (`src/smartroute/alerts/`) và kịch bản demo **"Bơm kịch bản mưa đột ngột"** trên bản đồ của Đỗ Viết Hoàng Long, module [`src/flood_predictor/safety_buffer.py`](../../src/flood_predictor/safety_buffer.py) mở rộng `FutureFloodForecaster` với 3 nhóm chức năng hoạt động theo mọi `area_id`:

1. **Tốc độ dâng nước cục bộ $\frac{dH}{dt}$ (`rising_rate` / `compute_rising_rate`):** Sai phân hữu hạn (`forward` mặc định, `central`, `backward`) trên đường cong dự báo thật $H_{\text{water}}(e, t)$ trong cửa sổ $\Delta t$ (mặc định 15 phút), tách rõ thành phần do triều (`tidal_dh_dt_mps`) và do mưa (`rain_dh_dt_mps`), xuất đồng thời `m/s`, `m/h`, `cm/phút` và hướng biến thiên (`RISING | FALLING | STEADY | NO_DATA`).
2. **Thời gian an toàn còn lại (`safety_buffer` / `compute_edge_safety_buffer`):** Tìm thời điểm chính xác $t_{\text{unsafe}}$ mà $H_{\text{water}}(e, \tau) > H_{\text{safe}}$ trong cửa sổ nhìn trước (mặc định 120 phút, bước lấy mẫu 5 phút kết hợp chia đôi **bisection** trên đường cong M5 thực đến sai số $\le 1\text{ giây}$), từ đó tính:
   $$\text{Safety Buffer} = (t_{\text{unsafe}} - t_{\text{entry}}) - T_{\text{cross}}$$
   - `UNSAFE_NOW`: đã vượt $H_{\text{safe}}$ ngay lúc vào cạnh ($H(t) > H_{\text{safe}}$).
   - `CRITICAL` (**Bẫy Point of No Return**): lúc vào vẫn đi được ($H(t) \le H_{\text{safe}}$), nhưng nước dâng vượt $H_{\text{safe}}$ *trước khi xe kịp ra khỏi đoạn trũng* ($\text{Safety Buffer} \le 0$).
   - `WARNING`: qua được nhưng khoảng dự phòng hẹp ($0 < \text{Safety Buffer} \le 300\text{ s}$).
   - `SAFE`: an toàn vượt ngưỡng dự phòng hoặc không vượt $H_{\text{safe}}$ trong toàn cửa sổ.
   - `NO_DATA`: thiếu cao độ/mưa/triều hoặc hành trình vượt giới hạn dự báo (`can_enter_safely = None`, tuyệt đối không giả định khô).
3. **Quét lộ trình Point of No Return (`evaluate_route_safety` / `evaluate_route_result_safety`) & Kịch bản mưa đột ngột (`with_rain_surge`):**
   - Quét các cạnh phía trước theo lịch trình `RouteResult.arrival_times` (hoặc vận tốc xe), xác định đoạn trũng đe dọa đầu tiên và lùi về **ngã tư thoát hiểm cuối cùng (`decision_node_id`, `escape_edge_ids`)** có nhánh rẽ khô ráo khi truyền đồ thị `graph`.
   - `forecaster.with_rain_surge(intensity_mm_h=60.0, start=...)` tạo ngay forecaster kịch bản (`model_status="SCENARIO"`) dùng chung kho 21.928 cạnh đã biên dịch và mô hình triều đã nạp trong **$< 1\text{ ms}$** mà không ảnh hưởng forecaster gốc.

### Bảng Inputs / Outputs & Data Types cho Task 2 (Formal Specification)

| Thành phần | Tên tham số / Trường | Kiểu dữ liệu (Python) | Ý nghĩa & Ràng buộc |
|---|---|---|---|
| **Input** | `edge_id` / `upcoming_edges` | `EdgeIdLike` / `Sequence[EdgeIdLike]` | Cạnh hoặc danh sách cạnh phía trước xe (`"u:v:key"` hoặc `(u, v, key)`). |
| **Input** | `h_safe_m` | `float \| Vehicle \| VehicleProfile` | Ngưỡng ngập tối đa của xe (m, bao gồm biên), tự nhận `.h_safe` / `.h_safe_m`. |
| **Input** | `crossing_time_s` / `speed_mps` | `float \| None` | Thời gian đi hết cạnh (s) hoặc vận tốc xe (m/s) để suy ra từ chiều dài cạnh. |
| **Input** | `arrival_times` | `Sequence[TimestampLike] \| None` | Mốc giờ qua từng nút (nhận trực tiếp `RouteResult.arrival_times`). |
| **Input** | `intensity_mm_h`, `duration_minutes` | `float`, `float` | Cường độ (mm/h) và thời lượng (phút) cho `with_rain_surge(...)`. |
| **Output (`WaterRisingRate`)** | `dh_dt_mps`, `dh_dt_m_per_h`, `dh_dt_cm_per_min` | `float \| None` | Tốc độ dâng nước $\frac{dH}{dt}$ theo `m/s`, `m/h`, `cm/phút` (`None` khi `NO_DATA`). |
| **Output (`WaterRisingRate`)** | `tidal_dh_dt_mps`, `rain_dh_dt_mps` | `float \| None` | Đóng góp tốc độ dâng từ thủy triều và nước mưa. |
| **Output (`WaterRisingRate`)** | `trend` | `WaterTrend` (`Enum`) | `"RISING" \| "FALLING" \| "STEADY" \| "NO_DATA"`. |
| **Output (`EdgeSafetyBuffer`)** | `time_to_unsafe_s`, `unsafe_at_utc` | `float \| None`, `datetime \| None` | Thời gian còn lại (s) và mốc UTC chính xác ($\pm 1\text{ s}$) khi $H > H_{\text{safe}}$. |
| **Output (`EdgeSafetyBuffer`)** | `safety_buffer_s` | `float \| None` | $t_{\text{unsafe}} - t_{\text{entry}} - T_{\text{cross}}$ (s). $\le 0$ là không đủ thời gian vượt qua. |
| **Output (`EdgeSafetyBuffer`)** | `status`, `can_enter_safely` | `SafetyBufferStatus`, `bool \| None` | `"SAFE" \| "WARNING" \| "CRITICAL" \| "UNSAFE_NOW" \| "NO_DATA"`; `None` nếu `NO_DATA`. |
| **Output (`RouteSafetyAssessment`)** | `alert_level`, `point_of_no_return` | `Literal["NONE","WARNING","CRITICAL"]`, `bool` | Mức cảnh báo và cờ kích hoạt Point of No Return cho `smartroute.alerts`. |
| **Output (`RouteSafetyAssessment`)** | `decision_node_id`, `escape_edge_ids`, `decision_window_s` | `int \| None`, `tuple[str, ...]`, `float \| None` | Nút giao rẽ thoát hiểm cuối cùng, các cạnh rẽ khô ráo và thời gian còn lại để rẽ (s). |
| **Output (`RouteSafetyAssessment`)** | `message_vi` | `str` | Câu cảnh báo tiếng Việt sẵn sàng đưa lên UI / Web Speech API (`vi-VN`). |

### Ví dụ tích hợp cảnh báo Point of No Return (Trần Đức Toàn & Đỗ Viết Hoàng Long)

```python
from datetime import datetime, timezone
from src.flood_predictor import FutureFloodForecaster
from smartroute.routing.api import default_graph, plan_route
from smartroute.routing.types import Vehicle

# 1) Forecaster gốc theo khu vực (dùng được cho "binh_thanh" hoặc "hcmc" sau này)
forecaster = FutureFloodForecaster.for_area_live(area_id="binh_thanh", preload_area=True)
graph = default_graph()
t_now = datetime.now(timezone.utc)

# 2) Tuyến đường hiện tại của người dùng
route = plan_route((10.8016, 106.7115), (10.8297, 106.7360), t_now.timestamp(),
                   Vehicle.SCOOTER_AUTO, graph=graph, k_alternatives=0)

# 3) Demo nút "Bơm kịch bản mưa đột ngột" (+60 mm/h) — chạy < 1 ms, không load lại đồ thị
surge_fc = forecaster.with_rain_surge(intensity_mm_h=60.0, start=t_now, duration_minutes=120.0)

# 4) Quét Safety Buffer & Point of No Return dọc các cạnh phía trước
assessment = surge_fc.evaluate_route_result_safety(
    route,
    Vehicle.SCOOTER_AUTO,
    current_edge_index=0,
    lookahead_distance_m=1500.0,
    graph=graph,
)
if assessment.point_of_no_return:
    print(assessment.message_vi)              # Đưa vào Web Speech API (vi-VN)
    print("Ngã tư thoát hiểm:", assessment.decision_node_id, assessment.escape_edge_ids)
```



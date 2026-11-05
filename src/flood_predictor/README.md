# Thu thập lịch sử mưa và mực nước — Bình Thạnh / Phú An

Module lấy dữ liệu đầu vào, tạo đặc trưng chuỗi thời gian và tính baseline `H_water`. Cao độ đường được truyền từ M2 vào hàm tính; chưa cần cài module lấy cao độ hoặc huấn luyện mô hình.

Đã có [pipeline tính toàn vùng và bản đồ offline](AREA_GUIDE.md). Chọn `--road-source m2` để dùng graph, polygon Bình Thạnh và cao độ địa hình FABDEM đã lưu; các cạnh thiếu cao độ vẫn giữ trống. CLI lịch sử mặc định dùng mưa **GEE GSMaP** và mô hình triều **UTide** do người dùng cung cấp. Có thể chọn **IMERG**, CSV Phú An hoặc nguồn Open-Meteo cũ bằng cờ tường minh.

**Bắt đầu tại [hướng dẫn GEE + triều điều hòa](SATELLITE_TIDE_GUIDE.md)** nếu chưa có Cloud project và chuỗi quan trắc mực nước. Repo không kèm thông tin đăng nhập hoặc bộ hằng số thực của Phú An/Nhà Bè/Vũng Tàu; chương trình không tự tạo số liệu thay thế.

## Chạy

Chạy từ thư mục gốc repository sau khi cài `requirements.txt`, xác thực Earth Engine và tạo mô hình triều theo hướng dẫn trên:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2025-10-01 --end 2025-10-07 --gee-project YOUR_PROJECT_ID --tide-model data/flood/models/phu_an.json
```

Tọa độ mặc định `(10.81, 106.71)` là một điểm thử đại diện ở Bình Thạnh, không phải trạm đo hoặc ranh giới toàn khu vực. Đổi vị trí mưa bằng `--latitude` và `--longitude`; chọn IMERG bằng `--rain-source gee-imerg`. Triều điều hòa dùng trạm và mốc cao độ ghi trong `--tide-model`, độc lập tọa độ lấy mưa. `--gee-project` có thể bỏ nếu đã đặt biến môi trường `GEE_PROJECT`.

Có thể nhập địa chỉ thay cho cặp tọa độ:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --address "144 Điện Biên Phủ, Bình Thạnh, TP.HCM" --start 2025-10-01 --end 2025-10-07 --tide-model data/flood/models/phu_an.json
```

Module tự tìm tọa độ qua Photon/OpenStreetMap rồi dùng tọa độ đó cho yêu cầu mưa, lưu địa chỉ đã khớp vào `manifest.json`. Vẫn có thể truyền `--phu-an-csv` để dùng triều Phú An. Không được dùng đồng thời `--address` với `--latitude/--longitude`; hai cờ tọa độ phải đi cùng nhau. Kết quả địa chỉ chưa rõ sẽ trả danh sách ứng viên thay vì dùng điểm mặc định; có thể chọn bằng `--location-candidate`. Xem [hướng dẫn geocoding](../input_understanding/README.md).

Các tùy chọn khác: `--output data/flood/history`, `--chunk-days 31`, `--timeout 30`. Ngày bắt đầu/kết thúc bao gồm cả hai đầu, tính theo UTC; `--end` phải trước ngày hiện tại UTC. Dữ liệu gần hiện tại có thể chưa được nhà cung cấp cập nhật.

Để chạy lại cách tải Open-Meteo cũ, chọn cả hai nguồn. Chỉ trong chế độ Marine này, mực nước mặc định lấy tại tọa độ mưa; có thể đổi bằng cặp `--marine-latitude`/`--marine-longitude`.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2025-10-01 --end 2025-10-07 --rain-source open-meteo --tide-source open-meteo
```

## Lấy số thực đo Phú An từ KTTV Nam Bộ

Đã tích hợp bản tin **Dự báo đặc trưng thủy triều 5 ngày** (`HCMC_TVHN_YYYYMMDD.pdf`) trên [kttvnb.vn](https://kttvnb.vn/index.php/thong-tin-kttv/thuy-van). Bản tin có bảng thực đo của ngày trước và bảng dự báo các ngày tiếp theo; mỗi ngày có tối đa hai đỉnh và hai chân triều, kèm giờ xuất hiện. Đây là dữ liệu rời rạc theo cực trị, không phải chuỗi đo từng giờ.

Cài môi trường riêng (môi trường `.venv` đã được tạo và cài trong phiên triển khai này):

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Tự tìm và tải ba bản tin gần nhất:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.phu_an --latest --max-bulletins 3 --allow-http
```

Ngày 02/11/2026, HTTPS của website báo lỗi chứng chỉ; HTTP công khai vẫn tải được. `--allow-http` chọn rõ HTTP cho nguồn KTTV này; không tắt xác minh TLS. Bỏ cờ này khi HTTPS hoạt động bình thường. URL thực tế và giao thức tải được lưu trong manifest.

Để lấy bản tin lịch sử đã biết URL:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.phu_an --pdf-url https://kttvnb.vn/attachments/article/26763/HCMC_TVHN_20260222.pdf --allow-http
```

Có thể lặp `--pdf-url` để lấy nhiều bản tin. `--latest` chỉ tìm 1–8 bản tin trên trang danh mục hiện tại; không tự tải toàn bộ kho lịch sử hoặc đảm bảo phủ mọi ngày. Parser hiện hỗ trợ bảng bản tin `HCMC_TVHN`, không phải mọi loại PDF trên website. Khi bố cục không khớp, manifest ghi lỗi thay vì đoán cột.

Mỗi lần chạy tạo thư mục `data/flood/phu_an/<run_id>/`:

- `phu_an_observed.csv`: số thực đo với thời điểm đỉnh/chân triều.
- `phu_an_forecast.csv`: dự báo, giữ từng phiên bản theo `issued_at`; các bản tin có thể dự báo trùng ngày.
- `raw/*.pdf`: bản tin gốc.
- `manifest.json`: URL, thời điểm tải, SHA-256, số mốc trích được và lỗi.

Các ký hiệu `ct`, `*`, `-` hoặc ô trống ở cột triều được giữ trong `raw_level`/`raw_time` và đánh dấu thiếu; không chuyển thành 0. `07.30` được đọc là 07:30 giờ Việt Nam; `24.00` chuyển sang 00:00 ngày tiếp theo. Mực nước âm được giữ nguyên. Mốc cao độ trạm được ghi là chưa xác định trong bản tin, không gắn nhãn global mean sea level. Trạng thái `complete` của bộ tải PDF nghĩa là mọi bản tin đã đọc thành công, không có nghĩa mọi ô trong nguồn có số liệu.

## Ghép Phú An với mưa Open-Meteo

Truyền đường dẫn file thực đo vừa tạo vào luồng lịch sử (thay `<run_id>` bằng thư mục thật):

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2026-02-20 --end 2026-02-21 --rain-source open-meteo --tide-source phu-an-csv --phu-an-csv "data/flood/phu_an/<run_id>/phu_an_observed.csv"
```

Hai ngày UTC trên bao phủ các mốc của ngày 21/02 theo giờ Việt Nam trong bản tin ví dụ. Khi có `--phu-an-csv`, chương trình bỏ lượt gọi Marine API, dùng cột riêng `phu_an_level_m`, `phu_an_event_type`, `phu_an_issued_at`, `phu_an_source_url`, `phu_an_status`. Các cột marine cũ được giữ trống để tương thích schema; không trộn hai mốc cao độ.

Chỉ ghép mốc đúng giờ vào `hourly.csv`; ví dụ 07:30 không bị làm tròn thành 07:00 hoặc 08:00. Mọi sự kiện có timestamp trong khoảng yêu cầu được lưu thêm ở `phu_an_events.csv`, file gốc đầy đủ ở `raw/phu_an_observed.csv`. Không tự nội suy hoặc giữ giá trị trước đó. Vì chỉ có vài cực trị/ngày, `partial` và mã thoát 2 ở luồng theo giờ là bình thường.

Luồng thu thập này chỉ nhận `kind=observed`, từ chối file dự báo. Nếu một mốc được sửa ở bản tin sau, sử dụng phiên bản có `issued_at` mới nhất; không coi đây là replay theo dữ liệu sẵn có tại từng thời điểm quá khứ. Thu thập và ghép CSV không cần cao độ đường; hàm tính ở phần dưới nhận cao độ từ M2.

## Tính H_water — giao diện M2 → M5

Giao diện truy vấn M5 là [`EdgeTelemetryEstimator`](telemetry.py): cấu hình nguồn đường, nguồn mưa/triều và tham số một lần, rồi gọi `m5.h_telemetry(edge_id, t0)` để nhận `H_telemetry` bằng mét tại đúng `t0`. Dùng `m5.estimate(edge_id, t0)` khi cần thêm trạng thái, lý do thiếu dữ liệu và `graph_version`. `t0` phải có múi giờ; thiếu dữ liệu trả `None`, khác với kết quả khô `0.0`. Xem [ví dụ cấu hình và ánh xạ tọa độ → cạnh](AREA_GUIDE.md).

`calculate_h_water(...)` vẫn là hàm số học bên dưới, nhận các giá trị đầu vào đã được chọn tại `t0`; nó không tự tra `edge_id` hoặc lấy thời tiết. Hàm độc lập nằm trong `water_depth.py`:

```python
from src.flood_predictor.water_depth import calculate_h_water

result = calculate_h_water(
    road_elevation_m=1.35,       # thay bằng z(e) do M2 cung cấp
    tide_level_m=1.60,          # mực nước tại thời điểm cần tính
    rainfall_mm=70.0,          # tổng mưa trong cửa sổ, KHÔNG phải mm/h
    duration_hours=1.0,
    drainage_capacity_mm_h=20.0,  # tham số ví dụ, chưa hiệu chỉnh
    basin_connected=True,      # I_basin do M2/cấu hình cung cấp
    tide_to_road_offset_m=0.0,  # tide_in_road_datum = tide + offset
)
print(result.h_water_m)        # xấp xỉ 0.30 m
```

Công thức B0 theo kế hoạch:

```text
tide_depth = I_basin × max(0, tide_level_m + offset_m - road_elevation_m)
rain_ponding = max(0, rainfall_mm - drainage_capacity_mm_h × duration_hours) / 1000
H_water = tide_depth + rain_ponding
```

Đầu ra `WaterDepthResult` có tổng độ sâu, hai thành phần triều/mưa, tham số đầu vào, `status` và `reason_codes`. `H_water` tính bằng mét trên mặt đường, độc lập loại xe; M7 áp dụng ngưỡng xe sau đó.

- Mặc định `duration_hours=1`, `drainage_capacity_mm_h=0`, `basin_connected=True`, `tide_to_road_offset_m=0`. Đây là cấu hình prototype: chưa trừ thoát nước, giả định có liên thông triều và cùng mốc cao độ. Có thể thay từng tham số mà không sửa công thức.
- `road_elevation_m` bắt buộc và có thể âm. Cao độ/mực nước phải dùng cùng mốc sau phép cộng offset; hiện chưa tự xác định phép đổi mốc.
- Khi thiếu mưa hoặc thiếu triều cho đường có liên thông: `h_water_m=None`, `status=NO_DATA`; không trả 0 thay dữ liệu thiếu. Đường không liên thông triều chỉ cần mưa.
- Kết quả có đủ đầu vào mang `status=UNCALIBRATED`, kể cả độ sâu bằng 0; các số đầu ra chưa chứng minh độ chính xác ngoài thực tế.
- B0 xét lượng mưa vượt tiêu thoát trong một cửa sổ, không giữ trạng thái nước đọng giữa các lần gọi và chưa mô phỏng tương tác thủy lực mưa–triều. Khi chưa có khả năng thoát nước, giá trị mặc định 0 là giả định, không phải số đo.

### Tính trực tiếp từ CSV đã tải

```python
from src.flood_predictor.water_depth import HistoricalWaterEstimator

# Khởi tạo một lần, tái sử dụng cho nhiều đoạn đường M2.
estimator = HistoricalWaterEstimator(
    hourly_csv="data/flood/history/<run_id>/hourly.csv",
    phu_an_csv="data/flood/phu_an/<run_id>/phu_an_observed.csv",
)
result = estimator.estimate(
    at="2026-02-21T07:00:00+07:00",
    road_elevation_m=1.20,      # giá trị giả lập; khi tích hợp lấy từ M2
    basin_connected=True,
    rain_window_hours=1,
    drainage_capacity_mm_h=0,
)
print(result["h_water_m"], result["status"])
```

Nếu dùng bộ dữ liệu thực đo 21/02/2026 đã tải trong phiên triển khai, ví dụ trên có triều 1,46 m và mưa 0 mm, cho `H_water=0,26 m` **với cao độ giả lập 1,20 m**. Đây là kết quả chạy phần mềm theo giả định, không phải nhãn ngập thực tế.

Hàm đọc cả các mốc nửa giờ từ CSV sự kiện gốc. Trùng đúng mốc thì dùng giá trị thực đo; giữa hai mốc high/low khác loại thì mặc định nội suy tuyến tính, chỉ khi khoảng cách không vượt `max_tide_gap_hours=12`. Không ngoại suy ngoài khoảng có dữ liệu, không nội suy hai đỉnh hoặc hai chân liền nhau. Có thể tắt bằng `interpolate_tide=False`. Phương pháp và hai mốc nguồn được trả trong `tide_input`; nội suy là giả định đường cong, không phải quan trắc bổ sung.

Mưa được cộng trên cửa sổ kết thúc tại `at`; mốc CSV là cuối giờ tích lũy. Nếu cửa sổ cắt một phần giờ, phân bổ theo giả định cường độ đều trong giờ đó và ghi `rain_method=uniform_within_hour`. Nếu cửa sổ thiếu bất kỳ khoảng/giá trị nào thì trả `NO_DATA`. Không cộng cột `rain_mm` thêm vào `precipitation_mm`.

Đường chạy từ CSV có `mode=historical_reconstruction`: dùng thực đo và phiên bản bản tin mới nhất, có thể công bố sau thời điểm cần tính. Đây chưa phải dự báo vận hành hoặc backtest theo dữ liệu sẵn có lúc đó. Hàm số học `calculate_h_water` độc lập nguồn, nên sau này có thể nhận mưa/triều dự báo đã chọn đúng thời điểm phát hành.

Chạy bằng CLI (thay các `<run_id>` bằng thư mục dữ liệu tương ứng):

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.water_depth --hourly-csv "data/flood/history/<run_id>/hourly.csv" --phu-an-csv "data/flood/phu_an/<run_id>/phu_an_observed.csv" --at "2026-02-21T07:00:00+07:00" --road-elevation-m 1.20 --output data/flood/examples/h_water.json
```

Các tùy chọn: `--rain-window-hours`, `--drainage-capacity-mm-h`, `--tide-to-road-offset-m`, `--max-tide-gap-hours`, `--no-interpolation`, `--no-tidal-connection`. CLI in JSON; mã thoát 0 khi tính được, 2 khi `NO_DATA`, 1 khi đầu vào lỗi. Không gọi API hoặc tải dữ liệu mới trong bước tính.

## Dữ liệu và đầu ra

Nguồn mặc định hiện tại là GSMaP qua GEE và triều điều hòa. Với IMERG, mỗi mẫu 30 phút có đơn vị mm/h, nên tổng mưa một giờ là `0.5 × rate_00 + 0.5 × rate_30`. Mưa GEE được chuẩn hóa về `precipitation_mm` trong giờ trước timestamp để tương thích các cửa sổ tích lũy. Trường `rain_mm` giữ trống vì nguồn này không cung cấp riêng mưa lỏng. Triều điều hòa dùng `tide_level_m`, `tide_station`, `tide_vertical_datum`, `tide_method`, `tide_status`; không ghi vào cột Marine MSL hoặc cột Phú An thực đo. Raw model nằm ở `raw/tide_model.json`. Chi tiết chất lượng, độ trễ và giới hạn mô hình nằm trong [hướng dẫn nguồn mới](SATELLITE_TIDE_GUIDE.md).

Các ghi chú sau về Marine và retry áp dụng khi chọn nguồn Open-Meteo:

- Mưa: Historical Weather API, model `ecmwf_ifs` (9 km), `precipitation` và `rain` theo giờ. Open-Meteo cung cấp lịch sử IFS từ năm 2017.
- Triều: Marine API, `sea_level_height_msl`, giá trị mô hình mực nước biển bao gồm triều, đơn vị mét theo global mean sea level. Không dùng chiều cao sóng.
- Tải theo các khoảng ngày không chồng lấn. Retry tối đa 3 lần khi lỗi mạng/429/5xx; lỗi API được ghi vào manifest. Nếu một nguồn lỗi, nguồn còn lại vẫn được xuất.

Mỗi lần chạy tạo thư mục riêng trong `data/flood/history/<run_id>/`:

| File | Nội dung |
|---|---|
| `raw/*.json` | Phản hồi gốc mỗi nguồn/mỗi khoảng ngày |
| `hourly.csv` | Chuỗi theo giờ, ghép mưa và mực nước theo thời gian UTC |
| `manifest.json` | URL, tọa độ yêu cầu/trả về, thời điểm tải, nguồn/model, số giá trị có dữ liệu, lỗi và trạng thái |

Các cột chính: `time_utc`, `time_local` (UTC+7), `precipitation_mm`, `rain_mm`, `sea_level_height_msl_m`, `rain_status`, `marine_status`.

Đặc trưng: tổng `precipitation` 3/6/24 giờ và chênh lệch mực nước 1 giờ. Mưa tại timestamp là lượng tích lũy trong **giờ trước timestamp**, có cột đầu khoảng để tránh lệch thời gian. Không cộng `rain` thêm vào `precipitation`. Các cửa sổ đầu chuỗi chưa đủ giờ hoặc có giá trị thiếu giữ trống; nếu cần warm-up, tải thêm ngày trước khoảng phân tích.

`null` trong JSON được giữ thành ô trống trong CSV, không đổi thành 0, không nội suy. Mực nước âm được giữ vì đây là cao độ so với mốc. API có thể trả đủ timestamp nhưng tất cả giá trị mực nước là `null` tại tọa độ/thời gian chọn; chương trình vẫn lưu phản hồi và công bố số liệu thiếu. Việc trả được giá trị không đồng nghĩa đã kiểm chứng mực nước địa phương.

Mã thoát: `0` = mọi trường gốc có đủ dữ liệu; `2` = đã xuất dữ liệu nhưng thiếu một phần hoặc toàn bộ; `1` = lỗi thực thi; lỗi tham số CLI cũng dùng `2`. `complete` chỉ mô tả tính đầy đủ của dữ liệu tải về, không phải chất lượng dự báo. File manifest phân biệt các trạng thái `complete`, `partial`, `no_data`.

Dữ liệu tải về được bỏ qua bởi Git. Mỗi lần chạy giữ bản raw riêng, không ghi đè lần trước. Thời gian tải không phải thời gian phát hành dự báo; bộ này không dùng trực tiếp để đánh giá dự báo tại một thời điểm quá khứ.

## Kiểm thử phần mềm

```powershell
.venv\Scripts\python.exe -m pytest tests/test_suite -q
```

Các test dùng dữ liệu giả để kiểm tra việc chia khoảng, ghép thời gian, đơn vị, dữ liệu thiếu, cửa sổ tích lũy, retry và lưu kết quả một phần. Không yêu cầu mạng hoặc dữ liệu thực địa.

Parser Phú An được kiểm tra thêm bằng fixture bảng trích từ bản tin ngày 02/11/2026: chọn đúng bảng triều khi Phú An cũng xuất hiện trong bảng mưa, ô gộp tên trạm, phân biệt thực đo/dự báo, ngày qua năm mới, giờ nửa tiếng, số âm và ký hiệu thiếu. `tests/fixtures/phu_an_20261102.json` lưu URL gốc của fixture.

## Tài liệu và ghi nguồn

- [GSMaP V8 trên Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/JAXA_GPM_L3_GSMaP_v8_operational), [IMERG V07](https://developers.google.com/earth-engine/datasets/catalog/NASA_GPM_L3_IMERG_V07) và [UTide Python](https://github.com/wesleybowman/UTide): các nguồn mặc định mới.
- [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api): mưa ECMWF IFS.
- [Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api): MeteoFrance SMOC / Copernicus Marine Service cho mực nước gồm triều.
- [KTTV Nam Bộ](https://kttvnb.vn/index.php/thong-tin-kttv/thuy-van): bản tin thực đo/dự báo thủy triều Phú An. Nguồn được lưu trên từng dòng CSV.

Phạm vi ngày có dữ liệu phụ thuộc biến và vị trí; module không giả định lịch sử mực nước dài bằng lịch sử mưa.

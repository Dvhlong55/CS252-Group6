# H_water toàn vùng — MVP đã triển khai

Pipeline đọc graph M2 hoặc payload mẫu → chia ô 500 m → lấy mưa/triều dùng chung → gom nhóm tham số chính xác → tính B0 → xuất snapshot bất biến và bản đồ offline.

Chế độ M2 dùng đường OSM và polygon quận Bình Thạnh cũ. Chế độ fixture dùng đường, cao độ và polygon giả lập. Có hai chế độ: tái dựng lịch sử (`historical_reconstruction`) và dự báo theo thời điểm phát hành (`forecast`).

## Truy vấn M5: `edge_id, t0 → H_telemetry`

[`EdgeTelemetryEstimator`](telemetry.py) cấu hình nguồn đường, tham số vùng và nguồn mưa/triều một lần. Mỗi lần truy vấn chỉ cần ID cạnh và thời điểm cần tính. Nếu đầu vào là tọa độ, dùng module ánh xạ riêng trước khi gọi M5:

```python
from src.smartroute.routing.edge_lookup import EdgeLookup
from src.flood_predictor.area_config import load_area_config
from src.flood_predictor.road_provider import M2RoadProvider
from src.flood_predictor.telemetry import EdgeTelemetryEstimator

config = load_area_config("configs/areas/binh_thanh_m2.json")
provider = M2RoadProvider()
roads = provider.load_edges(config["area_id"])
mapper = EdgeLookup.from_road_input(roads)
match = mapper.nearest(10.81, 106.71)  # latitude, longitude; giới hạn mặc định 300 m

m5 = EdgeTelemetryEstimator(
    config=config,
    road_provider=provider,
    road_source="m2",
    rain_source="open-meteo",
    phu_an_csv="DUONG_DAN/phu_an_observed.csv",
)
assert m5.graph_version == match.graph_version
t0 = "2026-02-21T07:30:00+07:00"
h_telemetry_m = m5.h_telemetry(match.edge_id, t0)
details = m5.estimate(match.edge_id, t0)
```

Thay CSV bằng dữ liệu thực đo bao phủ `t0`; ví dụ này dùng tái dựng lịch sử và có thể tải mưa nếu cache chưa có. Với GEE, cấu hình `rain_source="gee-gsmap"`, `gee_project` và nguồn triều tương ứng. Với dự báo, cấu hình `mode="forecast"`, `run_issued_at` (mốc `as_of`) và `rain_forecasts`; hai đối số truy vấn vẫn là `edge_id, t0`.

Mapper đo khoảng cách tới hình học toàn cạnh trong hệ tọa độ mét. Kết quả chứa `edge_id` chuẩn `u:v:key`, `graph_version`, `distance_m`, tọa độ gần nhất và `candidate_edge_ids`. Tọa độ không xác định chiều đi hoặc tầng đường; các cạnh đồng khoảng cách được liệt kê và ID nhỏ nhất theo thứ tự số được chọn ổn định. Truy vấn vượt giới hạn khoảng cách báo lỗi. Có thể dùng `EdgeLookup.from_graphml()` hoặc CLI sau để đọc graph đã bổ sung cao độ mặc định, cùng graph mà M5 sử dụng:

```powershell
.venv\Scripts\python.exe -m src.smartroute.routing.edge_lookup --lat 10.81 --lon 106.71
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --edge-id "<u:v:key trả từ mapper>" --t0 2026-02-21T07:30:00+07:00 --rain-source open-meteo --phu-an-csv "DUONG_DAN/phu_an_observed.csv"
```

`--t0` tương đương `--at`/`--valid-at`. `t0` trong Python nhận chuỗi ISO hoặc `datetime` có múi giờ; `valid_at` trả về UTC, giữ đúng phút/giây đã yêu cầu. Độ sâu là giá trị tính tại `t0`, dùng cửa sổ mưa kết thúc tại `t0` và mực triều tại `t0`. `.h_telemetry(...)` trả mét hoặc `None` nếu thiếu dữ liệu; `0.0` là kết quả khô có đủ dữ liệu. `.estimate(...)` trả cùng độ sâu trong `h_telemetry_m` và metadata/lý do. ID không tồn tại báo lỗi. Truy vấn cạnh không xuất snapshot toàn vùng; kết quả đủ dữ liệu vẫn mang `model_status=UNCALIBRATED`.

## Chạy với GEE và triều điều hòa — mặc định mới

Đã có [model HOBO3 hiệu chỉnh về Phú An và hướng dẫn áp dụng](TIDE_TRANSFER_GUIDE.md).
Model này chỉ chạy tính ngập trong chế độ kịch bản mốc giả định; chưa xác minh EGM2008.

Thiết lập tài khoản/project Earth Engine và tạo mô hình từ chuỗi mực nước Phú An thực đo theo [hướng dẫn GEE + UTide](SATELLITE_TIDE_GUIDE.md). Không có model thực hoặc chưa xác thực GEE thì chưa thể lấy số liệu thật bằng luồng mới.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --at 2026-02-21T07:00:00+07:00 --gee-project YOUR_PROJECT_ID --tide-model data/flood/models/phu_an.json
```

Lệnh chọn `--rain-source gee-gsmap` và `--tide-source harmonic` theo mặc định CLI. Đổi sang IMERG bằng `--rain-source gee-imerg`. Nếu đã đặt `GEE_PROJECT`, không cần lặp `--gee-project`. Cờ `--phu-an-csv` khi không đặt `--tide-source` sẽ chọn nguồn CSV để tương thích các lần chạy cũ. Thiếu model/CSV cần thiết sẽ báo lỗi, không dùng số triều giả hoặc âm thầm gọi lại Open-Meteo.

GEE cung cấp ước lượng mưa đã xảy ra; không dùng được trong `--mode forecast`. Để dự báo tương lai, chọn rõ `--rain-source tomorrow-io` hoặc `open-meteo` và truyền các bản dự báo đã lưu. Triều điều hòa có thể dùng cho cả hai chế độ; khi dự báo, model và dữ liệu fit phải đã khả dụng tại `--as-of`.

Mô hình toàn vùng hiện chỉ nhận trạm **Phú An** vì cấu hình đang dùng phép truyền triều `identity`; không thay bằng Vũng Tàu/Nhà Bè mà chưa có mô hình truyền triều. Xuất riêng chuỗi triều bằng `harmonic_tide export` có thể dùng trạm khác. Cao độ đường và mực nước vẫn cần kiểm chứng cùng mốc cao độ; UTide không tự đổi mốc hoặc hiệu chỉnh mực nước từ biển vào sông.

Mưa được lấy tại điểm đại diện từng ô và giữ cache 24 giờ. Khóa cache phân biệt nguồn/collection, band, khoảng thời gian, tọa độ, cách lấy mẫu, revision và bước chuẩn hóa. Lưới đường 500 m không làm tăng độ phân giải mưa nguồn 0.1°. `inputs.json` lưu nguồn, checksum, thời điểm tải, trạng thái sản phẩm và thông tin mô hình triều. Thiếu một khoảng mưa cần dùng giữ `NO_DATA`; giá trị 0 chỉ xuất hiện khi nguồn thực sự trả 0.

Với GEE, `api_request_count` đếm lượt đánh giá dữ liệu (`getInfo`), không bao gồm khởi tạo client, tìm thông tin xác thực hoặc các lượt thử lại bên trong thư viện. Với triều điều hòa trong chế độ dự báo, chỉ báo triều cao yêu cầu `phu_an_alert_vertical_datum` trùng mốc model; chưa xác minh thì để trống thay vì so sánh hai mốc khác nhau.

## Chạy lại với mưa lịch sử Open-Meteo

Chạy từ thư mục gốc repository sau khi cài `requirements.txt`. Chế độ lịch sử lấy `precipitation` (tổng giáng thủy) của ECMWF IFS (9 km) từ Open-Meteo Historical Weather API hoặc cache. Truyền CSV thực đo Phú An bao phủ thời điểm cần tính.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --at 2026-02-21T07:00:00+07:00 --rain-source open-meteo --tide-source phu-an-csv --phu-an-csv "DUONG_DAN/phu_an_observed.csv"
```

Lệnh trên dùng 10 cạnh và polygon thử nghiệm trong `tests/fixtures/area_roads.json` và `configs/areas/binh_thanh.json`. Lượng mưa lấy từ Open-Meteo theo cờ đã chọn. Các lần tải thiếu mưa cho một ô giữ `NO_DATA` cho phần đường liên quan. Dữ liệu mưa fixture trong repo chỉ phục vụ kiểm thử và benchmark bằng HTTP mock.

`provided` giữ cao độ trong payload, null vẫn null. `assumed` chủ động dùng cao độ kịch bản, bỏ qua cao độ payload. Với mọi tham số, thứ tự ưu tiên là override cạnh → override ô → mặc định vùng. `--assumed-elevation-m` đặt mặc định vùng. Chọn `--rain-window-hours 12` để dùng tổng mưa trong 12 giờ trước t0.

Thay đường dẫn CSV bằng kết quả từ `python -m src.flood_predictor.phu_an ...` ở [hướng dẫn nguồn dữ liệu](README.md). Chọn bản tin chứa cực trị tại t0 hoặc hai cực trị khác loại bao quanh t0; bản tin mới nhất không đảm bảo bao phủ một ngày cũ. Không trộn CSV forecast vào historical. Chưa có bộ crawler tự tìm mọi bản tin theo ngày.

Mỗi ô có đường dùng một điểm đại diện; không gọi API từng đường. Lượt đầu gọi từng điểm của ô, chưa batch nhiều tọa độ vào một HTTP request. Chưa tự suy đoán hai điểm cùng ô nguồn Open-Meteo, kể cả khi provider trả về cùng tọa độ hoặc số mưa. Phương án giữ cache theo điểm đại diện được chọn để bảo toàn đúng tham số truy vấn. Xem [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) về dữ liệu ECMWF IFS; lưới tính 500 m không có nghĩa mưa có độ phân giải 500 m.

Cache mưa có TTL 24 giờ và khóa chứa URL/điểm, mô hình ECMWF IFS, khoảng ngày, revision và phiên bản chuẩn hóa. `--refresh` ép tải lại; `--data-revision <ten>` tách revision. Mapping có khóa từ graph, hình học/thuộc tính, polygon, grid, CRS và phiên bản thư viện. Đọc Phú An một lần mỗi run, chuẩn bị triều tại t0 một lần, không đọc CSV lại cho từng cạnh. Lỗi API của một nguồn tạo missing cho các ô liên quan; không tự thay bằng 0. `inputs.json` giữ tổng mưa đã dùng, cực trị/nguồn, checksum và thời điểm tải để giải thích hoặc tái tính kết quả B0.

## Dự báo cho Bình Thạnh từ bản mưa đã lưu và bản tin Phú An

M5 trả `h_telemetry_m` theo [thiết kế thời gian và hợp đồng đầu ra](../../docs/architecture/m5_telemetry_design.md). Mặc định Bình Thạnh phục vụ trong 6 giờ kể từ `as_of`, với cửa sổ mưa 1 giờ. Có thể thêm `--edge-id "u:v:k"` vào lệnh dự báo để tính riêng cạnh tại `--valid-at` và nhận JSON, hoặc bỏ cờ này để xuất snapshot toàn vùng.

Tải bản tin KTTV dạng PDF rồi nhập từ tệp cục bộ. Có thể lặp lại `--pdf-file` để giữ nhiều ngày phát hành.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.phu_an --pdf-file .\HCMC_TVHN_YYYYMMDD.pdf
.venv\Scripts\python.exe -m src.flood_predictor.forecast --provider open-meteo --latitude 10.8297 --longitude 106.7226
```

Lệnh thứ hai lưu bản Forecast API (`precipitation` theo giờ, Best Match) kèm tọa độ, checksum và `available_at` bằng lúc nhận dữ liệu. Đây là thời điểm dữ liệu có mặt ở máy, không phải giờ khởi chạy của mô hình. Lưu nhiều lần để so sánh dự báo theo thời điểm phát hành.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --mode forecast --rain-source open-meteo --tide-source phu-an-csv --as-of "<giờ đã có dữ liệu, ISO 8601>" --valid-at "<giờ cần dự báo, ISO 8601>" --phu-an-csv "<thư mục nhập PDF>\phu_an_forecast.csv" --rain-forecast "<tệp JSON đã lưu>"
```

Hai mốc giờ cần có offset, ví dụ `2026-11-03T17:00:00+07:00`. `valid_at` phải bằng hoặc sau `as_of`. Có thể lặp lại `--rain-forecast` với các bản lưu cùng điểm và mô hình. Khi chạy offline, M5 chọn bản mưa mới nhất có `available_at <= as_of` và bản tin Phú An mới nhất phát hành không muộn hơn `as_of` có chứa ngày dự báo. Với PDF lưu trữ, giờ phát hành in trên PDF được dùng làm mốc khả dụng của bản tin. Nội suy dùng cực trị thuộc cùng một bản tin và để trống khi thiếu điểm kẹp. Mưa dùng một điểm đại diện cho phạm vi khảo sát.

Snapshot dự báo bổ sung `hourly_forecast.csv` và bảng 24 giờ trên bản đồ, từ giờ tròn đầu tiên tại hoặc sau `valid_at`. Có thể cấu hình `phu_an_alert_level_m` để tô các giờ có mưa và Phú An đạt ngưỡng tham chiếu. Chỉ báo này ở cấp khu vực. Bản đồ đường giữ `h_water_m=null` khi thiếu cao độ. Snapshot dự báo thử nghiệm có `routing_ready=false` và con trỏ riêng `latest_forecast.json`. Trạng thái `NO_DATA` và mã thoát 2 có thể đi kèm một bảng mưa/triều đầy đủ nếu mọi cạnh thiếu cao độ.

## Dự báo mưa Tomorrow.io

Chọn `--provider tomorrow-io` để tải mưa từ Tomorrow.io Timelines API. Đặt API key vào biến môi trường `TOMORROW_API_KEY` trong cửa sổ PowerShell đang chạy. Với PowerShell 7, nhập key ẩn bằng lệnh sau.

```powershell
$env:TOMORROW_API_KEY = Read-Host 'Tomorrow.io API key' -MaskInput
.venv\Scripts\python.exe -m src.flood_predictor.forecast --provider tomorrow-io --latitude 10.8297 --longitude 106.7226
```

CLI in đường dẫn JSON đã lưu trong `data/flood/rain_forecasts/`. Bản lưu chứa thời điểm khả dụng, tọa độ yêu cầu, tham số request, checksum và chuỗi mưa. API key chỉ được dùng khi gửi request. Quyền dùng Timelines và trường mưa phụ thuộc tài khoản Tomorrow.io.

Adapter yêu cầu `rainAccumulation`, `timesteps=1h`, `units=metric` cho khoảng 5 giờ trước mốc giờ UTC hiện tại đến 72 giờ sau mốc đó. Theo định nghĩa của nhà cung cấp, `rainAccumulation` là tổng mưa lỏng trong giờ trước timestamp, đơn vị mm. M5 dùng timestamp làm cuối khoảng tích lũy. Khe trống, null hoặc thiếu trường mưa được giữ là thiếu dữ liệu. Request trả toàn bộ giá trị mưa trống sẽ báo lỗi. Giờ lẻ dùng giả định phân bố đều trong từng giờ của M5. [Định nghĩa trường mưa](https://docs.tomorrow.io/reference/data-layers-core) · [Timelines API](https://docs.tomorrow.io/reference/post-timelines)

Để tính H_telemetry và xuất bảng dự báo mưa 24 giờ, truyền cùng nguồn khi chạy M5.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --mode forecast --rain-source tomorrow-io --tide-source phu-an-csv --as-of "<giờ đã có bản mưa, ISO 8601>" --valid-at "<giờ cần tính, ISO 8601>" --phu-an-csv "<phu_an_forecast.csv>" --rain-forecast "<tệp JSON Tomorrow.io đã lưu>"
```

`as_of` phải bằng hoặc sau `available_at` trong bản lưu. Có thể cung cấp nhiều bản lưu của cùng nguồn, điểm và mô hình để chọn bản mới nhất đã khả dụng. Chạy từng nguồn trong một snapshot riêng để so sánh. Bản Tomorrow.io được dùng trong chế độ `forecast`. Snapshot và bản đồ ghi rõ nguồn Tomorrow.io. Dự báo tổng H_telemetry vẫn cần dữ liệu triều, cao độ và tuân theo giới hạn độ xa dự báo của cấu hình.

## Đầu ra và cách tra cứu

CLI in đường dẫn snapshot, `map.html` và `rain-map.svg`. SVG ghi lượng mưa theo nguồn đã chọn cho từng ô và mở trực tiếp trong trình duyệt. Mở trực tiếp HTML trong trình duyệt; không cần server, key bản đồ, CDN hoặc mạng. Bản đồ có lớp đường, ô max/mean, phóng to/kéo, bảng cạnh và chi tiết nguồn. Ô thiếu một phần dữ liệu được gạch xám; giá trị biết được chỉ nằm trong các trường chẩn đoán. Đường/cầu chồng lên nhau có thể che màu nhau; chọn đúng cạnh trong bảng để xem riêng.

```text
data/flood/areas/<area_id>/
  mapping/<hash>.json
  rain_cache/<hash>.json
  latest.json
  snapshots/<snapshot_id>/
    manifest.json
    edge_depths.json, edge_depths.csv
    edge_pieces.geojson, zone_summary.geojson
    response_groups.json, inputs.json
    config.json, road_input.json
    map.html, map-overview.svg, rain-map.svg
```

`latest.json` chỉ được thay nguyên tử sau khi ghi và đọc lại các artifact, lập checksum và chuyển thư mục snapshot thành công. Nếu xuất bản lỗi, snapshot cũ vẫn nguyên vẹn; thư mục `.pending_*` có thể còn để chẩn đoán. Run có thiếu đầu vào vẫn công bố một snapshot `PARTIAL` hoặc `NO_DATA` mới với đầy đủ cạnh, để không che giấu tình trạng hiện tại bằng kết quả cũ. Exit code: 0 cho `COMPLETE/PARTIAL`, 2 cho `NO_DATA`, 1 cho lỗi cấu hình/ghi dữ liệu. Consumer phải đọc `data_status`, không chỉ exit code.

Tra một cạnh đã tính, không gọi thời tiết:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --snapshot "DUONG_DAN_SNAPSHOT" --edge-id demo-a
```

```python
from src.flood_predictor.snapshot import lookup_edge_depth

depth = lookup_edge_depth(snapshot_path, "demo-a")
# Ghép vào graph bằng graph_version + edge_id; giữ cố định snapshot trong mỗi truy vấn.
# Nếu cần xác nhận thời điểm: lookup_edge_depth(snapshot_path, "demo-a", t0=t0).
```

Snapshot giữ nguyên thời điểm đã tính. Nếu truyền thêm `--t0` khi dùng `--snapshot`, hoặc `t0=` trong Python, thời điểm đó phải bằng `valid_at` của bản ghi sau khi chuẩn hóa UTC; sai thời điểm báo lỗi, không trả độ sâu cũ cho thời điểm mới.

Cạnh thiếu bất kỳ phần nào hoặc đi ra ngoài polygon có `h_water_m=null`; `known_max_depth_m` và `known_length_fraction` chỉ mô tả phần đã biết. Cạnh hoàn toàn ngoài vùng vẫn có bản ghi `OUTSIDE_AREA`. Tổng hợp vùng loại trùng hai chiều chỉ khi `physical_segment_id` đã xác nhận cùng geometry/thuộc tính; còn lại tính chiều dài cạnh có hướng. Tra cứu M5 nhận `edge_id`; nối địa chỉ với cạnh theo luồng geocoding → `EdgeLookup` → `EdgeTelemetryEstimator` ở ví dụ trên.

## Chạy với M2

M5 đọc trực tiếp RoadInput gzip trong `data/graphs/elevation/`. Provider kiểm checksum và giữ phiên bản graph cùng ID `u:v:key`. Mặc định `provided` dùng cao độ FABDEM. Cấu hình Bình Thạnh hiện bật kịch bản tạm thời `H_EGM2008 ≈ H_PhuAn + 0.89 m` khi mốc chưa được xác minh. Offset lấy từ [mô hình VIGAC2014, công thức (1)](https://vjs.ac.vn/index.php/jse/article/download/9702/pdf/0), với giả định số đọc Phú An gần đúng theo hệ cao độ quốc gia. Snapshot kịch bản có con trỏ riêng và `routing_ready=false`.

Dùng `--require-matching-tide-datum` để tắt kịch bản cho một lần chạy. Khi đó, cạnh chịu triều chưa có mốc khớp giữ `UNVERIFIED_TIDE_DATUM` và độ sâu trống. Nếu hai nguồn đã khai báo cùng mốc, M5 dùng offset 0 m.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --at 2026-02-21T07:00:00+07:00 --rain-source open-meteo --tide-source phu-an-csv --phu-an-csv "DUONG_DAN/phu_an_observed.csv"
```

Cấu hình `configs/areas/binh_thanh_m2.json` lấy feature `district` của polygon M2. Graph M2 được dựng với vùng đệm, vì vậy M5 giữ các cạnh ngoài polygon trong snapshot với `NO_DATA`.

| Trường M2 | Dữ liệu hiện có |
|---|---|
| `graph_version`, `crs` | SHA-256 của cache graph, `EPSG:4326` |
| `edge_id`, `geometry`, `length_m`, `name`, `u/v/key` | Lấy từ graph M2 |
| `road_elevation_m`, `elevation_source`, `vertical_datum` | Cao độ địa hình ước tính FABDEM V1-2 theo EGM2008. Công trình thiếu cao độ giữ `null`, `missing` |
| `road_structure_class`, `elevation_reason` | Giữ phân loại và lý do từ RoadInput, ví dụ `structure_requires_survey` cho cầu/hầm |
| `elevation_uncertainty_m` | `null` vì chưa có đánh giá sai số địa phương |

Ở chế độ `provided`, cao độ thiếu trả `NO_DATA`. Cấu hình mẫu giả định thoát nước 0 mm/h, có liên thông triều và mực triều địa phương bằng mực Phú An trước khi đổi mốc. Các giá trị này chưa được hiệu chỉnh cho từng cạnh. Nhóm cấu trúc `unknown` vẫn tách theo `edge_id`.

## Kiểm thử và benchmark

```powershell
.venv\Scripts\python.exe -m pytest tests/test_suite -q
.venv\Scripts\python.exe -m tests.benchmark.area_flood_benchmark --copies 100
```

Benchmark dùng transport HTTP giả lập, không đo tốc độ mạng hay độ chính xác dự báo. Trên 1.000 cạnh/1.200 phần đường mẫu: 4 vị trí truy vấn lúc cache trống, 0 lúc cache đủ; 206 lần tính B0 thay cho 1.100 phần đủ dữ liệu tính riêng, kết quả khớp. Nhóm unknown cố ý không gộp. Báo cáo nằm ở `data/flood/benchmarks/area_flood.json`, có thời gian thực đo từng bước và bộ nhớ Python (không bao gồm native GEOS/PROJ).

Giới hạn mô hình giữ nguyên: B0 cộng thành phần triều và mưa vượt thoát nước, không mô phỏng thủy lực hay lưu trạng thái nước tồn đọng. Mưa 0 trong 12 giờ vẫn có thể H_water > 0 do triều. Kết quả có đủ dữ liệu luôn là `model_status=UNCALIBRATED`, không được mô tả là đã kiểm chứng ngập thật.

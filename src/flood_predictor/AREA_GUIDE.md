# H_water toàn vùng — MVP đã triển khai

Pipeline đọc graph M2 hoặc payload mẫu → chia ô 500 m → lấy mưa/triều dùng chung → gom nhóm tham số chính xác → tính B0 → xuất snapshot bất biến và bản đồ offline.

Chế độ M2 dùng đường OSM và polygon quận Bình Thạnh cũ. Chế độ fixture dùng đường, cao độ và polygon giả lập. Có hai chế độ: tái dựng lịch sử (`historical_reconstruction`) và dự báo theo thời điểm phát hành (`forecast`).

## Chạy với mưa lịch sử Open-Meteo

Chạy từ thư mục gốc repository sau khi cài `requirements.txt`. Chế độ lịch sử lấy `precipitation` (tổng giáng thủy) của ECMWF IFS (9 km) từ Open-Meteo Historical Weather API hoặc cache. Truyền CSV thực đo Phú An bao phủ thời điểm cần tính.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --at 2026-02-21T07:00:00+07:00 --phu-an-csv "DUONG_DAN/phu_an_observed.csv"
```

Lệnh mặc định dùng 10 cạnh và polygon thử nghiệm trong `tests/fixtures/area_roads.json` và `configs/areas/binh_thanh.json`. Lượng mưa vẫn lấy từ Open-Meteo. Các lần tải thiếu mưa cho một ô giữ `NO_DATA` cho phần đường liên quan. Dữ liệu mưa fixture trong repo chỉ phục vụ kiểm thử và benchmark bằng HTTP mock.

`provided` giữ cao độ trong payload, null vẫn null. `assumed` chủ động dùng cao độ kịch bản, bỏ qua cao độ payload. Với mọi tham số, thứ tự ưu tiên là override cạnh → override ô → mặc định vùng. `--assumed-elevation-m` đặt mặc định vùng. Chọn `--rain-window-hours 12` để dùng tổng mưa trong 12 giờ trước t0.

Thay đường dẫn CSV bằng kết quả từ `python -m src.flood_predictor.phu_an ...` ở [hướng dẫn nguồn dữ liệu](README.md). Chọn bản tin chứa cực trị tại t0 hoặc hai cực trị khác loại bao quanh t0; bản tin mới nhất không đảm bảo bao phủ một ngày cũ. Không trộn CSV forecast vào historical. Chưa có bộ crawler tự tìm mọi bản tin theo ngày.

Mỗi ô có đường dùng một điểm đại diện; không gọi API từng đường. Lượt đầu gọi từng điểm của ô, chưa batch nhiều tọa độ vào một HTTP request. Chưa tự suy đoán hai điểm cùng ô nguồn Open-Meteo, kể cả khi provider trả về cùng tọa độ hoặc số mưa. Phương án giữ cache theo điểm đại diện được chọn để bảo toàn đúng tham số truy vấn. Xem [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) về dữ liệu ECMWF IFS; lưới tính 500 m không có nghĩa mưa có độ phân giải 500 m.

Cache mưa có TTL 24 giờ và khóa chứa URL/điểm, mô hình ECMWF IFS, khoảng ngày, revision và phiên bản chuẩn hóa. `--refresh` ép tải lại; `--data-revision <ten>` tách revision. Mapping có khóa từ graph, hình học/thuộc tính, polygon, grid, CRS và phiên bản thư viện. Đọc Phú An một lần mỗi run, chuẩn bị triều tại t0 một lần, không đọc CSV lại cho từng cạnh. Lỗi API của một nguồn tạo missing cho các ô liên quan; không tự thay bằng 0. `inputs.json` giữ tổng mưa đã dùng, cực trị/nguồn, checksum và thời điểm tải để giải thích hoặc tái tính kết quả B0.

## Dự báo cho Bình Thạnh từ bản mưa đã lưu và bản tin Phú An

Tải bản tin KTTV dạng PDF rồi nhập từ tệp cục bộ. Có thể lặp lại `--pdf-file` để giữ nhiều ngày phát hành.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.phu_an --pdf-file .\HCMC_TVHN_YYYYMMDD.pdf
.venv\Scripts\python.exe -m src.flood_predictor.forecast --latitude 10.8297 --longitude 106.7226
```

Lệnh thứ hai lưu bản Forecast API (`precipitation` theo giờ, Best Match) kèm tọa độ, checksum và `available_at` bằng lúc nhận dữ liệu. Đây là thời điểm dữ liệu có mặt ở máy, không phải giờ khởi chạy của mô hình. Lưu nhiều lần để so sánh dự báo theo thời điểm phát hành.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --mode forecast --as-of "<giờ đã có dữ liệu, ISO 8601>" --valid-at "<giờ cần dự báo, ISO 8601>" --phu-an-csv "<thư mục nhập PDF>\phu_an_forecast.csv" --rain-forecast "<tệp JSON đã lưu>"
```

Hai mốc giờ cần có offset, ví dụ `2026-11-03T17:00:00+07:00`. `valid_at` phải bằng hoặc sau `as_of`. Có thể lặp lại `--rain-forecast` với các bản lưu cùng điểm và mô hình. Khi chạy offline, M5 chọn bản mưa mới nhất có `available_at <= as_of` và bản tin Phú An mới nhất phát hành không muộn hơn `as_of` có chứa ngày dự báo. Với PDF lưu trữ, giờ phát hành in trên PDF được dùng làm mốc khả dụng của bản tin. Nội suy dùng cực trị thuộc cùng một bản tin và để trống khi thiếu điểm kẹp. Mưa dùng một điểm đại diện cho phạm vi khảo sát.

Snapshot dự báo bổ sung `hourly_forecast.csv` và bảng 24 giờ trên bản đồ, từ giờ tròn đầu tiên tại hoặc sau `valid_at`. Có thể cấu hình `phu_an_alert_level_m` để tô các giờ có mưa và Phú An đạt ngưỡng tham chiếu. Chỉ báo này ở cấp khu vực. Bản đồ đường giữ `h_water_m=null` khi thiếu cao độ. Snapshot dự báo thử nghiệm có `routing_ready=false` và con trỏ riêng `latest_forecast.json`. Trạng thái `NO_DATA` và mã thoát 2 có thể đi kèm một bảng mưa/triều đầy đủ nếu mọi cạnh thiếu cao độ.

## Đầu ra và cách tra cứu

CLI in đường dẫn snapshot, `map.html` và `rain-map.svg`. SVG ghi lượng mưa Open-Meteo theo từng ô và mở trực tiếp trong trình duyệt. Mở trực tiếp HTML trong trình duyệt; không cần server, key bản đồ, CDN hoặc mạng. Bản đồ có lớp đường, ô max/mean, phóng to/kéo, bảng cạnh và chi tiết nguồn. Ô thiếu một phần dữ liệu được gạch xám; giá trị biết được chỉ nằm trong các trường chẩn đoán. Đường/cầu chồng lên nhau có thể che màu nhau; chọn đúng cạnh trong bảng để xem riêng.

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
```

Cạnh thiếu bất kỳ phần nào hoặc đi ra ngoài polygon có `h_water_m=null`; `known_max_depth_m` và `known_length_fraction` chỉ mô tả phần đã biết. Cạnh hoàn toàn ngoài vùng vẫn có bản ghi `OUTSIDE_AREA`. Tổng hợp vùng loại trùng hai chiều chỉ khi `physical_segment_id` đã xác nhận cùng geometry/thuộc tính; còn lại tính chiều dài cạnh có hướng. Tra cứu M5 nhận `edge_id`; nối địa chỉ với cạnh vẫn cần một bước riêng.

## Chạy với M2

Lệnh sau dùng graph OSM thật, mưa lịch sử Open-Meteo, triều Phú An từ CSV và cao độ giả định 1,20 m.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --road-source m2 --at 2026-02-21T07:00:00+07:00 --elevation-mode assumed --assumed-elevation-m 1.2 --phu-an-csv "DUONG_DAN/phu_an_observed.csv"
```

`M2RoadProvider` dùng loader kiểm tra checksum của M2 và giữ nguyên `edge_id` theo `u:v:key`. Cấu hình `configs/areas/binh_thanh_m2.json` lấy feature `district` của polygon M2. Graph M2 được dựng với vùng đệm, vì vậy M5 giữ các cạnh ngoài polygon trong snapshot với `NO_DATA`.

| Trường M2 | Dữ liệu hiện có |
|---|---|
| `graph_version`, `crs` | SHA-256 của cache graph, `EPSG:4326` |
| `edge_id`, `geometry`, `length_m`, `name`, `u/v/key` | Lấy từ graph M2 |
| `road_elevation_m`, `elevation_source`, `vertical_datum` | Hiện lần lượt là `null`, `missing`, `unknown` |
| `road_structure_class` | Cầu/hầm từ tag `bridge=yes`/`tunnel=yes`; cạnh còn lại là `unknown` |
| `physical_segment_id`, `layer`, `elevation_uncertainty_m` | Chưa có, các trường này là tùy chọn |

Ở chế độ `provided`, cao độ thiếu trả `NO_DATA`. Thoát nước, liên thông triều, offset đổi mốc và phép truyền triều là tham số M5. Cấu hình mẫu giả định thoát nước 0 mm/h, có liên thông triều, offset 0 m và mực triều địa phương bằng mực Phú An trước khi đổi mốc. Các giá trị này chưa được hiệu chỉnh cho từng cạnh. Nhóm cấu trúc `unknown` vẫn tách theo `edge_id`.

## Kiểm thử và benchmark

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests/test_suite -p 'test_*.py' -v
.venv\Scripts\python.exe -m tests.benchmark.area_flood_benchmark --copies 100
```

Benchmark dùng transport HTTP giả lập, không đo tốc độ mạng hay độ chính xác dự báo. Trên 1.000 cạnh/1.200 phần đường mẫu: 4 vị trí truy vấn lúc cache trống, 0 lúc cache đủ; 206 lần tính B0 thay cho 1.100 phần đủ dữ liệu tính riêng, kết quả khớp. Nhóm unknown cố ý không gộp. Báo cáo nằm ở `data/flood/benchmarks/area_flood.json`, có thời gian thực đo từng bước và bộ nhớ Python (không bao gồm native GEOS/PROJ).

Giới hạn mô hình giữ nguyên: B0 cộng thành phần triều và mưa vượt thoát nước, không mô phỏng thủy lực hay lưu trạng thái nước tồn đọng. Mưa 0 trong 12 giờ vẫn có thể H_water > 0 do triều. Kết quả có đủ dữ liệu luôn là `model_status=UNCALIBRATED`, không được mô tả là đã kiểm chứng ngập thật.

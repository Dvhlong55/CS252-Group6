# H_water toàn vùng — MVP đã triển khai

Pipeline chạy độc lập với M2: đọc payload đường → chia ô 500 m → lấy mưa/triều dùng chung → gom nhóm tham số chính xác → tính B0 → xuất snapshot bất biến và bản đồ offline.

**Phạm vi hiện tại:** tái dựng lịch sử (`historical_reconstruction`). M2 để trống; đường/cao độ/polygon mẫu là giả lập. Chưa có polygon hành chính hoặc toàn bộ đường thật Bình Thạnh. `--mode forecast` báo `FORECAST_NOT_IMPLEMENTED`; không dùng thực đo để giả làm dự báo tương lai. Các bước MVP 1–6 trong plan đã có code; bước forecast là phần phát triển tiếp theo.

## Chạy ngay, không cần mạng

Từ thư mục gốc repository, sau khi tạo `.venv`:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m src.flood_predictor.area --at 2026-02-21T07:00:00+07:00
```

Mặc định dùng:

- `configs/areas/binh_thanh.json`: polygon vuông giả lập 1 km, lưới 500 m, EPSG:32648.
- `tests/fixtures/area_roads.json`: 10 cạnh, gồm đường cùng nhóm, đường cao hơn, cầu, hai chiều, đường cắt nhiều ô, cấu trúc unknown và một cạnh thiếu cao độ.
- `tests/fixtures/area_rain.json`: hai chuỗi mưa **giả lập**, cửa sổ có đủ 12 giờ trước t0 mẫu.
- `tests/fixtures/area_phu_an_observed.csv`: cực trị **giả lập** đúng schema Phú An; URL nguồn có tiền tố `synthetic-fixture:`.

Kết quả mẫu lúc 07:00 ngày 21/02/2026: 10 bản ghi, 12 phần đường, 4 ô, 9 nhóm; 9 cạnh có độ sâu, 1 `NO_DATA` vì thiếu cao độ. `demo-a` và `demo-b` có H_water 0,32 m; `demo-e` qua nhiều ô có max 0,34 m; `demo-d` không liên thông triều có 0,02 m. Đây là kiểm tra phần mềm bằng dữ liệu giả lập, không phải kết luận ngập thực tế.

Muốn thử mặt đường cùng cao độ hoặc tích lũy mưa 12 giờ:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --at 2026-02-21T07:00:00+07:00 --elevation-mode assumed --assumed-elevation-m 1.2 --rain-window-hours 12
```

`provided` giữ cao độ trong payload, null vẫn null. `assumed` chủ động dùng cao độ kịch bản, bỏ qua cao độ payload. Với mọi tham số, thứ tự ưu tiên là override cạnh → override ô → mặc định vùng; null khai báo rõ không bị thay bằng giá trị mặc định. `--assumed-elevation-m` đặt mặc định vùng, không ghi đè override cạnh/ô.

## Dùng mưa Open-Meteo thật và triều Phú An đã tải

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --at 2026-02-21T07:00:00+07:00 --rain-source open-meteo --phu-an-csv "DUONG_DAN/phu_an_observed.csv"
```

Thay đường dẫn CSV bằng kết quả từ `python -m src.flood_predictor.phu_an ...` ở [hướng dẫn nguồn dữ liệu](README.md). Chọn bản tin chứa cực trị tại t0 hoặc hai cực trị khác loại bao quanh t0; bản tin mới nhất không đảm bảo bao phủ một ngày cũ. Không trộn CSV forecast vào historical. Chưa có bộ crawler tự tìm mọi bản tin theo ngày.

Mỗi ô có đường dùng một điểm đại diện; không gọi API từng đường. Lượt đầu gọi từng điểm của ô, chưa batch nhiều tọa độ vào một HTTP request. Chưa tự suy đoán hai điểm cùng ô nguồn Open-Meteo, kể cả khi provider trả về cùng tọa độ hoặc số mưa. Phương án giữ cache theo điểm đại diện được chọn để bảo toàn đúng tham số truy vấn. Xem [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) về dữ liệu ERA5; lưới tính 500 m không có nghĩa mưa có độ phân giải 500 m.

Cache mưa có TTL 24 giờ và khóa chứa URL/điểm, mô hình ERA5, khoảng ngày, revision và phiên bản chuẩn hóa. `--refresh` ép tải lại; `--data-revision <ten>` tách revision. Mapping có khóa từ graph, hình học/thuộc tính, polygon, grid, CRS và phiên bản thư viện. Đọc Phú An một lần mỗi run, chuẩn bị triều tại t0 một lần, không đọc CSV lại cho từng cạnh. Lỗi API của một nguồn tạo missing cho các ô liên quan; không tự thay bằng 0. `inputs.json` giữ tổng mưa đã dùng, cực trị/nguồn, checksum và thời điểm tải để giải thích hoặc tái tính kết quả B0.

## Đầu ra và cách tra cứu

CLI in đường dẫn snapshot và `map.html`. Mở trực tiếp HTML trong trình duyệt; không cần server, key bản đồ, CDN hoặc mạng. Bản đồ có lớp đường, ô max/mean, phóng to/kéo, bảng cạnh và chi tiết nguồn. Ô thiếu một phần dữ liệu được gạch xám; giá trị biết được chỉ nằm trong các trường chẩn đoán. Đường/cầu chồng lên nhau có thể che màu nhau; chọn đúng cạnh trong bảng để xem riêng.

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
    map.html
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

Cạnh thiếu bất kỳ phần nào hoặc đi ra ngoài polygon có `h_water_m=null`; `known_max_depth_m` và `known_length_fraction` chỉ mô tả phần đã biết. Cạnh hoàn toàn ngoài vùng vẫn có bản ghi `OUTSIDE_AREA`. Tổng hợp vùng loại trùng hai chiều chỉ khi `physical_segment_id` đã xác nhận cùng geometry/thuộc tính; còn lại tính chiều dài cạnh có hướng. Không gán giá trị max của ô cho mọi địa chỉ trong ô. Tra địa chỉ thật → cạnh thật đang chờ M2.

## Tích hợp M2 sau này

Không có code tải graph, lấy cao độ hay routing M2 trong thay đổi này. `--road-source m2` trả `M2_NOT_CONFIGURED`. Hiện thực `M2RoadProvider.load_edges(area_id)` trong `road_provider.py` để trả đúng [hợp đồng M2](../../docs/architecture/m2_flood_input_contract.md); các bước sau giữ nguyên.

| Trường M2 | Yêu cầu |
|---|---|
| `schema_version`, `graph_version`, `crs` | `1.0`, phiên bản graph, `EPSG:4326` |
| `edge_id`, `geometry` | ID duy nhất; LineString/MultiLineString 2D lon/lat hợp lệ, không tự giao hoặc đi lặp |
| `road_elevation_m` | Mét; null nếu chưa có |
| `elevation_source`, `vertical_datum` | measured/estimated/assumed/missing; mốc cao độ, có thể unknown |
| `road_structure_class` | ground/bridge/tunnel/elevated/unknown |
| `physical_segment_id`, `layer`, `length_m`, `name`, `u/v/key`, `elevation_uncertainty_m` | Tùy chọn; chiều dài dùng trong model được tính từ hình học |

`area_polygon`, thoát nước, mask liên thông triều, offset đổi mốc và identity transfer nằm trong cấu hình module ngập. Không có hiệu chỉnh mốc tự động: offset 0 của cấu hình mẫu là giả định. Profile cao độ chưa được sử dụng; mọi phần đường kế thừa giá trị cao độ cấp cạnh. Không làm tròn cao độ để ép gom nhóm. `unknown` giữ riêng theo edge_id.

## Kiểm thử và benchmark

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests/test_suite -p 'test_*.py' -v
.venv\Scripts\python.exe -m tests.benchmark.area_flood_benchmark --copies 100
```

Benchmark dùng transport HTTP giả lập, không đo tốc độ mạng hay độ chính xác dự báo. Trên 1.000 cạnh/1.200 phần đường mẫu: 4 vị trí truy vấn lúc cache trống, 0 lúc cache đủ; 206 lần tính B0 thay cho 1.100 phần đủ dữ liệu tính riêng, kết quả khớp. Nhóm unknown cố ý không gộp. Báo cáo nằm ở `data/flood/benchmarks/area_flood.json`, có thời gian thực đo từng bước và bộ nhớ Python (không bao gồm native GEOS/PROJ).

Giới hạn mô hình giữ nguyên: B0 cộng thành phần triều và mưa vượt thoát nước, không mô phỏng thủy lực hay lưu trạng thái nước tồn đọng. Mưa 0 trong 12 giờ vẫn có thể H_water > 0 do triều. Kết quả có đủ dữ liệu luôn là `model_status=UNCALIBRATED`, không được mô tả là đã kiểm chứng ngập thật.

# Địa chỉ → tọa độ cho khu vực thí điểm Bình Thạnh

`geocoding.py` dùng Photon/OpenStreetMap, chỉ cần thư viện chuẩn Python. Module trả WGS84 `latitude`, `longitude`, địa chỉ đã khớp, loại kết quả và các phương án khác. Tọa độ lấy từ dịch vụ geocoding, không tự suy ra từ tên đường bằng công thức.

## Gọi trong Python

```python
from src.input_understanding.geocoding import geocode_address

location = geocode_address("144 Điện Biên Phủ, Bình Thạnh, TP.HCM")
if location["status"] in ("MATCHED", "SELECTED"):
    latitude = location["latitude"]
    longitude = location["longitude"]
    print(latitude, longitude, location["matched_address"])
else:
    print(location["status"], location["candidates"])
```

Đã chạy thử truy vấn trên, dịch vụ trả `latitude=10.7961974`, `longitude=106.7035178`, địa chỉ khớp `144 Điện Biên Phủ, Khu phố 58, Gia Định, Thành phố Hồ Chí Minh, Việt Nam`. Tên đơn vị hành chính trong dữ liệu có thể khác nhãn Bình Thạnh của vùng thí điểm. `MATCHED` là khớp chuỗi địa chỉ trong dữ liệu, không phải chứng nhận độ chính xác thực địa.

## Chạy từ terminal

```powershell
.venv\Scripts\python.exe -m src.input_understanding.geocoding "144 Điện Biên Phủ, Bình Thạnh, TP.HCM"
```

Dùng `--output data/geocoding/location.json` để lưu JSON. Kết quả ví dụ đã chạy nằm ở `data/geocoding/example.json` (file sinh ra, không commit Git).

| Status | Ý nghĩa |
|---|---|
| `MATCHED` | Chỉ có một kết quả khớp số nhà + đường hoặc tên địa điểm; được chọn tự động |
| `APPROXIMATE` | Có một kết quả nhưng chưa khớp đủ; có thể chỉ là điểm đại diện đường/khu vực |
| `AMBIGUOUS` | Có nhiều phương án; tọa độ cấp ngoài cùng là null, từng phương án có tọa độ riêng |
| `NOT_FOUND` | Không có ứng viên phù hợp trong vùng tìm kiếm; không thay bằng tọa độ mặc định |
| `SELECTED` | Người gọi đã chỉ định `candidate_id` từ danh sách ứng viên |

Khi cần chọn một ứng viên đã xem, truyền `candidate_id="N..."` vào hàm hoặc `--candidate-id N...` vào CLI. Đây là ID OSM có tiền tố N/W/R, không phải thứ tự trong danh sách. CLI trả mã 0 cho `MATCHED/SELECTED`, 2 cho các trường hợp cần làm rõ, 1 cho lỗi đầu vào hoặc dịch vụ. Lỗi mạng không được lưu thành một kết quả “không tìm thấy”.

## Ghép với module mưa/triều

CLI lịch sử nhận thêm `--address`; không dùng đồng thời với `--latitude/--longitude`:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --address "144 Điện Biên Phủ, Bình Thạnh, TP.HCM" --start 2026-02-20 --end 2026-02-21 --phu-an-csv "data/flood/phu_an/<run_id>/phu_an_observed.csv"
```

Thay `<run_id>` bằng thư mục bản tin đã tải. Luồng này chuyển địa chỉ thành tọa độ trước khi gọi Open-Meteo, lưu kết quả geocoding trong trường `location` của manifest và giữ tọa độ ô lưới mưa thực tế ở metadata nguồn. Vị trí địa chỉ và tâm ô lưới thời tiết có thể khác nhau.

Nếu không có `--phu-an-csv`, chương trình dùng luồng Marine API hiện có. Muốn chỉ định một ứng viên địa chỉ, dùng `--location-candidate N...`. `APPROXIMATE/AMBIGUOUS/NOT_FOUND` không tự kích hoạt tải thời tiết; chương trình in danh sách để người dùng sửa địa chỉ hoặc chọn ứng viên rõ ràng.

## Phạm vi và cấu hình

- Giữ nguyên địa chỉ gốc để truy vết. Chuẩn hóa Unicode/khoảng trắng và bỏ các hậu tố khu vực quen thuộc sau dấu phẩy (Bình Thạnh, TP.HCM, Việt Nam, phường dạng số) khỏi chuỗi gửi đi; số nhà và tên đường được giữ. Việc ưu tiên vị trí thực hiện bằng tọa độ trung tâm và hộp tìm kiếm.
- `PILOT_BBOX=(106.675, 10.775, 106.78, 10.87)` theo thứ tự tây, nam, đông, bắc là **hộp tìm kiếm thử nghiệm**, chứa cả vùng lân cận. Không xem đây là ranh giới hành chính Bình Thạnh chính xác; kết quả ghi `scope.boundary_verified=false`. Khi M2 có polygon, có thể thêm bước xác định điểm nằm trong vùng.
- `PhotonGeocoder(bbox=(west,south,east,north))` cho phép thay hộp tìm kiếm. Kết quả ngoài hộp hoặc ngoài Việt Nam bị loại cả ở phía client.
- Nếu nhiều ứng viên khớp, module không âm thầm lấy phần tử đầu tiên. Nếu chỉ khớp cấp đường, tọa độ là điểm đại diện và được ghi `approximate`.
- Cache JSON nằm ở `data/geocoding/`, giữ kết quả có ứng viên 7 ngày, kết quả rỗng 1 giờ. Cùng truy vấn và cấu hình dùng lại cache, không gọi web. Cache lỗi được bỏ qua để tải lại. `--cache-dir` hoặc tham số `cache_dir` đổi nơi lưu.
- Biến môi trường `PHOTON_ENDPOINT` hoặc tham số `endpoint` thay máy chủ mà không sửa mã. Mặc định là `https://photon.komoot.io/api/`; HTTP chỉ được hỗ trợ cho localhost khi tự chạy dịch vụ.
- Giới hạn một yêu cầu mỗi 1,1 giây trong một process, khóa khi có nhiều thread, User-Agent riêng. Không tự quét địa chỉ hoặc chạy batch; với triển khai nhiều process/người dùng cần bộ giới hạn chung và máy chủ phù hợp.
- Không thêm dependency; không có API key cho endpoint demo hiện tại. Photon cho phép dùng demo với lượng yêu cầu vừa phải, có thể giới hạn và không bảo đảm luôn sẵn sàng. [Điều kiện dùng Photon](https://github.com/komoot/photon#demo-server).

Geocoding trả tọa độ; bước tiếp theo dùng [`smartroute.routing.edge_lookup`](../smartroute/routing/edge_lookup.py) để ánh xạ `(latitude, longitude)` sang `edge_id` của M2. Module đo khoảng cách tới toàn bộ hình học cạnh, giới hạn mặc định 300 m, và trả `graph_version`, khoảng cách cùng các ID đồng khoảng cách trong `candidate_edge_ids`. Tọa độ không xác định được chiều đi hoặc tầng đường; khi nhiều cạnh trùng vị trí, module chọn ID nhỏ nhất theo thứ tự số `(u, v, key)` và giữ các ứng viên để caller kiểm tra.

```powershell
.venv\Scripts\python.exe -m src.smartroute.routing.edge_lookup --lat 10.81 --lon 106.71
```

Graph mặc định là bản M2 đã bổ sung cao độ trong `data/graphs/elevation/`, cùng phiên bản dùng cho M5. Sau khi chọn cạnh, gọi `EdgeTelemetryEstimator.h_telemetry(edge_id, t0)` để tính độ sâu tại `t0`; xem [ví dụ tích hợp](../flood_predictor/AREA_GUIDE.md). M5 lấy cao độ từ RoadInput, còn liên thông thủy lực từ cấu hình. Không tự tái sử dụng CSV mưa của địa chỉ khác chỉ vì có cùng trạm Phú An.

Nguồn và ghi công: © OpenStreetMap contributors, ODbL; Photon. API sử dụng `q`, `bbox`, `lat/lon`, trả điểm GeoJSON theo thứ tự `[longitude, latitude]`, được chuyển thành hai trường rõ ràng. [Tài liệu Photon API](https://github.com/komoot/photon/blob/master/docs/api-v1.md).

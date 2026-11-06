# Hợp đồng đầu vào M2 → module dự báo ngập

Cập nhật 05/11/2026. M5 đọc graph M2 offline qua `M2RoadProvider` và dùng polygon quận Bình Thạnh cũ từ M2. M2 cung cấp ID, hình học, chiều dài, tag cầu/hầm và cao độ FABDEM theo EGM2008 khi có; công trình chưa có cao độ giữ `null`. Giao diện truy vấn M5 nhận `edge_id, t0` và trả `H_telemetry` tại đúng `t0`. Xem [hướng dẫn chạy](../../src/flood_predictor/AREA_GUIDE.md).

## 1. Ranh giới trách nhiệm

M2 cung cấp danh sách đoạn đường, hình học và cao độ/metadata khi có. Module ngập nhận dữ liệu đó, chia vùng, lấy mưa/triều, tính H_telemetry và xuất kết quả theo `edge_id`.

Module ngập **không cần đối tượng graph, danh sách node hoặc thuật toán routing** để tính toàn vùng. Mỗi đoạn đường chỉ cần một bản ghi theo hợp đồng này. Một adapter ở thời điểm tích hợp sẽ chuyển dữ liệu nội bộ M2 sang cấu trúc chung.

Polygon khu vực, nguồn thời tiết, chế độ lịch sử/dự báo và các tham số thủy văn được cấu hình trước cho module ngập. `edge_id` và `t0` là hai đầu vào mỗi truy vấn. Không yêu cầu M2 biết API mưa/triều hoặc tự xác định khả năng thoát nước.

Ánh xạ tọa độ thuộc [`smartroute.routing.edge_lookup`](../../src/smartroute/routing/edge_lookup.py), trước M5: `EdgeLookup.from_road_input(payload).nearest(latitude, longitude)` trả ID cùng `graph_version`. Khoảng cách đo tới hình học cạnh, giới hạn mặc định 300 m. Các cạnh đồng khoảng cách được trả trong `candidate_edge_ids`; caller cần phân biệt chiều/tầng khi có thêm ngữ cảnh. Module không dùng snap node của router để suy ra cạnh.

## 2. Dữ liệu M2 cần xuất sau này

### Thông tin chung của một bộ đường

| Trường | Kiểu | Bắt buộc | Ý nghĩa và giá trị giả lập hiện tại |
|---|---|---|---|
| `schema_version` | string | Có | Phiên bản hợp đồng, bắt đầu `1.0` |
| `graph_version` | string | Có | Phiên bản bộ đường; fixture dùng `fixture-v1`, không có nghĩa đã có graph thật |
| `crs` | string | Có | Adapter chuẩn hóa về `EPSG:4326`; GeoJSON theo thứ tự `[longitude, latitude]` |
| `edges` | array | Có | Danh sách các đoạn đường; hiện dùng 6–10 bản ghi giả lập |

### Thuộc tính từng đoạn đường

| Trường | Kiểu/đơn vị | Mức yêu cầu | Mục đích / xử lý khi thiếu |
|---|---|---|---|
| `edge_id` | string | Bắt buộc | ID duy nhất trong bộ đường, giữ nguyên khi trả kết quả; fixture như `demo-e01` |
| `geometry` | GeoJSON LineString hoặc MultiLineString | Bắt buộc | Ánh xạ vào vùng, chọn vị trí lấy mưa và hiển thị bản đồ; không thay bằng tâm quận khi thiếu |
| `road_elevation_m` | number hoặc null, mét | Trường bắt buộc, giá trị cho phép null | Cao độ mặt đường, ưu tiên giá trị thấp nhất dọc đoạn cho B0. `null` không đồng nghĩa 0 |
| `elevation_source` | `measured`, `estimated`, `assumed`, `missing` | Bắt buộc | Phân biệt cao độ đo, ước lượng, giả định và thiếu; fixture ghi `assumed` hoặc `missing` |
| `vertical_datum` | string | Bắt buộc | Mốc cao độ nếu biết; `unknown` khi chưa có; fixture dùng `assumed_common_datum` |
| `road_structure_class` | `ground`, `bridge`, `tunnel`, `elevated`, `unknown` | Bắt buộc, cho phép `unknown` | Ngăn gộp sai các đường chồng tầng; fixture ghi rõ từng trường hợp |
| `length_m` | number, mét | Tùy chọn | Nếu không có, module ngập tính từ geometry sau khi chiếu sang CRS tính mét |
| `name` | string hoặc null | Tùy chọn | Nhãn hiển thị, không dùng thay ID |
| `u`, `v`, `key` | string/int hoặc null | Tùy chọn | Giữ tham chiếu tới graph có hướng khi M2 đã có; không cần để chạy mô hình ngập |
| `physical_segment_id` | string hoặc null | Tùy chọn | Nhận biết hai chiều cùng mặt đường để chia sẻ trạng thái và tránh đếm trùng thống kê |
| `layer` | int hoặc null | Tùy chọn | Phân biệt tầng khi các đường giao nhau trên bản đồ |
| `elevation_uncertainty_m` | number >= 0 hoặc null | Tùy chọn | Chất lượng cao độ; chưa dùng để tự tạo khoảng tin cậy cho H_water |
| `elevation_profile` | array `{distance_m, elevation_m}` hoặc null | Nâng cấp sau | Cao độ theo chiều dài để tính chính xác hơn khi một cạnh cắt nhiều vùng |

M2 chỉ cần hỗ trợ các trường bắt buộc ở phiên bản đầu. Các trường cho phép `null/unknown` chưa có dữ liệu có thể để đúng giá trị đó; module ngập không yêu cầu thu thập cho đủ mới chạy.

`edge_id` là khóa opaque đối với module ngập: M5 không phân tích cấu trúc của chuỗi. Export M2 và mapper dùng ID chuẩn `u:v:key` của cạnh có hướng `(u,v,key)`; fixture vẫn có thể dùng ID như `demo-a`. Khóa kết quả đầy đủ gồm `graph_version + edge_id + valid_at` (và `as_of` với dự báo). Không nối ID giữa hai phiên bản graph khác nhau.

## 3. Tham số không bắt buộc lấy từ M2

| Tham số | Bên cung cấp hiện tại | Cấu hình thử nghiệm |
|---|---|---|
| `area_id`, `area_polygon`, `area_version` | Cấu hình vùng của module ngập | Polygon giả lập có nhãn, hoặc polygon nghiên cứu do nhóm cung cấp |
| `t0`, `run_issued_at`, `mode` | Lệnh gọi module ngập | Thời gian có múi giờ; lịch sử/dự báo tách biệt |
| `grid_size_m`, gốc lưới | Cấu hình chia vùng | 500 m ban đầu, cấu hình được |
| `rain_window_hours` | Cấu hình mô hình | 1 giờ mặc định hoặc 12 giờ khi người chạy chọn |
| `basin_connected` | Cấu hình thủy văn theo đoạn/vùng | Demo có giá trị true/false chủ động, kèm provenance `assumed` |
| `drainage_capacity_mm_h` | Cấu hình thủy văn theo đoạn/vùng | 0 mặc định của prototype, ghi là giả định, không phải số đo |
| `tide_to_road_offset_m` | Cấu hình chuyển mốc | 0 cho kịch bản cùng mốc giả định; chưa coi là phép đổi mốc đã kiểm chứng |
| `local_tide_transfer_id` | Cấu hình mô hình triều | `identity` cho prototype |
| Nguồn mưa, trạm triều, cache, nội suy | M4/M5 hiện có và cấu hình nguồn | Open-Meteo và Phú An |

Nếu M2 sau này có `basin_connected` hoặc mã vùng thoát nước, adapter có thể chuyển thành override có nguồn gốc; không đưa chúng thành điều kiện bắt buộc của M2 hiện tại.

Thứ tự lấy tham số thủy văn: **override theo đoạn → theo vùng → cấu hình mặc định của lần chạy**. Mỗi giá trị hiệu dụng phải giữ nhãn nguồn. Thiếu một trường không có mặc định đã khai báo thì trả `NO_DATA` cho phần đường liên quan, không âm thầm suy ra từ khoảng cách tới sông.

### Hai chế độ cao độ độc lập với nguồn đường

- `elevation_mode=provided`: dùng `road_elevation_m` trong payload, từ fixture hoặc M2 thật. Giá trị null tạo `NO_DATA`; không tự rơi về cao độ giả định chung. Fixture có thể chứa các giá trị khác nhau với `elevation_source=assumed` để kiểm tra gom nhóm.
- `elevation_mode=assumed`: dùng cao độ kịch bản cấu hình theo đoạn → vùng → toàn khu vực. Việc bỏ qua cao độ payload là lựa chọn chủ động của chế độ này và phải ghi trong manifest. Không có giá trị giả định đã khai báo thì vẫn `NO_DATA`.

Nguồn đường `fixture/m2` và chế độ cao độ `provided/assumed` là hai lựa chọn riêng. Dữ liệu đến từ M2 không tự động có nghĩa cao độ đã được đo chính xác.

## 4. Payload tối thiểu minh họa

Tọa độ và cao độ dưới đây chỉ tạo một đoạn giả lập để kiểm tra giao diện; không mô tả đường đã khảo sát:

```json
{
  "schema_version": "1.0",
  "graph_version": "fixture-v1",
  "crs": "EPSG:4326",
  "edges": [
    {
      "edge_id": "demo-e01",
      "name": "Đoạn đường giả lập A",
      "geometry": {
        "type": "LineString",
        "coordinates": [[106.7000, 10.8000], [106.7020, 10.8000]]
      },
      "road_elevation_m": 1.20,
      "elevation_source": "assumed",
      "vertical_datum": "assumed_common_datum",
      "road_structure_class": "ground"
    }
  ]
}
```

Vùng giả lập phải có polygon riêng trong `AreaConfig` và bao phủ các đường fixture. Không dùng tọa độ mẫu để tuyên bố đã có toàn bộ mạng đường Bình Thạnh.

## 5. Giao diện provider

```python
class RoadProvider:
    def load_edges(self, area_id: str) -> dict:
        """Trả payload theo schema 1.0, không lấy mưa/triều."""
        ...

provider = M2RoadProvider()
area_config = load_area_config("configs/areas/binh_thanh_m2.json")
road_input = provider.load_edges(area_config["area_id"])
mapping = build_area_mapping(area_config, road_input)
```

Lời gọi chạy đầy đủ nằm trong `run_area(...)` của `src/flood_predictor/area.py`. [`EdgeTelemetryEstimator`](../../src/flood_predictor/telemetry.py) giữ các thiết lập đó cho truy vấn từng cạnh: `m5.h_telemetry(edge_id, t0)` trả số mét hoặc `None`; `m5.estimate(edge_id, t0)` trả bản ghi có metadata. `t0` phải có múi giờ; `valid_at` chuẩn hóa UTC và không làm tròn về giờ. Chế độ fixture tiếp tục dùng `FixtureRoadProvider` với cấu hình vùng demo riêng.

## 6. Kiểm tra hợp đồng và xử lý thiếu dữ liệu

- Lỗi cấu trúc như thiếu/đúp ID, geometry sai hoặc CRS không hợp lệ: từ chối payload với danh sách lỗi trước khi gọi API thời tiết. Không bỏ lặng lẽ đoạn bị lỗi.
- Danh sách đường rỗng: báo `EMPTY_ROAD_INPUT`, không công bố snapshot “phủ toàn vùng” và không sinh đường ngẫu nhiên để lấp.
- Thiếu cao độ, kiểu cấu trúc unknown hoặc mốc cao độ unknown không phải lỗi JSON. Giữ bản ghi, áp dụng chế độ cao độ/giả định đã chọn và ghi `NO_DATA` hoặc `UNCALIBRATED` phù hợp.
- Đường `road_structure_class=unknown` không gộp với cầu/đường mặt đất đã biết. Nếu không có metadata tầng/đoạn vật lý để phân biệt, giữ các đường unknown thành nhóm riêng theo edge khi có nguy cơ trùng hình học; không giả định chung mặt đường.
- Khi không có `physical_segment_id`, giữ bản ghi có hướng và không suy ra hai hình học giống nhau chắc chắn cùng mặt đường. Thống kê chiều dài cần ghi rõ tính theo cạnh có hướng; chỉ công bố thống kê đoạn vật lý khi đã có cách loại trùng đáng tin cậy.
- Nếu `elevation_profile` chưa có, dùng giá trị thấp nhất cấp cạnh cho các phần giao và gắn nhãn kế thừa; không tạo ra các điểm cao độ giả.
- M2 thay phiên bản hoặc hình học/thuộc tính: xây lại mapping và snapshot phụ thuộc; không nối kết quả cũ bằng ID đơn lẻ.

## 7. Phần module ngập trả lại

```text
graph_version, edge_id, valid_at (= t0 chuẩn hóa UTC), mode
h_telemetry_m, h_water_m (tên tương thích), tidal_depth_m, rain_ponding_m
known_length_fraction, model_status, data_status, reason_codes
elevation_used_m hoặc tham chiếu phần đường, assumptions, source_revisions
```

`snapshot_id` chỉ có khi xuất snapshot; `as_of` có trong kết quả dự báo. Truy vấn đơn cạnh không tạo snapshot. Thiếu dữ liệu trả `h_telemetry_m=null`; giá trị `0.0` chỉ biểu thị mô hình tính được cạnh khô. ID không tồn tại báo lỗi.

M6/M7/M8 sau này dùng `graph_version + edge_id` để ghép lại vào graph. Module ngập không xây route, không tạo trọng số xe trong bước này. Khi một cạnh đi qua nhiều vùng, danh sách phần đường là nguồn giải thích chính; không cộng các thành phần từ những phần khác nhau rồi coi đó là cùng một phép tính.

## 8. Thay fixture bằng M2 sau này

1. M2 xuất payload schema 1.0 hoặc có adapter chuyển đổi tương đương.
2. Chạy cùng bộ contract tests đang dùng cho fixture: đơn vị, ID, CRS, geometry và missing data.
3. Chọn `road_source=m2`, dùng graph_version thật và xây lại mapping.
4. So sánh một tập cạnh nhỏ giữa cách tính theo nhóm và cách tính từng cạnh.
5. Giữ nguyên phần lấy mưa/triều, công thức H_water và schema snapshot; chỉ thay nguồn đường.

Không đặt bước hoàn thiện M2 vào điều kiện hoàn thành MVP của module ngập. MVP hiện tại được nghiệm thu trên danh sách đường giả lập; chưa được mô tả là dự báo đầy đủ đường thực của Bình Thạnh.

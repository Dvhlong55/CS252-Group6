# Kế hoạch tính H_water toàn vùng theo nhóm đường và hiển thị heatmap

Ngày lập: 02/11/2026. Cập nhật triển khai 03/11/2026: **MVP bước 1–6 đã có code**, kèm benchmark offline bước 8. Bước 7 forecast và tích hợp M2 thật để phát triển sau. Xem [hướng dẫn chạy](../../src/flood_predictor/AREA_GUIDE.md). Khu vực thí điểm: Bình Thạnh, TP.HCM; polygon và đường mẫu hiện là giả lập.

Cập nhật 03/11/2026 theo yêu cầu người dùng: **M2 tạm để trống**. Module ngập phát triển độc lập bằng `FixtureRoadProvider` theo [hợp đồng đầu vào M2](m2_flood_input_contract.md). Không triển khai lấy graph, lấy cao độ, map-matching hoặc routing M2 trong phạm vi này. Schema, provider fixture, mapping, tính theo nhóm, snapshot, lookup edge_id và bản đồ đã có code. `M2RoadProvider` chỉ là placeholder báo lỗi khi được chọn.

## 1. Kết quả cần đạt

Mỗi lần chạy module với `area_id`, `t0` và chế độ dữ liệu, hệ thống tạo một snapshot H_water cho **toàn bộ đoạn đường trong bộ đầu vào của vùng đã chọn**. Hiện bộ này là fixture; sau này thay bằng dữ liệu M2. Mỗi đoạn đường có bản ghi kết quả riêng, nhưng các giá trị được phép bằng nhau và có thể tham chiếu một kết quả tính dùng chung.

Không gọi API cho từng con đường. Dữ liệu mưa và triều được lấy theo vùng có chung đầu vào, sau đó tái sử dụng cho nhiều đường. Heatmap biểu diễn độ sâu tính được và trạng thái thiếu dữ liệu; truy vấn một địa chỉ chỉ tra snapshot thay vì tải lại toàn vùng.

“Toàn bộ” được đo bằng coverage so với danh sách đoạn đường đầu vào có phiên bản. Chạy đủ 100% fixture không đồng nghĩa đã phủ các đường thật ở Bình Thạnh. Đường thiếu dữ liệu vẫn phải có bản ghi `NO_DATA`, không bị bỏ khỏi kết quả và không mặc định khô.

## 2. Quyết định thiết kế: hai lớp gom nhóm

### Lớp A — Vùng dùng chung dữ liệu đầu vào

`forcing_zone` xác định nguồn mưa và nguồn/biến đổi triều cho một vùng:

```text
forcing_zone = vùng không gian dùng chung rain_source_key + tide_source_key
```

- Mưa: các vị trí được nhà cung cấp ánh xạ tới cùng dữ liệu lưới và cùng cấu hình truy vấn có thể dùng chung một chuỗi mưa.
- Triều: trước mắt dùng dữ liệu Phú An. Các vùng có thể chung chuỗi trạm nhưng khác mặt nạ liên thông, độ trễ hoặc phép đổi mốc cao độ.
- Hai điểm chỉ có cùng số mm ở một giờ không đủ để kết luận chúng luôn dùng chung nguồn. Không gom nguồn chỉ bằng khoảng cách hoặc sự bằng nhau của một lần đo.
- Cùng một nguồn được tải một lần cho cửa sổ thời gian cần thiết, sau đó phân phối tới các vùng sử dụng nguồn đó.

### Lớp B — Nhóm đoạn đường có cùng cách tính độ sâu

`response_group` chứa các đoạn đường có cùng đầu vào hiệu dụng của công thức:

```text
response_group_key = (
    forcing_zone_id,
    road_elevation_m,
    basin_connected,
    drainage_capacity_mm_h,
    tide_to_road_offset_m,
    local_tide_transfer_id,
    road_structure_class,
    parameter_version
)
```

Cùng key, cùng t0 và cùng phiên bản dữ liệu thì gọi `calculate_h_water(...)` một lần, rồi gán kết quả cho mọi thành viên. `local_tide_transfer_id` xác định độ trễ/hiệu chỉnh mực nước địa phương nếu có; MVP dùng identity và ghi là giả định. Cầu, đường trên cao, hầm và đường mặt đất không được gộp chỉ vì chồng lên nhau trên bản đồ.

MVP chỉ gộp khi tham số bằng nhau chính xác. Nếu mỗi đoạn có cao độ khác nhau thì vẫn tính riêng bằng hàm số học nhẹ; lợi ích lớn nhất vẫn là giảm truy cập mạng. Không làm tròn cao độ ngay từ đầu để ép các đường có cùng H_water.

Khi cần gom các giá trị “gần giống”, bổ sung chế độ xấp xỉ có cấu hình và đo sai số so với tính từng đoạn. Với các tham số khác cố định, riêng thành phần triều của B0 thay đổi không quá độ chênh cao độ; điều này hỗ trợ chọn dung sai nhưng không đảm bảo sai số cho các biến khác. Đặc biệt không gom xấp xỉ qua ngưỡng phân loại của M7 khi chưa kiểm tra.

### Ví dụ minh họa, không phải số đo

Giả định triều 1,50 m, mưa vượt thoát nước quy đổi thành 0,02 m; tất cả cao độ cùng mốc:

| Đoạn đường | Vùng nguồn | Cao độ | Liên thông triều | H_water |
|---|---|---:|---|---:|
| A | Z1 | 1,20 m | Có | 0,32 m |
| B | Z1 | 1,20 m | Có | 0,32 m |
| C | Z1 | 1,60 m | Có | 0,02 m |
| D | Z1 | 1,20 m | Không | 0,02 m |

A và B dùng chung một phép tính. C và D cùng kết quả nhưng khác nguyên nhân, không cần ép vào cùng nhóm. Việc nhiều giá trị cuối bằng nhau không làm mất metadata riêng của từng đoạn.

## 3. Phạm vi địa lý và giao diện M2 để trống

Không phụ thuộc vào code M2 trong lúc triển khai plan. Module chỉ đọc một payload đường có schema cố định từ provider. Danh sách đầy đủ, kiểu dữ liệu, quy tắc null và ví dụ JSON nằm trong [m2_flood_input_contract.md](m2_flood_input_contract.md).

| Đầu vào dự kiến từ M2 | Vai trò | Cách dùng trước khi có M2 |
|---|---|---|
| `schema_version`, `graph_version`, `crs` | Phiên bản và hệ tọa độ của bộ đường | `1.0`, `fixture-v1`, `EPSG:4326` |
| `edge_id` | Khóa riêng cho từng đoạn/cạnh có hướng | ID giả lập ổn định, không dùng tên đường làm khóa |
| `geometry` | Hình học đường để chia vùng và vẽ bản đồ | LineString/MultiLineString giả lập có nhãn |
| `road_elevation_m` | Cao độ đầu vào của H_water | Giá trị giả lập theo đoạn, hoặc null để thử thiếu dữ liệu |
| `elevation_source`, `vertical_datum` | Nguồn và mốc cao độ | `assumed`, `assumed_common_datum`; không gán là số đo |
| `road_structure_class` | Phân biệt mặt đất/cầu/hầm/đường trên cao | Gán rõ trong fixture; cho phép `unknown` khi không biết |
| `length_m`, `name`, `u/v/key`, `physical_segment_id`, `layer`, profile/sai số cao độ | Trường tùy chọn phục vụ tổng hợp và tích hợp sau | Có thể để trống; tính chiều dài từ geometry, không yêu cầu topology |

`area_polygon`, t0, kích thước ô, nguồn mưa/triều, khả năng thoát nước, mask liên thông và phép đổi mốc là **cấu hình của module ngập**, không bắt buộc M2 cung cấp. Tham số thủy văn được lấy theo override đoạn → vùng → mặc định đã khai báo, luôn giữ nguồn gốc/giả định.

- Polygon nghiên cứu thuộc `AreaConfig`; giai đoạn fixture có thể dùng polygon giả lập. Không lấy hộp tìm kiếm geocoder làm ranh giới thật của Bình Thạnh.
- `road_source=fixture` là lựa chọn phát triển hiện tại. `road_source=m2` để dành cho adapter tương lai; khi chưa có phải báo `M2_NOT_CONFIGURED`, không tạo kết quả giả dưới tên M2.
- `elevation_mode=provided` dùng cao độ đã có trong payload; null là thiếu dữ liệu. `elevation_mode=assumed` dùng cao độ kịch bản cấu hình riêng. Cả hai độc lập với việc provider là fixture hay M2 thật.
- Hai chiều của cùng mặt đường chỉ chia sẻ kết quả/thống kê đoạn vật lý khi có metadata xác nhận. Với cấu trúc unknown không tự gộp các đường chồng nhau.
- Nếu tất cả đường có cùng cao độ, thoát nước, liên thông và nguồn mưa/triều thì cùng H_water là hợp lệ; không thêm nhiễu để tạo heatmap đa dạng.
- Hoàn thiện M2, tải graph OSM và tính cao độ thực được thực hiện sau bởi người dùng, không đưa thành bước chặn MVP của module ngập.

## 4. Chia vùng không gian

MVP đề xuất dùng lưới vuông với kích thước cấu hình được, bắt đầu thử `500 m`. Đây là đơn vị tổ chức tính toán/hiển thị, không phải tuyên bố dữ liệu mưa có độ phân giải 500 m.

Quy trình xây vùng tĩnh:

1. Chuyển polygon và hình học đường sang hệ tọa độ phẳng phù hợp để tính khoảng cách, diện tích và giao cắt bằng mét. GeoJSON xuất ra dùng WGS84.
2. Tạo lưới có gốc cố định và ID ổn định; cắt ô theo polygon nghiên cứu.
3. Giao cắt hình học đường với các ô. Lưu `edge_piece_id`, `parent_edge_id`, `zone_id`, chiều dài phần giao và thuộc tính M2 tương ứng.
4. Đoạn nằm đúng ranh giới ô phải có quy tắc gán tất định để không đếm hai lần. Kiểm tra tổng chiều dài các phần khớp phần đường trong phạm vi.
5. Đường đi qua nhiều vùng được chia thành các phần tính toán; không chỉ gán theo trung điểm nếu điều đó làm mất một phần ngập.
6. Giữ nguyên danh sách edge từ provider; các phần giao là overlay tham chiếu về `parent_edge_id`. Module ngập không tạo hoặc sửa topology graph M2.
7. Thêm lớp vùng thủy lực/thoát nước khi có dữ liệu. Cắt hoặc tách nhóm tại ranh giới cống, đê, vùng bảo vệ; không gom chỉ vì hai đoạn gần nhau về hình học.

Nếu M2 chỉ có một giá trị cao độ thấp nhất cho cả cạnh dài, có thể dùng nó cho các phần với nhãn `inherited_edge_minimum`; không giả vờ đã biết cao độ từng phần. Bước cải thiện sau là M2 cấp profile cao độ dọc tuyến.

## 5. Lấy và cache mưa/triều

### Mưa Open-Meteo

- Chọn điểm đại diện nằm trong mỗi ô có đường. Lượt thiết lập đầu tiên ánh xạ các điểm này sang dữ liệu nguồn; không geocode từng đường vì payload provider đã có hình học, kể cả khi đó là fixture.
- Lưu tọa độ yêu cầu, tọa độ trả về, model, endpoint, độ phân giải thời gian, cấu hình chọn ô lưới, đơn vị, cửa sổ dữ liệu và thời điểm phát hành/tải.
- Một điểm trả về cùng tọa độ lưới chưa đủ để gộp nếu model, tham số nội suy/hiệu chỉnh độ cao hoặc cách chọn ô khác nhau. Khóa nguồn phải chứa các khác biệt có ảnh hưởng đó; dùng cấu hình truy vấn thống nhất khi so sánh.
- Khóa cache tối thiểu: `provider + product/model + canonical_location + effective_query_parameters + time_window + run_revision`. Gộp chỉ sau khi chứng minh các vị trí dùng cùng chuỗi đầu vào theo cùng cấu hình.
- Nếu chưa xác định chắc ánh xạ lưới nhà cung cấp, giữ cache theo điểm đại diện ô của dự án; vẫn giảm số vị trí truy vấn từ số đường xuống số ô, không gán nhầm dữ liệu chỉ để giảm request.
- Có thể gửi nhiều tọa độ trong một request khi endpoint hỗ trợ; đo cả số HTTP request và số vị trí được truy vấn, không coi batch là miễn phí về hạn mức. Open-Meteo có giao diện truy vấn theo tọa độ và thông tin mô hình/ô lưới. [Weather Forecast API](https://open-meteo.com/en/docs).
- Cửa sổ mưa phải gồm warm-up cần thiết, ví dụ ít nhất 12 giờ trước t0 khi cấu hình tích lũy 12 giờ. Cache đúng nguồn và phiên bản, không dùng chuỗi mưa của một địa chỉ cũ cho mọi vùng theo mặc định.

### Triều Phú An

- Tải/đọc bản tin một lần theo kỳ cập nhật và thời gian cần dùng, không tải lại cho từng ô hoặc từng đường.
- Dùng lại parser hiện có; giữ riêng `observed` và `forecast`, thời điểm phát hành, thời điểm cực trị, URL, SHA-256 và mốc cao độ chưa xác định trong bản tin.
- Chuỗi Phú An có thể là đầu vào chung toàn vùng thí điểm, nhưng chỉ các đoạn `basin_connected=True` mới nhận thành phần ngập triều.
- Nếu chưa có mô hình truyền triều địa phương, dùng cùng chuỗi với `transfer=identity`, gắn giả định. Không biến khoảng cách tới trạm thành một công thức hiệu chỉnh tùy ý.
- Nội suy giữa hai cực trị khác loại theo quy tắc đã có, giới hạn độ dài khoảng; không ngoại suy hoặc làm đầy các khoảng thiếu vượt giới hạn.

Mỗi lần chạy vẫn xử lý toàn vùng, nhưng chỉ tải lại dữ liệu hết hiệu lực hoặc chưa có trong cache. Không bắt buộc gọi web ở mọi lần chạy nếu đầu vào chưa thay đổi.

## 6. Phân biệt tính lịch sử và dự báo

Hiện code có `HistoricalWaterEstimator` cho tái dựng lịch sử; đây là MVP đầu tiên của tính toàn vùng. Chế độ phải được ghi trong snapshot:

| Chế độ | Đầu vào hợp lệ | Điều cần bảo toàn |
|---|---|---|
| `historical_reconstruction` | Mưa ERA5 và triều thực đo đã công bố | Có thể biết dữ liệu sau t0; không gọi đó là dự báo tại t0 |
| `forecast` | Mưa dự báo và bản tin triều dự báo có `issued_at <= run_issued_at` | Chỉ dùng dữ liệu đã sẵn có khi chạy; không lấy thực đo tương lai để lấp thiếu |

MVP không tự chuyển từ chế độ này sang chế độ khác. Để hỗ trợ t0 tương lai, cần bổ sung adapter Weather Forecast và lựa chọn phiên bản bản tin Phú An dự báo. Nếu thiếu dự báo hoặc không có hai mốc triều phù hợp, trả `NO_DATA` cho nhóm bị ảnh hưởng. `t0` là thời điểm cần tính; `run_issued_at` là thời điểm phát hành snapshot, không đồng nhất hai trường.

Kết quả tại thời điểm khởi hành dùng chung cho toàn bộ truy vấn routing theo phạm vi hiện tại của dự án; chưa tính lại tại thời điểm xe đến từng cạnh.

## 7. Luồng xử lý mỗi lần chạy

```mermaid
flowchart TD
    A[AreaConfig + RoadInput từ fixture hoặc M2 sau này + t0] --> B[Đọc hoặc xây mapping đường - vùng]
    B --> C[Danh sách nguồn mưa và triều cần dùng]
    C --> D[Đọc cache / tải phần thiếu]
    D --> E[Chuẩn hóa đầu vào tại t0 theo từng nguồn]
    E --> F[Gom response_group và tính H_water]
    B --> F
    F --> G[Gán cho phần đường và tổng hợp cạnh M2]
    G --> H[Kiểm tra coverage và tạo snapshot]
    H --> I[Routing M6/M7/M8]
    H --> J[Đường tô màu + bản đồ vùng]
    H --> K[Tra địa chỉ / tọa độ / edge_id]
```

Chi tiết:

1. Kiểm tra cấu hình, polygon/graph version, t0 có múi giờ, mode và cao độ/giả định.
2. Nạp mapping tĩnh đã lưu; chỉ xây lại khi graph, polygon hoặc zoning config thay đổi.
3. Tạo tập khóa nguồn duy nhất, chuẩn bị cửa sổ thời gian và tải có giới hạn tần suất.
4. Tính mưa tích lũy và mực nước tại t0 một lần cho mỗi nguồn/biến đổi triều.
5. Tạo các nhóm tham số, gọi `calculate_h_water` một lần mỗi nhóm. Giữ nguyên công thức B0 trong bước này để đo riêng tác động của việc gom nhóm.
6. Gán kết quả cho tất cả phần đường. Tổng hợp về cạnh gốc theo quy tắc ở mục 8.
7. Kiểm tra số cạnh, tính hợp lệ đơn vị, trạng thái thiếu và nguồn dữ liệu.
8. Ghi artifacts vào thư mục snapshot mới. Chỉ chuyển con trỏ `latest` sau khi toàn bộ artifact hợp lệ đã được ghi; lỗi ghi không làm hỏng snapshot trước.
9. Trả `snapshot_id`, thời điểm hiệu lực, trạng thái chạy, số cạnh có/thiếu dữ liệu và đường dẫn đầu ra. M6/router đọc một snapshot cố định trong mỗi truy vấn.

Hướng tối ưu: chi phí mạng tỷ lệ với số nguồn/vị trí truy vấn, không tỷ lệ số đường. Tính theo nhóm tỷ lệ với số nhóm tham số; vẫn cần bước gán O(số phần đường + số cạnh) để xuất coverage đầy đủ. Không tuyên bố một lần gọi API là đủ trước khi biết vùng ánh xạ sang bao nhiêu nguồn.

## 8. H_water của cạnh, của đường và của vùng

### Cạnh routing

- Cạnh nằm trọn trong một nhóm: dùng trực tiếp H_water của nhóm.
- Cạnh đi qua nhiều nhóm: MVP lấy **max H_water của các phần có đủ dữ liệu** làm đại lượng quyết định vượt ngưỡng, nhưng chỉ công bố `h_water_m` đầy đủ nếu mọi phần cần thiết đều có dữ liệu.
- Nếu một phần thiếu dữ liệu: `h_water_m=null`, trạng thái `NO_DATA`; có thể kèm `known_max_depth_m` và `known_length_fraction` để chẩn đoán, không coi phần còn lại là khô.
- Max không dùng thay trung bình khi cần mô hình thời gian đi qua nước. Giai đoạn sau có thể tính thời gian theo từng phần rồi cộng, trong khi tiêu chí vượt ngưỡng vẫn xét đoạn sâu nhất.
- Một tên đường dài có nhiều cạnh và nhiều H_water; API theo tên đường trả danh sách đoạn hoặc thống kê kèm vị trí sâu nhất, không ép cả tên đường về một giá trị duy nhất.

### Vùng hiển thị

Mỗi ô có thể có nhiều response_group. Lưu `h_max_m`, `h_mean_length_weighted_m`, số cạnh/phần đường và tỷ lệ chiều dài có dữ liệu. Mean có trọng số chiều dài chỉ dùng cho hiển thị/tóm tắt, không thay H_water của cạnh trong routing.

Không cộng chiều dài hai lần khi đường hai chiều trùng hình học: dùng mapping đoạn vật lý hoặc quy tắc loại trùng rõ ràng cho thống kê bản đồ; vẫn giữ đủ cạnh có hướng cho routing.

## 9. Heatmap và bản đồ đường

Phiên bản đầu ưu tiên hai lớp có thể đối chiếu với nhau:

1. **Lớp đường tô màu:** mỗi edge piece mang màu theo H_water, popup hiển thị độ sâu, t0, cao độ M2/giả định, nguồn mưa/triều và trạng thái.
2. **Lớp vùng tô màu:** mỗi ô dùng `h_max_m` mặc định và có tùy chọn xem mean theo chiều dài. Chú giải ghi rõ là thống kê độ sâu trên đường trong ô, không phải nước phủ mọi vị trí trong cả ô.

Phân lớp màu ban đầu có thể dùng 0; (0–0,05]; (0,05–0,20]; (0,20–0,30]; >0,30 m. Đây là mức hiển thị đề xuất, không phải ngưỡng bảo đảm xe đi được; biên và đơn vị phải được thống nhất trong cấu hình. Màu xám/hatch cho `NO_DATA`; không dùng màu khô cho thiếu dữ liệu. Khi ô chỉ có một phần dữ liệu, hiển thị tỷ lệ coverage và dấu hiệu riêng.

Lớp “heatmap mượt” có thể bổ sung sau như hiệu ứng trực quan. Không lấy ảnh màu hoặc phép làm mượt Gaussian làm đầu vào tính lại H_water/routing; cách đó có thể làm loãng điểm ngập hoặc lan màu qua sông/đê/cầu. Không làm mượt qua ranh giới thủy lực, không vẽ giá trị ở vùng không có dữ liệu rồi gọi đó là dự báo.

Giữ cùng thang màu giữa các t0 để so sánh. Bộ lọc thời gian phải cập nhật đồng thời lớp đường, lớp vùng và snapshot metadata, tránh hiển thị các phiên bản khác nhau.

## 10. Schema và giao diện dự kiến

```text
AreaConfig:
  area_id, polygon, area_version, graph_version, grid_size_m, mode
  road_source, fixture_path?, input_schema_version
  elevation_mode, assumed_elevation_m?, rain_window_hours
  drainage_defaults, tide_transfer_config, interpolation_config

EdgeZoneMapping:
  edge_piece_id, parent_edge_id, zone_id, geometry, length_m
  elevation_m, elevation_source, basin_connected, drainage_profile_id
  bridge_tunnel_layer, response_group_id, mapping_version

GroupPrediction:
  response_group_id, t0, h_water_m, tidal_depth_m, rain_ponding_m
  model_status, data_status, reason_codes, input_source_keys

EdgePrediction:
  edge_id, snapshot_id, t0, h_water_m, known_max_depth_m
  known_length_fraction, model_status, data_status, reason_codes

ZoneSummary:
  zone_id, snapshot_id, h_max_m, h_mean_length_weighted_m, coverage_fraction

SnapshotManifest:
  snapshot_id, run_issued_at, t0, mode, versions, source_revisions
  edge_count_expected, edge_count_returned, edge_count_with_depth
  status, api_request_count, unique_source_count, timings, assumptions
```

Tách `model_status=UNCALIBRATED` khỏi `data_status=AVAILABLE/NO_DATA/STALE` để không nhầm có đủ dữ liệu với mô hình đã được kiểm chứng. Tính tương thích với trường `status` hiện có qua adapter, không đổi ngầm ý nghĩa của dữ liệu cũ.

```python
provider.load_edges(area_id) -> RoadInput
build_area_mapping(area_config, road_input) -> AreaMapping
prepare_area_inputs(mapping, t0, mode, run_issued_at) -> InputSnapshot
predict_area(mapping, inputs, model_config) -> AreaFloodSnapshot
lookup_edge_depth(snapshot_id, edge_id) -> EdgePrediction
lookup_location_depth(snapshot_id, latitude, longitude) -> list[EdgePrediction]
```

Khi chưa có M2, API tra cứu nhận trực tiếp `edge_id` của fixture; popup trên bản đồ fixture cũng dùng ID này. Lookup tọa độ chỉ thử trên hình học giả lập có nhãn, không coi là map-matching địa chỉ thật. Luồng địa chỉ → geocoder → M2 tìm đoạn đường → snapshot được giữ làm điểm tích hợp sau này, không chặn MVP hiện tại. Không chỉ tra ô heatmap rồi gán max của ô cho mọi địa chỉ.

CLI hiện có (chạy trên một dòng hoặc dùng dấu tiếp dòng của shell):

```text
python -m src.flood_predictor.area --area-config configs/areas/binh_thanh.json
    --road-source fixture --fixture-path tests/fixtures/area_roads.json
    --at 2026-02-21T07:00:00+07:00 --mode historical_reconstruction
    --elevation-mode provided
```

Lệnh trên dùng cao độ trong fixture, có thể khác nhau giữa các đoạn nhưng đều được gắn nhãn giả lập. Để thử cao độ chung, chọn `--elevation-mode assumed --assumed-elevation-m 1.20`; 1,20 m chỉ là ví dụ. Sau khi người dùng bổ sung M2, đổi `--road-source m2` mà không sửa pipeline ngập. Nguồn mặc định là fixture mưa/triều; chọn `--rain-source open-meteo --phu-an-csv <file>` để dùng dữ liệu web. Lookup tọa độ vẫn là giao diện dự kiến; hiện lookup theo edge_id.

## 11. Cấu trúc triển khai

```text
src/flood_predictor/
    area.py                  # điều phối một lần chạy toàn vùng
    area_config.py           # polygon, phiên bản và cấu hình mô hình
    road_input.py            # schema/validation hợp đồng M2, không chứa code M2
    road_provider.py         # interface + FixtureRoadProvider; adapter M2 bổ sung sau
    zoning.py                # lưới và mapping edge-pieces
    source_mapping.py        # nguồn mưa/triều dùng chung
    area_inputs.py           # cache, thời gian và phiên bản dữ liệu
    response_groups.py       # nhóm tham số và tính B0 theo nhóm
    snapshot.py              # xuất cạnh/vùng/manifest, công bố nguyên tử
    map_export.py            # GeoJSON đường/vùng và thuộc tính heatmap
    water_depth.py           # tái sử dụng hàm calculate_h_water hiện có
configs/areas/binh_thanh.json
tests/test_suite/test_area_flood.py
tests/test_suite/test_road_input_contract.py
tests/fixtures/area_roads.json
tests/benchmark/area_flood_benchmark.py
data/flood/areas/<area_id>/mapping/<mapping_version>/
data/flood/areas/<area_id>/snapshots/<snapshot_id>/
```

Đầu ra MVP: `edge_depths` dạng bảng, `edge_pieces.geojson`, `zone_summary.geojson`, `manifest.json`. Có thể dùng CSV cho bảng nhỏ ban đầu; định dạng hiệu quả hơn chỉ bổ sung khi benchmark cho thấy cần. Giao diện bản đồ đọc các artifact này, không chứa logic tính độ sâu riêng.

Không viết lại geocoder, parser Phú An hoặc công thức B0. Tách bước đọc/chuẩn hóa chuỗi đầu vào khỏi vòng lặp tính từng đường để tránh khởi tạo `HistoricalWaterEstimator` và đọc CSV lặp lại cho từng cạnh.

## 12. Thứ tự triển khai và điều kiện hoàn thành

| Bước | Công việc | Điều kiện hoàn thành |
|---|---|---|
| 1 | Schema RoadInput, provider fixture và polygon thử nghiệm; M2 để trống | Fixture đúng hợp đồng, không import/gọi M2, có ID/hình học/cao độ giả định rõ ràng |
| 2 | Mapping đường–ô và tách phần giao | Mọi edge trong phạm vi được ánh xạ, không đếm trùng ranh giới, bảo toàn chiều dài |
| 3 | Nguồn dùng chung, cache và batch input | Cùng nguồn không bị tải lại trong một run; có metadata nguồn/t0 đầy đủ |
| 4 | Nhóm tham số và tính H_water toàn vùng lịch sử | Khớp baseline tính riêng từng edge piece trong sai số số học; không có cạnh bị bỏ quên |
| 5 | Tổng hợp cạnh, snapshot và lookup theo edge_id | Snapshot sẵn giao diện cho router sau này; xử lý cạnh nhiều ô và phần thiếu dữ liệu trên fixture |
| 6 | Bản đồ đường + ô tô màu | Popup và màu đối chiếu được với số liệu; missing và khô khác nhau |
| 7 | Chế độ forecast | Lấy đúng phiên bản mưa/triều dự báo; không rò rỉ thực đo sau thời điểm phát hành |
| 8 | Benchmark và tối ưu | Đo lợi ích cache/gom nhóm; chỉ thêm gom xấp xỉ/heatmap mượt nếu có cơ sở |

MVP hoàn thành ở bước 6 trên dữ liệu đường giả lập, với chế độ lịch sử và `road_source=fixture` được ghi rõ; không cần M2 hoạt động. Việc xuất snapshot cho graph đường thật được nghiệm thu riêng sau khi người dùng bổ sung M2 và adapter. Nếu mục tiêu bàn giao là dự báo t0 tương lai, bước 7 bắt buộc trước khi gọi phần dự báo hoàn tất.

## 13. Kiểm thử và benchmark

Các kiểm thử chức năng cần có:

- Pipeline fixture chạy được khi M2 hoàn toàn chưa tồn tại; chọn M2 chưa cấu hình báo lỗi rõ ràng. Payload sai ID/geometry bị từ chối trước khi gọi thời tiết; danh sách rỗng không được báo là đã phủ toàn vùng.
- Bộ contract tests dùng lại khi thay FixtureRoadProvider bằng M2RoadProvider; các đầu vào chuẩn hóa giống nhau phải tạo cùng kết quả ngập.
- Hai edge cùng nguồn và tham số có cùng H_water; thay đổi cao độ hoặc mask phải phản ánh đúng công thức.
- Các edge gần nhau nhưng khác ô mưa/thoát nước/cầu-hầm không bị gộp sai.
- Đường cắt nhiều ô, đi dọc biên ô, có hình học nhiều phần; ID và chiều dài không mất/trùng.
- Cạnh có một phần ngập sâu phải phản ánh max; cạnh có một phần thiếu phải giữ trạng thái không đầy đủ.
- Thiếu cao độ M2 khác với cao độ 0; dùng cao độ giả định phải là cấu hình chủ động.
- Cùng dữ liệu, cấu hình và phiên bản cho kết quả tất định; thay mưa chỉ cập nhật các nhóm phụ thuộc nguồn đó.
- Snapshot cũ không bị sửa dở khi tải API lỗi hoặc ghi output thất bại; router không đọc chéo phiên bản.
- Cache không trộn ERA5 với dự báo, không trộn mốc thời gian/phiên bản trạm, không làm mới giả tuổi dữ liệu khi đọc cache.
- Forecast chỉ dùng dữ liệu có sẵn tại thời điểm phát hành; historical được gắn nhãn riêng.
- Màu/popup/đơn vị khớp số liệu, không làm tròn qua ngưỡng M7; heatmap không thay đổi kết quả routing.

Benchmark cùng graph, cùng t0, cùng dữ liệu:

| Phương án | Mục đích |
|---|---|
| Tính riêng từng phần đường, dùng đầu vào đã tải | Baseline đúng để so sánh kết quả số |
| Gom nguồn + nhóm tham số chính xác | Đo thời gian chuẩn hóa, số phép tính, RAM và thời gian xuất snapshot |
| Gom xấp xỉ (nếu triển khai sau) | Đo sai số độ sâu, thay đổi phân loại M7 và mức giảm chi phí |

Đếm API bằng mock hoặc log lượt chạy có kiểm soát; không gọi API thật cho từng cạnh chỉ để tạo benchmark. Đo cold-cache và warm-cache riêng. Báo cáo số cạnh, số ô, số nguồn, số nhóm, thời gian, peak RAM và coverage; chưa cam kết độ trễ cụ thể trước khi có graph thực.

## 14. Công việc nên làm đầu tiên

Tạo schema và FixtureRoadProvider theo [hợp đồng đầu vào M2](m2_flood_input_contract.md), với 6–10 đoạn đường: hai đoạn giống nhau, một đoạn cao hơn, một đoạn không liên thông triều, một đoạn cắt hai ô, một cầu hoặc hầm, một đoạn thiếu cao độ. Viết luồng **mapping → dùng chung dữ liệu → tính theo nhóm → xuất đầy đủ kết quả cạnh → bản đồ màu** bằng fixture này. Không triển khai M2 hoặc thu thập mạng đường thật ở bước hiện tại; sau này chỉ thay provider để mở rộng sang graph Bình Thạnh.

Không cần chờ cao độ thực để làm bước đó: dùng các giá trị giả lập có nhãn. Không cần heatmap mượt ở vòng đầu; bảng kết quả cạnh và lớp đường tô màu đủ để kiểm tra thiết kế có gộp đúng hay không.

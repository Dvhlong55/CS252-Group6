# Cao độ cạnh z(e): FABDEM cho Bình Thạnh

Đã bổ sung pipeline lấy **cao độ địa hình ước tính từ dữ liệu thật** cho M2.
Đây chưa phải cao độ mặt đường được đo đạc tại hiện trường. Không dùng số này
để khẳng định chính xác ngưỡng ngập 0,1–0,5 m.

## Dữ liệu và cách tính

- Nguồn: [FABDEM V1-2, University of Bristol](https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/),
  ô `N10E106_FABDEM_V1-2.tif`, phát hành tháng 1/2023.
- FABDEM hiệu chỉnh ảnh hưởng của nhà/cây trong Copernicus DEM. Độ phân giải
  1 arc-second, khoảng 30 m. Đây không phải dữ liệu địa hình cập nhật năm 2026.
- Tọa độ ngang: WGS84 / EPSG:4326. Cao độ: mét trên **EGM2008 / EPSG:3855**.
- Crop giữ nguyên ô lưới gốc, không nội suy hoặc tăng độ phân giải giả.
- `z_e_m = min(DEM[cell])` trên các ô raster mà **toàn bộ đường tim cạnh đi qua**.
  Mask `all_touched=True` bao gồm ô ở giữa đoạn, không chỉ hai đầu mút.
  Chuẩn hóa chiều hình học trước raster hóa giúp cạnh đảo chiều có cùng kết quả.
- Kiểm tra SHA-256 raster trước khi tính; lưu fingerprint graph gốc và nguồn DEM.
  Tệp [metadata](../../data/elevation/binh_thanh_fabdem.meta.json) ghi cửa sổ crop,
  URL, CRC32 của member ZIP, ETag và fingerprint tile nguồn.

Graph gốc dùng để tái lập benchmark vẫn ở `data/graphs/`. Các graph đã bổ sung
cao độ và payload cho M5 nằm trong [`data/graphs/elevation/`](../../data/graphs/elevation/).
Số lượng cạnh, topology, chiều đi, tốc độ và travel time được giữ nguyên.
Kết quả thống kê nằm trong [summary.json](../../data/graphs/elevation/summary.json).

Kết quả ngày 3/11/2026:

| Graph | Cạnh có cao độ ước tính | Cầu/hầm chưa có cao độ mặt đường | Min / trung vị / max (m, EGM2008) |
|---|---:|---:|---|
| G-B | 21.809 / 21.928 | 119 | 0,00 / 5,00 / 16,36 |
| G-A | 6.893 / 6.979 | 86 | 0,00 / 3,68 / 13,70 |

Không có cạnh thiếu coverage raster hoặc nodata trong hai graph này.
Giá trị 0 trong các cạnh có dữ liệu đến từ raster, không phải giá trị bù thiếu.

## Dùng trong M2/M5

```python
from smartroute.routing.graph_builder import load_graph

graph = load_graph("data/graphs/elevation/binh_thanh.graphml.gz")
for u, v, k, edge in graph.edges(keys=True, data=True):
    z = edge.get("road_elevation_m")  # == z_e_m; None nếu thiếu
    datum = edge["vertical_datum"]  # EGM2008
    source = edge["elevation_source"]  # estimated hoặc missing
```

Hai track đều được xuất thành GraphML, CSV gzip và **RoadInput v1.0**:

| Track | Tên gốc trong data/graphs/elevation/ |
|---|---|
| G-B, xe máy | `binh_thanh` |
| G-A, ô tô | `binh_thanh_drive` |

Hậu tố lần lượt: `.graphml.gz`, `.elevation.csv.gz`, `.road_input.json.gz`.
Đọc payload và kiểm tra bằng code của nhánh `feat/flood-predictor`:

```python
import gzip
import json
from src.flood_predictor.road_input import validate_road_input

with gzip.open("data/graphs/elevation/binh_thanh.road_input.json.gz", "rt") as f:
    payload = validate_road_input(json.load(f))
# payload["edges"] có edge_id, geometry, road_elevation_m,
# elevation_source, vertical_datum, road_structure_class, ...
```

`M2RoadProvider` của teammate hiện là stub. Có thể nối provider vào payload này.
Nếu dùng `FixtureRoadProvider` hiện có, giải nén `.json.gz` thành `.json` trước;
provider đó chưa đọc gzip. Không đổi `elevation_mode` sang `assumed` khi muốn
dùng giá trị FABDEM trong payload.

## Giá trị thiếu và giới hạn tích hợp

- **Cầu/hầm hoặc layer khác 0:** terrain không xác định cao độ mặt cầu/hầm.
  Giữ `road_elevation_m=null`, `elevation_source=missing` trong JSON. GraphML
  không có trường số này. `dem_min_m` chỉ là địa hình bên dưới, không thay thế
  cao độ công trình. Lý do: `structure_requires_survey`.
- **Nodata hoặc cạnh ra ngoài raster:** không gán 0 và không lấy min từ một
  phần dữ liệu để giả làm min toàn cạnh. Ghi `dem_nodata` hoặc `outside_dem`.
- **Cao độ âm** là giá trị hợp lệ; không clamp thành 0.
- **Sai số tại Bình Thạnh chưa được đo:** `elevation_uncertainty_m=null`.
  Số chữ số float trong file không biểu thị độ chính xác đo đạc. Nhà/cây có thể
  còn ảnh hưởng sau hiệu chỉnh; đường đắp cao, ngõ nhỏ và ô sát sông cần khảo sát.
- Không có tag cầu/hầm chỉ cho phép giả định cạnh ở mặt đất; OSM có thể thiếu tag.
- **EGM2008 không tự động bằng Hòn Dấu.** Chưa có phép đổi mốc được kiểm chứng
  giữa DEM và trạm Phú An/Nhà Bè. M5 cần offset đúng và cùng mốc trước khi trừ
  `H_tide - road_elevation_m`; không coi offset mặc định 0 là đã hiệu chuẩn.
- Chưa tính `I_basin`/`basin_connected` từ thủy lực. Mô hình ngập vẫn cần đầu vào
  này, mực triều, mưa và hiệu chuẩn tại địa phương.

## Tái lập

Sau `pip install -r requirements.txt -e .`, tính lại hoàn toàn offline:

```bash
.venv/bin/python -m smartroute.routing.elevation
.venv/bin/pytest tests/routing/test_elevation.py -q
```

Để tải lại tile gốc từ Bristol và tạo crop (có truy cập mạng):

```bash
.venv/bin/python -m pip install -r requirements-elevation-download.txt
.venv/bin/python benchmarks/routing/acquire_elevation.py --download
.venv/bin/python -m smartroute.routing.elevation
```

Downloader dùng HTTP Range để chỉ lấy một member của ZIP lớn. Tile đầy đủ ở
`.cache/elevation/`; repo giữ crop nhỏ và nguồn/license. Không truyền flag
`--download` thì acquisition script chỉ dùng cache đã kiểm checksum.

## Attribution và giấy phép dữ liệu

FABDEM và các giá trị cao độ phái sinh: **CC BY-NC-SA 4.0** (phi thương mại,
ghi nguồn, chia sẻ tương tự). Giữ [license](../../data/elevation/FABDEM_license.txt)
và [readme gốc](../../data/elevation/FABDEM_readme.txt) cùng dữ liệu.
Các bản sao chỉ chuẩn hóa khoảng trắng/xuống dòng và gạch chân tiêu đề;
cache tải xuống giữ nguyên byte gốc.
Thành phần OSM giữ attribution **© OpenStreetMap contributors, ODbL 1.0**.

Hawker, L., Uhe, P., Paulo, L., Sosa, J., Savage, J., Sampson, C., & Neal, J.
(2022). *A 30 m global map of elevation with forests and buildings removed.*
Environmental Research Letters, 17(2), 024016.

FABDEM is produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and
© Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the
European Union and ESA; all rights reserved.
The organisations in charge of the Copernicus programme by law or by delegation
do not incur any liability for any use of the Copernicus WorldDEM-30.

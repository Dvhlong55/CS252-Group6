# Bằng chứng routing tuần 8

Lệnh: `/Users/bao/Documents/ChatGPT/CS252/CS252-Group6-demo/.venv/bin/python scripts/week8_routing_proof.py`.

Snapshot `2026-11-16T17:30:00+07:00`; ngập **32 cm là dữ liệu mô phỏng**, không phải đo thực địa.
Import process mới **1.355 s**; không xóa cache filesystem. Không tính import/startup vào latency request đã sẵn sàng.
Dry/flood dùng cùng giờ để tách tác động overlay; một warm-up rồi đo mỗi tổ hợp một lần. p50 là median; p95 dùng nearest rank. Latency gồm snap, snapshot, search, verify; không sinh alternatives.

| Đồ thị | Nodes / edges | Load (s) | Load + route đầu (s) | A* n / max / p50 / p95 (ms) | Gap max (m) | Trạng thái / kết quả |
|---|---:|---:|---:|---:|---:|---|
| runtime_GB | 9654 / 21928 | 0.793 | 0.829 | 160 / 121.890 / 30.349 / 83.864 | 179.698 | {'OK': 160} / PASS |
| required_drive_GA | 3160 / 6979 | 0.257 | 0.265 | 160 / 57.616 / 10.783 / 21.469 | 179.698 | {'OK': 148, 'NO_SAFE_ROUTE': 12} / PASS |

Runtime dùng `binh_thanh.graphml.gz` (G-B); file `_drive` được kiểm riêng (G-A), không dùng số của graph này để mô tả graph kia.

## runtime_GB

File `data/graphs/binh_thanh.graphml.gz`, SHA-256 `65efafd1f3c4181929175d3e50c640597ef274d85906b5a968c036f6126f4e7a`.
Connectivity PASS: kiểm khoảng cách polyline, cặp cạnh chung node, edge tồn tại và khớp danh sách node cho mọi tuyến OK. NO_SAFE_ROUTE là từ chối an toàn, phải rỗng; không tính là tuyến thành công hay polyline đứt.
Toàn bộ tổ hợp có tuyến OK: PASS; trạng thái `{'OK': 160}`. G-A có thể cô lập điểm snap FTU2 khi ngập; không đổi NO_SAFE_ROUTE sang OSRM để che việc này.
An toàn PASS: 60 tổ hợp flood xe gầm thấp, 0 vi phạm; 26 cạnh ngập mô phỏng.
Mọi lối ra ngập: ['NO_SAFE_ROUTE', 'NO_SAFE_ROUTE', 'NO_SAFE_ROUTE', 'NO_SAFE_ROUTE']; giữ nguyên NO_SAFE_ROUTE, không fallback.
Cặp scooter đổi đường / SUV lội: ba_chieu→ftu2, bx_mien_dong→hutech, binh_trieu→hutech.

| SUV qua vùng | Độ sâu tại lúc đến cạnh (m) | Khoảng cách (m) |
|---|---:|---:|
| ba_chieu_ftu2_SUV_flood | 0.2764 | 3232.7 |
| bx_mien_dong_hutech_SUV_flood | 0.2808 | 3061.0 |
| binh_trieu_hutech_SUV_flood | 0.2881 | 2787.4 |

Bề mặt của 488 cạnh đã dùng: `{'unknown': 488}`. Geometry/cạnh OSM chứng minh tuyến bám mạng đường; **chưa kiểm chứng mọi đoạn là đường nhựa**.

### Proxy loại đường (không chứng nhận mặt nhựa)

Toàn graph: **0 / 21928** cạnh có key `surface`, **0** cạnh có giá trị surface. PASS về loại đường: **routes use only OSM motor-vehicle road classes; paving not verified (no surface data)**.
Có **2** cạnh đã dùng cần xem xét highway/access/service; kiểm tag tiếp cận: **FAIL**. Tag bị thiếu không chứng minh đường công cộng; `service=alley` tự nó không chứng minh đường riêng.
Nguồn: `graph_builder.build_graph` bổ sung motorcar/motorcycle/motor_vehicle/width/access nhưng không thêm surface; `osmnx.graph._convert_path` chỉ giữ useful_tags_way. Dữ liệu OSM raw đã lưu có surface, nhưng bước trích graph bỏ tag này; không tải hay dựng lại graph trong lần kiểm tra.
Tỷ lệ dùng tổng chiều dài cạnh của từng tuyến làm mẫu số; mixed-class giữ chung một nhóm, không chia giả chiều dài. NO_SAFE_ROUTE không có tuyến để thống kê. OSRM chỉ có geometry, không có edge tags nên proxy loại đường của fallback **chưa xác minh**.

| Cạnh cần xem xét | Tên | Highway / access / service | Lý do |
|---|---|---|---|
| `[8269060750, 8269093222, 0]` | Unnamed OSM road | `service` / `None` / `driveway` | service_requires_review |
| `[8269093222, 8269060754, 0]` | Unnamed OSM road | `service` / `None` / `driveway` | service_requires_review |

<details>
<summary>Tỷ lệ chiều dài theo highway — 160 tuyến trả về</summary>

| Tuyến | Chiều dài (m) | Loại đường: tỷ lệ chiều dài | Cạnh cần xem xét |
|---|---:|---|---|
| `hang_xanh_ftu2_SCOOTER_AUTO_dry` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_ftu2_SCOOTER_AUTO_flood` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_ftu2_MOTORBIKE_MANUAL_dry` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_ftu2_MOTORBIKE_MANUAL_flood` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_ftu2_SEDAN_dry` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_ftu2_SEDAN_flood` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_ftu2_SUV_dry` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_ftu2_SUV_flood` | 1896.3 | primary: 18.44%; residential: 14.93%; service: 7.70%; tertiary: 13.73%; trunk: 42.93%; trunk_link: 2.27% | không có |
| `hang_xanh_hutech_SCOOTER_AUTO_dry` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_hutech_SCOOTER_AUTO_flood` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_hutech_MOTORBIKE_MANUAL_dry` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_hutech_MOTORBIKE_MANUAL_flood` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_hutech_SEDAN_dry` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_hutech_SEDAN_flood` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_hutech_SUV_dry` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_hutech_SUV_flood` | 1376.7 | primary: 31.04%; service: 6.70%; trunk: 59.13%; trunk_link: 3.13% | không có |
| `hang_xanh_landmark81_SCOOTER_AUTO_dry` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_landmark81_SCOOTER_AUTO_flood` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_landmark81_MOTORBIKE_MANUAL_dry` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_landmark81_MOTORBIKE_MANUAL_flood` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_landmark81_SEDAN_dry` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_landmark81_SEDAN_flood` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_landmark81_SUV_dry` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_landmark81_SUV_flood` | 1779.3 | primary: 25.85%; primary_link: 6.52%; residential: 22.89%; service: 3.39%; trunk: 41.35% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `hang_xanh_ung_van_khiem_SCOOTER_AUTO_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_SCOOTER_AUTO_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_ung_van_khiem_SEDAN_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_SEDAN_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_ung_van_khiem_SUV_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_SUV_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_thanh_da_SCOOTER_AUTO_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SCOOTER_AUTO_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_MOTORBIKE_MANUAL_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_MOTORBIKE_MANUAL_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SEDAN_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SEDAN_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SUV_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SUV_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `ba_chieu_ftu2_SCOOTER_AUTO_dry` | 3215.2 | primary: 59.98%; residential: 6.83%; secondary: 2.64%; service: 4.94%; tertiary: 25.62% | không có |
| `ba_chieu_ftu2_SCOOTER_AUTO_flood` | 2802.7 | primary: 56.75%; residential: 11.61%; secondary: 3.03%; service: 17.95%; tertiary: 10.66% | không có |
| `ba_chieu_ftu2_MOTORBIKE_MANUAL_dry` | 3215.2 | primary: 59.98%; residential: 6.83%; secondary: 2.64%; service: 4.94%; tertiary: 25.62% | không có |
| `ba_chieu_ftu2_MOTORBIKE_MANUAL_flood` | 2802.7 | primary: 56.75%; residential: 11.61%; secondary: 3.03%; service: 17.95%; tertiary: 10.66% | không có |
| `ba_chieu_ftu2_SEDAN_dry` | 3215.2 | primary: 59.98%; residential: 6.83%; secondary: 2.64%; service: 4.94%; tertiary: 25.62% | không có |
| `ba_chieu_ftu2_SEDAN_flood` | 3784.7 | primary: 50.76%; residential: 13.28%; secondary: 2.24%; service: 4.19%; tertiary: 6.88%; trunk: 21.51%; trunk_link: 1.14% | không có |
| `ba_chieu_ftu2_SUV_dry` | 3215.2 | primary: 59.98%; residential: 6.83%; secondary: 2.64%; service: 4.94%; tertiary: 25.62% | không có |
| `ba_chieu_ftu2_SUV_flood` | 3232.7 | primary: 59.65%; residential: 14.01%; secondary: 2.63%; service: 4.91%; tertiary: 18.80% | không có |
| `ba_chieu_hutech_SCOOTER_AUTO_dry` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SCOOTER_AUTO_flood` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_MOTORBIKE_MANUAL_dry` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_MOTORBIKE_MANUAL_flood` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SEDAN_dry` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SEDAN_flood` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SUV_dry` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SUV_flood` | 3265.1 | primary: 61.22%; residential: 6.72%; secondary: 2.60%; service: 3.21%; trunk: 24.93%; trunk_link: 1.32% | không có |
| `ba_chieu_landmark81_SCOOTER_AUTO_dry` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_landmark81_SCOOTER_AUTO_flood` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_landmark81_MOTORBIKE_MANUAL_dry` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_landmark81_MOTORBIKE_MANUAL_flood` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_landmark81_SEDAN_dry` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_landmark81_SEDAN_flood` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_landmark81_SUV_dry` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_landmark81_SUV_flood` | 3667.7 | primary: 55.38%; primary_link: 3.16%; residential: 17.09%; secondary: 2.31%; service: 1.99%; trunk: 20.06% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `ba_chieu_ung_van_khiem_SCOOTER_AUTO_dry` | 3186.3 | primary: 60.52%; residential: 9.55%; secondary: 7.62%; service: 0.40%; tertiary: 21.91% | không có |
| `ba_chieu_ung_van_khiem_SCOOTER_AUTO_flood` | 3177.1 | primary: 60.70%; residential: 21.33%; secondary: 16.44%; service: 0.40%; tertiary: 1.14% | không có |
| `ba_chieu_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 3186.3 | primary: 60.52%; residential: 9.55%; secondary: 7.62%; service: 0.40%; tertiary: 21.91% | không có |
| `ba_chieu_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 3177.1 | primary: 60.70%; residential: 21.33%; secondary: 16.44%; service: 0.40%; tertiary: 1.14% | không có |
| `ba_chieu_ung_van_khiem_SEDAN_dry` | 3186.3 | primary: 60.52%; residential: 9.55%; secondary: 7.62%; service: 0.40%; tertiary: 21.91% | không có |
| `ba_chieu_ung_van_khiem_SEDAN_flood` | 3177.1 | primary: 60.70%; residential: 21.33%; secondary: 16.44%; service: 0.40%; tertiary: 1.14% | không có |
| `ba_chieu_ung_van_khiem_SUV_dry` | 3186.3 | primary: 60.52%; residential: 9.55%; secondary: 7.62%; service: 0.40%; tertiary: 21.91% | không có |
| `ba_chieu_ung_van_khiem_SUV_flood` | 3177.1 | primary: 60.70%; residential: 21.33%; secondary: 16.44%; service: 0.40%; tertiary: 1.14% | không có |
| `ba_chieu_thanh_da_SCOOTER_AUTO_dry` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `ba_chieu_thanh_da_SCOOTER_AUTO_flood` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `ba_chieu_thanh_da_MOTORBIKE_MANUAL_dry` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `ba_chieu_thanh_da_MOTORBIKE_MANUAL_flood` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `ba_chieu_thanh_da_SEDAN_dry` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `ba_chieu_thanh_da_SEDAN_flood` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `ba_chieu_thanh_da_SUV_dry` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `ba_chieu_thanh_da_SUV_flood` | 6306.0 | primary: 35.56%; residential: 7.41%; secondary: 56.83%; service: 0.20% | không có |
| `bx_mien_dong_ftu2_SCOOTER_AUTO_dry` | 2704.2 | primary: 35.79%; secondary: 36.73%; service: 7.69%; tertiary: 19.79% | không có |
| `bx_mien_dong_ftu2_SCOOTER_AUTO_flood` | 3317.7 | primary: 29.17%; residential: 9.08%; secondary: 48.67%; service: 6.27%; tertiary: 6.81% | không có |
| `bx_mien_dong_ftu2_MOTORBIKE_MANUAL_dry` | 2704.2 | primary: 35.79%; secondary: 36.73%; service: 7.69%; tertiary: 19.79% | không có |
| `bx_mien_dong_ftu2_MOTORBIKE_MANUAL_flood` | 3317.7 | primary: 29.17%; residential: 9.08%; secondary: 48.67%; service: 6.27%; tertiary: 6.81% | không có |
| `bx_mien_dong_ftu2_SEDAN_dry` | 2704.2 | primary: 35.79%; secondary: 36.73%; service: 7.69%; tertiary: 19.79% | không có |
| `bx_mien_dong_ftu2_SEDAN_flood` | 3317.7 | primary: 29.17%; residential: 9.08%; secondary: 48.67%; service: 6.27%; tertiary: 6.81% | không có |
| `bx_mien_dong_ftu2_SUV_dry` | 2704.2 | primary: 35.79%; secondary: 36.73%; service: 7.69%; tertiary: 19.79% | không có |
| `bx_mien_dong_ftu2_SUV_flood` | 3317.7 | primary: 29.17%; residential: 9.08%; secondary: 48.67%; service: 6.27%; tertiary: 6.81% | không có |
| `bx_mien_dong_hutech_SCOOTER_AUTO_dry` | 2939.6 | primary: 35.57%; secondary: 33.79%; service: 5.24%; tertiary: 25.40% | không có |
| `bx_mien_dong_hutech_SCOOTER_AUTO_flood` | 3333.7 | primary: 31.37%; residential: 28.30%; secondary: 21.41%; service: 6.27%; tertiary: 12.65% | không có |
| `bx_mien_dong_hutech_MOTORBIKE_MANUAL_dry` | 2939.6 | primary: 35.57%; secondary: 33.79%; service: 5.24%; tertiary: 25.40% | không có |
| `bx_mien_dong_hutech_MOTORBIKE_MANUAL_flood` | 3333.7 | primary: 31.37%; residential: 28.30%; secondary: 21.41%; service: 6.27%; tertiary: 12.65% | không có |
| `bx_mien_dong_hutech_SEDAN_dry` | 2939.6 | primary: 35.57%; secondary: 33.79%; service: 5.24%; tertiary: 25.40% | không có |
| `bx_mien_dong_hutech_SEDAN_flood` | 3998.7 | primary: 69.01%; residential: 4.12%; service: 3.85%; tertiary: 1.58%; trunk: 20.36%; trunk_link: 1.08% | không có |
| `bx_mien_dong_hutech_SUV_dry` | 2939.6 | primary: 35.57%; secondary: 33.79%; service: 5.24%; tertiary: 25.40% | không có |
| `bx_mien_dong_hutech_SUV_flood` | 3061.0 | primary: 34.16%; residential: 11.46%; secondary: 29.88%; service: 5.03%; tertiary: 19.46% | không có |
| `bx_mien_dong_landmark81_SCOOTER_AUTO_dry` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_landmark81_SCOOTER_AUTO_flood` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_landmark81_MOTORBIKE_MANUAL_dry` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_landmark81_MOTORBIKE_MANUAL_flood` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_landmark81_SEDAN_dry` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_landmark81_SEDAN_flood` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_landmark81_SUV_dry` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_landmark81_SUV_flood` | 4002.7 | primary: 28.71%; residential: 9.44%; secondary: 58.80%; service: 3.05% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `bx_mien_dong_ung_van_khiem_SCOOTER_AUTO_dry` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_ung_van_khiem_SCOOTER_AUTO_flood` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_ung_van_khiem_SEDAN_dry` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_ung_van_khiem_SEDAN_flood` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_ung_van_khiem_SUV_dry` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_ung_van_khiem_SUV_flood` | 2265.8 | primary: 42.72%; residential: 3.74%; secondary: 50.81%; service: 2.73% | không có |
| `bx_mien_dong_thanh_da_SCOOTER_AUTO_dry` | 4399.3 | primary: 2.32%; residential: 13.35%; secondary: 69.93%; service: 1.41%; tertiary: 13.01% | không có |
| `bx_mien_dong_thanh_da_SCOOTER_AUTO_flood` | 4399.3 | primary: 2.32%; residential: 13.35%; secondary: 69.93%; service: 1.41%; tertiary: 13.01% | không có |
| `bx_mien_dong_thanh_da_MOTORBIKE_MANUAL_dry` | 4399.3 | primary: 2.32%; residential: 13.35%; secondary: 69.93%; service: 1.41%; tertiary: 13.01% | không có |
| `bx_mien_dong_thanh_da_MOTORBIKE_MANUAL_flood` | 4399.3 | primary: 2.32%; residential: 13.35%; secondary: 69.93%; service: 1.41%; tertiary: 13.01% | không có |
| `bx_mien_dong_thanh_da_SEDAN_dry` | 4596.0 | primary: 6.96%; residential: 5.62%; secondary: 66.93%; service: 1.35%; tertiary: 19.15% | không có |
| `bx_mien_dong_thanh_da_SEDAN_flood` | 4596.0 | primary: 6.96%; residential: 5.62%; secondary: 66.93%; service: 1.35%; tertiary: 19.15% | không có |
| `bx_mien_dong_thanh_da_SUV_dry` | 4596.0 | primary: 6.96%; residential: 5.62%; secondary: 66.93%; service: 1.35%; tertiary: 19.15% | không có |
| `bx_mien_dong_thanh_da_SUV_flood` | 4596.0 | primary: 6.96%; residential: 5.62%; secondary: 66.93%; service: 1.35%; tertiary: 19.15% | không có |
| `binh_trieu_ftu2_SCOOTER_AUTO_dry` | 2441.6 | residential: 0.42%; secondary: 5.48%; service: 5.98%; tertiary: 88.12% | không có |
| `binh_trieu_ftu2_SCOOTER_AUTO_flood` | 3055.0 | residential: 10.20%; secondary: 24.71%; service: 4.78%; tertiary: 60.31% | không có |
| `binh_trieu_ftu2_MOTORBIKE_MANUAL_dry` | 2441.6 | residential: 0.42%; secondary: 5.48%; service: 5.98%; tertiary: 88.12% | không có |
| `binh_trieu_ftu2_MOTORBIKE_MANUAL_flood` | 3055.0 | residential: 10.20%; secondary: 24.71%; service: 4.78%; tertiary: 60.31% | không có |
| `binh_trieu_ftu2_SEDAN_dry` | 2441.6 | residential: 0.42%; secondary: 5.48%; service: 5.98%; tertiary: 88.12% | không có |
| `binh_trieu_ftu2_SEDAN_flood` | 3055.0 | residential: 10.20%; secondary: 24.71%; service: 4.78%; tertiary: 60.31% | không có |
| `binh_trieu_ftu2_SUV_dry` | 2441.6 | residential: 0.42%; secondary: 5.48%; service: 5.98%; tertiary: 88.12% | không có |
| `binh_trieu_ftu2_SUV_flood` | 3055.0 | residential: 10.20%; secondary: 24.71%; service: 4.78%; tertiary: 60.31% | không có |
| `binh_trieu_hutech_SCOOTER_AUTO_dry` | 2676.9 | primary: 2.90%; residential: 0.38%; secondary: 4.99%; service: 3.44%; tertiary: 88.27% | không có |
| `binh_trieu_hutech_SCOOTER_AUTO_flood` | 3110.6 | primary: 2.50%; residential: 44.05%; secondary: 9.88%; service: 4.73%; tertiary: 38.83% | không có |
| `binh_trieu_hutech_MOTORBIKE_MANUAL_dry` | 2676.9 | primary: 2.90%; residential: 0.38%; secondary: 4.99%; service: 3.44%; tertiary: 88.27% | không có |
| `binh_trieu_hutech_MOTORBIKE_MANUAL_flood` | 3110.6 | primary: 2.50%; residential: 44.05%; secondary: 9.88%; service: 4.73%; tertiary: 38.83% | không có |
| `binh_trieu_hutech_SEDAN_dry` | 2676.9 | primary: 2.90%; residential: 0.38%; secondary: 4.99%; service: 3.44%; tertiary: 88.27% | không có |
| `binh_trieu_hutech_SEDAN_flood` | 3696.3 | primary: 6.03%; residential: 0.28%; secondary: 24.86%; service: 2.49%; tertiary: 60.73%; trunk: 5.17%; trunk_link: 0.44% | không có |
| `binh_trieu_hutech_SUV_dry` | 2676.9 | primary: 2.90%; residential: 0.38%; secondary: 4.99%; service: 3.44%; tertiary: 88.27% | không có |
| `binh_trieu_hutech_SUV_flood` | 2787.4 | primary: 2.79%; residential: 6.29%; secondary: 4.80%; service: 3.31%; tertiary: 82.82% | không có |
| `binh_trieu_landmark81_SCOOTER_AUTO_dry` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_landmark81_SCOOTER_AUTO_flood` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_landmark81_MOTORBIKE_MANUAL_dry` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_landmark81_MOTORBIKE_MANUAL_flood` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_landmark81_SEDAN_dry` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_landmark81_SEDAN_flood` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_landmark81_SUV_dry` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_landmark81_SUV_flood` | 3740.1 | primary: 4.84%; residential: 10.38%; secondary: 39.95%; service: 1.61%; tertiary: 43.22% | [8269060750, 8269093222, 0]; [8269093222, 8269060754, 0] |
| `binh_trieu_ung_van_khiem_SCOOTER_AUTO_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SCOOTER_AUTO_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SEDAN_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SEDAN_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SUV_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SUV_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_thanh_da_SCOOTER_AUTO_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SCOOTER_AUTO_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_MOTORBIKE_MANUAL_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_MOTORBIKE_MANUAL_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SEDAN_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SEDAN_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SUV_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SUV_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |

</details>

## required_drive_GA

File `data/graphs/binh_thanh_drive.graphml.gz`, SHA-256 `9246b9d56f9d2bc2ae63cd5f180514f39c2985a8a8bafaee8e603157a0cf09cf`.
Connectivity PASS: kiểm khoảng cách polyline, cặp cạnh chung node, edge tồn tại và khớp danh sách node cho mọi tuyến OK. NO_SAFE_ROUTE là từ chối an toàn, phải rỗng; không tính là tuyến thành công hay polyline đứt.
Toàn bộ tổ hợp có tuyến OK: FAIL; trạng thái `{'OK': 148, 'NO_SAFE_ROUTE': 12}`. G-A có thể cô lập điểm snap FTU2 khi ngập; không đổi NO_SAFE_ROUTE sang OSRM để che việc này.
An toàn PASS: 60 tổ hợp flood xe gầm thấp, 0 vi phạm; 20 cạnh ngập mô phỏng.
Mọi lối ra ngập: ['NO_SAFE_ROUTE', 'NO_SAFE_ROUTE', 'NO_SAFE_ROUTE', 'NO_SAFE_ROUTE']; giữ nguyên NO_SAFE_ROUTE, không fallback.
Cặp scooter đổi đường / SUV lội: bx_mien_dong→hutech, binh_trieu→hutech.

| SUV qua vùng | Độ sâu tại lúc đến cạnh (m) | Khoảng cách (m) |
|---|---:|---:|
| hang_xanh_ftu2_SUV_flood | 0.3079 | 1427.6 |
| ba_chieu_ftu2_SUV_flood | 0.2793 | 3049.1 |
| bx_mien_dong_ftu2_SUV_flood | 0.2828 | 2423.3 |
| bx_mien_dong_hutech_SUV_flood | 0.2828 | 2762.7 |
| binh_trieu_ftu2_SUV_flood | 0.2881 | 2211.5 |
| binh_trieu_hutech_SUV_flood | 0.2881 | 2550.9 |

Bề mặt của 245 cạnh đã dùng: `{'unknown': 245}`. Geometry/cạnh OSM chứng minh tuyến bám mạng đường; **chưa kiểm chứng mọi đoạn là đường nhựa**.

### Proxy loại đường (không chứng nhận mặt nhựa)

Toàn graph: **0 / 6979** cạnh có key `surface`, **0** cạnh có giá trị surface. PASS về loại đường: **routes use only OSM motor-vehicle road classes; paving not verified (no surface data)**.
Có **0** cạnh đã dùng cần xem xét highway/access/service; kiểm tag tiếp cận: **PASS**. Tag bị thiếu không chứng minh đường công cộng; `service=alley` tự nó không chứng minh đường riêng.
Nguồn: `graph_builder.build_graph` bổ sung motorcar/motorcycle/motor_vehicle/width/access nhưng không thêm surface; `osmnx.graph._convert_path` chỉ giữ useful_tags_way. Dữ liệu OSM raw đã lưu có surface, nhưng bước trích graph bỏ tag này; không tải hay dựng lại graph trong lần kiểm tra.
Tỷ lệ dùng tổng chiều dài cạnh của từng tuyến làm mẫu số; mixed-class giữ chung một nhóm, không chia giả chiều dài. NO_SAFE_ROUTE không có tuyến để thống kê. OSRM chỉ có geometry, không có edge tags nên proxy loại đường của fallback **chưa xác minh**.

| Cạnh cần xem xét | Tên | Highway / access / service | Lý do |
|---|---|---|---|
| Không có | — | — | — |

<details>
<summary>Tỷ lệ chiều dài theo highway — 148 tuyến trả về</summary>

| Tuyến | Chiều dài (m) | Loại đường: tỷ lệ chiều dài | Cạnh cần xem xét |
|---|---:|---|---|
| `hang_xanh_ftu2_SCOOTER_AUTO_dry` | 1309.2 | primary: 44.87%; tertiary: 55.13% | không có |
| `hang_xanh_ftu2_MOTORBIKE_MANUAL_dry` | 1309.2 | primary: 44.87%; tertiary: 55.13% | không có |
| `hang_xanh_ftu2_SEDAN_dry` | 1309.2 | primary: 44.87%; tertiary: 55.13% | không có |
| `hang_xanh_ftu2_SUV_dry` | 1309.2 | primary: 44.87%; tertiary: 55.13% | không có |
| `hang_xanh_ftu2_SUV_flood` | 1427.6 | primary: 41.14%; residential: 20.77%; tertiary: 38.08% | không có |
| `hang_xanh_hutech_SCOOTER_AUTO_dry` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_hutech_SCOOTER_AUTO_flood` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_hutech_MOTORBIKE_MANUAL_dry` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_hutech_MOTORBIKE_MANUAL_flood` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_hutech_SEDAN_dry` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_hutech_SEDAN_flood` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_hutech_SUV_dry` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_hutech_SUV_flood` | 1425.2 | primary: 24.53%; residential: 4.13%; tertiary: 11.19%; trunk: 57.12%; trunk_link: 3.02% | không có |
| `hang_xanh_landmark81_SCOOTER_AUTO_dry` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_landmark81_SCOOTER_AUTO_flood` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_landmark81_MOTORBIKE_MANUAL_dry` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_landmark81_MOTORBIKE_MANUAL_flood` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_landmark81_SEDAN_dry` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_landmark81_SEDAN_flood` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_landmark81_SUV_dry` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_landmark81_SUV_flood` | 1795.1 | primary: 25.62%; primary_link: 6.46%; residential: 26.93%; trunk: 40.98% | không có |
| `hang_xanh_ung_van_khiem_SCOOTER_AUTO_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_SCOOTER_AUTO_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_ung_van_khiem_SEDAN_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_SEDAN_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_ung_van_khiem_SUV_dry` | 1528.2 | primary: 38.44%; residential: 5.55%; secondary: 10.34%; tertiary: 45.68% | không có |
| `hang_xanh_ung_van_khiem_SUV_flood` | 1519.0 | primary: 38.67%; residential: 30.16%; secondary: 28.79%; tertiary: 2.38% | không có |
| `hang_xanh_thanh_da_SCOOTER_AUTO_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SCOOTER_AUTO_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_MOTORBIKE_MANUAL_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_MOTORBIKE_MANUAL_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SEDAN_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SEDAN_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SUV_dry` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `hang_xanh_thanh_da_SUV_flood` | 4647.9 | primary: 19.40%; residential: 5.33%; secondary: 75.27% | không có |
| `ba_chieu_ftu2_SCOOTER_AUTO_dry` | 2930.6 | primary: 65.80%; residential: 6.67%; secondary: 2.90%; tertiary: 24.63% | không có |
| `ba_chieu_ftu2_MOTORBIKE_MANUAL_dry` | 2930.6 | primary: 65.80%; residential: 6.67%; secondary: 2.90%; tertiary: 24.63% | không có |
| `ba_chieu_ftu2_SEDAN_dry` | 2930.6 | primary: 65.80%; residential: 6.67%; secondary: 2.90%; tertiary: 24.63% | không có |
| `ba_chieu_ftu2_SUV_dry` | 2930.6 | primary: 65.80%; residential: 6.67%; secondary: 2.90%; tertiary: 24.63% | không có |
| `ba_chieu_ftu2_SUV_flood` | 3049.1 | primary: 63.25%; residential: 16.14%; secondary: 2.78%; tertiary: 17.83% | không có |
| `ba_chieu_hutech_SCOOTER_AUTO_dry` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SCOOTER_AUTO_flood` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_MOTORBIKE_MANUAL_dry` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_MOTORBIKE_MANUAL_flood` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SEDAN_dry` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SEDAN_flood` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SUV_dry` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_hutech_SUV_flood` | 3276.9 | primary: 58.62%; residential: 7.76%; secondary: 2.59%; tertiary: 4.87%; trunk: 24.84%; trunk_link: 1.32% | không có |
| `ba_chieu_landmark81_SCOOTER_AUTO_dry` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_landmark81_SCOOTER_AUTO_flood` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_landmark81_MOTORBIKE_MANUAL_dry` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_landmark81_MOTORBIKE_MANUAL_flood` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_landmark81_SEDAN_dry` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_landmark81_SEDAN_flood` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_landmark81_SUV_dry` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_landmark81_SUV_flood` | 3646.9 | primary: 55.70%; primary_link: 3.18%; residential: 18.62%; secondary: 2.33%; trunk: 20.17% | không có |
| `ba_chieu_ung_van_khiem_SCOOTER_AUTO_dry` | 3149.6 | primary: 61.23%; residential: 8.90%; secondary: 7.71%; tertiary: 22.16% | không có |
| `ba_chieu_ung_van_khiem_SCOOTER_AUTO_flood` | 3140.4 | primary: 61.41%; residential: 20.81%; secondary: 16.63%; tertiary: 1.15% | không có |
| `ba_chieu_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 3149.6 | primary: 61.23%; residential: 8.90%; secondary: 7.71%; tertiary: 22.16% | không có |
| `ba_chieu_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 3140.4 | primary: 61.41%; residential: 20.81%; secondary: 16.63%; tertiary: 1.15% | không có |
| `ba_chieu_ung_van_khiem_SEDAN_dry` | 3149.6 | primary: 61.23%; residential: 8.90%; secondary: 7.71%; tertiary: 22.16% | không có |
| `ba_chieu_ung_van_khiem_SEDAN_flood` | 3140.4 | primary: 61.41%; residential: 20.81%; secondary: 16.63%; tertiary: 1.15% | không có |
| `ba_chieu_ung_van_khiem_SUV_dry` | 3149.6 | primary: 61.23%; residential: 8.90%; secondary: 7.71%; tertiary: 22.16% | không có |
| `ba_chieu_ung_van_khiem_SUV_flood` | 3140.4 | primary: 61.41%; residential: 20.81%; secondary: 16.63%; tertiary: 1.15% | không có |
| `ba_chieu_thanh_da_SCOOTER_AUTO_dry` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `ba_chieu_thanh_da_SCOOTER_AUTO_flood` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `ba_chieu_thanh_da_MOTORBIKE_MANUAL_dry` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `ba_chieu_thanh_da_MOTORBIKE_MANUAL_flood` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `ba_chieu_thanh_da_SEDAN_dry` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `ba_chieu_thanh_da_SEDAN_flood` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `ba_chieu_thanh_da_SUV_dry` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `ba_chieu_thanh_da_SUV_flood` | 6269.4 | primary: 35.77%; residential: 7.07%; secondary: 57.16% | không có |
| `bx_mien_dong_ftu2_SCOOTER_AUTO_dry` | 2394.5 | primary: 40.42%; secondary: 41.48%; tertiary: 18.10% | không có |
| `bx_mien_dong_ftu2_MOTORBIKE_MANUAL_dry` | 2394.5 | primary: 40.42%; secondary: 41.48%; tertiary: 18.10% | không có |
| `bx_mien_dong_ftu2_SEDAN_dry` | 2394.5 | primary: 40.42%; secondary: 41.48%; tertiary: 18.10% | không có |
| `bx_mien_dong_ftu2_SUV_dry` | 2394.5 | primary: 40.42%; secondary: 41.48%; tertiary: 18.10% | không có |
| `bx_mien_dong_ftu2_SUV_flood` | 2423.3 | primary: 39.94%; residential: 19.91%; secondary: 37.75%; tertiary: 2.40% | không có |
| `bx_mien_dong_hutech_SCOOTER_AUTO_dry` | 2607.3 | primary: 37.12%; residential: 2.26%; secondary: 38.10%; tertiary: 22.52% | không có |
| `bx_mien_dong_hutech_SCOOTER_AUTO_flood` | 3552.7 | primary: 27.24%; residential: 18.10%; secondary: 45.45%; tertiary: 9.20% | không có |
| `bx_mien_dong_hutech_MOTORBIKE_MANUAL_dry` | 2607.3 | primary: 37.12%; residential: 2.26%; secondary: 38.10%; tertiary: 22.52% | không có |
| `bx_mien_dong_hutech_MOTORBIKE_MANUAL_flood` | 3552.7 | primary: 27.24%; residential: 18.10%; secondary: 45.45%; tertiary: 9.20% | không có |
| `bx_mien_dong_hutech_SEDAN_dry` | 2607.3 | primary: 37.12%; residential: 2.26%; secondary: 38.10%; tertiary: 22.52% | không có |
| `bx_mien_dong_hutech_SEDAN_flood` | 3552.7 | primary: 27.24%; residential: 18.10%; secondary: 45.45%; tertiary: 9.20% | không có |
| `bx_mien_dong_hutech_SUV_dry` | 2607.3 | primary: 37.12%; residential: 2.26%; secondary: 38.10%; tertiary: 22.52% | không có |
| `bx_mien_dong_hutech_SUV_flood` | 2762.7 | primary: 35.04%; residential: 23.39%; secondary: 33.11%; tertiary: 8.47% | không có |
| `bx_mien_dong_landmark81_SCOOTER_AUTO_dry` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_landmark81_SCOOTER_AUTO_flood` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_landmark81_MOTORBIKE_MANUAL_dry` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_landmark81_MOTORBIKE_MANUAL_flood` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_landmark81_SEDAN_dry` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_landmark81_SEDAN_flood` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_landmark81_SUV_dry` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_landmark81_SUV_flood` | 3956.7 | primary: 29.04%; residential: 11.48%; secondary: 59.48% | không có |
| `bx_mien_dong_ung_van_khiem_SCOOTER_AUTO_dry` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_ung_van_khiem_SCOOTER_AUTO_flood` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_ung_van_khiem_SEDAN_dry` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_ung_van_khiem_SEDAN_flood` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_ung_van_khiem_SUV_dry` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_ung_van_khiem_SUV_flood` | 2203.9 | primary: 43.92%; residential: 3.85%; secondary: 52.24% | không có |
| `bx_mien_dong_thanh_da_SCOOTER_AUTO_dry` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `bx_mien_dong_thanh_da_SCOOTER_AUTO_flood` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `bx_mien_dong_thanh_da_MOTORBIKE_MANUAL_dry` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `bx_mien_dong_thanh_da_MOTORBIKE_MANUAL_flood` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `bx_mien_dong_thanh_da_SEDAN_dry` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `bx_mien_dong_thanh_da_SEDAN_flood` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `bx_mien_dong_thanh_da_SUV_dry` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `bx_mien_dong_thanh_da_SUV_flood` | 4534.2 | primary: 7.05%; residential: 5.69%; secondary: 67.85%; tertiary: 19.41% | không có |
| `binh_trieu_ftu2_SCOOTER_AUTO_dry` | 2193.7 | residential: 0.47%; secondary: 6.09%; tertiary: 93.44% | không có |
| `binh_trieu_ftu2_MOTORBIKE_MANUAL_dry` | 2193.7 | residential: 0.47%; secondary: 6.09%; tertiary: 93.44% | không có |
| `binh_trieu_ftu2_SEDAN_dry` | 2193.7 | residential: 0.47%; secondary: 6.09%; tertiary: 93.44% | không có |
| `binh_trieu_ftu2_SUV_dry` | 2193.7 | residential: 0.47%; secondary: 6.09%; tertiary: 93.44% | không có |
| `binh_trieu_ftu2_SUV_flood` | 2211.5 | residential: 13.87%; secondary: 6.05%; tertiary: 80.08% | không có |
| `binh_trieu_hutech_SCOOTER_AUTO_dry` | 2406.5 | residential: 2.88%; secondary: 5.56%; tertiary: 91.57% | không có |
| `binh_trieu_hutech_SCOOTER_AUTO_flood` | 3351.8 | residential: 19.50%; secondary: 22.53%; tertiary: 57.98% | không có |
| `binh_trieu_hutech_MOTORBIKE_MANUAL_dry` | 2406.5 | residential: 2.88%; secondary: 5.56%; tertiary: 91.57% | không có |
| `binh_trieu_hutech_MOTORBIKE_MANUAL_flood` | 3351.8 | residential: 19.50%; secondary: 22.53%; tertiary: 57.98% | không có |
| `binh_trieu_hutech_SEDAN_dry` | 2406.5 | residential: 2.88%; secondary: 5.56%; tertiary: 91.57% | không có |
| `binh_trieu_hutech_SEDAN_flood` | 3351.8 | residential: 19.50%; secondary: 22.53%; tertiary: 57.98% | không có |
| `binh_trieu_hutech_SUV_dry` | 2406.5 | residential: 2.88%; secondary: 5.56%; tertiary: 91.57% | không có |
| `binh_trieu_hutech_SUV_flood` | 2550.9 | residential: 18.45%; secondary: 5.24%; tertiary: 76.31% | không có |
| `binh_trieu_landmark81_SCOOTER_AUTO_dry` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_landmark81_SCOOTER_AUTO_flood` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_landmark81_MOTORBIKE_MANUAL_dry` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_landmark81_MOTORBIKE_MANUAL_flood` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_landmark81_SEDAN_dry` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_landmark81_SEDAN_flood` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_landmark81_SUV_dry` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_landmark81_SUV_flood` | 3755.9 | primary: 4.82%; residential: 12.37%; secondary: 39.78%; tertiary: 43.04% | không có |
| `binh_trieu_ung_van_khiem_SCOOTER_AUTO_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SCOOTER_AUTO_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_MOTORBIKE_MANUAL_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_MOTORBIKE_MANUAL_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SEDAN_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SEDAN_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SUV_dry` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_ung_van_khiem_SUV_flood` | 2003.1 | residential: 4.75%; secondary: 14.56%; tertiary: 80.69% | không có |
| `binh_trieu_thanh_da_SCOOTER_AUTO_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SCOOTER_AUTO_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_MOTORBIKE_MANUAL_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_MOTORBIKE_MANUAL_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SEDAN_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SEDAN_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SUV_dry` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |
| `binh_trieu_thanh_da_SUV_flood` | 4120.5 | residential: 6.27%; secondary: 74.66%; tertiary: 19.08% | không có |

</details>

## Fallback và đối chiếu thuật toán

| Kiểm tra | Kết quả |
|---|---|
| Coverage graph hỏng | PASS; `{'osrm_precomputed': 160}`; unavailable=0; đường thẳng=0 |
| Giới hạn an toàn matrix | 0 tuyến flood xe gầm thấp còn cắt vùng: `[]`; API báo DEGRADED_DATA |
| Cùng optimum A*/Dijkstra | PASS; 160 cặp đối chiếu |
| Tổng node mở rộng | A* 429299; Dijkstra 730204 |
| Dijkstra latency p50 / p95 / max (ms) | 37.758 / 71.913 / 107.851 |

`crosses_flood_zone` của fallback dùng kiểm các đỉnh polyline trong hình tròn demo; không phải bản đồ ngập toàn thành phố hay kiểm giao đoạn liên tục. OSRM không có lớp độ sâu ngập. Coverage PASS không đồng nghĩa chứng nhận an toàn fallback ngoài mô phỏng.

Live: `{'status': 'NOT_RUN (offline default)'}`.
Chi tiết từng tuyến, snap distances, metadata, lệnh và source hashes nằm trong `routing_proof.json`. Không có tải graph/package trong lần đo này.

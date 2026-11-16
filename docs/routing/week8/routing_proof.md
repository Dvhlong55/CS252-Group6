# Bằng chứng routing tuần 8

Lệnh: `/Users/bao/Documents/ChatGPT/CS252/CS252-Group6-demo/.venv/bin/python scripts/week8_routing_proof.py --live`.

Snapshot `2026-11-16T17:30:00+07:00`; ngập **32 cm là dữ liệu mô phỏng**, không phải đo thực địa.
Import process mới **1.442 s**; không xóa cache filesystem. Không tính import/startup vào latency request đã sẵn sàng.
Dry/flood dùng cùng giờ để tách tác động overlay; một warm-up rồi đo mỗi tổ hợp một lần. p50 là median; p95 dùng nearest rank. Latency gồm snap, snapshot, search, verify; không sinh alternatives.

| Đồ thị | Nodes / edges | Load (s) | Load + route đầu (s) | A* n / max / p50 / p95 (ms) | Gap max (m) | Trạng thái / kết quả |
|---|---:|---:|---:|---:|---:|---|
| runtime_GB | 9654 / 21928 | 0.838 | 0.875 | 160 / 113.807 / 30.510 / 80.787 | 179.698 | {'OK': 160} / PASS |
| required_drive_GA | 3160 / 6979 | 0.260 | 0.269 | 160 / 54.073 / 10.814 / 21.826 | 179.698 | {'OK': 148, 'NO_SAFE_ROUTE': 12} / PASS |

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

## Fallback và đối chiếu thuật toán

| Kiểm tra | Kết quả |
|---|---|
| Coverage graph hỏng | PASS; `{'osrm_precomputed': 160}`; unavailable=0; đường thẳng=0 |
| Giới hạn an toàn matrix | 6 tuyến flood xe gầm thấp còn cắt vùng: `['bx_mien_dong_ftu2_SCOOTER_AUTO_flood', 'bx_mien_dong_ftu2_MOTORBIKE_MANUAL_flood', 'bx_mien_dong_ftu2_SEDAN_flood', 'binh_trieu_ftu2_SCOOTER_AUTO_flood', 'binh_trieu_ftu2_MOTORBIKE_MANUAL_flood', 'binh_trieu_ftu2_SEDAN_flood']`; API báo DEGRADED_DATA |
| Cùng optimum A*/Dijkstra | PASS; 160 cặp đối chiếu |
| Tổng node mở rộng | A* 429299; Dijkstra 730204 |
| Dijkstra latency p50 / p95 / max (ms) | 38.670 / 71.273 / 103.608 |

`crosses_flood_zone` của fallback dùng kiểm các đỉnh polyline trong hình tròn demo; không phải bản đồ ngập toàn thành phố hay kiểm giao đoạn liên tục. OSRM không có lớp độ sâu ngập. Coverage PASS không đồng nghĩa chứng nhận an toàn fallback ngoài mô phỏng.

Live: `{'status': 'UNREACHABLE_OR_INVALID', 'calls': 1, 'latency_ms': 2004.9803749998318, 'coordinate_count': 0, 'max_gap_m': None}`.
Chi tiết từng tuyến, snap distances, metadata, lệnh và source hashes nằm trong `routing_proof.json`. Không có tải graph/package trong lần đo này.

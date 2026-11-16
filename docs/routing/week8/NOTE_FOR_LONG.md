# Routing tuần 8 — ghi chú tích hợp cho Long

Nhánh `feat/osm-routing-week8`, base `feat/streamlit-demo`. Bảo chỉ sửa routing, không sửa UI/`app.py`/`src/main.py` hay module đồng đội. Bằng chứng mới nhất: [routing_proof.md](routing_proof.md), [server_smoke.json](server_smoke.json); lịch sử lệnh và số đo W3 trong [STATE.md](STATE.md).

**Hợp đồng `/api/route`** — [server.py:SmartRouteHandler.handle_route_api](../../../server.py):

| Trường/trạng thái | Ý nghĩa để UI sử dụng |
|---|---|
| `engine` | `astar_offline`, `osrm_precomputed`, `osrm_live`, hoặc `unavailable` |
| `latency_ms` | Thời gian xử lý handler, gồm cả đối chiếu tuyến khô nếu cần |
| `crosses_flood_zone` | A*: có dùng cạnh trong `FLOOD_EDGES`; OSRM: có đỉnh polyline trong vùng tròn; `null` khi không có tuyến |
| `flood_zone_avoided` | Chỉ fallback: đã tránh vùng demo theo kiểm tra đỉnh; không chứng nhận tránh mọi vùng ngập |
| `NO_SAFE_ROUTE` | Từ chối an toàn, giữ nguyên kết quả A*, **không thay bằng OSRM**; `coords=[]`, thời gian không hữu hạn xuất `null` |
| `ROUTING_UNAVAILABLE` | Graph và dự phòng đều không dùng được; `coords=[]` |
| `DEGRADED_DATA` | Có tuyến nhưng không thể khẳng định an toàn; cần hiện `alert`/`explanation` |

`is_rerouted` ở A* chỉ bật khi xe không lội được và tuyến khô cùng thời điểm vốn dùng cạnh ngập. Fallback OSRM live khi flood luôn cảnh báo `DEGRADED_DATA`; không được tự diễn giải thành “an toàn”. Matrix cũ còn **6 tổ hợp** xe gầm thấp cắt vùng: Bến xe Miền Đông/Cầu Bình Triệu → FTU2, mỗi cặp có scooter/manual/sedan; handler đã cảnh báo, chưa sửa dữ liệu cũ. Coverage dự phòng **160/160** chỉ chứng minh có tuyến đường liên tục.

**Chạy thử:** từ repo root, dùng đúng venv; bỏ biến `SMARTROUTE_FORCE_FALLBACK` để chạy bình thường.

```sh
PY=/Users/bao/Documents/ChatGPT/CS252/CS252-Group6-demo/.venv/bin/python
export PYTHONPATH=$PWD/src
export MPLCONFIGDIR=${TMPDIR:-/tmp}/mpl
SMARTROUTE_FORCE_FALLBACK=1 "$PY" server.py 5599
```

Khởi động trước demo **ít nhất 1 phút** theo dự phòng vận hành trong brief, đợi log ready/warm-up. Đợt W3: import process mới **1,442 s**, nạp runtime **0,838 s**, A* warm-up hoàn tất trước phục vụ; đây không phải cold boot máy vì filesystem đã warm. Không dùng lại con số cold import trong brief để làm kết quả đo. Live có budget khoảng **2 s** kể cả DNS chậm; nếu worker còn treo, yêu cầu live tiếp theo fail-fast. Matrix hoạt động offline, không phụ thuộc reachability live.

**Vùng ngập và cặp demo:** constant cũ là cạnh **Bạch Đằng dài 6,164 m**, không khớp câu chuyện. Nay dùng **26 cạnh** Nguyễn Gia Trí/Đường D5 trong vùng demo; **32 cm là dữ liệu mô phỏng**, không phải đo thực tế. W3 xác nhận scooter đổi đường/SUV lội ở **Bà Chiểu → FTU2**, **Bến xe Miền Đông → HUTECH**, **Cầu Bình Triệu → HUTECH**; max depth SUV tại lúc đến cạnh lần lượt **0,2764 / 0,2808 / 0,2881 m**, thấp hơn mức nhập vì overlay suy giảm theo thời gian. Hàng Xanh → FTU2 trên graph runtime đã đi ngoài vùng; nên ưu tiên hai cặp đến HUTECH cho diễn tập.

**Các điểm Long cần xử lý trước demo** — chỉ đọc [build_ui.py:executeRouting](../../../build_ui.py):

- UI chưa kiểm các status lỗi/cảnh báo trên. Nhánh `hasDetour` chọn `ROUTES` nhúng thay vì tuyến API; khi API rỗng, UI vẫn lấy embedded route hoặc vẽ đường thẳng. Cần chặn vẽ/chạy mô phỏng khi `NO_SAFE_ROUTE`/`ROUTING_UNAVAILABLE`, và hiển thị cảnh báo khi `DEGRADED_DATA`.
- Matrix JSON mới không tự cập nhật `ROUTES` đã nhúng trong HTML; Long cần rebuild theo quy trình UI sau khi kiểm status và ưu tiên API. Circle UI hiện **125 m**, selector routing **130 m**; nhãn Ung Văn Khiêm cần đồng bộ với Nguyễn Gia Trí/D5.
- Giờ UI hiện chỉ chọn dry/flood; server vẫn đưa `time.time()` vào `depart_at`. Số W3 cố định tại `2026-11-16T17:30:00+07:00`; riêng cặp Bà Chiểu có thể đổi hành vi theo congestion lúc chạy server.
- Runtime dùng **G-B `binh_thanh.graphml.gz`**, còn file **G-A `_drive`** trong phân công đã được kiểm riêng: **148 OK, 12 NO_SAFE_ROUTE** khi xe gầm thấp tới FTU2 lúc flood. Không đổi graph/ép fallback để che từ chối an toàn. Các cạnh có geometry OSM nhưng thiếu `surface`; chưa có bằng chứng mọi đoạn là nhựa.

Smoke đã qua **80 lượt thường + 80 lượt ép fallback** qua HTTP, kèm kiểm tra graph hỏng và giữ nguyên NO_SAFE_ROUTE. Chưa push hay mở PR; PR dự kiến base `feat/streamlit-demo`.

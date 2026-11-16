# Week 8 — trạng thái bàn giao routing

Nguồn yêu cầu: `/Users/bao/.codex/attachments/4988fb2f-3abb-4cce-b9be-a8f3a0d9d5d8/Pasted text.txt`; đã đọc cùng `task_week8.md`, phần THÁI BẢO. Chỉ làm trên `feat/osm-routing-week8`; chỉ commit cục bộ, không push/PR. Không sửa UI hay module đồng đội.

| node | status | evidence (file/commit/command output) | notes |
|---|---|---|---|
| W0 | DONE | `a829945` (fallback/server), `92fa333` (matrix/script); kiểm tra bootstrap bên dưới | Đúng nhánh; HEAD gốc `73f85a1` bằng `origin/feat/streamlit-demo`; index ban đầu sạch. |
| W1 | DONE | `482e39a`; pytest **364 passed, 1 deselected in 59.41s** | Fixture liên tục; sửa ưu tiên src cho test. |
| W2 | DONE | `scripts/week8_server_smoke.py`, `server_smoke.json`; HTTP **80 + 80 PASS** | Đã dừng server; lỗi UI và giới hạn fallback chuyển W4. |
| W3 | TODO | | Script proof offline, JSON/Markdown và kiểm tra live tùy chọn. |
| W4 | TODO | | Ghi chú tích hợp cho Long. |
| W5 | TODO | | Kiến trúc đồ thị cho Trung Duy. |
| W6 | TODO | | Q&A và đối chiếu Dijkstra. |
| W7 | TODO | | Kiểm tra cuối, bàn giao, chờ duyệt push/PR. |

## Môi trường và lệnh tái lập

Chạy từ `/Users/bao/Documents/ChatGPT/CS252/CS252-Group6`:

```sh
PY=/Users/bao/Documents/ChatGPT/CS252/CS252-Group6-demo/.venv/bin/python
export PYTHONPATH=$PWD/src
export MPLCONFIGDIR=${TMPDIR:-/tmp}/mpl
```

Không cài package. Không dùng Python hệ thống. Các thư mục `.lab04_inputs/`, `.week8_inputs/`, `lab04/`, `.DS_Store` giữ ngoài commit. Không tìm thấy `AGENTS.md` ở repo hoặc các thư mục cha qua `rg --files --hidden -g AGENTS.md -g '!.git' -g '!.venv' .` và kiểm tra đường dẫn cha.

## Nhật ký bằng chứng

### W0

- Đã đọc `fallback.py`, diff routing trong `server.py`, `complete_osrm_matrix.py`.
- Lệnh kiểm tra dữ liệu: dùng `$PY` đọc `git show HEAD:data/precomputed_routes.json` và JSON working tree, so sánh mọi key cũ: **200 → 232**, thêm **32**, tất cả entry cũ không đổi. Chạy `git rev-parse HEAD` và `git rev-parse origin/feat/streamlit-demo`: bằng nhau.
- `$PY` in `sys.version`: Python **3.12.16** (chi tiết phiên bản trong đầu ra bootstrap). Không có thay đổi staged trước khi bắt đầu.

### W1

- Lệnh: `$PY -m pytest -q tests/routing -p no:cacheprovider`.
- Lần đầu sau sửa fixture: **363 passed, 1 failed, 1 deselected in 48.63s**; lỗi `test_load_integrations_discovers_toan`, nhãn chỉ `clearance=duy`.
- Tái hiện riêng bằng `$PY -m pytest -q tests/routing/test_webster_signal.py::TestIntegrationWithThaiBaoRouter::test_load_integrations_discovers_toan -p no:cacheprovider`: vẫn lỗi. `$PY` in `sys.path`, `smartroute.__file__`, `smartroute_integrations.__file__`: routing từ đúng `src`, nhưng package integrations cũ ở root che `src/smartroute_integrations/signal.py`. Không thiếu package; không sửa module Toàn/Duy. `tests/routing/conftest.py` đưa `src` lên trước root, giống `server.py`.
- Lần chạy lại toàn suite: **364 passed, 1 deselected in 59.41s**. `IN_ZONE` cũng được bổ sung điểm để bài test thật sự chọn alternative thay vì loại tuyến đầu vì bị đứt.

### W2

- Lệnh: `$PY -u scripts/week8_server_smoke.py`. Script tự khởi động `$PY -u server.py 5599`, đợi warm-up/ready; chạy mọi tổ hợp UI yêu cầu; khởi động lại với `SMARTROUTE_FORCE_FALLBACK=1`; dừng cả hai subprocess trong `finally`. Bind thành công nên dùng HTTP, không cần fake-handler thay thế transport. Fake handler chỉ dùng thêm cho fault probes.
- Bằng chứng từng query/response time: `docs/routing/week8/server_smoke.json`. Normal **80** lượt `astar_offline`, max **107.610 ms**, ready **2.823 s**; rehearsal **80** lượt `osrm_precomputed`, max **1.629 ms**, ready **1.574 s** (filesystem đã warm, không gọi đây là cold boot).
- Fault probes xác nhận `NO_SAFE_ROUTE` giữ nguyên, strict JSON dùng `null` thay Infinity; invalid node, thiếu graph, polyline đứt, exception đều sang matrix; toàn bộ engine hỏng trả `ROUTING_UNAVAILABLE`/coords rỗng; OSRM live khi flood luôn `DEGRADED_DATA` và truyền `flood_zone_avoided`.
- Lần smoke đầu đã phát hiện matrix cũ còn tuyến scooter qua vùng: `bx_mien_dong→ftu2`, `binh_trieu→ftu2`. Điều kiện không qua vùng thuộc smoke normal trong brief; fallback chỉ kiểm coverage/continuity. Không sửa dữ liệu cũ; vẫn ghi crossings trong JSON và server cảnh báo `DEGRADED_DATA`, không tuyên bố SAFE.
- `rg -n 'FLOOD_EDGE' --glob '*.py' .` xác nhận constant đơn không còn dùng; đã bỏ. `is_rerouted` A* đối chiếu tuyến khô cùng thời điểm với `FLOOD_EDGES`, thay vì gắn cho mọi xe gầm thấp khi flood. Thêm telemetry cho fallback và unavailable.
- Đọc `build_ui.py` bằng `rg` và `sed -n '1270,1445p'`: `calculateRoute()` không kiểm `NO_SAFE_ROUTE`, `ROUTING_UNAVAILABLE`, `DEGRADED_DATA`; nhánh `hasDetour` ưu tiên ROUTES nhúng hơn API; API rỗng chuyển về embedded route hoặc đường thẳng; không hiển thị engine/cảnh báo fallback. Không sửa UI.
- Đọc `graph_builder.py`, các `.meta.json`: runtime `default_graph()` dùng `binh_thanh.graphml.gz` (G-B), file `_drive` là G-A. W3 sẽ đo cả hai, không gán nhầm số liệu. `server.py:handle_route_api` dùng giờ UI chỉ chọn dry/flood; `depart_at` vẫn là `time.time()` (ghi giới hạn cho Long).
- Đọc installed `osmnx/distance.py` bằng `rg`: `nearest_nodes` tạo BallTree mỗi lần cho graph geographic; warm-up không cache index. Đã sửa comment server cho chính xác.

## Quy tắc tiếp tục (áp dụng sau mỗi node)

Sau compaction đọc lại brief ở đường dẫn trên và file này. Tiếp tục node chưa DONE đầu tiên; không làm lại node DONE nếu bằng chứng còn đủ. Mỗi node chuyển DOING trước khi làm, DONE cùng bằng chứng trước commit. Số đo được lấy từ lệnh chạy trong phiên này hoặc proof output, không chép số từ brief.

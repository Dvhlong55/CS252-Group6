# Week 8 — trạng thái bàn giao routing

Nguồn yêu cầu: `/Users/bao/.codex/attachments/4988fb2f-3abb-4cce-b9be-a8f3a0d9d5d8/Pasted text.txt`; đã đọc cùng `task_week8.md`, phần THÁI BẢO. Chỉ làm trên `feat/osm-routing-week8`; chỉ commit cục bộ, không push/PR. Không sửa UI hay module đồng đội.

| node | status | evidence (file/commit/command output) | notes |
|---|---|---|---|
| W0 | DONE | `a829945` (fallback/server), `92fa333` (matrix/script); kiểm tra bootstrap bên dưới | Đúng nhánh; HEAD gốc `73f85a1` bằng `origin/feat/streamlit-demo`; index ban đầu sạch. |
| W1 | DONE | `482e39a`; pytest **364 passed, 1 deselected in 59.41s** | Fixture liên tục; sửa ưu tiên src cho test. |
| W2 | DONE | `8611c8e`; `scripts/week8_server_smoke.py`, `server_smoke.json`; HTTP **80 + 80 PASS** | Đã dừng server; lỗi UI và giới hạn fallback chuyển W4. |
| W3 | DONE | `163dde9`; `scripts/week8_routing_proof.py`, `routing_proof.json`, `routing_proof.md`; mọi gate PASS | G-B đủ tuyến; G-A có từ chối an toàn, xem coverage riêng. |
| W4 | DONE | `1ec514c`; `NOTE_FOR_LONG.md` | Response contract, rehearsal, demo pairs, lỗi UI và giới hạn đã ghi rõ. |
| W5 | DONE | `07fd470`; `muc3_kien_truc_do_thi.md`; local citations resolve | Mermaid + file:function; phân biệt G-A/G-B, snapshot/TD và giới hạn pavement. |
| W6 | DONE | `ad66f25`; `QA_routing.md`; W3 Dijkstra comparison, PDF local | 8 Q&A; mỗi câu trả lời 3–5 câu, nguồn cụ thể. |
| W7 | DONE | Commit chứa STATE này; full suite, smoke, proof, scope check bên dưới | Chỉ commit local; chờ người dùng duyệt push/PR theo brief. |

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

### W3 — đang thực hiện

- Lần proof đầu: `$PY -u scripts/week8_routing_proof.py --live`; import **1.854 s**, G-B load **1.160 s**, A* max **126.386 ms**, topology/safety đều PASS; dừng ở G-A do `TypeError: unhashable type: 'list'` trong `demo_flood_edges`. Chưa gọi live và chưa xuất proof vì lỗi. Sửa helper hỗ trợ tên OSM đã simplify dạng list và thêm regression test, không thay danh sách đường ngập.
- Profile bằng `$PY` + `cProfile.Profile().enable(); load_graph(); ...; pstats.Stats(...).sort_stats('cumtime').print_stats(18)`: đọc XML chiếm **1.536 / 1.960 s** có instrumentation. Đang giảm event XML từ start/end xuống end và dùng Shapely `from_wkt(array)`; giữ toàn bộ checksum/metadata/attribute validation. Đã đọc source installed `shapely/io.py:from_wkt` (array_like, invalid mặc định raise).
- Lệnh đọc nguồn kiến trúc: `cat src/smartroute/routing/{api,graph_builder,boundary,costs,verify,adapters,search,routing_config.yaml}` (đã đọc bằng các lệnh `cat`/`sed` riêng); đọc `.meta.json` của cả graph. Source numbers dùng trong tài liệu đều đối chiếu ở đây/proof.
- `$PY` + `pdfplumber.open(...).pages[i].extract_text()` tìm `pathfinding`/`AI boundary` trong PDF local: `presentation/Week7/Reference/SmartRoute-Dynamic-Risk-Aware-Navigation (1).pdf`, trang **4**, có “AI boundary: 0% pathfinding”; `presentation/CS252_GROUP_06.pdf`, trang **27**, có “No Pathfinding”, AI chỉ parse text qua consensus.
- Pytest tự ghi lại `docs/routing/evidence/performance.json` và `performance_td.json` (không sửa tay); sẽ khôi phục đúng HEAD trước bàn giao, không stage output ngoài week8.
- Kiểm tra loader/fallback/adversarial sau tối ưu: `$PY -m pytest -q tests/routing/test_graph_builder.py tests/routing/test_adversarial.py tests/routing/test_fallback.py -p no:cacheprovider` → **211 passed, 1 deselected in 1.32s**. Proof tiếp theo: G-B load **0.903 s**, load+route đầu **0.949 s**; G-A load **0.317 s**. G-A có **148 OK + 12 NO_SAFE_ROUTE** (mọi xe gầm thấp đi FTU2 lúc flood), không phải polyline đứt. Báo cáo tách coverage OK và continuity các tuyến trả về; không ép mở cạnh/OSRM cho các trường hợp từ chối an toàn.
- Live đầu tiên trả tuyến nhưng mất **5588.153 ms** dù socket timeout cấu hình **2 s**. Sửa `fetch_osrm_live` có deadline wall-clock qua daemon worker và semaphore chỉ cho một request còn chạy; quá hạn trả None, các lần gọi tiếp fail-fast đến khi worker kết thúc. Có test DNS giả bị treo và giới hạn worker. Không sửa hard gate.


### W3 — kết quả hoàn tất

- Lệnh: `$PY -u scripts/week8_routing_proof.py --live` (sau sửa/format). Import **1.442 s**; G-B **9654 nodes / 21928 edges**, load **0.838 s**, load + route đầu **0.875 s**. A* **160** lượt, max/p50/p95 **113.807/30.510/80.787 ms**.
- G-A: **3160 / 6979**, load **0.260 s**, A* max **54.073 ms**; trạng thái **{'OK': 148, 'NO_SAFE_ROUTE': 12}**. Continuity PASS trên các tuyến trả về; NO_SAFE_ROUTE không tính là tuyến thành công.
- Gap max **179.698 m**; runtime **60** tổ hợp flood xe gầm thấp, **0** vi phạm. Fallback **{'osrm_precomputed': 160}**, unavailable **0**, đường thẳng **0**; vẫn có **6** tổ hợp matrix cũ cắt vùng, đã gắn cảnh báo ở API.
- Live: `{'status': 'UNREACHABLE_OR_INVALID', 'calls': 1, 'latency_ms': 2004.9803749998318, 'coordinate_count': 0, 'max_gap_m': None}`. Đây là phép thử reachability, không chứng nhận dữ liệu ngập.
- Validation sau deadline fix: **212 passed, 1 deselected in 1.23s** (fallback + graph_builder + adversarial); ruff check trên các file thay đổi PASS sau chỉnh import/format.
- So sánh reader cũ từ `git show 73f85a1:src/smartroute/routing/graph_builder.py` với reader mới bằng `$PY`/AST: graph attrs và mọi node/edge attrs bằng nhau trên cả hai file. Checksum và safety gates giữ nguyên.

### W4

- Tạo `NOTE_FOR_LONG.md` từ W2/W3; số đo W3 được ghi nhãn đợt đo, các kết quả mới nhất xem proof. Lệnh đọc UI: `$PY` kiểm `executeRouting`, đếm `NO_SAFE_ROUTE`, `ROUTING_UNAVAILABLE`, `DEGRADED_DATA`, `flood_zone_avoided`: đều **0** guard/tên tương ứng. Không sửa/rebuild UI.
- Số độ sâu SUV, cạnh cũ, số cạnh flood, coverage và mặt đường trích từ `$PY` đọc `routing_proof.json` trong phiên này. Budget khởi động **1 phút** là khuyến nghị từ brief, không phải latency đo.

### W5

- Viết Mục 3 theo source đã đọc tại W2/W3; đọc thêm `temporal.py` bằng `sed`/`rg` để kiểm FIFO envelope. Mỗi đoạn dẫn file:function; số nodes/edges, gap, refused cases lấy W3. `$PY` kiểm mọi local Markdown link trong tài liệu: đều tồn tại.
- Ghi đúng công thức code hiện tại: flood multiplier áp dụng drive+signal; bridge W_eff chưa được nạp; không nhận vơ penalty ổ gà hoặc bảo đảm mặt đường nhựa.

### W6

- `QA_routing.md` có **8** câu hỏi, trả lời **3–5** câu. `$PY` đọc `routing_proof.json` và tính `100*(1-astar_expanded_total/dijkstra_expanded_total)`: A* **429299**, Dijkstra **730204**, giảm **41.20834725638315%**, cùng optimum trên **160** tổ hợp. Không dùng kết luận giả “luôn nhanh hơn”.
- AI boundary trích PDF local đã extract tại W3; Q&A phân biệt snapshot, TD, graph thật sự hỏng, từ chối an toàn và giới hạn OSRM/UI.

### W7 — kiểm tra cuối và bàn giao

- `$PY -m pytest -q tests/routing -p no:cacheprovider`: **366 passed, 1 deselected in 47.07s**; lần trước đó **366 passed, 1 deselected in 48.21s**. Chỉ đổi biểu thức path tương đương trong conftest để ruff nhận diện bootstrap import; chạy lại toàn suite sau chỉnh sửa.
- `$PY -m ruff check src/smartroute/routing/fallback.py src/smartroute/routing/graph_builder.py tests/routing/test_fallback.py tests/routing/conftest.py scripts/complete_osrm_matrix.py scripts/week8_routing_proof.py scripts/week8_server_smoke.py`: **All checks passed**. `git diff --check`: sạch.
- `$PY -u scripts/week8_server_smoke.py`: HTTP normal **80 PASS**, max **130.942 ms**; fallback **80 PASS**, max **1.481 ms**. Fault probes PASS, cả server đã dừng; JSON lưu từng query.
- `$PY -u scripts/week8_routing_proof.py` **không --live**: socket bị chặn trong phần offline, matrix đầy đủ nên không cần thử live; mọi gate hiệu năng/topology/safety/coverage runtime PASS. Kiểm lại mọi `input_sha256` với file hiện tại: khớp.
- Final G-B: import **1.517 s**, load **0.874 s**, load + route đầu **0.914 s**; **{'OK': 160}**, A* max/p50/p95 **142.624/32.645/86.709 ms**, max gap **179.698 m**. Final G-A: load **0.279 s**, A* max **57.328 ms**, **{'OK': 148, 'NO_SAFE_ROUTE': 12}**.
- Fallback final **{'osrm_precomputed': 160}**, unavailable **0**, đường thẳng **0**. Live không cần cho lượt cuối; lần W3 được lưu trong commit `163dde9` và nhật ký phía trên (có thể hết budget).
- Phạm vi: `$PY` kiểm `git diff origin/feat/streamlit-demo --` các UI/module đồng đội/`costs.py`: không đổi; so sánh matrix giữ nguyên **200** entry cũ, chỉ thêm **32**. Mọi link Markdown local đều resolve; Q&A **8** mục; kiến trúc có **1** Mermaid.
- Khôi phục đúng các output pytest tự tạo ngoài phạm vi bằng `git restore --source=HEAD -- docs/routing/evidence/performance.json docs/routing/evidence/performance_td.json`; không stage dữ liệu/caches ngoài week8 hay untracked của người dùng.

**Kết luận có giới hạn:** tốc độ dưới ngưỡng PASS trên lần đo (không bao gồm import), continuity và bám cạnh OSM PASS, fallback availability PASS; phần chứng minh mọi đoạn là đường nhựa **CHƯA XÁC MINH** vì thiếu `surface`. Đây không phải tuyên bố cả tiêu chí mặt đường đã đạt. UI vẫn bỏ qua status; matrix cũ có **6** tổ hợp qua vùng ngập và API cảnh báo; G-A từ chối an toàn **12** ca. Không sửa UI hay nới hard gate để làm đẹp kết quả.

Các node DONE nghĩa là đã thực hiện/kiểm tra/bàn giao đủ phần được phép; những giới hạn trên vẫn mở cho Long. Số đo cũ trong NOTE/Q&A được gắn nhãn W3; bảng proof chứa lần kiểm tra mới nhất.

Lệnh sau khi người dùng duyệt (chưa chạy), từ repo root:

```sh
git push -u origin feat/osm-routing-week8
gh pr create --draft --base feat/streamlit-demo --head feat/osm-routing-week8 --title "feat(routing): week 8 demo-safe routing (A* < 1 s, OSRM fallback, D5 flood zone)" --body-file docs/routing/week8/NOTE_FOR_LONG.md
```

## Quy tắc tiếp tục (áp dụng sau mỗi node)

Sau compaction đọc lại brief ở đường dẫn trên và file này. Tiếp tục node chưa DONE đầu tiên; không làm lại node DONE nếu bằng chứng còn đủ. Mỗi node chuyển DOING trước khi làm, DONE cùng bằng chứng trước commit. Số đo được lấy từ lệnh chạy trong phiên này hoặc proof output, không chép số từ brief.

## Follow-up F1–F5

Brief hiện tại: `/Users/bao/.codex/attachments/7960c48c-ee04-4f15-be5d-84297e721314/Pasted text.txt`. Đã đọc cùng `.week8_inputs/CODEX_PROMPT_week8_routing.md` và STATE này. Các bản brief đính kèm đều cùng SHA-256 qua `shasum -a 256`; tiếp tục từ HEAD `1a3d728`, không làm lại W0–W7. `git status --short --branch` xác nhận đúng nhánh và chỉ có untracked của người dùng; `git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}'` báo **no upstream configured**, vì vậy hiện chỉ được commit local, không mở PR. F1–F5 cho phép push cuối nếu nhánh đã có upstream; quy tắc này thay điều kiện push cũ của W7. Không dùng mạng ngoài `router.project-osrm.org` trong F1; các bước sau chạy offline.

| node | status | evidence | notes |
|---|---|---|---|
| F1 | DONE | `flood_repair.json`, smoke/proof, tests; commit cùng STATE | 6 → 0 crossings; 226 entry còn lại byte-identical. |
| F2 | DONE | `routing_proof.py` + JSON/MD, NOTE; commit cùng STATE | Class proxy PASS; G-B có 2 driveway cần review; asphalt chưa xác minh. |
| F3 | DONE | `week8_graph_cut.py`, `graph_cut.json`, architecture/Q&A | Cut thật trong G-A; G-B giữ kết nối service bị filter drive loại. |
| F4 | DONE | `ui_status_patch.diff`, `ui_patch_check.json`, NOTE | Temporary apply/syntax/13 behavior probes PASS; tracked UI giữ nguyên. |
| F5 | DONE | `final_validation.json`, final smoke/proof; commit cùng STATE | 437 passed; ruff PASS; offline gates PASS; no upstream → không push/PR. |

### F1 — sửa matrix và kiểm chứng

- `$PY -m pytest -q tests/routing/test_matrix_repair.py tests/routing/test_fallback.py -p no:cacheprovider` trước sửa: **6 failed, 251 passed**; đúng hai cặp `bx_mien_dong→ftu2`, `binh_trieu→ftu2` × scooter/manual/sedan. Regression kiểm mọi status trên **87** entry flood non-SUV, kể cả ngoài UI; thêm kiểm reject crossing/gap, giữ nguyên dữ liệu khi fetch thất bại và chạy lại không gọi mạng.
- `$PY -u scripts/complete_osrm_matrix.py --repair-flood`: **8** OSRM attempts, **2** accepted (chia sẻ tuyến thật cho ba tier cùng cặp), **6 → 0** crossings. Cả hai via cũ và node G-B `366389946` bị loại vì còn cắt vùng; node G-B `5778363358` tại `(10.8033958, 106.719265)` cho tuyến hợp lệ. Full GeoJSON qua `fetch_osrm` hiện có; không cắt/ghép tọa độ hay thêm đường giả. Chi tiết latency/gap/via trong `flood_repair.json`; độ sâu **32 cm mô phỏng**.
- `$PY` so sánh `subprocess.check_output(['git','show','HEAD:data/precomputed_routes.json'])` với file hiện tại, dùng `value_spans()` từ script: **232** entry, chỉ **6** target thay đổi; **226** parsed values và raw UTF-8 value bytes bằng nhau. Mask các value được sửa rồi so sánh toàn bộ raw document cũng bằng nhau, nên dấu phẩy/whitespace ngoài value được bảo toàn; baseline `1a3d728` và hashes lưu trong `flood_repair.json`.
- Cùng lệnh pytest sau sửa: **257 passed in 0.22s**. `$PY -m ruff check scripts/complete_osrm_matrix.py tests/routing/test_matrix_repair.py tests/routing/test_fallback.py scripts/week8_routing_proof.py scripts/week8_server_smoke.py`: PASS. `git diff --check`: PASS.
- `$PY -u scripts/week8_server_smoke.py`: HTTP **80 normal + 80 fallback PASS**, max **115.876 / 1.646 ms**, fault probes PASS, server đã dừng. Smoke nay chặn scooter crossing cả trong fallback.
- `$PY -u scripts/week8_routing_proof.py --live`: mọi gate PASS, thêm gate fallback flood avoidance; **160** fallback precomputed, **0** crossings. G-B load **0.793 s**, A* max **109.594 ms**; G-A load **0.253 s**, A* max **51.346 ms**. Live riêng **1** call hết budget ở **2005.325 ms**, status `UNREACHABLE_OR_INVALID`; lưu snapshot live trong `flood_repair.json` để lần proof offline sau không xóa bằng chứng. Đây là timeout có giới hạn, không phải tuyên bố live luôn reachable.

### F2 — proxy loại đường và thiếu surface

- `$PY` + `load_graph`/`Counter` kiểm **toàn bộ** graph: G-B **0/21928**, G-A **0/6979** cạnh có key surface (không chỉ tập cạnh đã dùng). Đọc `graph_builder.py:build_graph`, `fresh_graphs.py:rebuild`, `.meta.json` và installed `osmnx/settings.py:useful_tags_way`, `osmnx/graph.py:_convert_path`: danh sách mặc định không có surface; builder chỉ thêm motorcar/motorcycle/motor_vehicle/width/access; converter bỏ các tag ngoài danh sách.
- `$PY` + `gzip.decompress`/`xml.etree.ElementTree.fromstring` đọc local `data/graphs/osm_20261102/tile_0_0.osm.gz`: way **32576377** (Trường Sa), **32576891** (Hoa Sứ), **32577357** (Hoa Mai) có surface=asphalt trong raw. Đây là bằng chứng extraction bỏ tag; không phải mọi đường thiếu tag ngoài thực tế, cũng không phải kiểm định asphalt hiện trạng. Không download hoặc rebuild graph.
- `$PY -u scripts/week8_routing_proof.py` (offline, socket guard bật): **160 G-B / 148 G-A** tuyến trả về đều có tỷ lệ chiều dài theo highway; mixed-class giữ nhóm chung để không chia giả chiều dài. Mọi tuyến trả về chỉ có motor-vehicle road classes, **0** cạnh highway thuộc track/path/footway/cycleway/pedestrian/steps. G-B có **2** cạnh `service=driveway` trên các tuyến tới Landmark81: `(8269060750,8269093222,0)` và `(8269093222,8269060754,0)`, cùng way **889441944**; G-A **0** cạnh bị gắn cờ. `public_access_review_pass=False` của G-B được giữ rõ, không ghi expected 0 thành kết quả thực tế. Không sửa mạng đường/hard gate.
- `$PY` đọc proof, kiểm mỗi returned route: tổng share bằng **1** (abs_tol=1e-12), tổng chiều dài proxy khớp `distance_m` (abs_tol=1e-6); refused route không có share. JSON có danh sách flags mỗi tuyến và tập cạnh duy nhất; Markdown có bảng tỷ lệ từng tuyến. Fallback không có highway/access/service edge tags nên proxy của OSRM ghi NOT_VERIFIED.
- `$PY -m pytest -q tests/routing/test_week8_proof.py -p no:cacheprovider`: **2 passed in 0.10s**; kiểm không double-count mixed class và không bỏ sót tag hạn chế dạng list/semicolon. `$PY -m ruff check scripts/week8_routing_proof.py tests/routing/test_week8_proof.py` và `git diff --check`: PASS.
- NOTE cập nhật kết quả F1, road-class proxy và đề xuất tuần 10 ưu tiên replay raw hiện có với surface; acquisition mới là công việc tương lai riêng. Wording giữ: **routes use only OSM motor-vehicle road classes; paving not verified (no surface data)**, không đồng nhất class PASS với quyền đi đường hay chất lượng mặt đường.

### F3 — xác định cut thực tế, không chỉ phỏng đoán

- Đọc `api._snap/plan_route`, `costs.ReferenceCost`, builder và metadata; chạy `$PY -u scripts/week8_graph_cut.py` offline (lệnh và graph SHA-256 trong `graph_cut.json`). G-A **12** từ chối xe gầm thấp tới FTU2; ca Hàng Xanh scooter khô **OK**, lúc ngập bị cut.
- G-A snap FTU2 vào **5110358420**, cách tọa độ **96.245 m**; bỏ đúng **20** flood edges thì chỉ **7** node còn đi tới đích. Ba cạnh từ ngoài vào nhóm là **(366436544,2692283106,0)**, **(366436544,4089515445,0)**, **(1276696942,2692283106,0)**; tất cả thuộc overlay và ReferenceCost trả vô hạn cho scooter/manual/sedan với **0.32 m mô phỏng**.
- G-B có **26** flood edges, snap FTU2 vào **14302699915**, cách **58.087 m** (node này không có trong G-A). Đối chứng: plan_route cho scooter trên G-B vẫn **OK tới chính đích G-A 5110358420**, dùng **0** flood edges và vào nhóm qua **(11393903678,5110358420,0)** chứa way **610082063**. Raw `tile_2_1.osm.gz` xác nhận `highway=service, service=alley, motorcar=no, motorcycle=yes`; filter drive loại kết nối này. Không suy ô tô được vào hẻm cấm.
- Metadata: cùng mask/buffer **400 m**, G-B **9654/21928**, G-A **3160/6979**, coverage **97.36965257278506% / 95.69713430058087%** theo mẫu số eligibility khác nhau. Đây là cut thật trong G-A nhưng thiếu kết nối so với G-B, không chứng minh mọi đường ngoài thực địa đều ngập hay ranh giới G-A nhỏ hơn.
- Thêm đoạn **5 câu** trong kiến trúc/Q&A; sửa Q&A về F1. `$PY -m ruff check scripts/week8_graph_cut.py` và `git diff --check`: PASS. Kiểm link bằng regex đầu tiên sai với tên PDF chứa ngoặc; đã sửa parser nhận Markdown angle target và chạy lại: local links cả hai file PASS. Không đổi runtime graph/hard gate.

### F4 — patch UI chưa áp dụng

- `git show origin/feat/streamlit-demo:build_ui.py` và `git rev-parse origin/feat/streamlit-demo`: base **73f85a155e4fd712c6c6037841f25976f5e6cadc**. Hàm thật là `executeRouting()`, không phải calculateRoute. Tạo unified diff bằng `$PY`/difflib từ base, chỉ lưu `docs/routing/week8/ui_status_patch.diff`; **186** dòng diff ở lần kiểm tra.
- `git apply --check <absolute patch>` rồi `git apply <absolute patch>` **chỉ trong tempfile copy**: PASS. Patch chặn cả status từ chối khi response bất thường có coords, chặn API rỗng/network failure, xóa route/callout cũ, dừng simulation; valid API coords thắng embedded data. Badge cho DEGRADED_DATA hoặc engine khác astar_offline; alert qua textContent; request ID ngăn late response phục hồi tuyến sau refusal mới.
- `$PY ast.parse` patched copy PASS; evaluator HTML ban đầu dùng literal_eval không xử lý phép cộng catalog, đã thay evaluator giới hạn Constant/BinOp(Add)/Name với catalog giả (không execute build script). `node --check TEMP/inline.js` PASS bằng Node đã có **v24.22.2**, không cài package.
- `node TEMP/check.cjs` chạy chính hàm executeRouting với DOM/Leaflet/fetch mock: **13 ca PASS**, danh sách và patch SHA-256 trong `ui_patch_check.json`, gồm late-response race, refusal có coords, lỗi kết nối, ưu tiên API và badge. Chưa chạy browser/visual rendering; giới hạn ghi trong NOTE/check JSON.
- `git diff --exit-code HEAD -- build_ui.py smartroute_demo.html index.html app.py src/main.py`: PASS, không sửa tracked UI hoặc rebuild HTML. NOTE dẫn patch và hướng dẫn Long kiểm/apply trên nhánh UI.

### F5 — kiểm tra cuối follow-up

- `$PY -m pytest -q tests/routing -p no:cacheprovider`: **437 passed, 1 deselected in 43.99s**. Ruff trên toàn bộ file Python thay đổi ở F1–F4: PASS; exact command trong `final_validation.json`. Không cài/download dependency.
- `$PY -u scripts/week8_server_smoke.py`: **80 normal + 80 fallback PASS**, response max **116.412 / 2.010 ms**, fault probes PASS, subprocess server đã dừng.
- Sau khi tests và smoke kết thúc, `$PY -u scripts/week8_routing_proof.py` offline với socket guard: mọi gate định tuyến PASS; **160** fallback precomputed, **0** crossing xe gầm thấp. G-B load **0.793 s**, load + first route **0.829 s**, A* max/p50/p95 **121.890/30.349/83.864 ms**, status **{'OK': 160}**; G-A load **0.257 s**, A* max **57.616 ms**, status **{'OK': 148, 'NO_SAFE_ROUTE': 12}**. Gap max **179.698 m**. Không gọi live lại ngoài F1.
- `$PY` kiểm mọi source/graph input SHA-256 của proof, matrix after_sha256, tỷ lệ chiều dài từng tuyến và patch SHA-256: khớp. So sánh raw value spans lần cuối với `git show 1a3d728:data/precomputed_routes.json`: **232** keys, chỉ **6** target đổi, **226** entry khác byte-identical. Kiểm local Markdown links: **72** link hợp lệ.
- `git restore --source=HEAD -- docs/routing/evidence/performance.json docs/routing/evidence/performance_td.json` rồi diff exit-code xác nhận sạch. Scope diffs với base xác nhận UI/module đồng đội/hard gate không đổi; so với đầu follow-up graph/server/routing runtime cũng giữ nguyên. Untracked có từ bootstrap được giữ nguyên, không stage.
- Các giới hạn còn mở được ghi đúng trong NOTE/proof: surface **0/21928 G-B, 0/6979 G-A**, chưa xác minh asphalt; road-class proxy PASS nhưng G-B có **2 service=driveway** cần review (không giả expected 0); patch UI chưa áp dụng, chỉ temporary apply/syntax và **13** logic probes; G-A **12 NO_SAFE_ROUTE** là cut của mạng drive, không bị thay bằng OSRM. **32 cm luôn là mô phỏng**.
- Follow-up commits trước node này: `bba58a3` F1, `d48dbaa` F2, `ea6cc90` F3, `be5a766` F4. `git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}'` vẫn báo no upstream configured; chỉ commit local, **không push, không mở PR**. Các lệnh mở PR trong nhật ký W7 là hướng dẫn cũ, không áp dụng cho follow-up này.
- Lệnh push để người dùng tự chạy nếu muốn công bố nhánh (chưa chạy): `git -C /Users/bao/Documents/ChatGPT/CS252/CS252-Group6 push -u origin feat/osm-routing-week8`. Không cung cấp hoặc chạy lệnh tạo PR mới.

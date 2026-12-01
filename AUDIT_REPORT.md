# Báo Cáo Kiểm Thử, Kiểm Toán Bug Tiềm Ẩn & Đối Chiếu Tính Năng PDF — CS252-Group6 (SmartRoute)

> **Ngày kiểm toán & cập nhật vá lỗi:** 2026-12-01 / 2026-12-02  
> **Phạm vi:** Toàn bộ repository `CS252-Group6` (toàn bộ bộ test `pytest`, kiểm tra tĩnh `mypy`/`ruff`/`node --check`, kiểm toán mã nguồn toàn bộ các phân hệ và đối chiếu 9 file PDF duy nhất trong repo).

---

## 0. Checklist Tiến Độ Khắc Phục (Cập nhật trực tiếp)

### 0.1. Test & Kiểm tra tĩnh
- [x] **Sửa 3 test fail trên Windows 64-bit (`ctypes` `GetCurrentProcess` `WinError 0xc0000008`)** trong `benchmarks/routing/controlled_evaluation.py`, `tests/routing/perf_worker.py`, `tests/routing/td_perf_worker.py` -> chấm dứt hoàn toàn lỗi `WinError 0xc0000008`. Ở lượt chạy hồi quy cuối cùng toàn bộ repo, **1,191 / 1,191 test hoạt động đều PASS (0 fail, 6 skip có chủ đích, 1 deselected `network`, 44 subtests pass)** bao gồm cả `test_same_cache_loader_semantics`, `test_full_graph_performance`, `test_td_full_graph_performance`.
- [x] **Sửa lỗi `mypy`** (`src/smartroute/routing/__init__.py:8` bổ sung return type `-> Any`) -> `mypy src/smartroute/routing` **0 lỗi / 24 files**.
- [x] **Sửa toàn bộ cảnh báo lỗi nghiêm trọng / biến dư (`E9`, `E7`, `F821`, `F841`)** (`src/smartroute/web/services.py` v.v.) -> `ruff check --select E9,E7,F821,F841` **0 lỗi** (`ruff --select E9,F,E7` giảm từ 30 -> 26, chỉ còn `F401`/`F541` mang tính thẩm mỹ).
- [x] **Kiểm tra cú pháp JS (`node --check`)** trên cả 7 file (`web/static/js/*.js` + `src/smartroute/routing/browser.js`) -> **7/7 PASS**, và rebuild `smartroute_demo.html` (`build_ui.py --repo-only`, 0 corruption).

### 0.2. Lỗi Critical (6/6 đã fix)
- [x] **C-01** (`server.py:1112-1121`) — Chặn Path Traversal `%2e%2e` bằng `unquote()` + `Path.resolve().is_relative_to(ROOT.resolve())` + harden `do_PUT` giới hạn 1 MiB.
- [x] **C-02** (`src/smartroute/web/app.py:1725`, `server.py:2972`) — Khóa `?inject=1` trên `GET /api/rss_flood_news` yêu cầu quyền Dev (`enable_dev_mode` + `role=='dev'` hoặc `X-Dev-Key` hợp lệ); khóa `_RSS_CACHE_LOCK` trong `server.py`.
- [x] **C-03** (`src/input_understanding/citywide_geocoder.py:8-22`) — Đổi `_SEARCH_CACHE` sang `OrderedDict` để chấm dứt crash vĩnh viễn sau 512 truy vấn (`dict.popitem(last=False)`).
- [x] **C-04** (`src/smartroute/hazard_parser/spatial_matcher.py:186`) — Đổi `resolve_street()` -> `resolve()` + sửa nhánh dead code khớp tên hẻm.
- [x] **C-05** (`src/smartroute/hazard_parser/query_parser.py:606`) — Trả `resolved_street.canonical_name` (`str`) thay vì object `ResolvedLocation`.
- [x] **C-06** (`src/smartroute/routing/browser.js:261`) — Sửa `edges[threatIdx][0]` -> `edges[edgeIds[threatIdx]][0]`.

### 0.3. Lỗi High (Đã fix 36/37 mục — chỉ giữ nguyên H-12 theo test contract)
- [x] **H-01** (`src/smartroute/web/rate_limit.py`, `src/smartroute/web/app.py`) — Thêm tự dọn key hết hạn trong `SlidingWindowRateLimiter`; khóa `enforce_rate_limit` luôn tính theo `request.client.host` (không thể vượt bằng cách xoay `X-Device-Id`); ký HMAC cookie `sr_device_id` & gắn HMAC vào `get_reporter_fingerprint`; bổ sung rate-limit cho `/api/v1/auth/register` (10/10p), `/api/v1/auth/login` (20/10p), `/api/dev/auth/unlock` (10/10p), `POST /api/v1/vehicles` (20/10p), `/api/v1/translate` & `/api/translate` (60/p) và `force_refresh` trên `/api/v1/flood-map` & `/api/m5_flood_map` (6/p).
- [x] **H-02** (`src/smartroute/db/repositories.py:659-677`) — `list_active_floods(hold_last_known=True)` chỉ giữ lại báo cáo `expired` đã từng xác thực (`is_official == 1` hoặc `corroborated_count >= 2`), không bao giờ kích hoạt lại `pending` rác.
- [x] **H-03** (`src/smartroute/web/app.py`) — Chặn `GET /api/parse_hazard` bằng `405 Method Not Allowed` (chỉ cho `POST`); bổ sung kiểm tra bất thường trời khô `cross_check_report_anomaly` (`DRY_WEATHER_ANOMALY`) cho `POST /api/parse_hazard`; khi `enable_dev_mode=False` (production chuẩn), từ chối `rain_surge_mm_h > 0` (`400`) trên `/api/route` & `/api/m5_flood_map` và ép `live=0` -> `live=auto` trên `/api/m5_flood_map`. *(Các endpoint legacy `/api/*` vẫn giữ đường đọc tương thích cho UI `/` nhưng đã khóa hoàn toàn cờ giả lập/dev trong prod).*
- [x] **H-04** (`src/smartroute/web/services.py:2376`, `web/static/js/geocoder_search.js:104`, `web/static/js/user_app.js:253`) — Sửa cả 2 nhánh `/api/v1/geocode` (xuất đủ cả `{display_name, lat, lon}` và `{matched_address, latitude, longitude}`; bỏ tham số `limit=` gây `TypeError` trên `PhotonGeocoder.geocode()`).
- [x] **H-05** (`build_ui.py:2705-2765` + rebuild `smartroute_demo.html`) — Chống DOM XSS bằng `_escapeHtmlUi()` và gắn `addEventListener` thay vì nội suy chuỗi vào `onclick="..."`.
- [x] **H-06** (`src/smartroute/web/services.py`) — Khi mọi tuyến OSRM đều ngập, trả về `coords: []`, `eta_minutes: 0`, `alert.triggered: True` thay vì trả tuyến ngập; thêm `get_shared_citywide_m5()` và nối `citywide_m5` + `depart_dt_utc` vào cả 3 điểm gọi `_route_osrm_citywide` cùng thông báo phân biệt rõ tuyến trong/ngoài vùng phủ M5. *(File dữ liệu DEM toàn TP.HCM vẫn cần cung cấp thêm theo mục `M-02` ở §3.2).*
- [x] **H-07** (`src/smartroute/web/services.py:2172, 3440`) — Departure Advisor nay gọi `_merge_m5_depths(m5_fc, slot_utc, depths, self.graph)` cho toàn bộ đồ thị từng khung giờ, không chỉ `dry_edges`.
- [x] **H-08** (`build_ui.py:5050` + rebuild `smartroute_demo.html`) — `executeAiQuery()` nay đọc `origin_coords`/`dest_coords` cho địa điểm `"custom"` và 7 tuyến đường ngoài `LANDMARKS`.
- [x] **H-09** (`build_ui.py:4947` + rebuild `smartroute_demo.html`) — Bỏ lời gọi `renderReportedHazardMarkers()` không tồn tại khi offline sudden rain và vẽ vòng tròn ngập an toàn vào `m5PonrLayers`.
- [x] **H-10** (`src/smartroute/routing/multimodal.py:89-121`) — Bảo toàn trạng thái `DEGRADED_DATA` xuyên suốt 2 chặng và tự nạp `default_graph()` trước khi kiểm tra phạm vi HCMC.
- [x] **H-11** (`src/smartroute/alerts/point_of_no_return.py:253, 512, 621`, `proximity.py:153`) — Sửa bất đẳng thức `>=` cho điểm ngập & cạnh thoát hiểm PoNR; kiểm tra quyền truy cập xe `road_access()` cho lối thoát hiểm; unwrap `.value` của `alert_level`; áp dụng trần toàn cục `0.50 m` (`universal_limit_m`) trong `proximity.py`.
- [ ] **H-12** (`src/smartroute/signals/webster.py:191-222`) — Giữ nguyên giá trị `45.0 / 30.0 / 40.0` vì `tests/routing/test_webster_lookup.py:34-40` đang assert cứng các hằng số này (cần thống nhất lại yêu cầu Tuần 8 trước khi đổi).
- [x] **H-13** (`src/smartroute/signals/webster.py:225-238`) — Chặn chuỗi rỗng / `< 2` ký tự và loại bỏ khớp chuỗi con ngược `clean in k` / `clean in alias_clean`.
- [x] **H-14** (`src/smartroute/alerts/proximity.py:284-315`) — Tính tầm quét từ đầu cạnh để không `break` bỏ sót cạnh đầu tiên dài >200 m, hỗ trợ mọi `Mapping` (`MappingProxyType`), và fail-closed với độ sâu `NaN`/`+inf`/âm.
- [x] **H-15** (`src/smartroute/routing/api.py:406-466`, `src/smartroute/routing/alternatives.py:37-95`) — `_Penalized` nay ủy quyền `objective_weight` + `heuristic_scale`, `alternatives()` nhận `search_cost` mang `AlphaObjective` & cạnh bị `banned`, đồng thời lan truyền `data_reason_codes`/`DEGRADED_DATA` sang `result.alternatives`.
- [x] **H-16** (`src/smartroute/routing/browser.js:241-306`) — Không kích hoạt PoNR giả khi `surgeDepthCm <= 0 && dhDtCmPerMin <= 0`, bỏ hệ số tự chế `0.65`, sửa `>= hSafeCm` và tránh chọn lối thoát nằm trong tâm ngập.
- [x] **H-17** (`src/smartroute/routing/fallback.py:50-65, 156-170`) — `lookup_precomputed()` chỉ fallback sang phân khúc có `H_safe <=` xe yêu cầu (xe tay ga không còn rơi sang tuyến SUV/xe số), đồng thời kẹp Haversine `[0.0, 1.0]`.
- [x] **H-18** (`src/flood_predictor/citywide.py:589-611`) — Sửa dấu mặc định `tide_to_road_offset_m` từ `-0.89` -> `+0.89`, xử lý an toàn tham số `None` tường minh và chuẩn hóa lại trọng số IDW khi điểm lưới mưa bị `None`.
- [x] **H-19** (`src/flood_predictor/citywide.py:674-715`) — Sửa nhánh fallback B1 dùng đúng `step_hours = self._forcing.rain_window_hours` (1.0 h) thay vì `0.25 h` (hết lỗi thổi phồng cường độ mưa 4x).
- [x] **H-20** (`src/flood_predictor/future_forecast.py:1681-1695`, `citywide.py:608-615`) — Chuẩn hóa lại trọng số IDW trên các điểm lưới mưa có dữ liệu và trả `NaN`/`None` khi tất cả điểm đều `None` (tuân thủ Fail-Closed QĐ11).
- [x] **H-21** (`src/flood_predictor/future_forecast.py:2126-2150`) — Khóa cache `FloodHazardOverlay._depth_slice_cache` theo `(t, as_of_epoch)` và thêm `_slice_lock`, tự động vô hiệu cache cũ sau `refresh_rain_forecast()`.
- [x] **H-22** (`src/flood_predictor/future_forecast.py:2799-2825`) — Đồng hóa `with_tide_residual_anchor()` nay lan truyền xuống trạm chính trong `_tide_bank` và xóa `_b1_grid_history_cache`.
- [x] **H-23** (`src/flood_predictor/safety_buffer.py:705-715, 1021`) — Chèn `t_exit_drag` vào `sample_times` (đã sắp xếp) và sửa `nh < h_safe_m` ở kiểm tra ngã rẽ thoát hiểm.
- [x] **H-24** (`src/flood_predictor/future_forecast.py:1523-1535`) — Fallback sang trọng số đều `1/K` cho bất kỳ cạnh nào có trung điểm `NaN` trong `_get_rain_weights()`.
- [x] **H-25** (`src/flood_predictor/tide_network.py:202-225`) — Đánh giá động `spec.model._unavailable_reason(as_of)` thay vì đóng băng tại `as_of` lúc khởi tạo.
- [x] **H-26** (`src/smartroute/underpass/matcher.py:11, 39-60`) — Lọc bỏ `EXCLUDED_KINDS` (`building_passage`, `culvert`), ưu tiên `tunnel=yes` trên cạnh OSMnx gộp và decode `highway`.
- [x] **H-27** (`src/smartroute/underpass/graph_source.py:83-105`) — Không dừng sớm ở `building_passage`/`culvert` trước khi xét các thẻ `tunnel=yes` còn lại hoặc `layer < 0`; parse số thực cho `layer < 0`.
- [x] **H-28** (`src/smartroute/hazard_parser/spatial_matcher.py:220`) — Sửa `decay_rate=0.018` (/phút) -> `0.0003` (/giây) (hết lỗi rút nước nhanh 60 lần).
- [x] **H-29** (`src/smartroute/hazard_parser/query_parser.py:207-225, 491`) — Không nhận nhầm `"ngập 40cm"` trên đường thành `H_safe` của xe; giữ `sanitized_query` ở output và thêm guardrail kiểm tra `NaN` cho `H_safe`.
- [x] **H-30** (`src/smartroute/hazard_parser/llm_extractor.py:206-218`) — Tôn trọng `provider="gemini"` và prefix API key, không gửi nhầm Gemini key sang OpenAI khi môi trường có `OPENAI_API_KEY`.
- [x] **H-31** (`src/smartroute/hazard_parser/delta_overlay.py:336-358`) — Đồng bộ `_is_expired_or_dissipated()` với `_evaluate_decay()` (`peak_depth_m > 0 else depth_m`, tôn trọng `default_decay_lambda_per_s == 0.0`, fail-closed cho độ sâu âm).
- [x] **H-32** (`src/smartroute/crowd_consensus/filter.py`) — Kẹp `confidence` hữu hạn trong `[0.0, 0.95]` trên cả nhánh đạt quorum lẫn nhánh đơn lẻ (ngăn `NaN -> 0.95`), xử lý an toàn `coordinates=[None, None]` & `lat`/`lon`, và chặn cùng object tự đồng thuận (`item is candidate_obj or prior is candidate`) bên cạnh lọc trùng `reporter_id`/`source_id` (tương thích cả FastAPI prod luôn có HMAC `reporter_fingerprint` lẫn bộ test unit/legacy mock đồng hồ).
- [x] **H-33** (`src/smartroute/ingestion/rss_crawler.py:131-265`) — Bổ sung bộ lọc phủ định (`"hết ngập"`, `"khô ráo"`, `"nước đã rút"`), lọc tỉnh khác và bỏ qua `guid` đã `published` để không lặp 18 lần.
- [x] **H-34** (`src/smartroute/hazard_parser/firebase_store.py:50-235`) — Chặn scheme ngoài `http(s)://`, che `[REDACTED]` cho `?auth=` trong lỗi, sanitize `hazard_id` ở `delete_hazard()`, hỗ trợ schema `street_name`/`coordinates` trong `save_hazard()`.
- [x] **H-35** (`src/smartroute/hf_analyzer/analyzer.py:58-75`, `client.py:71-80`) — Xét `clear_kw` trước `flood_kw`, dùng word-boundary `\blu\b` và hỗ trợ dict payload `{"labels", "scores"}` trong `_normalize_scores()`.
- [x] **H-36** (`src/smartroute/crowd_consensus/demo.py:76-114`) — Đổi khóa `"depth"` -> `"depth_cm"` (hết lỗi báo ngập 30 mét).
- [x] **H-37** (`src/main.py:129-240`) — Chỉ ghi báo cáo đã xác thực vào `InMemoryDeltaOverlay`, đọc lại `overlay.get_by_street()` cho Stage 6, dùng `reporter_id` tách biệt trong demo và chỉ in `"Đã né ngập thành công"` khi `flood_avoided=True`.

### 0.4. Lỗi Medium & Low đã fix
- [x] **M-01** (`src/smartroute/web/services.py`, `src/smartroute/db/repositories.py`) — Throttle `_persist_weather_snapshot()` (tối đa 1 lần / 60s nếu dữ liệu không đổi) và tự dọn `sessions` hết hạn cùng `weather_snapshots` cũ hơn 7 ngày trong `purge_expired()`.
- [x] **M-02** (`src/smartroute/web/app.py`) — Lưu token HMAC-SHA256 (`_dev_cookie_token()`) thay vì plaintext `SMARTROUTE_DEV_KEY` trong `sr_dev_key`, bật `secure=True` khi chạy HTTPS / `X-Forwarded-Proto: https`, xóa cả `DEV_KEY_COOKIE` khi logout user và bổ sung `POST /api/dev/auth/logout`.
- [x] **M-03** (`src/smartroute/web/services.py`, `server.py`) — Chuẩn hóa `custom_h > 2.0` (cm -> m) đồng bộ trên cả FastAPI (`plan_integrated_route`, `compute_m5_forecast`) và `server.py`.
- [x] **M-04** (`src/smartroute/web/services.py`, `server.py`) — Sửa `passable` dùng `<` khớp hoàn toàn với `blocked_mask` (`>=`) tại ranh giới `H == H_safe` trên cả FastAPI và `server.py`.
- [x] **M-05** (`src/smartroute/web/app.py`, `src/smartroute/db/repositories.py`) — Cập nhật `rep.depth_m` hậu đồng thuận & `rep.verified = True` trước khi sync lên Firebase, đồng thời đánh dấu hết hạn các dòng `pending` trong cùng cụm đã xác nhận (giữ `corroborated_count=1` để không xung đột `H-02`) giúp `pending_count` chính xác.
- [x] **M-06** (`server.py`) — `_get_m5_live_forecaster()` làm mới trên bản sao `base.for_live_rain_refresh()` rồi hoán đổi nguyên tử dưới `_M5_LOCK`; khóa `_RSS_CACHE_LOCK`; giới hạn body `1 MiB` và bắt `ValueError` ở `do_PUT`.
- [x] **M-07** (`build_ui.py` + rebuild `smartroute_demo.html`) — `registerNewCustomVehicle()` nay lưu bền vững qua `POST /api/v1/vehicles` và ghi lại `id` trả về; `handleLogin()` ưu tiên `activeVehicle.id` cho `default_vehicle_id`; `renderFloodOverviewList()` hiển thị đúng tên xe thay vì `undefined`.
- [x] **M-08** (`src/smartroute/web/app.py`, `build_ui.py`, `web/static/manifest.json`) — Phục vụ `/sw.js` & `/static/sw.js` kèm header `Service-Worker-Allowed: /`, gắn `<link rel="manifest">` + đăng ký `/sw.js` (`scope: '/'`) vào `smartroute_demo.html`, bổ sung `icons` vào `web/static/manifest.json`.
- [x] **M-09** (`web/static/js/dev_workbench.js`) — Vẫn hiển thị lớp bản đồ ngập `mapResp` và gợi ý hub `data.multimodal` khi `NO_SAFE_ROUTE`; sửa `injectSuddenRainPonr()` không vẽ đè marker PoNR cũ lên tuyến mới an toàn; bọc `try/catch` + kiểm tra `resp.ok` cho các lệnh `fetch`.
- [x] **M-11** (`src/flood_predictor/zoning.py`, `citywide.py`, `telemetry.py`, `future_forecast.py`, `safety_buffer.py`) — Ghi `.compact.json.gz` nguyên tử (temp + `os.replace`); khóa `_tile_spatial` bằng `self._lock` và chống trùng lặp `edge_id` trong `flood_map_in_radius()`; kiểm tra `mode` hợp lệ trong `EdgeTelemetryEstimator`; thêm fallback glob ở `ensure_rain_grid_forecast`, kiểm tra tất cả `rain_forecasts` cho `forecast_grid`, snapshot `(forcing, as_of)` dưới `_refresh_lock`, dùng mảnh chi phối `dom_piece` cho bất định/kết nối lưu vực; bật lực cản nước V3 trong `evaluate_route_safety_buffer()` (chỉ tra lại lực cản khi `0.05 < h0 < clearance` nên giữ vững độ trễ `<250 ms`).
- [x] **M-12** (`src/smartroute/alerts/voice.py`, `point_of_no_return.py`, `src/smartroute/routing/costs.py`, `search.py`, `departures.py`, `api.py`) — Sửa `selectVietnameseVoice()` ưu tiên `vi` + `\b(an|nam|linh)\b`; đổi `AlphaObjective` sang `threading.local()` & chống chia cho 0 ở `risk_penalty_s`; mặc định `v_max_mps=16.67`; `departures.py` giữ nguyên tọa độ gốc khi gọi `plan_route` để bảo toàn fallback ngõ cụt F-0011; bổ sung `_NODE_INDEX_LOCK`/`_CORE_CACHE_LOCK` trong `api.py`; không dùng haversine ghi đè khoảng cách đường bộ trong `point_of_no_return.py`.
- [x] **M-13** (`scheduler.py`, `osm_reverse.py`, `geocoding.py`, `citywide_geocoder.py`, `translator.py`, `query_parser.py`, `llm_extractor.py`, `delta_overlay.py`, `consensus_adapter.py`, `spatial_matcher.py`, `rss_ingestor.py`, `clearance.py`) — Lock & backoff cho `scheduler.run_once()`; chống race rate-limit `osm_reverse.py`; nhả `_REQUEST_LOCK` trước HTTP 20s ở `geocoding.py`; không cache lỗi mạng ở `translator.py`; bỏ dấu bộ lọc HCMC VietMap; hỗ trợ tiếng Việt không dấu + chặn số nhà `"12H"` + ranh giới `\b` alias ngắn ở `query_parser.py`; giữ `severity` LLM + lọc phủ định + dấu phẩy `0,5m` + chặn `"ngập 2 chiều"` + tôn trọng `use_llm=False` ở `llm_extractor.py`; `_last_update_ts` đơn điệu + đọc `_safety_hold` dưới lock + gộp bảng đường/cạnh trong `all_active_hazards()` ở `delta_overlay.py`; lock + giới hạn 1,000 + gỡ pending đã duyệt ở `consensus_adapter.py`; hỗ trợ non-MultiGraph ở `spatial_matcher.py`; giữ timestamp lịch sử & parse `"false"` ở `rss_ingestor.py`; chặn `NaN`/âm `custom_h_safe_m` & siết khớp đơn từ ở `clearance.py`.
- [x] **Low (`L-01`, `L-03`, `L-04`, `L-05`, `L-06`, `L-07`)** — Kẹp Haversine `[0, 1]` (`filter.py`, `fallback.py`); sửa câu tiếng Việt cụt khi `safety_buffer_s <= 0` & bổ sung Web Audio API beep fallback (`voice.py`); sửa rẽ nhầm gần đích, bỏ `idx` khỏi `alertedKeys`, bỏ qua ngập phía sau lưng (`ang > 105°`, `d > 20 m`) trong `gps_nav.js` và tạm dừng `watchPosition` nhàn rỗi khi dẫn đường thật trong `user_app.js`; đổi `_SHARED_*_TRIED` sang cooldown 60s & không chặn `force_refresh=True` (`web/services.py`); mặc định `build_ui.py` chỉ ghi trong repo trừ khi truyền `--all-targets`; bỏ qua thẻ `<data/>` rỗng chặn `layer_overrides` & ghi cache nguyên tử bằng `tempfile.mkstemp` (`underpass/graph_source.py`, `client.py`).

### 0.5. Tính năng PDF đã bổ sung thêm
- [x] **`render.yaml` (PDF §3.2 `M-09`)** — Tạo file cấu hình triển khai Render tại gốc repo (`python run_web.py`, `/healthz`, cấu hình production an toàn đồng bộ với `railway.toml`).
- [x] **CLI `--rain-mm-h` cho Underpass (PDF §3.3 `P-07`)** — Thêm tham số `--rain-mm-h` vào lệnh `route` của `src/smartroute/underpass/__main__.py` và truyền vào `warnings_for_route()`.
- [x] **Đăng ký Service Worker & Manifest trên `/` (PDF §3.3 `P-03`)** — Hoàn thiện `manifest.json` (icons), `Service-Worker-Allowed: /`, và đăng ký `/sw.js` ngay trên trang chính `smartroute_demo.html`.
- [x] **Nối dây `citywide_m5` vào `_route_osrm_citywide` (PDF §3.2 `M-02`, phần mã nguồn)** — Sẵn sàng chấm ngập M5 ngay khi nạp file dữ liệu DEM/M2 toàn TP.HCM.

---

## 1. Tổng Quan Kết Quả Chạy Test & Kiểm Tra Tĩnh

### 1.1. Kết quả `pytest` toàn bộ repository (Trước & Sau khi fix)

Theo cấu hình [pyproject.toml](pyproject.toml) (`addopts = "-m 'not network'"`), tổng cộng có **1,198 test cases** được thu thập (**1 deselected** đánh dấu `@pytest.mark.network`, **1,197 selected**). Toàn bộ **1,197 / 1,197** test đã được chạy hết:

| Phân hệ / Nhóm test | Số test | Trước fix (Pass/Fail/Skip) | Sau fix (Pass/Fail/Skip) | Ghi chú |
|---|---:|---|---|---|
| `tests/crowd_consensus/` | 21 | 21 / 0 / 0 | **21 / 0 / 0** | 100% pass |
| `tests/hazard_parser/` | 92 | 92 / 0 / 0 | **92 / 0 / 0** | 100% pass |
| `tests/routing/` | 595 | 592 / **3** / 0 | **595 / 0 / 0** | Đã sửa dứt điểm 3 lỗi `ctypes` Windows 64-bit *(lưu ý: `test_performance.py` cần chạy không tranh chấp CPU)* |
| `tests/test_suite/` (non-socket, 33 files) | 386 | 380 / 0 / 6 | **380 / 0 / 6** | + 44 subtests pass; 6 skip có chủ đích (`test_benchmark_w8.py:186`) |
| `tests/test_suite/` (FastAPI `TestClient` & HTTP server, 10 files) | 103 | 103 / 0 / 0 | **103 / 0 / 0** | 100% pass khi được phép bind loopback socket |
| **TỔNG CỘNG (Selected)** | **1,197** | 1,188 / 3 / 6 | **1,191 / 0 / 6 (99.5% pass, 0 fail)** | + 1 deselected (`network`) |

#### Chi tiết 3 test bị `FAILED` (Lỗi thật trên Windows 64-bit)
1. `tests/routing/test_controlled_evaluation.py::test_same_cache_loader_semantics`
2. `tests/routing/test_performance.py::test_full_graph_performance`
3. `tests/routing/test_performance.py::test_td_full_graph_performance`

- **Nguyên nhân gốc rễ:** Cả 3 test đều gọi subprocess có hàm đo Peak RSS bằng Windows `ctypes` tại:
  - `benchmarks/routing/controlled_evaluation.py:55-56`
  - `tests/routing/perf_worker.py:67-70`
  - `tests/routing/td_perf_worker.py:68-71`
- Các file này gọi `h = ctypes.windll.kernel32.GetCurrentProcess()` rồi truyền thẳng `h` vào `ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)` mà **không khai báo `restype = wintypes.HANDLE` và `argtypes`**. Trên Windows 64-bit, `GetCurrentProcess()` mặc định bị ép kiểu `c_int` 32-bit, làm handle giả `-1` (`0xFFFFFFFFFFFFFFFF`) bị cắt còn `0x00000000FFFFFFFF` và ném lỗi `OSError: [WinError -1073741816] Windows Error 0xc0000008` (`STATUS_INVALID_HANDLE`).
- **Cách sửa:** Khai báo `kernel32.GetCurrentProcess.restype = wintypes.HANDLE` và `psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]`.

### 1.2. Kết quả Kiểm Tra Tĩnh (`mypy`, `ruff`, `node --check`)

| Công cụ | Phạm vi | Trước fix | Sau fix | Chi tiết chính |
|---|---|---|---|---|
| `mypy` | `src/smartroute/routing` (24 files) | **1 lỗi** | **0 lỗi (PASS)** | Đã thêm `-> Any` tại `src/smartroute/routing/__init__.py:8` |
| `ruff check --select E9,E7,F821,F841` | `src/`, `server.py`, `app.py`, `build_ui.py` | **2 lỗi (`F841`)** | **0 lỗi (PASS)** | Không còn lỗi cú pháp, biến chưa định nghĩa hay biến dư |
| `ruff check --select E9,F,E7` | `src/`, `server.py`, `app.py`, `build_ui.py` | **30 cảnh báo** | **26 cảnh báo** | Chỉ còn `F401` (unused import) & `F541` (f-string thừa tiền tố `f`) |
| `node --check` | `web/static/js/*.js` + `browser.js` (7 files) | **6/6 PASS** | **7/7 PASS** | Toàn bộ mã nguồn JS phía trình duyệt hợp lệ cú pháp |

---

## 2. Danh Sách Bug Tiềm Ẩn Theo Mức Độ & Phân Hệ

> Toàn bộ lỗi dưới đây đã được đối chiếu trực tiếp trên mã nguồn kèm vị trí file và số dòng cụ thể.

### 2.1. Mức độ CRITICAL (Nghiêm trọng — Bảo mật, Crash hệ thống hoặc Sai lệch nghiêm trọng)

| ID | Vị trí | Mô tả & Nguyên nhân gốc rễ | Tác động |
|---|---|---|---|
| **C-01** | `server.py:1112-1121` | **Path Traversal đọc tệp tùy ý qua URL-encoding:** `do_GET` kiểm tra `norm_path = posixpath.normpath(url.path)` và `".." in url.path` **trước khi** URL-decode, sau đó gọi `super().do_GET()` (vốn tự chạy `unquote` trong `translate_path()`). | Request dạng `/assets/%2e%2e/.env` hoặc `/assets/%2e%2e/data/smartroute.db` vượt qua bộ lọc và đọc được khóa bí mật `.env` hoặc toàn bộ SQLite DB (password/session hashes). |
| **C-02** | `src/smartroute/web/app.py:1712-1722`, `src/smartroute/web/services.py:3796-3893`, `server.py:1099-1100, 2959-3033` | **Endpoint `GET /api/rss_flood_news` không xác thực cho phép bơm ngập giả vào DB production & Firebase:** Ngay cả khi `SMARTROUTE_ENABLE_DEV_MODE=false`, endpoint mở công khai và nhận `?fallback=1&inject=1`, ghi thẳng các bản tin lịch sử/fallback vào `hazard_reports` (`environment="prod"`, `is_official=1`, `status="verified"`, `require_distinct_reporters=False`) rồi sync lên Firebase. | Bất kỳ người dùng ẩn danh nào (hoặc CSRF qua GET) đều có thể chặn tuyến đường production của toàn bộ người dùng khác. |
| **C-03** | `src/input_understanding/citywide_geocoder.py:18, 634-636` | **Crash vĩnh viễn citywide geocoder sau 512 truy vấn:** `_SEARCH_CACHE` là `dict` thường, nhưng khi vượt 512 phần tử, dòng 636 gọi `_SEARCH_CACHE.popitem(last=False)` -> `TypeError: dict.popitem() takes no arguments (1 given)`. Vì key mới đã được chèn ở dòng 634 và không có `try/except`, kích thước cache giữ nguyên >512. | Mọi truy vấn geocoding không có trong cache sau truy vấn thứ 512 sẽ crash liên tục cho đến khi restart server. |
| **C-04** | `src/smartroute/hazard_parser/spatial_matcher.py:185` | **Gọi hàm không tồn tại `resolve_street()`:** Khi `ParsedHazardReport` không có tọa độ GPS, `snap_report()` gọi `self.resolver.resolve_street(street)`, nhưng `HCMCStreetResolver` (`street_resolver.py:268`) chỉ có phương thức `resolve()`. | Mọi báo cáo ngập không kèm tọa độ đi qua `SpatialHazardMatcher` sẽ crash ngay với `AttributeError`. |
| **C-05** | `src/smartroute/hazard_parser/query_parser.py:589-602` | **`_resolve_location()` trả về object `ResolvedLocation` thay vì `str`:** Dù khai báo `-> Optional[str]`, dòng 600 trả về `resolved_street` thay vì `resolved_street.canonical_name` cho các đường không có trong `BINH_THANH_ALIASES` (vd: `"Võ Oanh"`, `"D3"`, `"NHC"`, `"UVK"`, `"XVNT"`, `"DBP"`...). | Gây `TypeError` khi `json.dumps()` và crash tại `src/smartroute/web/services.py:2538` (hàm regex yêu cầu chuỗi). |
| **C-06** | `src/smartroute/routing/browser.js:261` | **Sai chỉ số mảng trong fallback Point-of-No-Return phía trình duyệt:** `threatIdx` là chỉ số trong mảng `edgeIds` của tuyến đường (`0..edgeIds.length-1`), nhưng dòng 261 viết `let decisionNodeId = edges[threatIdx][0]` thay vì `edges[edgeIds[threatIdx]][0]`. | Khi không tìm được ngã rẽ thoát phía trước, trình duyệt chỉ định nút giao thoát hiểm ở một vị trí ngẫu nhiên không liên quan trên đồ thị. |

---

### 2.2. Mức độ HIGH (Cao — Vi phạm bất biến an toàn, sai logic nghiệp vụ, lỗ hổng kiểm soát truy cập)

#### A. Web Backend, Database & Frontend UI
| ID | Vị trí | Mô tả & Tác động |
|---|---|---|
| **H-01** | `src/smartroute/web/app.py:391-399, 433-443`, `rate_limit.py:15-33` | **Vượt Rate-Limit & Giả mạo Quorum QĐ14 qua header `X-Device-Id`:** Cả `get_reporter_fingerprint` và `enforce_rate_limit` đều ưu tiên header `X-Device-Id` do client tự gửi trước IP. Một attacker xoay `X-Device-Id` mỗi request có thể tự tạo 2–3 báo cáo để qua quorum QĐ14 và làm phình RAM không giới hạn trong `SlidingWindowRateLimiter._hits` (không dọn key cũ). Ngoài ra các endpoint auth (`/api/v1/auth/login`, `/register`, `/api/dev/auth/unlock`), `POST /api/v1/vehicles`, `/api/translate` chưa có rate limit. |
| **H-02** | `src/smartroute/db/repositories.py:528-537, 659-697, 752-758` | **Báo cáo CHƯA xác thực (`pending`) hết hạn bị "thăng hạng" thành ngập đã xác thực trong 6 giờ khi `hold_last_known=True`:** Khi hết hạn 300s, cả `pending` lẫn `verified` đều bị đổi sang `status='expired'` mà không lưu trạng thái từng xác thực. Khi nguồn thời tiết suy giảm (`DEGRADED_DATA`), `list_active_floods()` lấy mọi dòng `status='expired'` trong 6 giờ qua đưa vào `depths` ở độ sâu tối đa — khiến 1 tin rác đơn lẻ hết hạn tự biến thành vùng cấm ngập production. |
| **H-03** | `src/smartroute/web/app.py:1345-1750` | **Vượt cơ chế cô lập Production Mode qua các endpoint legacy `/api/*`:** Ngay cả khi `SMARTROUTE_ENV=production` và `SMARTROUTE_ENABLE_DEV_MODE=false`, FastAPI vẫn mở `GET /api/route` (nhận `rain_surge_mm_h` và chạy `demo_hydrology`), `GET/POST /api/m5_flood_map` (nhận `live=0`, `force_refresh=1` không rate-limit), và `GET /api/parse_hazard` (ghi thẳng vào DB production qua GET, bỏ qua kiểm tra bất thường trời khô `DRY_WEATHER_ANOMALY`). |
| **H-04** | `src/smartroute/web/services.py:2340-2383`, `geocoding.py:143`, `geocoder_search.js:101-111`, `user_app.js:249-259` | **Cả 2 nhánh của `/api/v1/geocode` đều lỗi với `user.html` & `dev.html`:** (1) Nhánh chính trả `{display_name, lat, lon}`, nhưng JS frontend đọc `c.matched_address`, `c.latitude`, `c.longitude` -> toàn bộ `undefined`. (2) Nhánh fallback gọi `self.geocoder.geocode(query, limit=limit)`, nhưng `PhotonGeocoder.geocode()` không có tham số `limit` -> luôn ném `TypeError` và trả `UNAVAILABLE`. |
| **H-05** | `build_ui.py:2706-2747` (`smartroute_demo.html`) | **Stored/Reflected DOM XSS trong ô tìm kiếm & thêm xe tùy chỉnh:** Biến `safeQ` và `v.brand`/`v.model` được nội suy trực tiếp vào `container.innerHTML` và thuộc tính `onclick="..."` không thoát ký tự HTML/JS -> thực thi JavaScript tùy ý trên origin ứng dụng. |
| **H-06** | `src/smartroute/web/services.py:636-637, 722-756, 1620-1631, 2950-2961, 3108-3119` | **`_route_osrm_citywide` trả về tọa độ tuyến bị ngập & `citywide_m5` hoàn toàn chưa nối dây:** Khi mọi ứng viên OSRM bị chặn ngập, dòng 722 vẫn chọn `chosen = formatted[0]` trả về tọa độ ngập với `alert.triggered=False` (khác `server.py:979`). Ngoài ra cả 3 điểm gọi đều không truyền `citywide_m5` / `depart_dt_utc`, khiến bước kiểm tra ngập M5 dọc polyline OSRM không bao giờ chạy dù `explanation` vẫn ghi `"OSRM + M5"`. |
| **H-07** | `src/smartroute/web/services.py:2092-2153, 3382-3435`, `server.py:2270-2341` | **Departure Advisor chỉ tính độ sâu ngập M5 trên `dry_edges`, bỏ trống 0 cm cho toàn bộ đường vòng:** `m5_fc.predict_edges_at(slot_dts, edge_ids=dry_edges)` chỉ gán độ sâu cho các cạnh tuyến gốc khô ráo. Ở chế độ production, khi tuyến gốc ngập, thuật toán tìm đường vòng chạy qua các đường kế cận cũng đang ngập theo M5 nhưng bị coi là 0 cm và báo `REROUTED` / `n_flood = 0` an toàn giả. |
| **H-08** | `build_ui.py:1800-1810, 5023-5040`, `services.py:2478-2495` | **AI Query (`executeAiQuery`) lỗi âm thầm với địa điểm toàn TP.HCM và 7 tuyến đường có tên:** `/api/parse_query` trả `origin_key="custom"` kèm `origin_coords` hoặc 7 key đường mới (`cau_sai_gon`, `dien_bien_phu`, `dinh_bo_linh`...), nhưng `build_ui.py` xóa trắng `mapPoints` rồi gán vào `<select>` mà không đọc `origin_coords`/`dest_coords` -> `selectedPlace()` trả `null` và hủy tìm đường. |
| **H-09** | `build_ui.py:4928-4929` (`smartroute_demo.html:5898-5899`) | **Fallback mưa đột ngột khi offline bị crash `ReferenceError`:** `injectSuddenRain()` gọi `renderReportedHazardMarkers()` — hàm không hề được định nghĩa ở bất kỳ đâu, làm crash trước khi kịp chạy PNR và cảnh báo giọng nói/rung. |

#### B. Routing, Signals & Alerts
| ID | Vị trí | Mô tả & Tác động |
|---|---|---|
| **H-10** | `src/smartroute/routing/multimodal.py:68, 93-101, 104-115` | **`plan_multimodal` tự nâng cấp `DEGRADED_DATA` thành `OK` & bỏ qua kiểm tra phạm vi HCMC khi `graph=None`:** Dù 2 chặng chấp nhận `DEGRADED_DATA`, dòng 114 hardcode `"status": RouteStatus.OK.value` (vi phạm Fail-Closed QĐ11). Ngoài ra khi gọi không truyền `graph` lúc đồ thị mặc định là `hcmc`, điều kiện `graph is not None` bỏ qua bước kiểm tra phạm vi Bình Thạnh và định tuyến toàn TP qua 5 hub Bình Thạnh. |
| **H-11** | `src/smartroute/alerts/point_of_no_return.py:512, 627`, `proximity.py:153`, `browser.js:242, 305` | **Sai bất đẳng thức ngưỡng ngập (`>` thay vì `>=`) và bỏ qua trần toàn cục `0.50 m` trong PoNR:** Router và QĐ3C cấm cạnh khi `H_water >= min(H_safe, 0.50)`. `point_of_no_return.py` kiểm tra `h_entry > clearance` (nên tại đúng `0.20 m` cho xe tay ga với `rate=0` vẫn báo `SAFE`, và chấp nhận cạnh thoát hiểm có độ sâu bằng đúng `H_safe`) và không chặn trần `0.50 m` khi có `clearance_m` tùy chỉnh. |
| **H-12** | `src/smartroute/signals/webster.py:191-222` | **Bảng tra `MAJOR_INTERSECTIONS_WEBSTER_LOOKUP` hardcode `R/2` thay vì `R²/(2(R+G))`:** Hàng Xanh (`90/30` -> đúng là `33.75s`, ghi `45.0s`), D2-D5 (`60/40` -> đúng `18.0s`, ghi `30.0s`), Đinh Bộ Lĩnh (`80/35` -> đúng `27.83s`, ghi `40.0s`) — thổi phồng độ trễ đèn đỏ thêm **33%–67%** và mâu thuẫn với `signal_delay_v2()` trong cùng file. |
| **H-13** | `src/smartroute/signals/webster.py:225-236, 279-280` | **Lỗi khớp chuỗi con trong `get_major_intersection_delay`:** Kiểm tra `clean in k` / `clean in alias_clean` khiến chuỗi rỗng `""`, ký tự `"a"` hay `"nguyễn"` đều khớp nhầm vào `"hang_xanh"` / `"nguyễn gia trí"` và cộng nhầm 30–45s trễ. |
| **H-14** | `src/smartroute/alerts/proximity.py:265-282` | **Lệnh `break` sớm bỏ sót điểm ngập trên cạnh đầu tiên dài >200 m hoặc tuyến đường cong:** Tính khoảng cách tới trung điểm cạnh (`edge_len / 2`), nên khi xe ở đầu đoạn đường dài `250 m` đang đi chậm `3 m/s` (`125 m > 100 m` và `41.7s > 30s`), vòng lặp `break` ngay ở cạnh 0 dù cạnh đó đang `CLOSED` hoặc ngập `0.60 m`. |
| **H-15** | `src/smartroute/routing/api.py:348-359, 410-418`, `alternatives.py:37-52` | **`AlphaObjective` bị bỏ qua khi tạo tuyến phụ (`alternatives`) và bị xóa khỏi nhãn `cost_model`:** Khi người dùng chọn chế độ `SAFE (alpha=0.30)`, tuyến chính đi vòng khô nhưng `alternatives()` lại chạy bằng `ReferenceCost` thuần thời gian (`alpha=1.0`), sinh tuyến phụ lội nước nhanh hơn (`delta_eta_s < 0`) trái với khẩu vị rủi ro đã chọn. |
| **H-16** | `src/smartroute/routing/browser.js:241-258, 270-284, 302-306` | **`findBrowserEscapeJunction` luôn kích hoạt PoNR giả, nhân hệ số tự chế `0.65` và không kiểm tra ngập trên lối thoát:** Ngay cả khi không có ngập (`surgeDepthCm=0`), hàm vẫn ép `threatIdx = startIdx + 2` và trả về `triggered: true, threat_status: 'CRITICAL'`; đồng thời chọn lối rẽ thoát đầu tiên mà không kiểm tra lối rẽ đó có đang ngập/đóng hay không. |
| **H-17** | `src/smartroute/routing/fallback.py:50, 149-160` | **Fallback bảng tuyến tiền tính toán (`lookup_precomputed`) có thể dẫn ô tô vào hẻm xe máy hoặc dẫn xe tay ga vào nước sâu:** Khi thiếu khóa `(orig, dest, tier, scen)`, hàm duyệt cứng `("SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV")`, khiến `SEDAN` rơi về tuyến `SCOOTER_AUTO` (hẻm nhỏ) hoặc `SCOOTER_AUTO` (20 cm) rơi về tuyến `SUV` (50 cm). |

#### C. Flood Predictor (Thủy văn) & Underpass
| ID | Vị trí | Mô tả & Tác động |
|---|---|---|
| **H-18** | `src/flood_predictor/citywide.py:589-592, 697, 735` | **Đảo dấu mặc định `tide_to_road_offset_m` (`-0.89` thay vì `+0.89`) & crash `None` trong FABDEM-Direct:** Cả `binh_thanh_m2.json` và `hcmc_m2.json` đều dùng `+0.89 m`, nhưng fallback dòng 591 dùng `-0.89` (lệch mực nước thấp hơn **1.78 m** nếu cấu hình bỏ trống khóa này). Ngoài ra `float(params.get(..., default))` crash `TypeError` nếu khóa là `None` và bỏ qua kiểm tra `allow_assumed_tide_datum`. |
| **H-19** | `src/flood_predictor/citywide.py:686-695, 701-715` | **Lỗi đơn vị thời gian gấp 4 lần ở nhánh fallback B1 ponding:** Đưa tổng lượng mưa 1 giờ (`rain_mm`) vào bước mô phỏng 15 phút (`step_hours=0.25`), làm cường độ mưa bị thổi phồng **4x** (kích hoạt sớm bão hòa cống >70 mm/h) trong khi chỉ trừ 15 phút thoát nước. |
| **H-20** | `src/flood_predictor/future_forecast.py:1681-1686, 1919-1922, 1011-1018`, `citywide.py:608-611` | **Thay thế âm thầm `None -> 0.0` cho điểm lưới mưa bị thiếu mà không chuẩn hóa lại trọng số IDW:** Vi phạm quy tắc Fail-Closed QĐ11 ("missing inputs never mean dry"). Nếu 1 điểm lưới mưa trả `None`, các tuyến đường gần điểm đó bị tính thành mưa `0.0 mm` (khô ráo giả). |
| **H-21** | `src/flood_predictor/future_forecast.py:2110-2154, 2459-2566` | **`FloodHazardOverlay` trả dữ liệu ngập cũ (stale) sau `refresh_rain_forecast()`:** `_depth_slice_cache` chỉ đánh khóa theo `t: float`, không khóa thread và không xóa cache khi `refresh_rain_forecast()` cập nhật `_forcing`/`_as_of` tại chỗ. |
| **H-22** | `src/flood_predictor/future_forecast.py:2765-2791`, `harmonic_tide.py:262-293, 365-378` | **`with_tide_residual_anchor()` bị vô hiệu hóa hoàn toàn khi dùng `MultiStationTideBank`:** Chỉ thay `_harmonic_model` mà giữ nguyên `_tide_bank` và chia sẻ `_b1_grid_history_cache` chưa xóa; trên cấu hình đa trạm (`hcmc_m2.json`), đồng hóa số đo thực không có tác dụng. Đồng thời gọi chuỗi `with_residual_anchors()` nhiều lần làm méo phần dư. |
| **H-23** | `src/flood_predictor/safety_buffer.py:705-715, 725-746, 835-896` | **Bỏ sót mốc `t_exit_drag` (thời điểm thoát đoạn có lực cản nước) khỏi `sample_times`:** Vòng quét vượt ngưỡng chỉ duyệt `sample_times[1:]`, nên có thể trả về `SAFE` (`can_enter_safely=True`) ngay cả khi `depth_at_exit_m >= h_safe_m`. |
| **H-24** | `src/flood_predictor/future_forecast.py:1491-1492, 1523-1530, 1685, 1733`, `forecast.py:110-126` | **Cạnh thiếu tọa độ trung điểm (`NaN`) sinh độ sâu `NaN` nhưng gắn `valid_mask=True`:** Trong hàm vector hóa mưa đa điểm, `compute_idw_weights` lan truyền `NaN` toàn hàng trọng số mà không fallback sang trọng số đều như nhánh đơn cạnh. |
| **H-25** | `src/flood_predictor/tide_network.py:93, 204-208, 222-224` | **`MultiStationTideBank` đóng băng `unavailable_reason` tại thời điểm `as_of` lúc khởi tạo:** Khi `FutureFloodForecaster` tái sử dụng `tide_bank` cho `as_of` khác, lùi `as_of` sớm hơn gây crash `ValueError("HARMONIC_TRAINING_AFTER_AS_OF")` thay vì trả `None`, còn tiến `as_of` muộn hơn vẫn kẹt vĩnh viễn ở `None`. |
| **H-26** | `src/smartroute/underpass/matcher.py:40-57`, `client.py:60`, `__main__.py:121-127, 138, 152` | **Overpass underpass matcher vi phạm QĐ12 (không loại `building_passage`/`culvert`) và `hits[0]` có thể che mất hầm chui thật:** Trên cạnh OSMnx gộp nhiều `osmid`, `by_id[hits[0]]` có thể chọn `building_passage` đè lên `tunnel=yes` của đồ thị, làm **tắt cảnh báo hầm chui thật** trong `warnings_for_route()`. Ngoài ra `building_passage`/`culvert` lọt vào thống kê CLI và bản đồ HTML. |
| **H-27** | `src/smartroute/underpass/graph_source.py:83-99` | **`tunnel_kind()` dừng sớm ở `building_passage`/`culvert` trước khi xét thẻ còn lại hoặc `layer < 0`:** Cạnh gộp có cả `building_passage` lẫn `tunnel=yes` (hoặc `layer=-1`) bị bỏ qua hoàn toàn; đồng thời `x.strip().startswith("-")` nhận nhầm `"-"` hoặc `"-0"` là `layer < 0`. |

#### D. NLP, Crowd Consensus, Ingestion, Firebase & HF Analyzer
| ID | Vị trí | Mô tả & Tác động |
|---|---|---|
| **H-28** | `src/smartroute/hazard_parser/spatial_matcher.py:223` (vs `delta_overlay.py:53-59, 258, 297`) | **Lệch đơn vị tốc độ rút nước 60 lần:** `inject_report_into_overlay()` truyền `decay_rate=0.018` (đơn vị `/phút`) vào `add_hazard()` vốn kỳ vọng đơn vị `/giây` (`0.0003/s`). Ngập 0.50 m nạp qua `SpatialHazardMatcher` biến mất chỉ sau ~2 phút thay vì ~2 giờ. |
| **H-29** | `src/smartroute/hazard_parser/query_parser.py:486-493` | **Nhận nhầm độ sâu ngập của đường thành chiều cao chịu ngập `H_safe` của xe:** Regex `(?:gam cao|chiu ngap|ngap)\s*(\d+)...` khớp chuỗi `"ngập 40cm"` trong câu hỏi *"Đường Nguyễn Hữu Cảnh ngập 40cm, đi xe Vision..."* -> gán `h_safe_override = 0.40 m` cho xe tay ga Vision (thực tế chỉ chịu được 0.20 m), dẫn xe vào nước sâu chết máy. |
| **H-30** | `src/smartroute/hazard_parser/llm_extractor.py:87-92, 208-216` | **Gửi nhầm Gemini API key sang OpenAI khi có biến `OPENAI_API_KEY`:** `__init__` ưu tiên `GEMINI_API_KEY`, nhưng `_extract_with_llm()` đặt `is_openai = ... or os.getenv("OPENAI_API_KEY")` -> gửi Gemini key dưới dạng OpenAI Bearer token gây lỗi 401 liên tục dù đã chỉ định `provider="gemini"`. |
| **H-31** | `src/smartroute/hazard_parser/delta_overlay.py:346-350` (vs `278-298`) | **`_is_expired_or_dissipated()` mâu thuẫn với `_evaluate_decay()` làm hỏng overlay preload/frozen:** Thiếu fallback `peak_depth_m > 0 else depth_m` (mọi `HazardState` chỉ truyền `depth_m` bị coi là `0.0 < 0.05` và bị xóa/trả `None`), bỏ qua `default_decay_lambda_per_s == 0.0`, và chạy trước kiểm tra độ sâu âm (fail-open thay vì fail-closed). |
| **H-32** | `src/smartroute/crowd_consensus/filter.py:87-91, 227-243, 281`, `src/main.py:131-132` | **Vượt cơ chế chống Sybil khi `reporter_id=None` + `NaN` thành độ tin cậy `0.95`:** Khi `reporter_id` và `source_id` là `None`, bộ lọc bỏ qua kiểm tra trùng lặp, cho phép 1 báo cáo tự đồng thuận thành `K >= 2` (chính `src/main.py:131-132` đang tự tạo `history=[parsed]` để biến 1 tin chưa xác thực thành `verified=True`). Ngoài ra `min(0.95, float("nan"))` trong Python trả về **`0.95`**, âm thầm nâng `NaN` thành tin cậy cao. |
| **H-33** | `src/smartroute/ingestion/rss_crawler.py:131-135, 165-193, 214-236` | **`rss_crawler.py` đăng tin phủ định ("hết ngập") / tỉnh khác thành ngập chính thống production & lặp trùng mỗi 10 phút:** Khác `rss_ingestor.py`, `rss_crawler.py` không có từ khóa phủ định (`"hết ngập"`, `"khô ráo"`), không lọc tỉnh khác, và không kiểm tra `guid` đã publish hay chưa -> tạo tới 18 bản ghi `verified` trùng nhau trong cửa sổ 3 giờ. |
| **H-34** | `src/smartroute/hazard_parser/firebase_store.py:51-76, 88-98, 132-138, 205-224` | **Lỗ hổng bảo mật & lỗi schema ở `FirebaseHazardStore`:** (1) Lộ `?auth=<token>` trong chuỗi lỗi `HTTPError`/`URLError` trả ra `status()`; (2) `delete_hazard(hazard_id)` nối chuỗi trực tiếp không sanitize (`""` hoặc `"../..."` có thể xóa sạch cả nhánh `smartroute/hazards.json`); (3) Không giới hạn giao thức `https://` (`urlopen` cho phép `file://`); (4) Không gọi `remove_accents()` khi tạo key -> cắt nát tên đường tiếng Việt; (5) `save_hazard()` đọc `"street"`, `"lat"`, `"lon"` lệch schema với `ParsedHazardReport.to_dict()` (`"street_name"`, `"coordinates"`). |
| **H-35** | `src/smartroute/hf_analyzer/analyzer.py:58-74`, `client.py:71-77` | **Phân loại offline HF nhận nhầm đường hết ngập & từ thường tiếng Việt thành ngập khẩn cấp:** `flood_kw` chạy trước `clear_kw` nên `"het ngap"` là dead code; chuỗi `"lu"` khớp substring mọi từ chứa `lu` (`"lúc"`, `"luôn"`, `"lưu thông"`, `"Phan Đăng Lưu"`). Ngoài ra `_normalize_scores()` hỏng khi HF API trả dạng dict `{"labels": ..., "scores": ...}`. |
| **H-36** | `src/smartroute/crowd_consensus/demo.py:78-111` | **Sai đơn vị cm/m trong demo consensus:** Truyền giá trị cm (`25.0`, `30.0`, `45.0`) vào khóa `"depth"` (vốn tính bằng mét) -> in ra ngập sâu **30 mét (`3000 cm`)**. |
| **H-37** | `src/main.py:131-160, 186-216` | **CLI `src/main.py` nạp overlay nhưng không bao giờ truyền vào bước tìm đường:** `InMemoryDeltaOverlay` được ghi cả tin chưa xác thực/bị ignore nhưng bị bỏ quên ở Stage 6; dòng 213 luôn in `"Đã né ngập thành công"` khi `is_impassable=True` dù `flood_avoided=False`. |

---

### 2.3. Mức độ MEDIUM (Trung bình — Tính nhất quán, Race Condition, Hiệu năng & UX)

1. **SQLite ghi snapshot thời tiết trên MỌI request đọc (`services.py:1255, 1360, 2779-2794`):** Gây tranh chấp write-lock SQLite và làm phình DB không giới hạn (bảng `weather_snapshots` và `sessions` hết hạn không bao giờ được dọn).
2. **Bảo mật Cookie & Dev Key (`web/app.py:366-372, 539, 629-633`):** `sr_dev_key` lưu thẳng plaintext `SMARTROUTE_DEV_KEY` trong cookie; toàn bộ cookie thiếu cờ `secure=True`; `/api/v1/auth/logout` không xóa `sr_dev_key` và không có `/api/dev/auth/logout`.
3. **Lệch chuẩn đơn vị `custom_h` (`web/app.py:1357`, `services.py:2850, 3659`, `server.py:1730, 2651`):** `/api/route` và `/api/m5_forecast` không gọi `_normalize_custom_h`, nên truyền `custom_h=20` (cm) bị hiểu thành `20 m` rồi kẹp thành `1.50 m` (150 cm!).
4. **Mâu thuẫn cờ `passable` tại ranh giới `H == H_safe` (`services.py:1813, 1883, 1913`, `server.py:2820-2921`):** `blocked_mask` dùng `>=` nhưng `passable` dùng `<=`, nên đường ngập đúng 20.0 cm với xe 20 cm vừa tính là bị chặn vừa hiển thị `"Đi được"`.
5. **Firebase sync gửi độ sâu báo cáo thô thay vì độ sâu tổng hợp sau đồng thuận (`web/app.py:930-931, 1506-1507`, `repositories.py:566-617`):** Các dòng `pending` đã được xác nhận cụm cũng không đổi trạng thái, làm `pending_count` bị đội lên đến khi hết TTL 300s.
6. **Data race & thiếu kiểm tra `Content-Length` ở `server.py` (`496-522, 1164-1171, 2956-3045`):** `_M5_LIVE_FORECASTER` bị mutate tại chỗ ngoài `_M5_LOCK`; `_RSS_CACHE` không có lock; `do_PUT` không kiểm tra giới hạn kích thước body (`1 MiB`) hay `ValueError`.
7. **Lỗi UI tích hợp `build_ui.py` (`2752-2798, 3351, 3474-3478`):** (a) `registerNewCustomVehicle()` chỉ gọi `GET /api/vehicles` chứ không gọi `POST /api/v1/vehicles` -> mất xe mới sau khi reload; (b) `default_vehicle_id` lưu tên hiển thị (`"Honda Vision"`) trong khi `auth_vehicle.js` lưu khóa DB (`"cat_000_honda_vision"`); (c) `renderFloodOverviewList()` đọc `activeVehicle.name` là `undefined` cho xe trong `VEHICLE_CATALOG`.
8. **PWA / Service Worker hỏng scope & thiếu đăng ký (`web/app.py:449-456`, `build_ui.py`, `user.html:8, 1041`, `web/static/manifest.json`):** UI mặc định `/` (`smartroute_demo.html`) không link `manifest.json` và không đăng ký Service Worker; `user.html` đăng ký `/static/sw.js` thiếu header `Service-Worker-Allowed: /` nên SW không thể cache `/` hay `/assets/*`; `web/static/manifest.json` thiếu mảng `icons`.
9. **Lỗi `dev_workbench.js` (`233-282, 336-384`):** Khi `NO_SAFE_ROUTE` thoát sớm không vẽ bản đồ ngập đã fetch và bỏ qua `data.multimodal`; `injectSuddenRainPonr()` vẽ overlay PoNR của tuyến *cũ* đè lên tuyến *mới* sau khi reroute; nhiều hàm `fetch` thiếu `try/catch` và kiểm tra `resp.ok`.
10. **Model thủy triều Phú An đóng dấu `available_at = 2026-11-04` (`data/flood/phu_an_2022/calibrated/model.json:8`):** Chặn toàn bộ replay lịch sử trước ngày 04/11/2026 ở riêng trạm Phú An; `calibrate_tide_transfer.py` ghi file mà không gọi `_validate_model()`.
11. **Lỗi cache & thread-safety trong `flood_predictor`:**
    - `future_forecast.py:296-438, 735-742`: `ensure_rain_grid_forecast` thiếu fallback glob khi mất file index; truyền `now` lịch sử gây cache miss vô hạn; `_ForecastForcingCache` chỉ kiểm tra phần tử đầu `rain_forecasts[0]`.
    - `future_forecast.py:2488-2566, 3117-3186`: `refresh_rain_forecast()` ghi đè tọa độ tùy chỉnh sang lưới và `_build_forecast` đọc `_forcing`/`_as_of` không có lock (torn read).
    - `future_forecast.py:3144-3163, 2851-2868`: Tính bất định P10/P50/P90 lấy nhầm tham số thô `first_piece` thay vì piece chi phối; `with_rain_surge()` bỏ qua hiệu chỉnh sai số mưa và mưa đa điểm.
    - `safety_buffer.py:1020, 1322-1434`: Kiểm tra ngã rẽ thoát dùng `nh <= h_safe_m` (lệch với `<`) và `evaluate_route_safety_buffer` truyền `crossing_time_s` tính sẵn nên bỏ qua lực cản nước V3.
    - `citywide.py:538-554, 1009-1039`, `zoning.py:85-88`, `telemetry.py:50-134`: Cache `_tile_spatial` thiếu lock; `flood_map_in_radius` lặp cạnh khi tile chồng lấn; `zoning.py` ghi `.compact.json.gz` không atomic; `EdgeTelemetryEstimator` không validate `mode` và dựng lại toàn bộ lưới/STRtree cho mỗi cạnh lịch sử.
12. **Lỗi trong `routing`, `signals` & `alerts`:**
    - `proximity.py:156, 285-299`: Crash `AttributeError` khi `overlay` là `MappingProxyType`; fail-open với `NaN`/`+inf`/độ sâu âm (chuyển thành `0.0 m` / `INFO`).
    - `api.py:326-345`, `costs.py:159-173`: `plan_route` luôn tạo `signal_table` trước nên **bỏ qua hoàn toàn** bridge `smartroute_integrations.signal` dù `cost_model` ghi `signal=toan`.
    - `costs.py:309, 333-355`: `AlphaObjective` lưu `self._vehicle` mutable (không thread-safe); `risk_penalty_s` chia cho 0 nếu `h_safe_m == 0.05`.
    - `departures.py:47-54`: Snap tọa độ sang node `int` trước khi gọi `plan_route` làm vô hiệu hóa cơ chế fallback ngõ cụt F-0011.
    - `point_of_no_return.py:253, 282-286, 567-571, 616-638`: Tìm lối rẽ thoát không kiểm tra quyền truy cập xe (`car_ok` -> dẫn ô tô vào hẻm xe máy); dùng khoảng cách đường chim bay ghi đè khoảng cách đường bộ; không unwrap `.value` của enum `AlertLevel`.
    - `temporal.py:124`: Truyền `congestion_factor` tường minh sẽ âm thầm tắt hệ số hàng đợi đèn đỏ (`queue_factor=1.0`).
    - `alerts/voice.py:72-75`: Regex `/an|nam|linh/i` không có word-boundary -> khớp giọng tiếng Anh `"Samantha"`, `"Daniel"`, `"Susan"` trước giọng tiếng Việt!
    - `signals/webster.py` vs `routing_config.yaml` / `costs.py`: Chu kỳ đèn mặc định lệch gần **3x** (`tertiary`: `11.4s` vs `33.75s`), thứ tự chọn đường từ list highway ngược nhau, và `CONGESTION_BY_HOUR` dùng thang ngược (`[1.0, 1.5]` vs `[0.4, 1.0]`).
    - `api.py:319-325, 450-464`, `verify.py:91`, `search.py:86`: `data_reason_codes` không lan truyền sang `alternatives`; `SnapshotOverlay` duyệt & sắp xếp toàn bộ `O(E log E)` cạnh trên mỗi truy vấn; nội suy cạnh dài >300 m chỉ chạy khi `area_id == "hcmc"`; thiếu lock ở `_NODE_INDEX`/`_CORE_CACHE`/`_SIGNAL_TABLES`; mặc định `v_max_mps=1` làm heuristic mất tính admissible nếu thiếu metadata.
13. **Lỗi trong `hazard_parser`, `crowd_consensus`, `ingestion` & `geocoding`:**
    - `query_parser.py:205-228, 288, 436-596`: Bỏ quên `sanitized_query` ở đầu ra; `NaN` vượt guardrail `H_safe`; regex `từ...đến`/`giờ chiều` không hỗ trợ tiếng Việt không dấu; số nhà `"12H"` bị nhận thành `12:00`; alias `"d2"`/`"d5"` khớp substring `"d20"`.
    - `llm_extractor.py:175, 304, 323-331, 411-414`: Luôn ghi đè `severity` của LLM; `use_llm=False` bị bỏ qua khi truyền `parser` tùy chỉnh; không lọc phủ định (`"hết ngập"`); `"0,5m"` bị đọc thành `0.05m` và `"ngập 2 chiều"` thành `2.0m`.
    - `delta_overlay.py:201-267, 360, 435-444`: `all_active_hazards()` chỉ đọc `_street_table` (bỏ sót toàn bộ ngập từ `add_hazard()` / M5 `PhysicsFloodLoader`); `_last_update_ts` có thể lùi ngược gây báo stale sai; torn read trên `_safety_hold`/`_data_degraded`.
    - `consensus_adapter.py:170-197`: Bộ nhớ `pending_reports`/`verified_reports` tăng vô hạn, không lock, không gỡ tin đã xác thực khỏi `pending`.
    - `spatial_matcher.py:90, 144-149`: Crash trên non-MultiGraph; nhánh `is_alley_edge and report_wants_alley` cộng `+50` cho mọi hẻm bất kể tên đường (dòng 147-149 là dead code).
    - `osm_reverse.py:111-118`, `geocoding.py:130-141`, `citywide_geocoder.py:156-171, 393-400`: Race condition rate-limit ở `osm_reverse.py`; giữ lock toàn cục qua HTTP blocking 20s ở `geocoding.py`; bộ lọc HCMC của VietMap không bỏ dấu nên loại bỏ `"TP. Hồ Chí Minh"`; Nominatim/Photon không có rate-limit.
    - `translator.py:31-109, 166`: `@lru_cache` cache vĩnh viễn cả lỗi mạng tạm thời; `looks_vietnamese_ascii()` nhận nhầm từ tiếng Anh/Pháp (`den`, `tu`, `di`, `toi`).
    - `rss_ingestor.py:168-201, 294-297`: Gắn timestamp hiện tại cho bài báo fallback lịch sử; `verify_rss_article_with_llm` hardcode `gemini-2.0-flash` và hiểu nhầm chuỗi `"false"` là `True`.
    - `scheduler.py:56-117`: `run_once()` không có lock và rơi vào vòng lặp retry 15 giây/lần khi offline hoặc feed lỗi.
    - `clearance.py:120-162, 278-299`: Tìm kiếm token khớp nhầm từ khóa chung (`"Honda"`, `"125"`); không chặn `custom_h_safe_m < 0` hay `NaN`; `sync_unlisted_queue()` chỉ là stub xóa file local.
    - `crowd_consensus/filter.py:285-287`: Công thức `max(weighted_avg, max_depth)` luôn rút gọn về `max_depth` (phần trọng số trung bình là dead math).

### 2.4. Mức độ LOW (Nhẹ — Edge cases, vệ sinh mã nguồn & tiện ích)
- Thiếu kẹp `[0, 1]` trong công thức Haversine (nguy cơ `ValueError` với điểm đối cực) và hằng số bán kính Trái Đất không nhất quán (`6371009.0` vs `6371008.8` vs `6371000.0`).
- `alternatives.py:115` âm thầm chặn trần `k` ở 2 dù người dùng yêu cầu `k_alternatives=5`.
- `alerts/voice.py:53-61, 143-155`: Sinh câu tiếng Việt cụt (`"thời gian an toàn còn."`) khi `safety_buffer_s <= 0`; thiếu Web Audio beep fallback trong `triggerCrossPlatformAlertFeedback`.
- `web/services.py:410-439, 761-789, 1306-1324`: Cơ chế lazy-init `_SHARED_*_TRIED` khóa vĩnh viễn sau 1 lần lỗi khởi tạo; `force_refresh=True` bị bỏ qua 15s sau stale fallback.
- `gps_nav.js:228-252`, `user_app.js:739`: Gần đích đến phát lệnh rẽ sai do `nextPt == aheadPt`; cảnh báo ngập kích hoạt cả cho điểm ngập nằm phía sau lưng; chạy song song 2 `watchPosition`.
- `build_ui.py:6408-6420`: Mặc định ghi file ra ngoài thư mục repo (`ROOT.parent`) trừ khi truyền `--repo-only`.
- `hf_analyzer/models.py:9-10`: Mặc định dùng model tiếng Anh `facebook/bart-large-mnli` trong khi `MULTILINGUAL_ZERO_SHOT_MODEL` được định nghĩa nhưng không sử dụng.
- `underpass/graph_source.py:171-175`, `client.py:113-133`: Thẻ XML rỗng `<data/>` chặn `layer_overrides`; tên file `.tmp` cố định khi ghi cache; bỏ qua kiểm tra `expected_bbox` khi cache thiếu `bbox_wsen`.

---

## 3. Đối Chiếu Tính Năng Trong Các File PDF vs. Thực Tế Project

### 3.1. Danh sách 9 file PDF duy nhất trong repo (trên tổng 11 file)

| File PDF | Kích thước / Thời gian | Vai trò & Ghi chú |
|---|---|---|
| `task/Week9/Report_Beamer/document.pdf` | 687 KB · 30 trang (01/12/2026) | **Báo cáo tổng hợp đầy đủ & mới nhất** (12 modules M1–M12, 18 nhóm / 21 quyết định D1–D18, kết quả thực nghiệm Tuần 10) |
| `task/Week9/Report_Beamer/beamer.pdf` | 347 KB · 35 trang (01/12/2026) | Slide bảo vệ đầy đủ mới nhất (tương ứng `document.pdf`) |
| `task/Week9/Report_Beamer/algorithm_decisions.pdf` | 448 KB · 19 trang (01/12/2026) | Bản tiếng Việt chi tiết 18 quyết định thuật toán QĐ 1A–16 |
| `report/Week10_Final/main.pdf` | 664 KB · 19 trang (01/12/2026) | **Cảnh báo:** Thực chất là bản **Project Report (W4)** biên dịch lỗi 1 pass LaTeX (Mục lục trắng, toàn bộ tham chiếu hiện `??`, trích dẫn hiện `?`, lỗi gõ `Section efsec:multi-source-override`) |
| `docs/reports/main.pdf` | 646 KB · 20 trang (02/11/2026) | Bản W4 đã biên dịch đủ pass (có Mục lục và số mục) |
| `presentation/Week10/main.pdf` | 285 KB · 13 trang (01/12/2026) | Trùng MD5 (`D233ACE7...`) với `presentation/Week7/main.pdf` và `report/Week10_Final/reference_slides_latest.pdf` |
| `presentation/Week9/main.pdf` | 261 KB · 8 trang (01/12/2026) | Slide kiến trúc UI mới (Floating Action Rail, Unified 3-Tab Info Hub, 3-Tier Resiliency Chain) |
| `presentation/Week7/Reference/SmartRoute-Dynamic-Risk-Aware-Navigation (1).pdf` | 239 KB · 5 trang | Bản tóm tắt 4 trụ cột CT & KPI mục tiêu |
| `presentation/CS252_GROUP_06.pdf` | 15.1 MB · 44 trang | Bộ slide W4 đầy đủ (bao gồm ví dụ Quận 7 Trần Xuân Soạn, 10 modules, Track S-A/S-B, R-A/R-B, I-A/I-B, G-A/G-B) |

---

### 3.2. Các Tính Năng CÓ trong PDF nhưng CHƯA CÓ trong Project (Missing / Not Implemented)

| # | Tính năng trong PDF | Nguồn PDF | Thực trạng trong Project |
|---|---|---|---|
| **M-01** | **Thông báo đẩy chủ động (Opt-in Push Alerts) cho hành lang đi làm đã lưu (Saved Commute Corridors)** — lưu cục bộ trên thiết bị, đồng bộ gửi push khi có ngập trên tuyến quen thuộc | `document.pdf` (D4, tr.14–15) | **Chưa có.** Không có `PushManager`, Web Push API, `Notification.requestPermission`, hay logic đối chiếu sự cố với hành lang đi làm đã lưu. UI chỉ mới có Saved Places (điểm lẻ) và bảng tin sự cố chung. |
| **M-02** | **Dữ liệu cao độ DEM & Bản đồ ngập M5 toàn TP.HCM (Quận 7 — Trần Xuân Soạn, Nhà Bè, các quận nội thành)** | `report/Week10_Final/main.pdf` (§1.3, §4.3.5), `CS252_GROUP_06.pdf` (tr.44), `document.pdf` (§1.3) | **Chưa có dữ liệu ngoài Bình Thạnh.** `configs/areas/hcmc_m2.json` đã khai báo nhưng **thiếu cả `data/graphs/elevation/hcmc.road_input.json.gz` lẫn `data/elevation/hcmc_fabdem.tif`**; `areas.py:114` đặt `elevation_graph=None` cho `hcmc`. Ngoài Bình Thạnh, M5 trả về `OUTSIDE_COVERAGE`, và `citywide_m5` chưa hề được truyền vào `_route_osrm_citywide` (`services.py`). |
| **M-03** | **Hệ thống lai Track S-A (SPaT xác định pha đèn) cho whitelist các ngã tư lớn** (Hàng Xanh, Phạm Văn Đồng – Phan Văn Trị) khi có thời gian đến $t_a$ | `report/Week10_Final/main.pdf` (§4.1.3, tr.9–10), `CS252_GROUP_06.pdf` (tr.32) | **Chưa triển khai.** Chỉ có hằng số stub `MEGA_INTERSECTIONS_WHITELIST` (4 ngã tư) trong `src/smartroute/signals/webster.py:46-51` nhưng không có bất kỳ logic tính pha $\theta(v, t_a) = (t_a - \phi_v) \bmod C_v$ hay hàm nào gọi tới. |
| **M-04** | **Đính kèm ảnh chụp tùy chọn (Optional Photo) trên báo cáo cộng đồng & Giao diện Admin duyệt ảnh/camera offline** | `report/Week10_Final/main.pdf` (§4.3.3, tr.15) | **Chưa có.** API báo cáo ngập, schema SQLite `hazard_reports` và UI không có trường/chức năng upload ảnh hay màn hình admin duyệt ảnh. |
| **M-05** | **Đường cong lưu thông mượt tuyến tính từng khúc bảo toàn FIFO & phân tầng theo cấp đường `C_edge(road_class, t)`** | `document.pdf` (D7B tr.18, §5.3 tr.29), `beamer.pdf` (tr.34) | **Chưa có.** Hiện dùng 1 hàm Gaussian đồng nhất toàn mạng không phân biệt cấp đường (arterial vs. hẻm), và `temporal.py` lấy mẫu theo giờ rời rạc bằng bao trên bảo thủ thay vì cấu hình mượt theo cấp đường. |
| **M-06** | **Luồng đo mực nước thủy triều trực tiếp (Live Gauge) & Cửa sổ huấn luyện trượt 30 ngày gần nhất cho UTide** | `document.pdf` (D9, tr.19), `algorithm_decisions.pdf` (QĐ8, tr.10–11) | **Chưa tự động / Dữ liệu cũ.** 3 file model UTide (`phu_an_2022`, `nha_be_2022`, `thu_dau_mot_2022`) đều chỉ fit cố định từ 1 chuỗi 40 ngày năm **2022**; chưa có kết nối cảm biến live hay cron tự động cập nhật cửa sổ trượt 30 ngày gần nhất (`phu_an.py` chỉ chạy CLI rời đọc PDF KTTV Nam Bộ). |
| **M-07** | **Cầu tích hợp `smartroute_integrations.weff` & `smartroute_integrations.overlay`** | `src/smartroute/routing/adapters.py:30-33` (liên kết thiết kế M5–M7 trong PDF) | **Chưa có.** Thư mục `src/smartroute_integrations/` chỉ có `signal.py` (lại bị bypass bởi `signal_table`) và `clearance.py`; 2 module `weff` và `overlay` chưa tồn tại. |
| **M-08** | **Trạng thái tìm kiếm lưu cạnh đi vào cho luật cấm rẽ (Turn Restrictions) & Thành phần tràn hàng đợi Webster $d_2$** | `report/Week10_Final/main.pdf` (§4.2.2, tr.12), `document.pdf` (D6, D8) | **Chưa có.** A*/Dijkstra chỉ mở rộng theo trạng thái `(node, access_phase)`, chưa lưu incoming edge cho turn restrictions; tín hiệu chỉ tính số hạng đều $d_1 = R^2/(2C) \cdot CF$, chưa có số hạng phi tuyến tràn hàng đợi $d_2$ và chưa phân biệt rẽ phải khi đèn đỏ. |
| **M-09** | **Cấu hình triển khai Render (`render.yaml`)** | `document.pdf` (§5.4, tr.30) | **Chưa có.** Báo cáo ghi "Render deployment configuration", nhưng repo chỉ có `railway.toml` (Railway). |
| **M-10** | **Hiệu chuẩn thực địa & Bộ đánh giá định lượng đầy đủ theo KPI mục tiêu** | `document.pdf` (§2.3 tr.7, §5.2–5.3 tr.28–29), `report/Week10_Final/main.pdf` (§2.5) | **Chưa hoàn tất / Chưa đạt KPI:** (1) Mọi kết quả M5 đều gắn `UNCALIBRATED` (`routing_ready=False`); độ lệch datum Hòn Dấu `+0.89 m`, $C_{\text{drain}}$, độ dốc cản `2.0`, 4 ngưỡng $H_{\text{safe}}$, $\tau_{\text{conf}}=0.80$, $T_{\text{transfer}}=600\text{s}$ chưa được hiệu chuẩn thực địa; (2) KPI `MAPE <= 8%` chưa đạt (11.75% mô phỏng S2, 21.60% vs Google Maps 60 chuyến); (3) KPI `p95 < 50 ms` chưa đạt trên đường `plan_route` thực (53.7 ms); (4) Chưa có tập test gán nhãn đo độ chính xác JSON schema Guardrails (D16); (5) Chưa đo né ngập đối chứng thực tế với Google Maps; (6) Chưa benchmark CH/ALT/RL và static vs. `C_edge(t)`. |

---

### 3.3. Các Tính Năng CÓ trong PDF nhưng MỚI LÀM MỘT PHẦN / LỆCH SPEC / KHÔNG ĐỒNG BỘ

| # | Tính năng trong PDF | Thực trạng & Chỗ còn thiếu / lệch |
|---|---|---|
| **P-01** | **Time-Dependent A* (`V3-TD`) kết hợp `AlphaObjective` (D5) và `k <= 2` tuyến phụ (D4)** | Trong code (`src/smartroute/routing/api.py:310, 409`), chế độ `V3-TD` **tắt hoàn toàn** `alpha < 1` và **tắt hoàn toàn** sinh tuyến phụ (`others = []`). Ở chế độ `V3`, `alternatives()` lại bỏ qua `AlphaObjective`. Ngoài ra ở `V3-TD`, cạnh đã bị `+inf` trong một khung giờ sẽ bị khóa suốt yêu cầu đó dù nước rút về sau. |
| **P-02** | **Chuyển tiếp đa phương thức `V_hub` (D18 / QĐ16)** | Mới chỉ có **5 hub cứng ở Bình Thạnh** (`T_transfer = 600s` cố định), chặng 2 chỉ chạy lại đồ thị đường bộ bằng xe SUV (`0.50 m`) chứ không phải hành lang Metro/xe buýt thật; không hỗ trợ `V3-TD`/`alpha`; tự nâng `DEGRADED_DATA -> OK`; chỉ hiển thị trên `smartroute_demo.html`, bị bỏ qua trên `user.html` và `dev.html`. |
| **P-03** | **PWA (Add-to-Home-Screen) & Chế độ Offline trong trình duyệt (`document.pdf` §5.4, `Week9/main.pdf` tr.6)** | Bị tách làm đôi không hoàn chỉnh: UI mặc định `/` (`smartroute_demo.html`) có offline browser A* nhưng **không có `<link rel="manifest">` và không đăng ký Service Worker**; còn `/user-legacy` (`user.html`) có manifest (thiếu `icons`) và SW sai scope (`/static/sw.js`) nhưng **không có offline A*** (`user_app.js:503` fetch `/api/v1/offline-graph` rồi bỏ đi). |
| **P-04** | **GPS Turn-by-Turn, Cảnh báo đa kênh 3 mức & Point of No Return (D15, D18)** | UI mặc định `/` chỉ có mô phỏng lái xe (`setInterval`), **không có điều hướng GPS thời gian thực (`watchPosition`)**; `user.html` có GPS thật nhưng thiếu chọn chế độ `alpha`, thiếu hiển thị `multimodal`, thiếu nút lưu/xóa Saved Places. `alerts/voice.py` thiếu Web Audio beep fallback trong `triggerCrossPlatformAlertFeedback` và có bug chọn nhầm giọng tiếng Anh. |
| **P-05** | **Tối ưu giờ khởi hành 9 khung giờ (D17 / QĐ15)** | Đã có trên backend và UI, nhưng các endpoint advisor chỉ đánh giá ngập M5 trên `dry_edges` (bỏ trống độ sâu M5 trên đường vòng) và trong `departures.py` pre-snap làm vô hiệu hóa fallback ngõ cụt F-0011. |
| **P-06** | **Kiến trúc Web Server duy nhất (`server.py` vs `src/smartroute/web/`)** | `document.pdf` (§5.4) ghi hệ thống chạy `server.py`, còn `README.md` và `railway.toml` chạy `run_web.py` (FastAPI `src/smartroute/web/`). Hai backend trùng lặp hơn 5,000 dòng và lệch tính năng nặng: `server.py` thiếu SQLite, thiếu distinct-reporter quorum, thiếu `alpha`, thiếu `multimodal`, thiếu `/api/v1/routing/area` (trả 404 khi `smartroute_demo.html` tải trên `server.py`). |
| **P-07** | **Nhận diện hầm chui OSM (D12 / QĐ10)** | `graph_source.py` tuân thủ loại trừ `building_passage`/`culvert`, nhưng nhánh live Overpass (`client.py` + `matcher.py`) vẫn lấy và làm rò rỉ 2 loại này, thậm chí có thể che mất hầm chui thật trên cạnh gộp; CLI `run_underpass.py` chưa có tham số `--rain-mm-h`. |
| **P-08** | **Đồng bộ hàng đợi xe chưa có trong danh mục (`clearance.py`)** | `sync_unlisted_queue()` chỉ là stub xóa `unlisted_vehicles_queue.json` tại chỗ mà không gửi lên server; UI `build_ui.py` cũng chưa gọi `POST /api/v1/vehicles`. |
| **P-09** | **Pipeline snapshot lịch sử (`area.py`) vs dự báo tương lai (`future_forecast.py`)** | `area.py` chỉ hỗ trợ mô hình B0, 1 trạm thủy triều Phú An và 1 điểm mưa; chưa đồng bộ B1 stateful, đa trạm triều và lưới mưa đa điểm như `future_forecast.py`. |

---

### 3.4. Mâu Thuẫn Nội Bộ Giữa Các File PDF (Cần Đồng Bộ Trước Khi Nộp)

1. **`report/Week10_Final/main.pdf` bị cũ & lỗi biên dịch:** File trong thư mục nộp cuối kỳ (`Week10_Final`) vẫn là báo cáo Tuần 4 biên dịch thiếu pass (`??`, mục lục rỗng), trong khi báo cáo mới nhất nằm ở `task/Week9/Report_Beamer/document.pdf`.
2. **Ranh giới bất đẳng thức Hard Gate:** `report/Week10_Final/main.pdf` & `CS252_GROUP_06.pdf` ghi $H_{\text{water}} > H_{\text{safe}}$ (bằng vẫn đi được), trong khi `document.pdf`, `algorithm_decisions.pdf` và router code dùng $H_{\text{water}} \ge H_{\text{safe}}$.
3. **Miền giá trị $\alpha$:** `algorithm_decisions.pdf` & `presentation/Week10/main.pdf` ghi $\alpha \in [0, 1]$, trong khi `document.pdf` và code buộc $\alpha \in [0.20, 1.0]$.
4. **Thông số đồng thuận P7:** `presentation/Week9/main.pdf` (tr.4) ghi $R \le 150\text{ m}, \Delta t \le 45\text{ phút}$, trong khi `document.pdf` và code dùng $d \le 50\text{ m}, \Delta t \le 300\text{ s}$.
5. **Thẻ hầm chui OSM (QĐ10 vs D12):** `algorithm_decisions.pdf` (QĐ10, tr.13) gộp `building_passage` và `culvert` vào tập cảnh báo, còn `document.pdf` (D12, tr.21) yêu cầu **loại trừ** cả 2 thẻ này.
6. **Hệ số lưu thông $C_{\text{traffic}}$:** `algorithm_decisions.pdf` dùng chung 1 biến $C_{\text{traffic}}(t)$ cho cả cạnh và đèn đỏ, còn `document.pdf` tách thành $C_{\text{edge}}(t)$ và $C_{\text{queue}}(t)$.

---

## 4. Lộ Trình Khắc Phục Đề Xuất (Theo Thứ Tự Ưu Tiên)

### P0 — Sửa ngay (Bảo mật & Crash Production)
- [x] **Chặn Path Traversal trong `server.py:1112`** (URL-unquote + `Path.resolve().is_relative_to(...)` + harden `do_PUT`).
- [x] **Khóa `GET /api/rss_flood_news?fallback=1&inject=1` & chặn bypass production trên legacy `/api/*`** (`GET /api/parse_hazard` -> 405, `DRY_WEATHER_ANOMALY` trên `POST /api/parse_hazard`, khóa `rain_surge_mm_h > 0` & `live=0` khi `enable_dev_mode=False`).
- [x] **Sửa `citywide_geocoder.py`** dùng `OrderedDict` để tránh crash vĩnh viễn sau 512 truy vấn.
- [x] **Sửa `spatial_matcher.py:185`** (`resolve_street` -> `resolve` và `decay_rate=0.0003`), **`query_parser.py:600`** (`resolved_street.canonical_name`), và **`browser.js:261`** (`edges[edgeIds[threatIdx]][0]`).
- [x] **Chống XSS trong `build_ui.py:2706-2747`** (`_escapeHtmlUi` + `addEventListener`), sửa `renderReportedHazardMarkers` ở `build_ui.py:4928`, và rebuild `smartroute_demo.html`.
- [x] **Sửa lỗi 3 test fail trên Windows 64-bit** bằng `restype = wintypes.HANDLE` và `argtypes` trong `controlled_evaluation.py`, `perf_worker.py`, `td_perf_worker.py` + sửa lỗi `mypy` ở `src/smartroute/routing/__init__.py`.

### P1 — Sửa sớm (Bất biến an toàn & Đúng đắn thuật toán)
- [x] **Sửa `repositories.py`** để báo cáo `pending` hết hạn không bao giờ bị kích hoạt lại khi `hold_last_known=True`, tự hết hạn `pending` trong cụm đã xác thực và tự dọn `sessions`/`weather_snapshots` hết hạn.
- [x] **Bảo mật Rate-Limit, Cookie & Fingerprinting (`rate_limit.py`, `web/app.py`)** — Tự dọn key hết hạn, khóa rate-limit theo IP thật, ký HMAC cookie `sr_device_id` & `sr_dev_key` (`secure=True` dưới HTTPS), thêm rate-limit cho `/api/v1/auth/register`, `/login`, `/api/dev/auth/unlock`, `POST /api/v1/vehicles`, `/api/translate`, `/api/v1/translate`, `force_refresh`.
- [x] **Sửa lỗi `/api/v1/geocode`** (đồng bộ schema + bỏ `limit=` khi gọi `PhotonGeocoder`) và **`executeAiQuery`** trong `build_ui.py` (đọc `origin_coords`/`dest_coords`).
- [x] **Sửa toàn bộ các lỗi bất biến an toàn thủy văn & cảnh báo:** dấu `+0.89` & bước thời gian B1 trong `citywide.py`; chuẩn hóa trọng số IDW khi có `None` & lock/glob/dominant-piece trong `future_forecast.py`; khóa cache `FloodHazardOverlay` theo `(t, as_of_epoch)`; lan truyền `with_tide_residual_anchor()` xuống `_tide_bank`; đưa `t_exit_drag` vào `sample_times`, bật drag V3 & sửa `<` trong `safety_buffer.py`; sửa `>=` và trần `0.50 m` trong `point_of_no_return.py`/`proximity.py`; sửa `plan_multimodal` giữ nguyên `DEGRADED_DATA`; sửa `query_parser.py` không đọc `"ngập <N> cm"` làm `H_safe`; sửa `departure_advisor` đánh giá M5 toàn đồ thị (không chỉ `dry_edges`).
- [x] **Sửa `webster.py`** (chặn chuỗi rỗng/`<2` ký tự khi tìm ngã tư; giữ nguyên `45/30/40` theo `test_webster_lookup.py`), `proximity.py` (bỏ `break` sớm trên cạnh đầu dài và fail-closed với `NaN`/âm), và `voice.py` (ưu tiên `vi`, sửa câu cụt khi `safety_buffer_s <= 0`, bổ sung Web Audio API beep fallback).
- [x] **Sửa `underpass/matcher.py` & `graph_source.py` & `client.py`** (loại `building_passage`/`culvert`, ưu tiên `tunnel=yes`, bỏ qua `<data/>` rỗng, atomic temp file, thêm `--rain-mm-h`), `rss_crawler.py` (lọc phủ định + tỉnh khác + chống lặp GUID), `firebase_store.py` (sanitize `delete_hazard`, che token, kiểm tra scheme, khớp schema), `hf_analyzer` (xét `clear_kw` trước, `\blu\b`, hỗ trợ dict), `llm_extractor.py` (provider priority, negation, `0,5m`, `use_llm=False`), `delta_overlay.py` (`_is_expired_or_dissipated`, monotonic ts, lock, `all_active_hazards`), `crowd_consensus/filter.py` (`NaN` guard, Haversine clamp, chống tự đồng thuận object) & `demo.py` (`depth_cm`).

### P2 — Đồng bộ hóa Tính năng PDF & Dọn dẹp Kiến trúc
- [x] **Nối dây `citywide_m5` vào `_route_osrm_citywide` + bổ sung `render.yaml` + `--rain-mm-h` cho Underpass CLI + đăng ký PWA SW trên `/` + lưu xe tùy chỉnh qua `POST /api/v1/vehicles`.**
- [ ] **Bổ sung dữ liệu ngoài mã nguồn & hiệu chuẩn thực địa (§3.2 `M-02`, `M-06`, `M-10`):** nạp file DEM/M2 toàn TP.HCM (`hcmc_fabdem.tif` / `hcmc.road_input.json.gz`), kết nối trạm đo triều trực tiếp 30 ngày trượt và thực hiện hiệu chuẩn thực địa.
- [ ] **Tính năng sản phẩm mới trong PDF (§3.2 `M-01`, `M-03`, `M-04`, `M-05`, `M-07`, `M-08`) & hợp nhất kiến trúc UI/Server:** Web Push cho hành lang đi làm, SPaT Track S-A, upload ảnh/duyệt ảnh admin, đường cong `C_edge(road_class, t)`, turn restrictions + Webster `d2`, hợp nhất 1 giao diện duy nhất (`smartroute_demo.html` vs `user.html`) và loại bỏ trùng lặp giữa `server.py` với `src/smartroute/web/`.
- [x] **Sửa `alternatives()` (`AlphaObjective` + `banned` + `DEGRADED_DATA`), `lookup_precomputed()` (chỉ fallback sang tier bảo thủ hơn), `departures.py` (giữ F-0011), `AlphaObjective` (`threading.local`) và `src/main.py`.**
- [ ] **Thay `report/Week10_Final/main.pdf`** bằng bản biên dịch hoàn chỉnh mới nhất từ `task/Week9/Report_Beamer/document.pdf` và thống nhất các ký hiệu/ngưỡng giữa các PDF *(cần xác nhận của nhóm trước khi ghi đè file nộp)*.

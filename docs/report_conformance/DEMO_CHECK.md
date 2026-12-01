# DEMO_CHECK — P3 demo readiness (W10 final)

Checked on 2026-12-01, branch `eval/w10-final-25125090-local`. Scope: `server.py` + `smartroute_demo.html`.
The Railway deploy (`railway.toml` → `python run_web.py`, FastAPI) was also exercised with the same requests.

## 1. Environment

| Item | Value |
|---|---|
| OS | Windows 11 Home 10.0.26200 |
| Python | 3.11.4 (`.venv`, package editable from `src/`) |
| Port | 5577 (`PORT=5577 .venv/Scripts/python server.py 5577`) |
| Network | ON for the main pass; OFF simulated with `HTTP(S)_PROXY=http://127.0.0.1:9` for the offline pass |
| API keys present | **none**: GEMINI/OPENAI/LLM_API_KEY, GOOGLE_TRANSLATE/MAPS, VIETMAP, TOMORROW, HF_TOKEN, FIREBASE_* all unset; no `.env` (only `.env.example`) |
| Cold start `server.py` | **13.3 s** to the first HTTP 200 (graph + vehicle DB + parser load). The first `/api/route` then takes **~4.0 s** (lazy M5 forecaster init + A* warm-up); after that a route takes 0.1 to 0.4 s |
| Cold start `run_web.py` | 6.1 s to `/healthz`; first route 0.2 s; first `/api/safety_buffer` ~4.0 s (lazy M5 init) |

Latency note: on Windows, `http://localhost:5577` adds **~0.2 to 2 s per request** (IPv6 `::1` tried first). All numbers below use `127.0.0.1`. **Open the demo at `http://127.0.0.1:5577/`, not `localhost`.**

## 2. Per-endpoint results (server.py, warm, network on)

Demo date `2025-11-06` unless stated (T4b benchmark dates: 2025-11-06 and 2025-11-03; ODs from `benchmarks/routing/departure_window.py`).

| Endpoint | Request | HTTP | ms | Result / verdict |
|---|---|---|---|---|
| /api/route | HX→FTU2, Vision (0.20 m), 17:30, alternatives=1 | 200 | 395 | OK, 9.0 min, 1145 m, max depth 0. OK |
| /api/route | HX→FTU2, SUV (0.50 m), 17:30 | 200 | 114 | OK, 8.0 min, 1896 m. OK |
| /api/route | Bà Chiểu→Thanh Đa, Vision, 17:30 | 200 | 221 | OK, 30.0 min, 6.4 km. OK |
| /api/route | Ung Văn Khiêm→HX, Sedan (0.25 m), 18:00 | 200 | 76 | OK, 9.8 min, 2.1 km. OK |
| /api/route | Landmark 81→FTU2, Vision, 17:30, rain surge 60 mm/h | 200 | 100 | OK, 13.7 min, 2.7 km. OK |
| /api/route | time=25:99 | 200 | 3 | `INVALID_INPUT` "Giờ khởi hành phải có dạng HH:MM.". OK (contract: status in body, HTTP 200) |
| /api/route | **HX→FTU2, Vision, 2025-11-03 17:30 (flood evening)** | 200 | 170 | OK, `is_rerouted=true`, flood 33 cm, comparison route `blocked=true`, max depth on chosen path 0. OK |
| /api/route | HX→FTU2, SUV, 2025-11-03 17:30 | 200 | 109 | OK, not rerouted (50 cm clearance). OK |
| /api/departure_advisor | HX→FTU2 Vision 17:30 | 200 | 1111 | 9 slots, all SAFE, now with `arrival_time` and `n_flood`. OK |
| /api/departure_advisor | HX→FTU2 Fortuner (h_safe 50) 17:30 | 200 | 1064 | 9 slots, h_safe_cm=50. OK |
| /api/departure_advisor | Bà Chiểu→Thanh Đa Vision 16:30 | 200 | 2722 | 9 slots, "Khởi hành ngay lúc 16:30 đang tối ưu (17.3 phút…)". OK |
| /api/departure_advisor | UVK→HX Vision 2025-11-03 18:00 | 200 | 1014 | Before fix: 6 slots `DANGER_FLOOD` on a verified 0 cm route (**bug 2**). After fix: SAFE. OK |
| /api/departure_advisor | L81→FTU2 Vision 17:00 | 200 | 995 | Before fix: optimal 19:00 "saves 2.5 min" while arriving ~2 h later (**bug 4**, ranked by ride time). After fix (07b713c): optimal 17:00, arrive 17:10. OK |
| /api/parse_query | "Đi từ Hàng Xanh đến FTU2 lúc 17:30 bằng xe tay ga" | 200 | 7 | hang_xanh→ftu2, SCOOTER_AUTO 20 cm, 17:30, engine `regex_fallback`. OK |
| /api/parse_query | "Tôi muốn đi từ Bà Chiểu tới Thanh Đa lúc 5h30 chiều bằng Honda Wave" | 200 | 4 | ba_chieu→thanh_da, MANUAL 30 cm, 17:30. OK |
| /api/parse_query | "Từ Ung Văn Khiêm về ngã tư Hàng Xanh 18:00 đi Toyota Fortuner" | 200 | 23 | ung_van_khiem→hang_xanh, SUV 50 cm, 18:00. OK |
| /api/parse_query | "Landmark 81 đến Đại học Ngoại Thương lúc 17h bằng ô tô Vios" | 200 | 16 | **origin missed** (defaults to hang_xanh), conf 0.85: the regex parser needs "Từ …". With "Từ Landmark 81 …" it is correct. Limitation, see §4 |
| /api/parse_query | "Go from Hang Xanh to HUTECH at 5:30pm by scooter" | 200 | 257 | hang_xanh→hutech, 17:30 (online translate). OK |
| /api/rss_flood_news | default (live) | 200 | 1152 | `LIVE_FEED_READY`, 4 feeds, 0 flood articles today (dry season). OK |
| /api/rss_flood_news | repeat | 200 | 22 | cache_hit=true. OK |
| /api/rss_flood_news | fallback=1 | 200 | 18 | `FALLBACK_DEMO_MODE`, 3 historical VnExpress articles, Vietnamese text clean. OK |
| /api/rss_flood_news | force_refresh=1 | 200 | 1159 | live, 0 articles. OK |
| /api/rss_flood_news | inject=1&fallback=1 (the "Nạp tin vào bản đồ" button) | 200 | 4 | 3 articles, injected_count=3 into the overlay. OK |
| /api/vehicles | list / Honda Vision / Toyota Fortuner / Wave Alpha / Toyota Vios | 200 | 3–17 | 138 vehicles; 0.20 / 0.50 / 0.30 / 0.25 m, tiers correct. OK |
| /api/geocode | Hàng Xanh / Đại học Ngoại Thương / Thanh Đa / Ung Văn Khiêm | 200 | 1600–1700 | photon+nominatim, correct first hit. OK |
| /api/geocode | HUTECH | 200 | 2420 | first hit is the **Khu Công nghệ Cao campus (Thủ Đức)**, not Bình Thạnh. Data issue, use the landmark list |
| /api/hydrology | 2025-11-06 17:30 / 16:30 / 18:00 | 200 | 2–25 | rain 29.6 mm, tide 1.39–1.46 m, depth 1–8 cm. OK |
| /api/hydrology | 2025-11-03 17:30 | 200 | 15 | tide 1.70 m, primary 33 cm, max 36 cm (flood evening). OK |
| /api/hydrology | no params (now) | 200 | 2 | dry, 0 cm. OK |
| /api/safety_buffer | GET HX→FTU2 Vision now / 2026-11-21 | 200 | 97–122 | `threat_status=SAFE`, message_vi clean. OK |
| /api/safety_buffer | GET/POST JSON for 2025-11-03 and 2025-11-06 | 200 | 76–470 | `threat_status=NO_DATA` on every edge: "THIẾU DỮ LIỆU DỰ BÁO…" (reason `HARMONIC_MODEL_UNAVAILABLE_AS_OF`, the tide harmonic model is not valid for 2025 dates). Honest degradation, not a crash |
| /api/parse_hazard | form `text=Ngập sâu 40cm trên đường Ung Văn Khiêm…` (what the UI sends) | 200 | 4 | FLOOD, 40 cm, Ung Văn Khiêm, verified. OK |
| /api/hf_analyze | same text, no HF_TOKEN | 200 | 3 | local fallback classifier, "Very Negative". OK |

No 500s, no stack traces, and no mojibake in any response body. Vietnamese strings round-trip as UTF-8.

**LLM / keys:** with no keys, `/api/parse_query` reports `guardrails.engine = "regex_fallback"` (M6 parser, regex path). `/api/hf_analyze` and `/api/parse_hazard` work locally. The RSS endpoint calls `use_llm=False`. Confirmed: nothing needs a key.

**Offline pass** (dead proxy, server restarted):
- `/api/route`, advisor, hydrology, vehicles and safety_buffer are unchanged. Everything is local, and cold start is the same (13.8 s).
- `/api/rss_flood_news` (live): **8.3 s**, then `status=LIVE_FEED_READY`, 0 articles (the status label is misleading, but it does not crash). `?fallback=1` responds in 6 ms with 3 articles.
- `/api/geocode`: 4–6 s, then `provider=none`, 0 results. The search box finds nothing; the landmark list still works.
- `/api/parse_query` in Vietnamese: unaffected. In English, the translation fails after 2 s and "5:30pm" is parsed as **05:30**, so demo in Vietnamese only.

**FastAPI (`run_web.py`, the Railway deploy), same 45 requests:** all 200, no 500s. Differences: `/api/route` returns `alternatives` (2 for HX→FTU2). Advisor slots already had `arrival_time`/`n_flood`, and the advisor recommends the earliest arrival ("Khởi hành ngay lúc 17:30 đến sớm nhất…"); server.py recommended the shortest ETA until fix 07b713c and now also recommends the earliest arrival. The surge route returns `DEGRADED_DATA` for 2025 dates (no live weather) instead of OK.

## 3. Live demo script (~5 min)

Pre-flight (before class, ≥2 min ahead):
```
cd CS252-Group6
.venv\Scripts\python server.py 5577        # wait for "SmartRoute Live Web Visualizer is Running!" (~13 s)
curl "http://127.0.0.1:5577/api/route?orig=hang_xanh&dest=ftu2&date=2025-11-03&time=17:30"   # warm-up, ~4 s
curl "http://127.0.0.1:5577/api/rss_flood_news?fallback=1"                                     # warm RSS
```
Open **http://127.0.0.1:5577/** (not localhost). If you use the Railway URL instead, open it once ~1 min before to wake the service.

| t | Action in the UI | Expected on screen | Say |
|---|---|---|---|
| 0:00–0:40 | Set date **2025-11-03** and time **17:30** (`departureDateInput` / `departureTimeInput`). | Hydrology shows a 1.70 m tide and ~33 cm at the Ung Văn Khiêm / D2 hotspot | "Evening of 3/11/2025: high tide plus heavy rain." |
| 0:40–1:30 | Open the AI query box and type **`Từ Hàng Xanh đến ĐH Ngoại Thương lúc 17:30 đi xe Vision`**, then Enter. | Badge parses origin Hàng Xanh, destination ĐH Ngoại Thương CS2, Honda Vision 20 cm, 17:30; the route is drawn | "The parser runs without an API key (regex fallback); an LLM is optional." |
| 1:30–2:15 | Inspect the route. | ~9 min, ~1.1 km, marked rerouted; the comparison (fastest dry) route is blocked by 33 cm > 20 cm | "I1: every edge on the chosen path is below H_safe." |
| 2:15–3:00 | Change the vehicle to **Toyota Fortuner** (search "Fortuner" in the vehicle modal), then re-route. | 50 cm clearance; the direct ~1.9 km route, ~8 min, not rerouted | "Same flood, but the vehicle's clearance changes the answer." |
| 3:00–3:45 | Switch back to Vision and open the **Giờ vàng** tab (Departure Advisor). | 9 slots, 17:30 to 19:30; 17:30–19:15 REROUTED, 19:30 SAFE; each slot shows "Đến nơi HH:MM · 0 điểm ngập"; golden slot **17:30 (đến 17:39)**, recommendation "Khởi hành ngay lúc 17:30 đang tối ưu (9.0 phút…)". Ride time drops to 4.2 min at 19:30, but arrival is 19:34 (verified after fix 07b713c) | "Nine 15-minute slots over 2 hours, ranked by earliest arrival. Waiting shortens the ride but never gets you there sooner here — same as our benchmark: leave-now was earliest in 64/64 queries (T4b, simulation)." |
| 3:45–4:30 | Open the **Báo chí RSS** tab and press **Nạp tin vào bản đồ**. | Today's live feed is empty (dry season), so the button loads 3 historical VnExpress items (Ung Văn Khiêm …) and they appear on the map | "Live feeds are checked first; the historical fallback is labelled FALLBACK_DEMO_MODE." |
| 4:30–5:00 | Press **Bắt đầu** (`btnSimulateDrive`). | The vehicle animates along the route | Close. |

Backup queries (all verified): `Tôi muốn đi từ Bà Chiểu tới Thanh Đa lúc 5h30 chiều bằng Honda Wave`; `Từ Ung Văn Khiêm về ngã tư Hàng Xanh 18:00 đi Toyota Fortuner`; the chip `Từ Hàng Xanh qua ĐH HUTECH đi xe Vision lúc 17:30`.

## 4. Known failure modes and fallback lines

| Symptom | Cause | What to do or say |
|---|---|---|
| `python server.py` dies with `UnicodeDecodeError: 'charmap'` | Bug 1 (fixed in 5193333). Old checkouts still have it | Pull, or run with `set PYTHONUTF8=1` |
| First route takes ~4 s; the page takes ~13 s to come up | Graph + M5 forecaster load lazily | Do the pre-flight warm-up curl. "First query loads the 21,928-edge graph." |
| Every click is slow (+0.2–2 s) | `localhost` resolves to IPv6 first on Windows | Use `127.0.0.1` |
| RSS tab is empty or takes ~8 s | No flood news today, or no network | Press **Nạp tin vào bản đồ** (uses `fallback=1`, instant). "Live feed is empty in the dry season; this is the historical bulletin set." |
| Search box finds nothing | Geocoder (photon/nominatim) is offline | Use the landmark list or pick on the map |
| HUTECH from the search box lands in Thủ Đức | Geocoder returns the Khu Công nghệ Cao campus first | Use the landmark entry "ĐH HUTECH" or the AI chip |
| AI query ignores the origin | Regex fallback needs "Từ …" / "Đi từ …" | Always start the query with "Từ" |
| AI query without a time uses the current clock | By design, "now" is the default | Always include "lúc 17:30" |
| English query gets the wrong time offline | Translation needs network; "5:30pm" becomes 05:30 | Demo in Vietnamese |
| Safety-buffer / PoNR panel says "THIẾU DỮ LIỆU DỰ BÁO" | The tide harmonic model has no data for 2025 dates (`HARMONIC_MODEL_UNAVAILABLE_AS_OF`) | "The model refuses to guess (NO_DATA rather than a fake 0 cm)." To show PoNR, use today's date or 2026-11-21 17:30 |
| LLM key missing | Expected | "Regex/rule fallback; the LLM is optional." (`engine = regex_fallback`) |

## 5. Bugs

Fixed (each commit includes a test; the test failed before the fix and passes after):

| Commit | Area | Bug | Test |
|---|---|---|---|
| `5193333` | `src/smartroute/routing/config.py` | `routing_config.yaml` (now containing "QĐ…") was opened with the locale code page, so **`python server.py` crashed at import on Windows** (cp1252 `UnicodeDecodeError`) | `tests/test_suite/test_demo_readiness.py::test_routing_config_loads_without_utf8_mode` |
| `f2ac8ee` | `server.py` departure advisor | A verified route (H < H_safe on every edge) was labelled `DANGER_FLOOD` whenever any district zone was deeper than H_safe. This violates I1 and the fix already made in `services.py` (INVENTORY §F) | `tests/test_suite/test_demo_readiness.py::test_advisor_never_labels_a_verified_route_as_danger` |
| `69b2bb1` | `server.py` departure advisor | Slots lacked `arrive_at` / `arrival_time` / `n_flood` (report output 4, INVENTORY B7), so the UI line "Đến nơi … · N điểm ngập" never rendered | `tests/test_suite/test_demo_readiness.py::test_advisor_slots_carry_arrival_time_and_flood_points` |

| `07b713c` | `server.py` departure advisor | Ranked slots by in-vehicle ETA (the T4 flaw), so it recommended leaving up to 2 h later to "save" a few ride minutes while arriving later; contradicts QĐ17, T4b and `services._rank_departure_slots`. Now ranks routed slots by t0 + ETA and reports arrival minutes saved | `tests/test_suite/test_demo_readiness.py::test_advisor_recommends_earliest_arrival_not_shortest_ride` |

Not fixed: the page's **offline JS fallback** advisor (`smartroute_demo.html:5630`, only used when the server is unreachable) still ranks by ride time and says "giúp tiết kiệm X phút". Keep the server running during the demo.

Neighbouring suites still pass (re-run after 07b713c: `test_demo_readiness.py`, `test_m5_server_integration.py`, `test_audit_server_ui_fixes.py`, `tests/routing/test_departures.py`, `test_report_conformance_core.py` — 38 passed): `tests/test_suite/test_m5_server_integration.py`, `tests/test_suite/test_audit_server_ui_fixes.py`, `tests/routing/test_costs.py` and `tests/routing/test_report_conformance_core.py`.

Found but not fixed (out of scope: not a crash or wrong status, or documented as legacy):
- `server.py /api/route` asks for an alternative (`k_alternatives=1`) but returns no `alternatives` array. INVENTORY §F says only the FastAPI app got this fix, and the UI does not read the field.
- `server.py` advisor `arrival_time` uses the ETA rounded to 0.1 min, so it can differ by 1 minute from FastAPI (17:39 vs 17:38).
- `/api/rss_flood_news` reports `LIVE_FEED_READY` with `feeds_checked=4` even when every feed failed (offline). It should say empty or failed.
- `/api/parse_query` and `/api/parse_hazard` in server.py accept only query-string or form bodies, not JSON POST. The UI uses GET and form, so the demo is unaffected.
- `/api/geocode` "HUTECH" resolves to the Thủ Đức campus first.
- Regex query parser: no origin without "Từ"; English times are wrong offline.
- Safety buffer returns `NO_DATA` for 2025 dates (by design of the M5 harmonic model).
- Startup emits `EncodingWarning` from `graph_builder.py:194` (`read_text()` without encoding). The file is ASCII JSON, so it is harmless.

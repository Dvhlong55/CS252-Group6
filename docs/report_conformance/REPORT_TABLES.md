# Evidence tables for the final report (Bảng số liệu cho báo cáo cuối kỳ)

Each table below has a Markdown version, a LaTeX `tabular` version and the source file(s) it was copied from. Every number is taken from a file in this repository, or from `origin/feat/benchmark-w9` where stated. Where a value was recomputed from the raw CSV, the command is shown in a `<details>` block.

All benchmark tables are **Simulation (seed 42), not field data**. Tables 3 and 5 have **NO DATA**; do not fill them with estimates.

LaTeX notes: the tables use only `tabular`, `\hline` and math mode, so no extra package is needed. Put each one inside a `table` environment with your own `\caption{}` / `\label{}`.

Prepared 2026-12-01 on branch `eval/w10-final-25125090-local` (Dang Thanh Toan, 25125090).

---

## Table 1. Query latency (Độ trễ truy vấn)

**Simulation (seed 42), not field data.** Wall-clock times depend on the machine.

### 1a. Main table (T1): I1–I4 iterations, 50 seeded OD pairs, one timing per pair

| Iteration | Regime | p50 (ms) | p95 (ms) | Mean nodes expanded | Expanded vs I2 | p95 < 50 ms |
|---|---|---|---|---|---|---|
| I1 NetworkX (pre-flattened static weights) | static overlay | 5.0 | 10.3 | not instrumented | | yes |
| I2 Dijkstra | static overlay | 32.3 | 78.1 | 5,084 | 0.0 % | no |
| I3 A* (TD-A*, real `plan_route` search) | static overlay | 25.0 | **53.7** | 3,830 | −24.7 % | **no** |
| I4 A* on compiled snapshot (`compile_snapshot`, benchmark path) | static overlay | 22.2 | **46.9** | 3,830 | −24.7 % | **yes** |
| I1-dynamic | overlay changes every query (setup included) | 166.2 | 179.8 | not recorded | | no |
| I2 Dijkstra | overlay changes every query (setup included) | 18.0 | 59.1 | not recorded | | no |
| I3 A* | overlay changes every query (setup included) | 12.6 | 62.1 | not recorded | | no |
| I4 compiled per query | overlay changes every query (setup included) | 66.8 | 152.2 | not recorded | | no |

*Bảng 1a. Độ trễ I1–I4 (mô phỏng, seed 42).*

Reading the table:
- **p50 < 50 ms** holds for every method in the static regime.
- **p95 < 50 ms** holds only on pre-built static snapshots: **I4 compiled snapshot, 46.9 ms** (benchmark path), and I1, 10.3 ms. I1 is NetworkX on a graph whose static weights were flattened in advance. Neither number includes the one-off setup: 98.4 ms to compile I4 and 98.7 ms to flatten I1 (`algorithm_summary.csv`, column `setup_ms`). Neither path is the time-dependent route planner used by the app.
- The real TD-A* search used by `plan_route` (I3) has **p95 = 53.7 ms**, which misses the target.
- In the **dynamic-overlay regime** (overlay changes on every query, setup included), **p95 > 50 ms for all four methods** (59.1–179.8 ms).

Sources: `tests/evaluation_results/w10/T1_latency.csv`, `tests/evaluation_results/w10/T1_latency.md`, built from `docs/routing/evidence/algorithm_summary.csv` and `docs/routing/evidence/dynamic_i1_summary.csv`. Raw per-query timings are in `docs/routing/evidence/algorithm_queries.csv` (50 rows per iteration) and `docs/routing/evidence/dynamic_i1_queries.csv` (200 rows = 50 pairs × 4 methods). Generator: `benchmarks/routing/run_benchmarks.py` (`algorithm_tracks(graph, nodes, seed, 50)`). OD nodes are drawn from the largest strongly connected component of the car-accessible subgraph ("car core"). The vehicle is SCOOTER_AUTO, cost `ReferenceCost("V3", snapshot_at=0, congestion_factor=0.6)`.

T1 machine: **not recorded.** `docs/routing/evidence/benchmark_manifest.json` holds only `seed 42`, `scenario_pairs 50`, `wall_s 99.57`, `simulation true` and two SHA-256 hashes, with no CPU or RAM. The nearest record is `docs/routing/evidence/performance.json` (`macOS-27.2-arm64-arm-64bit`, Python 3.11.17), but that file is from a different run (200 pairs, p95 51.03 ms), so do not cite it as the T1 machine.

```latex
\begin{tabular}{llrrrrc}
\hline
Iteration & Regime & p50 (ms) & p95 (ms) & Nodes expanded & vs I2 & p95$<$50 ms \\
\hline
I1 NetworkX (pre-flattened static) & static & 5.0 & 10.3 & n/i & -- & yes \\
I2 Dijkstra & static & 32.3 & 78.1 & 5{,}084 & 0.0\% & no \\
I3 A* (TD-A*, \texttt{plan\_route}) & static & 25.0 & \textbf{53.7} & 3{,}830 & $-$24.7\% & \textbf{no} \\
I4 A* compiled snapshot (benchmark) & static & 22.2 & \textbf{46.9} & 3{,}830 & $-$24.7\% & \textbf{yes} \\
\hline
I1-dynamic & dynamic overlay & 166.2 & 179.8 & n/r & -- & no \\
I2 Dijkstra & dynamic overlay & 18.0 & 59.1 & n/r & -- & no \\
I3 A* & dynamic overlay & 12.6 & 62.1 & n/r & -- & no \\
I4 compiled per query & dynamic overlay & 66.8 & 152.2 & n/r & -- & no \\
\hline
\multicolumn{7}{l}{\footnotesize Simulation (seed 42), not field data. 50 OD pairs (car core), one timing per pair. n/i = not instrumented, n/r = not recorded.}\\
\end{tabular}
```

### 1b. QĐ2 memoization measurement (T1b): 200 seeded OD pairs, min of 3 repeats

| Configuration | Pairs | Repeats (min of) | p50 (ms) | p95 (ms) | p99 (ms) | Mean nodes expanded |
|---|---|---|---|---|---|---|
| Dijkstra (on-the-fly signal) | 200 | 3 | 27.54 | 48.91 | 50.30 | 4,940.0 |
| TD-A* (on-the-fly signal) | 200 | 3 | 25.06 | **53.33** | 57.72 | 4,100.2 |
| TD-A* + D_base memo (`plan_route`) | 200 | 3 | 25.27 | **53.86** | 58.45 | 4,100.9 |

*Bảng 1b. Đo riêng bảng D_base (QĐ2), mô phỏng seed 42.*

- The D_base memo table gives **no measurable gain**: p50 25.06 → 25.27 ms, p95 53.33 → 53.86 ms, nodes expanded the same.
- On the real `plan_route` path, TD-A* has p95 = **53.33–53.86 ms**, consistent with I3 in T1 (53.7 ms). It does **not** meet p95 < 50 ms.
- Note: on this OD set, plain Dijkstra has p95 48.91 ms, under 50 ms, while TD-A* does not. TD-A* still has the lower p50 and expands fewer nodes (4,100 vs 4,940, −17 %). Dijkstra also wins on p95 in the T1 dynamic regime (59.1 vs 62.1 ms). So "A* is faster" is true for p50 and nodes expanded, but not for p95 on every workload.
- T1 and T1b are **not directly comparable**. They use different OD sets (T1: 50 pairs from the car core; T1b: 200 pairs from the scooter public core), different timing protocols (T1: one timing per pair; T1b: minimum of 3), possibly different machines (T1 machine not recorded) and different departure settings (T1: epoch 0, V3 reference cost; T1b: 2026-11-21 17:30 ICT, no flood overlay, search only). Use T1 for the main table and T1b only for the QĐ2 paragraph.

Sources: `tests/evaluation_results/w10/T1b_report_latency.csv`, `tests/evaluation_results/w10/T1b_report_latency.md`. Generator: `benchmarks/routing/report_latency.py`. Machine (as written in the .md): "arm, 36 GiB RAM, Python 3.11.17". Graph: 9,654 nodes, 21,928 edges. Independent rerun on this branch: see `tests/evaluation_results/w10/VERIFY.md`.

```latex
\begin{tabular}{lrrrrrr}
\hline
Configuration & Pairs & Repeats & p50 (ms) & p95 (ms) & p99 (ms) & Nodes expanded \\
\hline
Dijkstra (on-the-fly signal) & 200 & min of 3 & 27.54 & 48.91 & 50.30 & 4{,}940.0 \\
TD-A* (on-the-fly signal) & 200 & min of 3 & 25.06 & \textbf{53.33} & 57.72 & 4{,}100.2 \\
TD-A* + $D_{base}$ memo (\texttt{plan\_route}) & 200 & min of 3 & 25.27 & \textbf{53.86} & 58.45 & 4{,}100.9 \\
\hline
\multicolumn{7}{l}{\footnotesize Simulation (seed 42), not field data. Scooter public core, depart 2026-11-21 17:30 ICT, no flood overlay; arm, 36 GiB, Python 3.11.17.}\\
\end{tabular}
```

---

## Table 2. Model evolution V1 / V2 / V3, scenario S2 (Tiến hóa mô hình)

**Simulation (seed 42), not field data.** Truth durations come from synthetic regimes, so MAPE is measured against simulated truth, not Google Maps.

Main rows (truth regime **T-base**, 100 trips per model):

| Model | Trips | Safe completion | Hydrolock risk | NO_SAFE_ROUTE | ETA MAPE (paired n = 30) |
|---|---|---|---|---|---|
| V1 | 100 | 30.0 % | 64.0 % | 6.0 % | 53.3 % |
| V2 | 100 | 42.0 % | 52.0 % | 6.0 % | 45.9 % |
| V3 | 100 | **85.0 %** | **0.0 %** | 15.0 % | **11.8 %** (11.75 % unrounded) |

*Bảng 2. So sánh V1/V2/V3 trên kịch bản S2, chế độ sự thật T-base (mô phỏng).*

Range over the three truth regimes (T-base, T-perturbed, T-adversarial; same S2 trips):

| Model | Safe completion | Hydrolock risk | NO_SAFE_ROUTE | ETA MAPE | paired n |
|---|---|---|---|---|---|
| V1 | 30.0–33.0 % | 61.0–64.0 % | 6.0 % | 53.3–57.6 % | 30–33 |
| V2 | 42.0–45.0 % | 49.0–52.0 % | 6.0 % | 45.9–53.2 % | 30–33 |
| V3 | 85.0 % | 0.0 % | 15.0 % | 11.8–25.7 % | 30–33 |

- Hydrolock risk is the share of trips whose route has at least one edge at or above the critical depth. NO_SAFE_ROUTE is the share of trips the router refused.
- MAPE is computed on the same paired set of trips for all three models (30–33 trips, not 100), so it can be compared across V1–V3 but rests on a small sample.
- Under T-adversarial (lognormal speeds, quadratic flood drag), V3's MAPE is 25.7 %, about twice its T-base value.
- V3 reaches 0 % hydrolock risk partly by refusing more trips: NO_SAFE_ROUTE is 15 % for V3 against 6 % for V1 and V2.

Sources: `tests/evaluation_results/w10/T2_model_evolution_S2.csv`, `tests/evaluation_results/w10/T2_model_evolution_S2.md`, built from `docs/routing/evidence/scenario_summary.csv` (unrounded MAPE for S2 T-base V3: 11.750460546485284).

```latex
\begin{tabular}{lrrrrr}
\hline
Model & Trips & Safe completion & Hydrolock risk & NO\_SAFE\_ROUTE & ETA MAPE ($n{=}30$) \\
\hline
V1 & 100 & 30.0\% & 64.0\% & 6.0\% & 53.3\% \\
V2 & 100 & 42.0\% & 52.0\% & 6.0\% & 45.9\% \\
V3 & 100 & \textbf{85.0\%} & \textbf{0.0\%} & 15.0\% & \textbf{11.8\%} \\
\hline
\multicolumn{6}{l}{\footnotesize Simulation (seed 42), not field data. S2, truth regime T-base. Across T-base/T-perturbed/T-adversarial:}\\
\multicolumn{6}{l}{\footnotesize V3 MAPE 11.8--25.7\%, V1 53.3--57.6\%, V2 45.9--53.2\%; V3 safe completion 85\% in all three.}\\
\end{tabular}
```

---

## Table 3. ETA comparison with Google Maps (So sánh ETA với Google Maps) — NO DATA

**There is no data for this table. Do not put any number in it.**

What exists (checked 2026-12-01 on every remote branch: `git branch -r`, 22 branches):
- `data/gmaps_ground_truth/gmaps_trips.csv` has a header and **2 data rows** on every branch that contains it. Both rows were collected on 2026-11-26: row 1 is a dry morning trip (Google ETA 6 min, 1.5 km), row 2 a rainy/tidal evening trip (18 min, 2.4 km). Two trips cannot support a MAPE.
- The screenshots both rows cite (`screenshots/hoang_long/01_sang_hutech_hangxanh.png`, `screenshots/thai_bao/02_chieu_mua_uvk.png`) are **missing**. Every `screenshots/<member>/` folder holds only a `.gitkeep`, and no `.png`/`.jpg` exists under `data/gmaps_ground_truth/screenshots/` on any remote branch.
- `audit_2026-11-30/GMAPS_COMPARISON.md`, the source cited for "56 pairs, MAPE 23.07 %, median error 17.7 %", **does not exist**. `git ls-files` has no such path, `git log --all -- '*GMAPS_COMPARISON*' 'audit_2026-11-30'` is empty, and `git grep GMAPS_COMPARISON` over all remote branches finds only the citation itself, in `docs/report_conformance/REPORT_CORRECTIONS.md` (§4) and the "23.07 %" figure in `docs/report_conformance/INVENTORY.md` (row C7). Those figures cannot be checked and must not go into the report.

### Steps to collect the data

1. **Choose the OD pairs, one per axis.** The 7 axes are assigned in `data/gmaps_ground_truth/README.md` §3. Suggested pairs use named points that `GET /api/v1/route` already accepts (`LANDMARKS` in `src/smartroute/web/services.py`):
   1. Điện Biên Phủ – Hàng Xanh – Cầu Sài Gòn: `dien_bien_phu` → `cau_sai_gon`
   2. Xô Viết Nghệ Tĩnh – Ung Văn Khiêm: `hang_xanh` → `ung_van_khiem`
   3. Nguyễn Gia Trí (D2) – D5 – HUTECH / FTU: `hutech` → `ftu2`
   4. Đinh Bộ Lĩnh – Bạch Đằng – Phan Chu Trinh: `bach_dang` → `dinh_bo_linh`
   5. QL13 – Bến xe Miền Đông – Cầu Bình Triệu: `bx_mien_dong` → `binh_trieu`
   6. Thanh Đa – Bình Quới: `ba_chieu` → `thanh_da`
   7. Phan Đăng Lưu – Nơ Trang Long – Chợ Bà Chiểu: no landmark exists for Nơ Trang Long, so record lat/lon for both ends.

   Write the exact origin and destination text (or lat/lon) into `origin` / `destination` so that SmartRoute is queried on the same points.
2. **Time slots and sample size.** Use the three slots in the README: Sáng (07:45), Trưa (12:15), Chiều (17:45). 7 axes × 3 slots × at least 3 days gives **at least 63 trips**. Also record every rain or tide event the README asks for (`weather` = Mưa vừa / Mưa lớn / Triều cường). Always use the same travel mode, either Xe máy or Ô tô, and write which one in `flood_note` because there is no mode column.
3. **Fill the existing CSV columns** of `data/gmaps_ground_truth/gmaps_trips.csv`: `id, collector, date, time_slot, weather, origin, destination, gmaps_eta_min, distance_km, traffic_color, passes_flood_point, flood_note, screenshot_file`. Use the formats in README §2 (date `YYYY-MM-DD`, ETA in minutes, traffic_color `Xanh/Cam/Đỏ`, passes_flood_point `Có/Không`).
4. **Commit a screenshot for every row** to `data/gmaps_ground_truth/screenshots/<member>/`, at the path written in `screenshot_file`. It must show the route, the ETA, the traffic colour and the phone clock. Rows without a screenshot are excluded.
5. **Get the SmartRoute ETA for the same OD, date and time.** Run the app (`src/smartroute/web/app.py`) and call:
   `GET /api/v1/route?orig=<key>&dest=<key>&date=<YYYY-MM-DD>&time=<HH:MM>&veh=<SCOOTER_AUTO|SEDAN>&alternatives=false`
   (or `orig_lat/orig_lon/dest_lat/dest_lon` instead of keys). Take `total_time_s / 60` from the response. The `eta_minutes` field is rounded to whole minutes, so do not use it for MAPE. Keep the `status`; drop rows whose status is `NO_SAFE_ROUTE` or `INVALID_INPUT`, and report how many were dropped. Save the results as a separate file (for example `data/gmaps_ground_truth/smartroute_eta.csv` with `id, smartroute_eta_min, status, distance_km`) and join it on `id`, so the hand-collected CSV stays unchanged.
6. **Compute MAPE** over the joined rows that have both values, treating Google as the reference: `MAPE = 100/n × Σ |ETA_SR − ETA_GM| / ETA_GM`. Report n, the median absolute percentage error, and the breakdown by axis, time slot and weather. State plainly that Google's ETA is a reference estimate, not measured travel time.
7. Label the table "Field data, n = …, collected <dates>" and cite the two CSVs.

<details><summary>MAPE script (run only once the data exists)</summary>

```python
import csv, statistics as st
gm = {r["id"]: r for r in csv.DictReader(open("data/gmaps_ground_truth/gmaps_trips.csv", encoding="utf-8"))}
sr = {r["id"]: r for r in csv.DictReader(open("data/gmaps_ground_truth/smartroute_eta.csv", encoding="utf-8"))}
ape = [abs(float(sr[i]["smartroute_eta_min"]) - float(g["gmaps_eta_min"])) / float(g["gmaps_eta_min"]) * 100
       for i, g in gm.items() if i in sr and sr[i]["status"] not in ("NO_SAFE_ROUTE", "INVALID_INPUT")
       and g["screenshot_file"] and g["gmaps_eta_min"]]
print("n", len(ape), "MAPE", round(st.mean(ape), 2), "median APE", round(st.median(ape), 2))
```
</details>

```latex
\begin{tabular}{lll}
\hline
Axis & Time slot & MAPE vs Google Maps \\
\hline
\multicolumn{3}{c}{\textbf{NO DATA} -- 2 trips collected, screenshots missing; see Section 5.3} \\
\hline
\end{tabular}
```

Sources checked: `data/gmaps_ground_truth/gmaps_trips.csv`, `data/gmaps_ground_truth/README.md`, `docs/report_conformance/REPORT_CORRECTIONS.md`, `docs/report_conformance/INVENTORY.md`.

---

## Table 4. Departure-time advisor, QĐ17 (Gợi ý giờ khởi hành)

**Simulation (seed 42), not field data.** Uses demo hydrology (`live=0`).

### 4a. Main row: T4b, 9-slot sweep (δ = 15 min, ΔT = 120 min), recommends the earliest arrival

| Metric | Value |
|---|---|
| Queries | 64 (2 dates × 4 departure times × 4 OD pairs × 2 vehicles) |
| Slots per query | 9 |
| Earliest-arrival slot = leave now | **64 / 64 (100 %)** |
| Mean arrival time saved | **0.0 min** (max 0.0). **No arrival-time saving is claimed.** |
| Mean in-vehicle ETA saved (slot with the lowest ETA vs leave now) | 4.93 min (median 4.65; > 0 in 48 / 64 queries) |
| Flood points avoided | 0 (0 flood points at baseline and 0 on the chosen slot, in all 64 queries) |
| Sweep latency (9 `plan_route` calls + hydrology) | p50 247.4 ms, p95 1,914.6 ms |
| Baseline status | SAFE 60, REROUTED 4 |

*Bảng 4a. Bộ gợi ý giờ khởi hành (T4b, mô phỏng). Đi ngay luôn là mốc đến sớm nhất.*

The in-vehicle saving is real only when the user waits. Because waiting adds to arrival time, leaving now is always the earliest arrival in this demo hydrology. Report the 4.93 min as "shorter time on the road if you choose to leave later", never as "arrive earlier".

<details><summary>Recomputation from the raw CSV (T4b)</summary>

```bash
python - <<'EOF'
import csv, statistics as st, numpy as np
r = list(csv.DictReader(open('tests/evaluation_results/w10/T4b_departure_window.csv')))
f = lambda k: [float(x[k]) for x in r]
print(len(r), {x['slots'] for x in r})                                   # 64 {'9'}
print(sum(x['best_time'] == x['leave_at'] for x in r))                    # 64 -> 100 %
print(st.mean(f('arrival_saved_min')), max(f('arrival_saved_min')))       # 0.0 0.0
print(round(st.mean(f('eta_saved_min')), 3), st.median(f('eta_saved_min')),
      sum(v > 0 for v in f('eta_saved_min')))                             # 4.933 4.65 48
print(sum(f('base_n_flood')), sum(f('best_n_flood')))                     # 0.0 0.0
s = sorted(f('sweep_ms'))
print(st.median(s), s[int(0.95 * (len(s) - 1))], np.percentile(s, 95))   # 247.45 1914.6 1981.3
EOF
```
</details>

The recomputed values **match** `T4b_departure_window.md`. One definitional note: the .md's p95 of 1,914.6 ms is the lower nearest-rank value (`sorted(x)[int(0.95*(n-1))]` in `benchmarks/routing/departure_window.py`, line 90). NumPy's default linear interpolation gives 1,981.3 ms. Both round to "≈ 1.9–2.0 s".

Sources: `tests/evaluation_results/w10/T4b_departure_window.csv`, `tests/evaluation_results/w10/T4b_departure_window.md`. Generator: `benchmarks/routing/departure_window.py` (in-process FastAPI `/api/departure_advisor`).

**How T4 differs from T4b.** `tests/evaluation_results/w10/T4_departure_advisor.csv` and `tests/evaluation_results/w10/T4_departure_advisor_summary.csv/.md` come from an earlier advisor (`tests/benchmark/departure_advisor_benchmark.py`). It uses the same 64 queries (dates, times, ODs, vehicles) but a **180-min horizon with 15-min steps** and **ranks slots by in-vehicle ETA without charging for waiting**. As a result it **never** recommends leaving now (0 / 64). The best slot is always at or near the end of the window (19:30–21:00); median wait is 180 min; mean in-vehicle saving is 5.47 min; and the mean door-to-door delta is **+171.3 min (arrives later)**. Its baseline statuses also differ (2025-11-03: DANGER_FLOOD 28, REROUTED 4; 2025-11-06: SAFE 32) because an older engine was used (`demo_hydrology_c_drain_v2`). T4 documents the flaw that QĐ17's earliest-arrival rule (T4b) fixes. **Do not report T4 as the advisor's result.**

### 4b. Stress test (hand-set flood depths, W9 sweep, not the demo hydrology)

**Simulation, not field data.** This is a separate experiment from `origin/feat/benchmark-w9`, run on that branch's older router. Flood depths are **hand-set** per W8 scenario (SC1 0.0 m dry control; SC2 0.12 / 0.32 m on Nguyễn Gia Trí + Đường D5; SC3 0.15 / 0.30 m on Bình Quới + Thanh Đa). Each is reported once at t0 and decayed as `depth × exp(−decay_per_min × age)`. The benefit of waiting therefore comes **from the assumed exponential decay, not from measured drainage** (generator docstring).

Parameters checked in the generator and the config on `origin/feat/benchmark-w9`:

| Parameter | Expected | Found | Where |
|---|---|---|---|
| Flood depths | hand-set | hand-set. SC2 0.12 m is a hand-set value inside a sourced 10–15 cm range; SC2 0.32 m is marked `assumption: true`; SC3 0.15 / 0.30 m are the ends of reported ranges, "hand-set, not per-street" | `tests/benchmark/scenarios/SC{1,2,3}_*.yaml` |
| decay_per_min | 0.018 | **0.018** | `src/smartroute/routing/routing_config.yaml` line 18 (`overlay: {decay_per_min: 0.018, ttl_s: 7200, stale_after_s: 900}`), read through `CONFIG["overlay"]` |
| ttl | 7200 s | **7200 s** | same line |
| flood threshold | 0.05 m | **0.05 m** | line 17 (`flood: {threshold_m: 0.05, ...}`), `FLOOD_THRESHOLD_M` in the script |
| Departure offsets | — | 0, 15, 30, 60, 90, 120, 180 min (7 slots; not the 9-slot δ = 15 min grid of QĐ17) | `DEFAULT_OFFSETS_MIN` |
| Best slot rule | — | earliest arrival (wait + travel) among slots with status OK and no unsafe segment | `best_departure()` |

The three parameter values are not hard-coded in the script; they are read from `CONFIG`. All three match the expected values.

Counts computed from the raw `W9_departure_SC1/2/3.csv` only (140 rows = 20 queries × 7 offsets):

| Metric | Value |
|---|---|
| Queries (scenario × depth × vehicle × OD) | 20 (SC1: 4, SC2: 8, SC3: 8) |
| Leave now: status OK | 15 |
| Leave now: NO_SAFE_ROUTE | 5 (SC2 0.32 m: scooter, sedan, manual moto; SC3 0.30 m: scooter, sedan) |
| Recommends a later slot | **5 / 20**, exactly the 5 NO_SAFE_ROUTE cases (+15 min × 3, +30 min × 2) |
| No safe departure within 180 min | 0 |
| Arrival minutes saved, over the 15 queries where leaving now is safe | mean **0.0**, median **0.0** (leaving now is already the best slot in all 15) |
| Arrival minutes saved, 5 later-slot queries | not defined (no safe trip when leaving now); the later slot makes a trip **possible**, arriving 19.4–40.5 min after t0 |
| Flood segments avoided (now − best), 15 comparable queries | 0 (sum 0) |
| Flooded segments still on the recommended route, 5 later-slot queries | 1, 3, 1, 1, 1 (≥ 0.05 m but below the vehicle's H_safe) |

*Bảng 4b. Kiểm thử áp lực W9 (độ sâu đặt tay, suy giảm giả định), không phải thủy văn demo.*

Cross-check against `W9_departure_summary.csv`: 20 rows, **0 mismatches** in `now_status`, `best_offset_min` or `best_flooded_segments`. All 15 `arrival_change_s` values are 0.0, and the 5 NO_SAFE_ROUTE rows are blank and carry the verdict "waiting makes a safe trip possible".

<details><summary>Exact script used (run from the repo root; read-only, uses <code>git show</code>)</summary>

```python
import csv, io, subprocess, statistics as st
B = "origin/feat/benchmark-w9"
def load(p): return list(csv.DictReader(io.StringIO(subprocess.check_output(["git","show",f"{B}:{p}"],text=True,encoding="utf-8"))))
raw = [r for s in ("SC1","SC2","SC3") for r in load(f"tests/evaluation_results/W9_departure_{s}.csv")]
summ = load("tests/evaluation_results/W9_departure_summary.csv")
groups = {}
for r in raw: groups.setdefault((r["scenario"],r["depth_m"],r["vehicle"],r["od"]),[]).append(r)
print("raw rows", len(raw), "queries", len(groups), "offsets", sorted({int(r["offset_min"]) for r in raw}))
out = []
for k, g in groups.items():
    now = next(r for r in g if r["offset_min"]=="0")
    ok = [r for r in g if r["status"]=="OK" and r["unsafe_edges"]=="0"]
    best = min(ok, key=lambda r: float(r["arrival_s"])) if ok else None
    now_ok = now["status"]=="OK" and now["unsafe_edges"]=="0"
    out.append(dict(key=k, now_status=now["status"], best_off=int(best["offset_min"]) if best else None,
        saved_min=(float(now["arrival_s"])-float(best["arrival_s"]))/60 if (best and now_ok) else None,
        fl_now=int(now["flooded_segments"]) if now_ok else None, fl_best=int(best["flooded_segments"]) if best else None,
        best_arr_min=float(best["arrival_s"])/60 if best else None))
later = [o for o in out if o["best_off"] not in (0, None)]
saved = [o["saved_min"] for o in out if o["saved_min"] is not None]
avoided = [o["fl_now"]-o["fl_best"] for o in out if o["fl_now"] is not None and o["fl_best"] is not None]
print("now OK", sum(o["now_status"]=="OK" for o in out), "now NO_SAFE_ROUTE", sum(o["now_status"]=="NO_SAFE_ROUTE" for o in out))
print("recommend later slot", len(later), [(o["key"][0],o["key"][1],o["key"][2],o["best_off"],round(o["best_arr_min"],1),o["fl_best"]) for o in later])
print("no safe departure in window", sum(o["best_off"] is None for o in out))
print("arrival saved (min) over", len(saved), "comparable queries: mean", st.mean(saved), "median", st.median(saved))
print("flood segments avoided over", len(avoided), ": sum", sum(avoided), "mean", st.mean(avoided))
print("flooded segs on best route (later-slot queries)", [o["fl_best"] for o in later])
sm = {(s["scenario"],s["depth_m"],s["vehicle"],s["od"]): s for s in summ}
mis = 0
for o in out:
    s = sm[o["key"]]
    if str(o["best_off"] if o["best_off"] is not None else "") != s["best_offset_min"] or str(o["fl_best"] if o["fl_best"] is not None else "") != s["best_flooded_segments"] or s["now_status"] != o["now_status"]:
        mis += 1; print("MISMATCH", o, s)
print("summary rows", len(summ), "mismatches", mis, "missing", set(groups)-set(sm))
```

Output:
```
raw rows 140 queries 20 offsets [0, 15, 30, 60, 90, 120, 180]
now OK 15 now NO_SAFE_ROUTE 5
recommend later slot 5 [('SC2', '0.32', 'SCOOTER_AUTO', 30, 34.4, 1), ('SC2', '0.32', 'SEDAN', 15, 20.4, 3), ('SC2', '0.32', 'MOTORBIKE_MANUAL', 15, 19.4, 1), ('SC3', '0.3', 'SCOOTER_AUTO', 30, 40.5, 1), ('SC3', '0.3', 'SEDAN', 15, 25.5, 1)]
no safe departure in window 0
arrival saved (min) over 15 comparable queries: mean 0.0 median 0.0
flood segments avoided over 15 : sum 0 mean 0
flooded segs on best route (later-slot queries) [1, 3, 1, 1, 1]
summary rows 20 mismatches 0 missing set()
```
</details>

Sources: `git show origin/feat/benchmark-w9:tests/evaluation_results/W9_departure_SC1.csv` (and `_SC2.csv`, `_SC3.csv`, `W9_departure_summary.csv`). Generator: `origin/feat/benchmark-w9:tests/benchmark/departure_time_benchmark.py`. Config: `origin/feat/benchmark-w9:src/smartroute/routing/routing_config.yaml`.

```latex
\begin{tabular}{lrrrrr}
\hline
Experiment & Queries & Leave now best & Later slot & Arrival saved (min) & Flood pts avoided \\
\hline
T4b, QĐ17 (demo hydrology) & 64 & 64 (100\%) & 0 & 0.0 & 0 \\
\multicolumn{6}{l}{\quad in-vehicle ETA saved if waiting: 4.93 min (mean); sweep p50 247.4 ms, p95 1{,}914.6 ms} \\
\hline
\multicolumn{6}{l}{\textit{Stress test (hand-set flood depths, W9 sweep, not the demo hydrology)}} \\
W9 SC1--SC3 & 20 & 15 & 5$^{a}$ & 0.0$^{b}$ & 0$^{b}$ \\
\hline
\multicolumn{6}{l}{\footnotesize Simulation (seed 42), not field data. No arrival-time saving is claimed.}\\
\multicolumn{6}{l}{\footnotesize $^{a}$ all 5 had NO\_SAFE\_ROUTE when leaving now; waiting 15--30 min made a safe trip possible (decay 0.018/min assumed).}\\
\multicolumn{6}{l}{\footnotesize $^{b}$ over the 15 queries where leaving now was safe.}\\
\end{tabular}
```

---

## Table 5. User survey (Khảo sát người dùng, Google Form) — NO DATA

**No survey data exists in the repository.** No form export, response CSV or summary was found, so the table must say "NO DATA" or be moved to Limitations / Future work (5.3).

```latex
\begin{tabular}{lll}
\hline
Question & n & Result \\
\hline
\multicolumn{3}{c}{\textbf{NO DATA} -- survey not run} \\
\hline
\end{tabular}
```

### Steps to collect the data

1. **Questions, each tied to a reported metric.** Use a 5-point Likert scale unless noted.
   1. Vehicle you use most (Xe tay ga / Xe số / Ô tô / SUV). Used to segment answers by the H_safe tiers.
   2. "The ETA shown was close to my actual travel time" (relates to Table 2 MAPE / Table 3).
   3. Optional: actual minutes for one trip you took with SmartRoute, plus the ETA shown (numeric). This is the only item that yields a field ETA error.
   4. "The flood warnings and avoided segments matched what I saw on the road" (relates to hydrolock risk, Table 2).
   5. "When SmartRoute said NO_SAFE_ROUTE or suggested a transfer hub, the advice was useful" (relates to Table 6).
   6. "The departure-time suggestion was useful" (Table 4). Add a follow-up: did you leave later? (Có / Không)
   7. "The route appeared fast enough" (relates to Table 1 latency).
   8. Would you use SmartRoute instead of Google Maps on a rainy or tidal day? (Có / Không / Tùy)
   9. Free text: one problem you met.
2. **Sample size.** Aim for **n ≥ 30** respondents who actually used the demo on at least one Bình Thạnh trip. Record how they were recruited (classmates, residents). Report n per question, since items 3 and 6 will have fewer answers.
3. **Consent and privacy.** Do not collect names or emails. Add a consent line at the top.
4. **Export.** In Google Forms go to Responses → Link to Sheets, then in Sheets use File → Download → CSV. Commit the file as `data/user_survey/responses_<date>.csv` (no personal fields), and commit the form questions as `data/user_survey/form_questions.md`.
5. **Report.** For each Likert item give n, the median and the % of answers 4–5. For item 3 give n and MAPE. Label the table "User survey, n = …, <dates>; self-reported, not a controlled study".

---

## Table 6. V_hub rescue, QĐ18 (Cứu chuyến bằng điểm trung chuyển V_hub)

**Simulation (seed 42), not field data.**

| Scenario | Trips | V3 NO_SAFE_ROUTE | Completed before | Rescued by V_hub | Completed after | Median multimodal time | Hubs |
|---|---|---|---|---|---|---|---|
| S2 | 100 | 15 | 85.0 % | **6 / 15** | **91.0 %** | 47.6 min | 5 |
| S3 | 100 | 24 | 76.0 % | **2 / 24** | **78.0 %** | 29.4 min | 5 |

*Bảng 6. Tỷ lệ hoàn thành trước/sau khi bật V_hub (mô phỏng, seed 42).*

- A trip counts as rescued when `plan_multimodal` finds a verified two-leg route through one of the 5 fixed hubs (10 min transfer; leg 2 uses H_safe = 0.50 m).
- **CLOSED edges block every vehicle, leg 2 included.** S3 contains CLOSED edges, which is why only 2 of 24 S3 trips are rescued.
- V3 here is the live `plan_route` (depart epoch 0). Its NO_SAFE_ROUTE count could differ slightly from the frozen evidence, but for these two scenarios it matches `docs/routing/evidence/scenario_summary.csv` (T-base V3 completed: S2 85, S3 76).

Sources: `tests/evaluation_results/w10/T5_vhub_rescue.csv`, `tests/evaluation_results/w10/T5_vhub_rescue.md`. Generator: `benchmarks/routing/vhub_rescue.py`.

```latex
\begin{tabular}{lrrrrrrr}
\hline
Scenario & Trips & No safe route & Before & Rescued & After & Median multimodal (min) & Hubs \\
\hline
S2 & 100 & 15 & 85.0\% & 6/15 & \textbf{91.0\%} & 47.6 & 5 \\
S3 & 100 & 24 & 76.0\% & 2/24 & \textbf{78.0\%} & 29.4 & 5 \\
\hline
\multicolumn{8}{l}{\footnotesize Simulation (seed 42), not field data. CLOSED edges block every vehicle, including leg 2, which limits rescue in S3.}\\
\end{tabular}
```

---

## Discrepancies found while building these tables

| # | Where | Issue | Evidence |
|---|---|---|---|
| D1 | `REPORT_CORRECTIONS.md` header ("T1 … 200 cặp OD") and §3 ("200 cặp OD cho độ trễ") | **T1 uses 50 OD pairs**, not 200. Only T1b uses 200. | `docs/routing/evidence/algorithm_queries.csv` has 50 rows per iteration; `run_benchmarks.py` calls `algorithm_tracks(graph, nodes, args.seed, 50)`; `dynamic_i1_queries.csv` has 50 pairs × 4 methods |
| D2 | `REPORT_CORRECTIONS.md` §1 row 3 ("p95 < 50 ms chỉ đạt với snapshot biên dịch sẵn (46.9 ms)") | Incomplete. T1 I1 (NetworkX on pre-flattened static weights) also passes (p95 10.3 ms), and T1b plain Dijkstra passes on its OD set (p95 48.91 ms). TD-A* (`plan_route`) fails in both. | `T1_latency.csv`, `T1b_report_latency.csv` |
| D3 | `REPORT_CORRECTIONS.md` §3 ("T1: xem benchmark_manifest.json") | The manifest records no machine, CPU, RAM or repeat count; T1 timed each pair once. The T1 machine is unknown. | `docs/routing/evidence/benchmark_manifest.json` |
| D4 | `REPORT_CORRECTIONS.md` §3 ("Apple Silicon (arm64)") | T1b's .md says only "arm, 36 GiB RAM, Python 3.11.17". "Apple Silicon" is an inference. | `T1b_report_latency.md` |
| D5 | `REPORT_CORRECTIONS.md` §4 and `INVENTORY.md` row C7 | Cite `audit_2026-11-30/GMAPS_COMPARISON.md` (56 pairs, MAPE 23.07 %, median 17.7 %). **The file does not exist on any branch or in git history.** These numbers must not be used. | `git ls-files`, `git log --all`, `git grep` over all remote branches |
| D6 | `T4b_departure_window.md` sweep p95 | 1,914.6 ms is the lower nearest-rank value; linear interpolation gives 1,981.3 ms. No data mismatch. | `departure_window.py` line 90 |
| D7 | T4 vs T4b | T4 (old advisor) recommends the end of the window in 64/64 queries, with door-to-door +171.3 min on average. It must not be cited as QĐ17's result. Its 2025-11-03 baseline statuses (DANGER_FLOOD 28) differ from T4b's (SAFE / REROUTED), because a different engine version was used. | `T4_departure_advisor.csv`, `T4b_departure_window.csv` |
| D8 | W9 summary vs raw SC CSVs | No mismatch (20/20 rows agree). | script above |
| D9 | T2 V3 MAPE | 11.8 % in the T2 table and 11.75 % in `REPORT_CORRECTIONS.md` are the same value (11.7505), rounded differently. Use one rounding consistently. | `scenario_summary.csv` |

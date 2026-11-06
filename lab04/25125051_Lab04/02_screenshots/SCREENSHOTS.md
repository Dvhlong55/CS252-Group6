# Screenshots from this run

Browser captures use headless Chromium, 1440 × 900 CSS pixels and deviceScaleFactor 2. External browser requests are blocked. CLI images render freshly captured stdout with the actual command. Every hazard/travel-time case is simulation on committed real OSM roads.

## S00_run_viewer_command.png

Scenario — Environment and Streamlit viewer start command

Input: macOS terminal on the student's own Mac; environment commands run live, Streamlit startup log recorded at 2026-11-06 13:57 ICT by the server used for S03-S07

Output: ProductName:		macOS
ProductVersion:		27.2
BuildVersion:		26B123

$ uname -a
Darwin baoheyhey.local 27.2.0 Darwin Kernel Version 27.2.0: Wed Oct 14 23:47:21 PDT 2026; root:xnu-13432.41.4~25/RELEASE_ARM64_T6030 arm64

$ .cache/lab04/venv/bin/python --version
Python 3.11.17

$ .cache/lab04/venv/bin/python -m streamlit run lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py --server.headless=true --server.port=8504 --browser.gatherUsageStats=false
2026-11-06 13:57:30.168 Uvicorn server started on 127.0.0.1:8504

  You can now view your Streamlit app in your browser.

  URL: http://127.0.0.1:8504

  For better performance, install the Watchdog module:

  $ xcode-select --install
  $ pip install watchdog

# Streamlit startup output above was recorded on this machine at 2026-11-06 13:57 ICT
# (.cache/lab04/viewer_server.txt) by the server that served the S03-S07 browser captures.
# Environment lines were captured live at render time.

Command
```text
sw_vers ; uname -a ; .cache/lab04/venv/bin/python --version ; .cache/lab04/venv/bin/python -m streamlit run lab04/25125051_Lab04/01_source_code/route_demo_viewer/app.py --server.headless=true --server.port=8504 --browser.gatherUsageStats=false
```

Commit `5d9b22386ea0c03c7e09be2dbc01c9daaa165b46`. Timestamp `2026-11-06T14:01:53.109800+00:00`. SHA-256 `df8a3c674ce2a4a4722ce90940c5ff6d4f5f112c3fa29f3d039b8ce1bff77a55`.

Caption: terminal image of commands run on the student's own Mac (macOS 27.2, arm64). The environment lines were captured live; the Streamlit startup output is the log recorded at 2026-11-06 13:57 ICT in `.cache/lab04/viewer_server.txt` by the server that served S03–S07 (the agent sandbox used for this refresh cannot open a local port, so the server was not restarted). Rendered with the same terminal renderer as S01, S02 and S08.

## S01_cli_scooter_flood.png

Scenario — CLI scooter flood

Input: OD 366419346 → 14086099584, SCOOTER_AUTO, V3 A*, 2026-11-06 17:30 ICT, Bạch Đằng edge 366419346:12437015526:0, simulated depth 0.30 m

Output: status | model | distance_m | ETA_s | drive_s | signal_s | hazard_s | latency_ms
OK | V3[reference,snapshot] | 812.6 | 222.14 | 141.14 | 81.00 | 0.00 | 941.47
81.0 s expected waiting at 2 signalised junctions.
Optimal for the departure snapshot; in-transit conditions may change.
Excluded Bạch Đằng: estimated depth 0.30 m > SCOOTER_AUTO clearance 0.20 m.
Alternative 1: ETA 260.3s, ΔETA +38.1s, Δdistance +7.3m
Alternative 2: ETA 280.1s, ΔETA +57.9s, Δdistance +237.8m

Command
```text
.cache/lab04/venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --vehicle SCOOTER_AUTO --depart 2026-11-06T17:30:00+07:00 --model V3 --algorithm astar --flood-edge 366419346:12437015526:0 --depth 0.30
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:33.820068+00:00`. SHA-256 `df732eb328a802e115662b1cdda1c5e3037dcaa53fac494942bce64efe95738d`.

## S02_cli_suv_flood.png

Scenario — CLI suv flood

Input: OD 366419346 → 14086099584, SUV, V3 A*, 2026-11-06 17:30 ICT, Bạch Đằng edge 366419346:12437015526:0, simulated depth 0.30 m

Output: status | model | distance_m | ETA_s | drive_s | signal_s | hazard_s | latency_ms
OK | V3[reference,snapshot] | 389.7 | 99.98 | 58.46 | 40.50 | 1.03 | 941.50
40.5 s expected waiting at 1 signalised junctions.
Optimal for the departure snapshot; in-transit conditions may change.

Command
```text
.cache/lab04/venv/bin/python -m smartroute.routing.cli --from 366419346 --to 14086099584 --vehicle SUV --depart 2026-11-06T17:30:00+07:00 --model V3 --algorithm astar --flood-edge 366419346:12437015526:0 --depth 0.30
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:36.458930+00:00`. SHA-256 `8f2e2e2d5f275e6213cb72fecbb38cea14e0190cf684629d60ede4c3ba609b0d`.

## S03_viewer_normal.png

Scenario — normal

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "none", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 98.956310 s, distance 389.708734 m, 19 edges, max depth 0.00 m, independent verifier accepted, warm render 0.035344 s. Detailed API output in viewer_normal.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=normal)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:40.643596+00:00`. SHA-256 `a7ef4503896565fed3f2e225f94537c5c4f1ebd70d31a5929e0e97b33a7e77a8`.

## S04_viewer_flood_scooter.png

Scenario — flood_scooter

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "flood", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 222.143046 s, distance 812.614798 m, 25 edges, max depth 0.00 m, independent verifier accepted, warm render 0.035574 s. Detailed API output in viewer_flood_scooter.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=flood_scooter)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:42.277430+00:00`. SHA-256 `8eb344ca86173fde6285b2c596131712fa8c70046cd1f89349a8c701b340319b`.

## S05_viewer_flood_suv.png

Scenario — flood_suv

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SUV", "model": "V3", "algorithm": "astar", "overlay": "flood", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 99.983616 s, distance 389.708734 m, 19 edges, max depth 0.30 m, independent verifier accepted, warm render 0.065655 s. Detailed API output in viewer_flood_suv.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=flood_suv)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:44.154796+00:00`. SHA-256 `8f90790aca3052aaf8d4f6bd0720bd6db0f8a32c71bec353674c64e73a358ed3`.

## S06_viewer_closure.png

Scenario — closure

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "closure", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 222.143046 s, distance 812.614798 m, 25 edges, max depth 0.00 m, independent verifier accepted, warm render 0.040744 s. Detailed API output in viewer_closure.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=closure)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:45.749977+00:00`. SHA-256 `e713e44542bc9d18c3508a78a00cda14a2425aaccf49c3c4f2ee1f7b8971edb0`.

## S07_viewer_dijkstra_vs_astar.png

Scenario — compare

Input: {"origin": 366419346, "destination": 14086099584, "vehicle": "SCOOTER_AUTO", "model": "V3", "algorithm": "astar", "overlay": "none", "depth_m": 0.3, "depart_at": 1793961000.0}

Output: OK, ETA 98.956310 s, distance 389.708734 m, 19 edges, max depth 0.00 m, independent verifier accepted, warm render 0.042363 s. Detailed API output in viewer_compare.json.

Command
```text
/Users/bao/Documents/ChatGPT/CS252/CS252-Group6/.cache/lab04/venv/bin/python lab04/25125051_Lab04/01_source_code/route_demo_viewer/capture_screenshots.py --url http://127.0.0.1:8504 (opens http://127.0.0.1:8504/?scenario=compare)
```

Commit `3428b4ae23f01fa281e6810c6ff222292606d14e`. Timestamp `2026-11-06T06:57:47.341950+00:00`. SHA-256 `0b6123456b43e3bf8f8c2150cb39472affbfd50fe87d3472831bb642756bc3cb`.

## S08_tests_green.png

Scenario — Routing and viewer verification

Input: Disposable dcabf06 feature checkout with committed R2 reconciliation, frozen graphs/truth/goldens, current viewer tests. Gate overlay and hashes are recorded in r2_gate_provenance.json.

Output: Routing gate output from final_routing_gate.txt
All checks passed!
Success: no issues found in 16 source files
Required test coverage of 92% reached. Total coverage: 92.96%
140 passed, 1 deselected, 47409 warnings in 72.16s (0:01:12)
2 passed, 139 deselected in 24.31s
search.py: 97.0588% (required >=95%)
costs.py: 97.5000% (required >=95%)
verify.py: 95.9459% (required >=95%)
Actual run scope outside allowed paths: []
PASS; elapsed_s=187.45

Viewer tests executed now
..................................                                       [100%]
34 passed in 4.83s


Command
```text
python benchmarks/routing/quality_gate.py --label lab04_final_r2
$ .cache/lab04/venv/bin/python -m pytest lab04/25125051_Lab04/01_source_code/route_demo_viewer/tests -q
```

Commit `7a44f7ccb988dfa3ebd51b02f1196a50eef1e06b`. Timestamp `2026-11-06T08:43:25.457917+00:00`. SHA-256 `6996892b3f6db934e43bb79937f102ad51018c7b616cbcfe9fbda3981940e80e`.

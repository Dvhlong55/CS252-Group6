# Contribution table check (document.tex, beamer.tex), 01/12/2026

Checked against `git log origin/demo_fix` (author per path). Only statements contradicted by the repository were changed.

| Row | Old statement | Evidence | Change |
|---|---|---|---|
| Long | "web application (Streamlit + Folium)" | Streamlit only in `app.py`, `demo_m4_m6.py` (legacy demos). UI is `web/` + `server.py` (HTML5/JS PWA); Long's commits: PWA Add-to-Home-Screen + Render config (6904003), floating action rail UI (c6f3062), AI NL assistant, departure advisor, RSS scanner (a4fddb3) | Rewritten to the web app / PWA / Week 9 features |
| Long | "coordinated 7-corridor Google Maps data collection" | Long added `data/gmaps_ground_truth` README and protocol (2ea3f96); the delivered data is 60 trips, not 7 corridors x 3 slots | "set up the ground-truth repository and data-collection protocol" |
| Long | "Point of No Return simulation" | no commit found attributing it to Long | removed |
| Toan 25125090 | "designed S2/S3 evaluation harnesses" | `benchmarks/routing` (S2/S3 scenarios): 31 commits by ntbaoheyhey, 4 by Risa4224 | removed |
| Toan 25125090 | "Google Maps 3-slot MAPE scripts" | `tests/benchmark/mape_gmaps.py` (441d856) reads gmaps_trips.csv; no 3-slot logic; data is a single window | "Google Maps ETA-comparison (MAPE) script" |
| Toan 25125090 | benchmarks "for departure-time and multi-modal modules" | `departure_time_benchmark.py`, `hub_benchmark.py` (441d856), W10 tables (4d5a084, 8981272, 0ecd61a) | kept, worded as scripts + evidence tables + independent re-runs |
| Toan 25125090 | (missing) | `hf_analyzer` commits (87ffaa1, b37ddd5) are from a separate exercise, not part of this project's report | not added (per author) |

Rows for Bao, Dung, Phuc, Duy, Tran Duc Toan were checked against authorship of the named modules (routing/departures.py, multimodal.py, flood_predictor, query_parser.py, rss_ingestor.py, crowd_consensus, signals, alerts) and left unchanged.
Not verifiable from git (left as written, owners should confirm): "Systematized the 12-module decomposition, 4 data tiers, Pattern Recognition linkage".
The AI-use declaration is not touched; it must be written by each student.

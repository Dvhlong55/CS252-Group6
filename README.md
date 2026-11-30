# CS252 - Computational Thinking | Group 06

> **Course:** CS252 - Computational Thinking (Academic Year 2026 - 2027)  
> **Institution:** Faculty of Information Technology, VNUHCM - University of Science (HCMUS)  
> **Course Instructor:** Nguyen Tuan Nam, Ph.D.  
> **Teaching Assistants:** Mai Anh Tuan, M.Sc. | Ho Tuan Thanh, M.Sc.  

---

## 👥 Team Roster

| No. | Student ID | Full Name | GitHub Username | Primary Role |
| :---: | :---: | :--- | :--- | :--- |
| 1 | **25125024** | **Do Viet Hoang Long** | `@Dvhlong55` | Team Leader / System Architect |
| 2 | **25125041** | **Pham Tien Dung** | `@dogsidtp` | Core Logic / Graph Routing Dev |
| 3 | **25125051** | **Nguyen Thai Bao** | `@ntbaoheyhey` | Algorithmic & Elevation Engine Dev |
| 4 | **25125090** | **Dang Thanh Toan** | `@Risa4224` | Research & Technical Writing Lead |
| 5 | **25125070** | **Le Quang Nguyen Phuc** | `@PureMisery` | NLP & Community Report Extraction Lead |
| 6 | **25125010** | **Pham Trung Duy** | `@PTDuy3107` | QA / Testing & Routing Benchmarking |
| 7 | **25125091** | **Tran Duc Toan** | `@Toan-Tran-lab` | Presenter & UI/Integration Dev |

---

## 🎯 Project Overview

- **Project Title:** Context-Aware Dynamic Routing Assistant Minimizing Real-World Urban Travel Time

### FastAPI web service

Install the backend dependencies with `python -m pip install -r requirements.txt` and start
the integrated web UI and API with `python run_web.py`. Locally the UI opens at
`http://127.0.0.1:8000/`. On Railway, `railway.toml` starts the same launcher on the
platform's `PORT` and checks `/healthz`. Use `/api/v1/health` for routing and forecast status.

Accounts, saved places, and reports use SQLite. For persistence across deployments, set
`SMARTROUTE_DB_PATH` to a file on the service's persistent volume. Keep the existing database
path when upgrading a service that already has one. Mount a new volume separately from the
repository's `data/` directory so the packaged routing graphs remain available.

Rainfall and tide inputs for the Binh Thanh pilot now support **GEE GSMaP / IMERG**
and **local UTide harmonic reconstruction**. The command-line default is GSMaP
with a supplied station model. First configure an Earth Engine project and fit a
model from real water-level observations using the
[setup guide](src/flood_predictor/SATELLITE_TIDE_GUIDE.md). Then run from the repository root:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor --start 2025-10-01 --end 2025-10-07 --gee-project YOUR_PROJECT_ID --tide-model data/flood/models/phu_an.json
```

Phu An station observations and forecasts can also be imported from KTTV Nam Bo PDF bulletins:

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.phu_an --latest --max-bulletins 3 --allow-http
```

See the [module guide](src/flood_predictor/README.md) for joining observed station
data with rainfall. Satellite rainfall is historical observation, so future rain
still requires a forecast provider. A tidal curve is an astronomical model in
the station's declared vertical datum, not a guarantee of actual river level.

The module also provides `calculate_h_water(...)` and `HistoricalWaterEstimator` in
`src/flood_predictor/water_depth.py`. Road elevation is passed in from M2; the baseline
returns separate tidal/rain contributions and marks estimates as uncalibrated.

Address lookup is available via [`src/input_understanding/geocoding.py`](src/input_understanding/README.md).
Use `--address "144 Điện Biên Phủ, Bình Thạnh, TP.HCM"` with the history CLI to resolve
coordinates automatically before downloading weather data.

Area-wide H_water snapshots and an offline road/zone map are available. The default
demo uses synthetic roads and elevations. Pass `--road-source m2` to load the
committed Bình Thạnh road graph, district polygon and estimated FABDEM elevations.
Missing elevations remain unavailable; `--elevation-mode assumed
--assumed-elevation-m <m>` explicitly selects a scenario instead.

```powershell
.venv\Scripts\python.exe -m src.flood_predictor.area --at 2026-02-21T07:00:00+07:00 --gee-project YOUR_PROJECT_ID --tide-model data/flood/models/phu_an.json
```

Use `--rain-source gee-imerg` to select IMERG. See [the area module guide](src/flood_predictor/AREA_GUIDE.md)
for historical and forecast inputs, cache behavior, snapshot lookup, M2 parameters
and benchmarks. Existing Open-Meteo workflows remain available with explicit source
flags documented in the guides.

For a single road, resolve `(latitude, longitude)` to the nearest edge with
[`EdgeLookup`](src/smartroute/routing/edge_lookup.py), then call
[`EdgeTelemetryEstimator.h_telemetry(edge_id, t0)`](src/flood_predictor/telemetry.py).
Configure the road provider and rain/tide sources once when constructing the
estimator. The result is `H_telemetry` in metres at the exact timezone-aware `t0`;
missing inputs return `None`, while a calculated dry edge returns `0.0`.
Use `.estimate(edge_id, t0)` for the depth plus timestamp, graph version and reason
codes. The [area guide](src/flood_predictor/AREA_GUIDE.md) includes Python and CLI
examples (`--edge-id ... --t0 ...`).

---

## 📁 Repository Structure

The repository follows the course reference layered architecture:

```text
CS252-Group6/
├── docs/                           # Documentation, technical reports, and governance
│   ├── reports/                    # Milestone engineering reports (PDF & Markdown)
│   ├── architecture/               # System diagrams, component flows, and representations
│   ├── failure_and_risk/           # Threat models, risk catalogues, and safety guardrails
│   ├── logbooks/                   # Meeting minutes, sprint task allocation, and progress notes
│   └── Team_Contract.md            # Working agreement and operational policies (Ex 2)
│
├── src/                            # System source code
│   ├── smartroute/                 # Core packages: routing, signals, crowd_consensus, hazard_parser, web
│   ├── flood_predictor/            # Hydrology, harmonic tide, future flood forecasting, and safety buffer
│   ├── input_understanding/        # City-wide geocoding, landmark resolution, and query helpers
│   ├── smartroute_integrations/    # Canonical cross-module integration bridges (clearance, signal)
│   └── main.py                     # CLI pipeline entry point
│
├── tests/                          # Testing and empirical evaluation suite
│   ├── benchmark/                  # Curated benchmark datasets and edge-case suites
│   ├── test_suite/                 # Automated unit and integration tests (pytest)
│   └── evaluation_results/         # Quantitative baseline vs. improved results
│
├── presentation/                   # Slide decks for lab checkpoints and final demo
├── .gitignore                      # Python environment ignore configuration
├── requirements.txt                # System dependencies
└── README.md                       # Project overview and orientation

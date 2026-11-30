# Engineering Handoff: SmartRoute City-Wide Expansion (`demo_fix`)

**To:** CS252 Group 06 SmartRoute Team (M5 Flood Predictor & FastAPI Web Developer)  
**From:** Principal Systems & ML Engineering  
**Branch:** `demo_fix`  
**Subject:** Transitioning SmartRoute from Bình Thạnh District-Specific to Full HCMC (All 22 Districts) Scale

---

## 1. Executive Summary

The `demo_fix` branch successfully expands SmartRoute's architectural envelope from a localized Bình Thạnh sandbox to a **city-wide operational footprint covering all 22 districts of Ho Chi Minh City (HCMC)**. 

### Key Architectural Achievements:
* **Preservation of High-Precision Engine:** The core high-precision A* routing engine coupled with the M5 FABDEM elevation and flood depth physics model remains fully intact for Bình Thạnh and any fully loaded district graph.
* **City-Wide Fallback & Geocoding:** Unbounded search, geocoding, reverse-geocoding, and routing are now enabled across the entire HCMC bounding box using a 2-tier geocoder and OSRM fallback.
* **Unified Telemetry & Crowd/RSS Feeds:** Crowd-sourced reports and live RSS feeds are now normalized into `GLOBAL_VERIFIED_REPORTS`, synced to Firebase Realtime Database, and projected onto map flood overlays.
* **Zero UI Disruption:** The web interface (`smartroute_demo.html` + `geocoder_search.js`) natively supports the new capabilities without requiring layout or workflow refactoring.

---

## 2. Summary of Changes Shipped

### A. Geocoding & Search Infrastructure
* **Files:** `src/input_understanding/citywide_geocoder.py`, `tests/test_suite/test_citywide_geocoding.py`
* **Details:** Implements a strict 2-tier HCMC geocoder bound by `HCMC_BBOX = (106.35, 10.35, 107.05, 11.17)`. 
  * *Tier 1:* Google Places API (New) & Geocoding API utilizing `GOOGLE_MAPS_API_KEY`.
  * *Tier 2:* Free Photon + Nominatim fallback featuring token-overlap ranking and an in-memory 10-minute TTL LRU cache.

### B. Core Server & Routing Enhancements
* **File:** `server.py`
* **Details:**
  * Added `GET /api/geocode` and `GET /api/reverse_geocode` (delegating to `osm_reverse.reverse_geocode_coords`).
  * Implemented `_route_osrm_citywide()` fallback triggered when route endpoints reside within HCMC but outside the currently loaded local district graph.
  * Unified crowd reports and live RSS inputs into `GLOBAL_VERIFIED_REPORTS` synced to Firebase RTDB (featuring a 5-minute RSS cache, 30-minute bulletin deduplication, and explicit `source: "rss"|"crowd"` tagging).
  * Added `active_floods(t_now, depart_at)` incorporating real-clock TTL and exponential flood subsiding curves based on departure time.

### C. Frontend & UI Modernization
* **Files:** `build_ui.py` (`smartroute_demo.html`), `web/static/js/geocoder_search.js`
* **Details:**
  * Purged hardcoded `LANDMARKS` and `QUICK_LANDMARKS` dropdown selectors.
  * Integrated a Grab/Google Maps-style debounced autocomplete search box.
  * Added `localStorage`-backed recent locations management (ranked by recency and frequency, capping at top 5–10 entries).
  * Integrated GPS current-location reverse-geocoding, dynamic map flood circle overlays, a live-ticking VN local clock, DB-driven vehicle clearance profiles (eliminating manual cm inputs), and full English/Vietnamese i18n support.

---

## 3. API Contracts (Shared Between `server.py` and FastAPI `run_web.py`)

| Endpoint | Method | Request Parameters / Body | Response Schema |
| :--- | :--- | :--- | :--- |
| `/api/geocode` | `GET` | `q`: string (query) | `[{"display_name": str, "lat": float, "lon": float, "source": str}]` |
| `/api/reverse_geocode` | `GET` | `lat`: float, `lon`: float | `{"display_name": str, "lat": float, "lon": float, "district": str}` |
| `/api/route` | `POST` | `{"origin": [lat, lon], "destination": [lat, lon], "depart_at": timestamp, "clearance_cm": int}` | `{"engine": "astar_offline" \| "osrm_citywide", "distance_m": float, "duration_s": float, "geometry": [[lat, lon], ...], "max_flood_cm": float}` |
| `/api/m5_flood_map` | `GET` | `lat`: float, `lon`: float, `radius_m`: float (default 5000) | `{"center": [lat, lon], "radius_m": float, "nodes": [{"lat": float, "lon": float, "flood_depth_cm": float}]}` |

---

## 4. How to Plug In City-Wide M5 Flood Prediction (Actionable Checklist)

To scale the M5 engine from Bình Thạnh to all 22 HCMC districts without breaking current routing behavior, execute the following integration steps:

### Step 1: Spatial Assets Provisioning
Drop the following city-wide assets into your data directories:
* Area config: `configs/areas/hcmc.json`
* Elevation DEM: `data/elevation/hcmc_fabdem.tif`
* Road graph: `data/graphs/hcmc.graphml.gz` (or structured tiled district graphs).

### Step 2: Update Area Resolvers & Graph Loaders
Update `DEFAULT_AREA_ID` and the area resolution logic in `server.py` and `src/smartroute/web/services.py`:
```python
# Ensure the forecaster and global graph initialize for the full city
forecaster = FutureFloodForecaster.for_area("hcmc")
GRAPH = load_graph_for_area("hcmc")
```
> *Note:* Once routing endpoints resolve inside the loaded `hcmc` graph, `handle_route_api()` will seamlessly switch from `osrm_citywide` to `astar_offline`, applying full M5 per-road flood depth calculations with **zero UI modifications required**.

### Step 3: Multi-Station Tide Calibration
Update `configs/areas/hcmc.json` to handle multi-station tide transfers (e.g., combining Phú An, Nhà Bè, and Cát Lái stations) and zone-specific drainage coefficients ($C_{\text{drain}}$) per district:
```json
{
  "area_id": "hcmc",
  "bounding_box": [106.35, 10.35, 107.05, 11.17],
  "tide_stations": ["phu_an", "nha_be", "cat_lai"],
  "default_drainage_coeff": 0.65
}
```

### Step 4: Unify Geocoder Services
Wire `src/input_understanding/citywide_geocoder.py` directly into the FastAPI application router at `src/smartroute/web/app.py` under `/api/v1/geocode`. This guarantees that both the legacy Tornado/Flask `server.py` and the FastAPI `run_web.py` run against an identical, singleton geocoding layer.

---

## 5. Environment Variables (`.env`)

Configure the following environment variables in your local deployment environment. All variables are optional and include safe operational fallbacks:

```env
# Tier-1 Vietnam Geocoding & Places Provider (recommended)
VIETMAP_API_KEY=<your_vietmap_api_key>

# Optional Google Maps Geocoding & Places Provider
GOOGLE_MAPS_API_KEY=<your_google_maps_api_key>

# Realtime Database Sync for Crowd & RSS Reports
FIREBASE_DB_URL=https://<your-project>-default-rtdb.asia-southeast1.firebasedatabase.app/

# Hugging Face Model Hub Token (for M5 / LLM Intent Parsers if applicable)
HF_TOKEN=<your_hf_token>
```
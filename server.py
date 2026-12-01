"""SmartRoute Integrated Live Server
Serves static frontend + Live backend pipeline connecting:
- M1 & M4 Clearance & Crowd Consensus (Trung Duy)
- M2 Graph & M8 Router (Thai Bao)
- M5 Flood Estimation (Tien Dung)
- M6 LLM Parser & Delta Overlay (Nguyen Phuc)
- M3 Webster Signals & Proximity Alerts (Duc Toan)
- M9 UX/UI & Mobile Demo (Hoang Long)
"""

from __future__ import annotations

import hmac
import json
import math
import os
import posixpath
import re
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit
from urllib.request import Request, urlopen
from typing import Any

# Setup Python paths
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

# Import Trung Duy's M1/M4 modules
from smartroute.crowd_consensus.clearance import (
    DEFAULT_TIER_H_SAFE,
    VehicleDatabase,
    get_vehicle_clearance,
    load_user_vehicle_profile,
    record_unlisted_vehicle,
    save_user_vehicle_profile,
)
from smartroute.crowd_consensus.filter import CrowdConsensusFilter, HazardReport
from flood_predictor.demo_hydrology import (
    HYDROLOGY_BASINS,
    compute_hydrology_snapshot,
    load_demo_drainage_model,
)
try:
    from flood_predictor import (
        DEFAULT_AREA_ID,
        FutureFloodForecaster,
        effective_drainage_capacity_mm_h,
    )
    M5_AVAILABLE = True
except Exception as _m5_exc:
    print(f"[*] Note: M5 FutureFloodForecaster unavailable ({_m5_exc})")
    DEFAULT_AREA_ID = "binh_thanh"
    FutureFloodForecaster = None  # type: ignore[assignment]
    effective_drainage_capacity_mm_h = None  # type: ignore[assignment]
    M5_AVAILABLE = False
# Thai Bao's demo-safe routing chain (stdlib only, always importable)
from smartroute.routing.config import CONFIG
from smartroute.routing.fallback import (
    astar_usable,
    demo_flood_edges, edges_in_zone, fallback_route, intersects_report, passes_zone,
)
from smartroute.routing.types import HazardState, Vehicle, edge_from_string
from smartroute.routing.route_details import terrain_elevations

try:
    from smartroute.db import Database as _AuthDatabase, UserRepository as _AuthUserRepository
    _AUTH_DB_IMPORT_OK = True
except Exception as _auth_db_exc:
    print(f"[*] Note: SQLite Auth DB unavailable ({_auth_db_exc})")
    _AuthDatabase = None  # type: ignore[assignment]
    _AuthUserRepository = None  # type: ignore[assignment]
    _AUTH_DB_IMPORT_OK = False

_AUTH_SESSION_COOKIE = "sr_session"
_AUTH_LOCK = threading.Lock()
_AUTH_USER_REPO: Any = None


def _get_auth_repo() -> Any:
    global _AUTH_USER_REPO
    if _AUTH_USER_REPO is not None:
        return _AUTH_USER_REPO
    if not _AUTH_DB_IMPORT_OK or _AuthDatabase is None or _AuthUserRepository is None:
        return None
    with _AUTH_LOCK:
        if _AUTH_USER_REPO is not None:
            return _AUTH_USER_REPO
        db_env = os.environ.get("SMARTROUTE_DB_PATH", "").strip()
        db_path = Path(db_env) if db_env else (ROOT / "data" / "smartroute.db")
        db_path.parent.mkdir(parents=True, exist_ok=True)
        _AUTH_USER_REPO = _AuthUserRepository(_AuthDatabase(db_path))
        return _AUTH_USER_REPO

# Import Nguyen Phuc's M6 LLM Hazard Parser, Query Parser, RSS Ingestor & Firebase Store
try:
    from smartroute.hazard_parser.llm_extractor import LLMHazardParser
    PARSER = LLMHazardParser()
    print("[*] Nguyen Phuc's LLM Hazard Parser loaded successfully.")
except Exception as e:
    print(f"[*] Note: LLMHazardParser fallback ({e})")
    PARSER = None

try:
    from smartroute.hazard_parser.query_parser import parse_user_query as M6_PARSE_USER_QUERY
    from smartroute.hazard_parser.rss_ingestor import fetch_and_parse_news as M6_FETCH_RSS_NEWS
    from smartroute.hazard_parser.firebase_store import FirebaseHazardStore
    FIREBASE_STORE = FirebaseHazardStore()
    print(f"[*] Nguyen Phuc's M4/M6 Query Parser, RSS Ingestor & Firebase RTDB loaded (configured={FIREBASE_STORE.is_configured}).")
except Exception as e:
    print(f"[*] Note: M4/M6 extras unavailable ({e})")
    M6_PARSE_USER_QUERY = None
    M6_FETCH_RSS_NEWS = None
    FIREBASE_STORE = None

try:
    from input_understanding.citywide_geocoder import (
        HCMC_CENTER as _HCMC_CENTER,
        _in_hcmc as _is_in_hcmc,
        reverse_geocode_hcmc as _vietmap_reverse_geocode,
        search_hcmc_places as _search_hcmc_places,
    )
except Exception as _geo_exc:
    print(f"[*] Note: Citywide geocoder unavailable ({_geo_exc})")
    _HCMC_CENTER = (10.7769, 106.7009)
    _is_in_hcmc = lambda lat, lon: (10.35 <= lat <= 11.17 and 106.35 <= lon <= 107.05)  # noqa: E731
    _vietmap_reverse_geocode = None
    _search_hcmc_places = None

try:
    from smartroute.hazard_parser.osm_reverse import reverse_geocode_coords as _osm_reverse_geocode
except Exception:
    _osm_reverse_geocode = None

# Import Dang Thanh Toan's Lab08 Hugging Face Hazard Sentiment & Intent Analyzer
try:
    from smartroute.hf_analyzer.analyzer import HazardSentimentAnalyzer
    HF_ANALYZER = HazardSentimentAnalyzer()
    print("[*] Hugging Face Hazard Analyzer loaded (token configured:", HF_ANALYZER.client.has_token, ")")
except Exception as e:
    print(f"[*] Note: HazardSentimentAnalyzer unavailable ({e})")
    HF_ANALYZER = None

# Optional router & flood calculation imports
try:
    from smartroute.routing.api import SnapshotOverlay, default_graph, plan_route
    from smartroute.routing.edge_lookup import EdgeLookup
    from smartroute.underpass import extract_from_graph, warnings_for_route

    print("Loading OSMnx graph for Binh Thanh...")
    if os.environ.get("SMARTROUTE_FORCE_FALLBACK") == "1":
        raise RuntimeError("SMARTROUTE_FORCE_FALLBACK=1 (rehearsing OSRM fallback)")
    GRAPH = default_graph()
    print(f"OSMnx Graph loaded: {GRAPH.number_of_nodes()} nodes, {GRAPH.number_of_edges()} edges")
    FLOOD_EDGES = demo_flood_edges(GRAPH)
    # Exercise snapping/search before accepting requests (startup is measured separately).
    _t = time.perf_counter()
    plan_route((10.8016, 106.7115), (10.8048, 106.7176), time.time(), Vehicle.SCOOTER_AUTO,
               graph=GRAPH, k_alternatives=0)
    print(f"A* warm-up done in {time.perf_counter() - _t:.2f} s; {len(FLOOD_EDGES)} demo flood edges")
    ROUTER_AVAILABLE = True
except Exception as e:
    print(f"[*] Note: Live OSMnx router engine not loaded ({e}). Using precomputed route database.")
    GRAPH = None
    ROUTER_AVAILABLE = False

# Load precomputed routes for instant zero-dependency execution
PRECOMP_PATH = ROOT / "data" / "precomputed_routes.json"
PRECOMPUTED: dict[str, dict] = {}
if PRECOMP_PATH.is_file():
    try:
        PRECOMPUTED = json.loads(PRECOMP_PATH.read_text(encoding="utf-8"))
    except Exception:
        PRECOMPUTED = {}


@lru_cache(maxsize=512)
def translate_via_google(text: str, source: str = "vi", target: str = "en") -> tuple[str, str]:
    """Translate text using Google Cloud Translation API v2 (if key set) or Google Translate gtx endpoint."""
    clean = (text or "").strip()
    if not clean or source == target:
        return text, "identity"

    api_key = os.environ.get("GOOGLE_TRANSLATE_API_KEY", "").strip()
    if api_key:
        try:
            payload = json.dumps({"q": clean, "source": source, "target": target, "format": "text"}).encode("utf-8")
            req = Request(
                f"https://translation.googleapis.com/language/translate/v2?key={quote(api_key)}",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                translated = data["data"]["translations"][0]["translatedText"]
                return translated, "google_translate_v2"
        except Exception:
            pass

    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl={quote(source)}&tl={quote(target)}&dt=t&q={quote(clean)}"
        )
        req = Request(url, headers={"User-Agent": "SmartRoute/1.0"})
        with urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            translated = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0])
            if translated:
                return translated, "google_translate_gtx"
    except Exception:
        pass

    return text, "fallback_identity"

LANDMARKS = {
    "hang_xanh": (10.8016, 106.7115),
    "ba_chieu": (10.8005, 106.6974),
    "hutech": (10.8021, 106.7145),
    "ftu2": (10.8048, 106.7176),
    "landmark81": (10.7950, 106.7218),
    "ung_van_khiem": (10.8080, 106.7180),
    "bx_mien_dong": (10.8143, 106.7117),
    "binh_trieu": (10.8183, 106.7134),
    "thanh_da": (10.8297, 106.7360),
    "seg_0": (10.79901, 106.72367),
    "seg_1": (10.80695, 106.71893),
    "seg_2": (10.80993, 106.71262),
    "seg_3": (10.80108, 106.71516),
    "seg_4": (10.80757, 106.71635),
    "seg_5": (10.81118, 106.71827),
    "seg_6": (10.78895, 106.7208),
    "seg_7": (10.80631, 106.71405),
    "seg_8": (10.80682, 106.71156),
    "seg_9": (10.81461, 106.71804),
    "seg_10": (10.82258, 106.73072),
    "seg_11": (10.83307, 106.74372),
    "seg_12": (10.79222, 106.70673),
    "seg_13": (10.80181, 106.71125),
    "seg_14": (10.81398, 106.7169),
    "seg_15": (10.78985, 106.69707),
    "seg_16": (10.79907, 106.71929),
    "seg_17": (10.80164, 106.71197),
    "seg_18": (10.78444, 106.70804),
    "seg_19": (10.7897, 106.71195),
    "seg_20": (10.79907, 106.72406),
    "seg_21": (10.80146, 106.70929),
    "seg_22": (10.81058, 106.70918),
    "seg_23": (10.81733, 106.71317),
    "seg_24": (10.80263, 106.69864),
    "seg_25": (10.80314, 106.69953),
    "seg_26": (10.80392, 106.7016),
    "seg_27": (10.80993, 106.71262),
    "seg_28": (10.81874, 106.70465),
    "seg_29": (10.82391, 106.70167),
    "seg_30": (10.80276, 106.69502),
    "seg_31": (10.81666, 106.69787),
    "seg_32": (10.82523, 106.70668),
    "seg_33": (10.8063, 106.69708),
    "seg_34": (10.81664, 106.69526),
    "seg_35": (10.82459, 106.69106),
    "seg_36": (10.80274, 106.69857),
    "seg_37": (10.81159, 106.69078),
    "seg_38": (10.82005, 106.68989),
    "seg_39": (10.81509, 106.68168),
    "seg_40": (10.8207, 106.69543),
    "seg_41": (10.82429, 106.70694),
    "seg_42": (10.78742, 106.71782),
    "seg_43": (10.79143, 106.7144),
    "seg_44": (10.79337, 106.70934),
    "seg_45": (10.80661, 106.69852),
    "seg_46": (10.80763, 106.70153),
    "seg_47": (10.80835, 106.70928),
    "seg_48": (10.80241, 106.69799),
    "seg_49": (10.80331, 106.6909),
    "seg_50": (10.80403, 106.68577),
    "seg_51": (10.80311, 106.69238),
    "seg_52": (10.80851, 106.68767),
    "seg_53": (10.81086, 106.68244),
    "seg_54": (10.80381, 106.68694),
    "seg_55": (10.80918, 106.68901),
    "seg_56": (10.81504, 106.69521),
    "seg_57": (10.7959, 106.69371),
    "seg_58": (10.79917, 106.69354),
    "seg_59": (10.80308, 106.69333),
    "seg_60": (10.81047, 106.71061),
    "seg_61": (10.81125, 106.70039),
    "seg_62": (10.81161, 106.69767),
    "seg_63": (10.80307, 106.71992),
    "seg_64": (10.80425, 106.71643),
    "seg_65": (10.80463, 106.71432),
    "seg_66": (10.80955, 106.71219),
    "seg_67": (10.81257, 106.71258),
    "seg_68": (10.8165, 106.71307),
    "seg_69": (10.78802, 106.71091),
    "seg_70": (10.79396, 106.69929),
    "seg_71": (10.79616, 106.69088),
    "seg_72": (10.82523, 106.70668),
    "seg_73": (10.83038, 106.70562),
    "seg_74": (10.8366, 106.70158),
}

GLOBAL_FILTER = CrowdConsensusFilter(quorum_count=2, max_distance_m=50.0, max_time_window_s=300.0)
GLOBAL_PENDING_REPORTS: list[HazardReport] = []
GLOBAL_VERIFIED_REPORTS: list[HazardReport] = []
REPORT_LOCK = threading.Lock()
REPORT_RADIUS_M = 80.0  # the disk shown for a community report on the map

# Hydrate verified crowd reports from Firebase RTDB on startup (if configured)
if FIREBASE_STORE is not None and FIREBASE_STORE.is_configured:
    try:
        _fb_res = FIREBASE_STORE.load_active_hazards()
        for _rec in (_fb_res.get("hazards", []) if isinstance(_fb_res, dict) else []):
            _lat = _rec.get("lat")
            _lon = _rec.get("lon")
            if _lat is None or _lon is None:
                continue
            GLOBAL_VERIFIED_REPORTS.append(
                HazardReport(
                    street=str(_rec.get("street", "Unknown")),
                    depth_m=float(_rec.get("depth_m", 0.30)),
                    severity=str(_rec.get("severity", "medium")),
                    timestamp=float(_rec.get("timestamp", time.time())),
                    latitude=float(_lat),
                    longitude=float(_lon),
                    confidence=float(_rec.get("confidence", 0.85)),
                    is_official_bulletin=(str(_rec.get("source", "")).lower() == "rss"),
                    verified=True,
                    hazard_type=str(_rec.get("hazard_type", "FLOOD")).upper(),
                    reporter_id=str(_rec.get("reporter_id", "firebase_sync")),
                )
            )
        if GLOBAL_VERIFIED_REPORTS:
            print(f"[*] Hydrated {len(GLOBAL_VERIFIED_REPORTS)} active hazard(s) from Firebase RTDB.")
    except Exception as _fb_exc:
        print(f"[*] Note: Firebase RTDB startup hydration skipped ({_fb_exc})")


def ingest_report(report):
    with REPORT_LOCK:
        now = report.timestamp
        GLOBAL_PENDING_REPORTS[:] = [
            r for r in GLOBAL_PENDING_REPORTS if now - r.timestamp <= GLOBAL_FILTER.max_time_window_s
        ]
        GLOBAL_VERIFIED_REPORTS[:] = [
            r for r in GLOBAL_VERIFIED_REPORTS if now - r.timestamp < CONFIG["overlay"]["ttl_s"]
        ]
        committed, updated = GLOBAL_FILTER.ingest_report(report, GLOBAL_PENDING_REPORTS, GLOBAL_VERIFIED_REPORTS)
        if committed and FIREBASE_STORE is not None and FIREBASE_STORE.is_configured:
            try:
                FIREBASE_STORE.save_hazard({
                    "street": report.street,
                    "source": "rss" if report.is_official_bulletin else "crowd",
                    "reporter_id": report.reporter_id or "crowd",
                    "lat": report.latitude,
                    "lon": report.longitude,
                    "hazard_type": report.hazard_type,
                    "depth_m": report.depth_m,
                    "severity": report.severity,
                    "timestamp": report.timestamp,
                    "confidence": report.confidence,
                })
            except Exception as _fb_save_exc:
                print(f"[*] Note: Firebase RTDB save skipped ({_fb_save_exc})")
        return committed, updated, len(GLOBAL_PENDING_REPORTS), len(GLOBAL_VERIFIED_REPORTS)


def active_floods(now, at=None):
    """One consistent snapshot for search, verification and fallback.

    `now` is the real clock: a report older than its TTL no longer exists.
    `at` is the departure instant being evaluated (defaults to `now`): the report
    must already have been filed by then, and it subsides with age at that instant.
    """
    at = now if at is None else at
    with REPORT_LOCK:
        reports = tuple(GLOBAL_VERIFIED_REPORTS)
    depths = {}
    for report in reports:
        if report.hazard_type != "FLOOD" or not 0.0 <= now - report.timestamp < CONFIG["overlay"]["ttl_s"]:
            continue
        age = at - report.timestamp
        # Grace window: the departure picker has minute granularity and is not refreshed
        # after page load, so a report filed up to 15 min after the chosen departure is
        # still treated as present (anything earlier is hidden: it did not exist yet).
        if -900.0 <= age < 0.0:
            age = 0.0
        if not 0.0 <= age < CONFIG["overlay"]["ttl_s"]:
            continue
        point = (report.latitude, report.longitude)
        if (None in point or not -90 <= point[0] <= 90 or not -180 <= point[1] <= 180
                or not math.isfinite(report.depth_m) or report.depth_m <= 0):
            continue
        depth = report.depth_m * math.exp(-CONFIG["overlay"]["decay_per_min"] * age / 60)
        depths[point] = max(depths.get(point, 0.0), depth)
    return depths


@lru_cache(maxsize=1)
def flood_edge_index(graph):
    return EdgeLookup(graph, graph_version="demo-runtime")


@lru_cache(maxsize=256)
def report_edges(graph, lat, lon):
    # The index uses WGS84. Refine its padded candidates with the very same
    # spherical segment/disk test used for the drawn route and standalone HTML.
    ids = flood_edge_index(graph).within_radius(lat, lon, REPORT_RADIUS_M * 1.01)
    hits = []
    for edge_id in ids:
        u, v, k = edge_from_string(edge_id)
        geom = graph.edges[u, v, k].get("geometry")
        coords = ([(y, x) for x, y in geom.coords] if geom is not None else
                  [(graph.nodes[n]["y"], graph.nodes[n]["x"]) for n in (u, v)])
        if intersects_report(coords, lat, lon, REPORT_RADIUS_M):
            hits.append((u, v, k))
    return tuple(hits)


@lru_cache(maxsize=1)
def basin_edges(graph):
    return {b["id"]: edges_in_zone(graph, b["lat"], b["lon"], b["radius_m"]) for b in HYDROLOGY_BASINS[1:]}


@lru_cache(maxsize=1)
def underpasses(graph):
    return extract_from_graph(graph)


VN_TZ = timezone(timedelta(hours=7))
_M5_LOCK = threading.Lock()
_M5_BASE_FORECASTER: Any = None
_M5_LIVE_FORECASTER: Any = None
_M5_LIVE_LAST_CHECK: float = 0.0
_M5_BASE_TRIED = False
_M5_BASE_ERROR: str | None = None
_M5_SPATIAL_CACHE: dict[int, dict[str, Any]] = {}


def _get_m5_base_forecaster(area_id: str = DEFAULT_AREA_ID) -> Any:
    """Lazily compile & cache the M5 FutureFloodForecaster (21,928 edges + UTide tide)."""
    global _M5_BASE_FORECASTER, _M5_BASE_TRIED, _M5_BASE_ERROR
    if not M5_AVAILABLE or FutureFloodForecaster is None:
        return None
    if _M5_BASE_FORECASTER is not None and _M5_BASE_FORECASTER.area_id == area_id:
        return _M5_BASE_FORECASTER
    with _M5_LOCK:
        if _M5_BASE_FORECASTER is not None and _M5_BASE_FORECASTER.area_id == area_id:
            return _M5_BASE_FORECASTER
        if _M5_BASE_TRIED and area_id == DEFAULT_AREA_ID:
            return None
        if area_id == DEFAULT_AREA_ID:
            _M5_BASE_TRIED = True
        try:
            t0 = time.perf_counter()
            anchor = datetime(2026, 11, 21, 10, 0, tzinfo=VN_TZ)
            seed_series = {anchor + timedelta(hours=h): 0.0 for h in range(-3, 8)}
            fc = FutureFloodForecaster.for_area(
                area_id=area_id,
                as_of=anchor,
                rain_series=seed_series,
                preload_area=True,
                enforce_as_of_not_future=False,
            )
            if area_id == DEFAULT_AREA_ID:
                _M5_BASE_FORECASTER = fc
            print(
                f"[*] M5 FutureFloodForecaster ready ({area_id}, {len(fc.edge_ids)} edges) "
                f"in {time.perf_counter() - t0:.2f} s"
            )
            return fc
        except Exception as exc:
            _M5_BASE_ERROR = str(exc)
            print(f"[*] Note: M5 FutureFloodForecaster init skipped ({exc})")
            return None


def _get_m5_live_forecaster(
    area_id: str = DEFAULT_AREA_ID,
    *,
    force_refresh: bool = False,
    cache_ttl_minutes: float = 30.0,
) -> tuple[Any, str | None]:
    """Return a cached Open-Meteo live forecaster sharing the compiled 21,928-edge store (<1 ms hit)."""
    global _M5_LIVE_FORECASTER, _M5_LIVE_LAST_CHECK
    base = _get_m5_base_forecaster(area_id)
    if base is None:
        return None, _M5_BASE_ERROR or "Base M5 forecaster unavailable"
    with _M5_LOCK:
        now_mono = time.perf_counter()
        if (
            not force_refresh
            and _M5_LIVE_FORECASTER is not None
            and _M5_LIVE_FORECASTER.area_id == area_id
            and (now_mono - _M5_LIVE_LAST_CHECK) < min(300.0, cache_ttl_minutes * 60.0)
        ):
            return _M5_LIVE_FORECASTER, None
        try:
            # Always refresh into a fresh forecaster instance before swapping so concurrent
            # readers never observe a half-mutated _M5_LIVE_FORECASTER.
            live_fc = base.for_live_rain_refresh()
            live_fc.refresh_rain_forecast(
                provider="open-meteo",
                cache_ttl_minutes=cache_ttl_minutes,
                force_refresh=force_refresh,
                allow_stale_fallback=True,
            )
            if area_id == DEFAULT_AREA_ID:
                _M5_LIVE_FORECASTER = live_fc
                _M5_LIVE_LAST_CHECK = now_mono
            return live_fc, None
        except Exception as exc:
            return None, str(exc)


def _weather_forecast_meta(
    fc: Any,
    query_dt_utc: datetime,
    *,
    mode: str,
    fallback_reason: str | None = None,
) -> dict[str, Any]:
    forcing = fc._forcing.forcing_at(query_dt_utc)
    capture = fc.last_rain_capture
    eff_c_drain = None
    if effective_drainage_capacity_mm_h is not None:
        defaults = fc._config.get("defaults", {})
        base_c = float(defaults.get("drainage_capacity_mm_h", 27.5))
        offset_m = float(defaults.get("tide_to_road_offset_m", 0.89))
        eff_c_drain = round(
            effective_drainage_capacity_mm_h(
                base_drainage_mm_h=base_c,
                tide_level_m=forcing.tide_level_m,
                rainfall_mm=forcing.rainfall_mm,
                duration_hours=fc.rain_window_hours,
                basin_connected=True,
                drainage_model=fc._store.drainage_model,
                road_elevation_m=2.0,
                tide_to_road_offset_m=offset_m,
            ),
            2,
        )
    return {
        "mode": mode,
        "provider": capture.provider if capture is not None else "scenario",
        "model_status": fc.model_status,
        "as_of_utc": fc.as_of.isoformat(),
        "valid_at_utc": query_dt_utc.isoformat(),
        "lead_hours": round(float(forcing.lead_hours), 3),
        "within_horizon": bool(forcing.within_horizon),
        "stale": bool(forcing.stale),
        "tide_level_m": round(float(forcing.tide_level_m), 3) if forcing.tide_level_m is not None else None,
        "tide_method": forcing.tide_method,
        "rainfall_1h_mm": round(float(forcing.rainfall_mm), 2) if forcing.rainfall_mm is not None else None,
        "effective_drainage_mm_h": eff_c_drain,
        "capture_file": capture.path.name if capture is not None else None,
        "capture_available_at_utc": capture.available_at.isoformat() if capture is not None else None,
        "cache_hit": bool(capture.cache_hit) if capture is not None else None,
        "fallback_used": bool(capture.fallback_used) if capture is not None else None,
        "fallback_reason": fallback_reason or (capture.error if capture is not None else None),
    }


def resolve_m5_forecaster_with_meta(
    eval_dt: datetime,
    *,
    baseline_rain_mm_h: float = 0.0,
    rain_surge_mm_h: float = 0.0,
    surge_pre_minutes: float = 0.0,
    surge_duration_minutes: float = 120.0,
    rain_series: dict[datetime, float] | None = None,
    live_mode: str = "auto",
    force_refresh: bool = False,
    area_id: str = DEFAULT_AREA_ID,
) -> tuple[Any, datetime, dict[str, Any] | None]:
    """Resolve M5 forecaster (auto-using live Open-Meteo when within 0..6h of now) + proof metadata."""
    base = _get_m5_base_forecaster(area_id)
    dt_utc = eval_dt.astimezone(timezone.utc) if eval_dt.tzinfo else eval_dt.replace(tzinfo=VN_TZ).astimezone(timezone.utc)
    if base is None:
        return None, dt_utc, None

    now_utc = datetime.now(timezone.utc)
    delta_s = (dt_utc - now_utc).total_seconds()
    in_live_window = -900.0 <= delta_s <= float(base.max_lead_hours) * 3600.0
    fallback_reason: str | None = None

    if live_mode == "live" or (live_mode == "auto" and in_live_window):
        live_fc, live_err = _get_m5_live_forecaster(area_id, force_refresh=force_refresh)
        if live_fc is not None:
            min_valid = live_fc.as_of - timedelta(minutes=15)
            max_valid = live_fc.as_of + timedelta(hours=live_fc.max_lead_hours)
            if min_valid <= dt_utc <= max_valid:
                query_dt = max(dt_utc, live_fc.as_of)
                fc = live_fc
                mode = "live_open_meteo"
                if rain_surge_mm_h > 0.0:
                    fc = live_fc.with_rain_surge(
                        intensity_mm_h=float(rain_surge_mm_h),
                        start=query_dt - timedelta(minutes=max(0.0, float(surge_pre_minutes))),
                        duration_minutes=max(1.0, float(surge_duration_minutes)),
                        as_of=query_dt,
                    )
                    fc._last_rain_capture = live_fc.last_rain_capture
                    mode = "live_open_meteo_with_surge"
                meta = _weather_forecast_meta(fc, query_dt, mode=mode)
                return fc, query_dt, meta
            fallback_reason = "outside_live_6h_horizon"
        else:
            fallback_reason = live_err or "live_fetch_unavailable"
    elif live_mode == "auto":
        fallback_reason = "outside_live_6h_horizon"

    if rain_series is not None:
        series = rain_series
    else:
        base_mm = max(0.0, float(baseline_rain_mm_h))
        series = {dt_utc + timedelta(hours=h): base_mm for h in range(-3, 8)}

    fc = base.with_rain_series(series, as_of=dt_utc, apply_rain_bias=False)
    mode = "scenario"
    if rain_surge_mm_h > 0.0:
        fc = fc.with_rain_surge(
            intensity_mm_h=float(rain_surge_mm_h),
            start=dt_utc - timedelta(minutes=max(0.0, float(surge_pre_minutes))),
            duration_minutes=max(1.0, float(surge_duration_minutes)),
            baseline_mm_h=max(0.0, float(baseline_rain_mm_h)),
            as_of=dt_utc,
        )
        mode = "scenario_with_surge"
    meta = _weather_forecast_meta(fc, dt_utc, mode=mode, fallback_reason=fallback_reason)
    return fc, dt_utc, meta


def get_m5_forecaster_for(
    eval_dt: datetime,
    *,
    baseline_rain_mm_h: float = 0.0,
    rain_surge_mm_h: float = 0.0,
    surge_pre_minutes: float = 0.0,
    surge_duration_minutes: float = 120.0,
    rain_series: dict[datetime, float] | None = None,
    use_live_rain: bool = False,
    area_id: str = DEFAULT_AREA_ID,
) -> Any:
    """Backward-compatible wrapper returning the resolved M5 FutureFloodForecaster."""
    fc, _, _ = resolve_m5_forecaster_with_meta(
        eval_dt,
        baseline_rain_mm_h=baseline_rain_mm_h,
        rain_surge_mm_h=rain_surge_mm_h,
        surge_pre_minutes=surge_pre_minutes,
        surge_duration_minutes=surge_duration_minutes,
        rain_series=rain_series,
        live_mode="live" if use_live_rain else "scenario",
        area_id=area_id,
    )
    return fc


def _simplify_polyline(coords: list[list[float]], max_pts: int = 8) -> list[list[float]]:
    if len(coords) <= max_pts:
        return coords
    step = (len(coords) - 1) / float(max_pts - 1)
    return [coords[int(round(i * step))] for i in range(max_pts)]


def _get_m5_edge_spatial_index(fc: Any, graph: Any) -> dict[str, Any]:
    """Build once and cache NumPy midpoint arrays, names, and simplified polylines for all 21,928 edges."""
    cache_key = id(graph)
    cached = _M5_SPATIAL_CACHE.get(cache_key)
    if cached is not None:
        return cached
    with _M5_LOCK:
        cached = _M5_SPATIAL_CACHE.get(cache_key)
        if cached is not None:
            return cached
        import numpy as np

        fc._store.ensure_full_area_compiled()
        if not fc._store._vec_ready:
            fc._store._prepare_vectorized(fc._forcing.forcing_at(fc.as_of).tide_datums)
        edge_ids = fc._store.edge_ids
        edge_tuples = fc._store._vec_edge_tuples
        n = len(edge_ids)
        mid_lat = np.full(n, np.nan, dtype=np.float64)
        mid_lon = np.full(n, np.nan, dtype=np.float64)
        lengths_m = np.zeros(n, dtype=np.float64)
        elevs_m = np.full(n, np.nan, dtype=np.float64)
        in_graph = np.zeros(n, dtype=np.bool_)
        names: list[str] = [""] * n
        coords_list: list[list[list[float]]] = [[] for _ in range(n)]

        for idx in range(n):
            et = edge_tuples[idx]
            compiled = fc._store._compiled_by_id.get(edge_ids[idx])
            if compiled is not None and compiled.road_elevation_m is not None:
                elevs_m[idx] = float(compiled.road_elevation_m)
            if et is None or et not in graph.edges:
                continue
            u, v, k = et
            data = graph.edges[u, v, k]
            geom = data.get("geometry")
            if geom is not None:
                pts = [[round(float(y), 5), round(float(x), 5)] for x, y in geom.coords]
            else:
                pts = [
                    [round(float(graph.nodes[u]["y"]), 5), round(float(graph.nodes[u]["x"]), 5)],
                    [round(float(graph.nodes[v]["y"]), 5), round(float(graph.nodes[v]["x"]), 5)],
                ]
            if len(pts) < 2:
                continue
            mid = pts[len(pts) // 2]
            mid_lat[idx] = mid[0]
            mid_lon[idx] = mid[1]
            lengths_m[idx] = float(data.get("length") or (compiled.total_length_m if compiled else 0.0))
            raw_name = data.get("name") or (compiled.name if compiled else None)
            if isinstance(raw_name, list):
                cleaned = [str(x).strip() for x in raw_name if str(x).strip()]
                street = " / ".join(dict.fromkeys(cleaned))
            elif raw_name:
                street = str(raw_name).strip()
            else:
                street = ""
            names[idx] = street
            coords_list[idx] = _simplify_polyline(pts, max_pts=8)
            in_graph[idx] = True

        built = {
            "edge_ids": edge_ids,
            "mid_lat": mid_lat,
            "mid_lon": mid_lon,
            "lengths_m": lengths_m,
            "elevs_m": elevs_m,
            "in_graph": in_graph,
            "names": names,
            "coords": coords_list,
        }
        _M5_SPATIAL_CACHE[cache_key] = built
        return built


def _flood_severity_band(depth_cm: float) -> str:
    if depth_cm >= 40.0:
        return "SEVERE"
    if depth_cm >= 20.0:
        return "DEEP"
    if depth_cm >= 10.0:
        return "MODERATE"
    if depth_cm >= 1.0:
        return "SHALLOW"
    return "DRY"


def _advisor_arrival_phrase(time_saved_min: float) -> str:
    """Compare the recommended slot's arrival with leaving now (QĐ17 advisor text).

    Only claim "earlier" when it really is: a tie (rounds to 0.0 min) says so, and a
    later arrival (chosen because leaving now has no safe route) gets no comparison.
    """
    if time_saved_min > 0.0:
        return f" đến nơi sớm hơn {time_saved_min} phút so với đi ngay"
    if time_saved_min == 0.0:
        return " đến nơi cùng lúc với đi ngay"
    return ""


def _now_vn_date_time() -> tuple[str, str]:
    now = datetime.fromtimestamp(time.time(), VN_TZ)
    return now.strftime("%Y-%m-%d"), now.strftime("%H:%M")


def _parse_local_datetime(date_str: str, time_str: str, default_clock: str | None = None) -> tuple[datetime, str, str]:
    now_date, now_clock = _now_vn_date_time()
    eff_date = (date_str or "").strip() or now_date
    day = datetime.strptime(eff_date, "%Y-%m-%d").date()
    clock = (time_str or "").strip() or (default_clock or now_clock)
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", clock):
        raise ValueError("Giờ khởi hành phải có dạng HH:MM.")
    h, m = map(int, clock.split(":"))
    dt = datetime(day.year, day.month, day.day, h, m, tzinfo=VN_TZ)
    return dt, eff_date, f"{h:02d}:{m:02d}"


def _edge_coords_latlon(graph: Any, edge_id: str) -> list[list[float]] | None:
    if graph is None or not hasattr(graph, "edges") or not hasattr(graph, "nodes"):
        return None
    try:
        u, v, k = edge_from_string(edge_id)
        if (u, v, k) not in graph.edges:
            return None
        geom = graph.edges[u, v, k].get("geometry")
        if geom is not None:
            return [[round(float(y), 6), round(float(x), 6)] for x, y in geom.coords]
        return [
            [round(float(graph.nodes[u]["y"]), 6), round(float(graph.nodes[u]["x"]), 6)],
            [round(float(graph.nodes[v]["y"]), 6), round(float(graph.nodes[v]["x"]), 6)],
        ]
    except Exception:
        return None


def _edge_midpoint_latlon(graph: Any, edge_id: str | None) -> list[float] | None:
    if not edge_id:
        return None
    coords = _edge_coords_latlon(graph, edge_id)
    if not coords:
        return None
    return coords[len(coords) // 2]


def _node_latlon(graph: Any, node_id: int | None) -> list[float] | None:
    if node_id is None or graph is None or not hasattr(graph, "nodes"):
        return None
    if node_id in graph.nodes:
        node = graph.nodes[node_id]
        return [round(float(node["y"]), 6), round(float(node["x"]), 6)]
    return None


def _assessment_to_payload(assessment: Any, graph: Any, *, include_edges: bool = False) -> dict[str, Any]:
    raw = assessment.to_dict()
    max_dh_dt_mps = raw.get("max_dh_dt_mps")
    max_dh_dt_cm_min = (
        round(float(max_dh_dt_mps) * 6000.0, 3)
        if isinstance(max_dh_dt_mps, (int, float)) and math.isfinite(max_dh_dt_mps)
        else None
    )
    escape_branches = []
    for eid in raw.get("escape_edge_ids", ()):
        pts = _edge_coords_latlon(graph, eid)
        if pts:
            escape_branches.append({"edge_id": eid, "coords": pts})

    payload: dict[str, Any] = {
        "area_id": raw["area_id"],
        "graph_version": raw["graph_version"],
        "evaluated_at_utc": raw["evaluated_at_utc"],
        "as_of": raw["as_of"],
        "h_safe_m": raw["h_safe_m"],
        "alert_level": raw["alert_level"],
        "point_of_no_return": raw["point_of_no_return"],
        "reroute_suggested": raw["reroute_suggested"],
        "threat_status": raw["threat_status"],
        "first_threat_edge_index": raw["first_threat_edge_index"],
        "first_threat_edge_id": raw["first_threat_edge_id"],
        "first_threat": raw["first_threat"],
        "distance_to_threat_m": round(raw["distance_to_threat_m"], 1) if raw["distance_to_threat_m"] is not None else None,
        "time_to_threat_s": round(raw["time_to_threat_s"], 1) if raw["time_to_threat_s"] is not None else None,
        "last_safe_edge_id": raw["last_safe_edge_id"],
        "decision_node_id": raw["decision_node_id"],
        "distance_to_decision_node_m": round(raw["distance_to_decision_node_m"], 1) if raw["distance_to_decision_node_m"] is not None else None,
        "decision_window_s": round(raw["decision_window_s"], 1) if raw["decision_window_s"] is not None else None,
        "escape_edge_ids": raw["escape_edge_ids"],
        "escape_branches": escape_branches,
        "threat_point": _edge_midpoint_latlon(graph, raw["first_threat_edge_id"]),
        "decision_point": _node_latlon(graph, raw["decision_node_id"]),
        "min_safety_buffer_s": round(raw["min_safety_buffer_s"], 1) if raw["min_safety_buffer_s"] is not None else None,
        "max_dh_dt_mps": max_dh_dt_mps,
        "max_dh_dt_cm_per_min": max_dh_dt_cm_min,
        "evaluated_edge_count": len(raw.get("edge_assessments", ())),
        "no_data_edge_count": len(raw.get("no_data_edge_ids", ())),
        "message_vi": raw["message_vi"],
        "model_status": raw["model_status"],
    }
    if include_edges:
        payload["no_data_edge_ids"] = raw["no_data_edge_ids"]
        payload["edge_assessments"] = raw["edge_assessments"]
    return payload


def _merge_m5_depths_into(
    fc: Any,
    eval_dt: datetime,
    depths: dict[tuple[int, int, int], float],
    graph: Any,
    *,
    min_depth_m: float = 0.01,
) -> int:
    """Evaluate vectorized M5 depths for all graph edges at ``eval_dt`` and fuse into ``depths``."""
    if fc is None or graph is None or not hasattr(graph, "edges"):
        return 0
    dt_utc = eval_dt.astimezone(timezone.utc) if eval_dt.tzinfo else eval_dt.replace(tzinfo=VN_TZ).astimezone(timezone.utc)
    arr_depths, valid_mask = fc.depth_arrays_at(dt_utc)
    wet_added = 0
    edge_tuples = fc._store._vec_edge_tuples
    for idx in range(len(arr_depths)):
        if not valid_mask[idx]:
            continue
        h_val = float(arr_depths[idx])
        if h_val < min_depth_m:
            continue
        edge_tuple = edge_tuples[idx]
        if edge_tuple is not None and edge_tuple in graph.edges:
            if h_val > depths.get(edge_tuple, 0.0):
                depths[edge_tuple] = h_val
            wet_added += 1
    return wet_added


def _parse_any_payload(raw_payload: str) -> dict[str, Any]:
    stripped = (raw_payload or "").strip()
    if stripped.startswith("{"):
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    qs = parse_qs(raw_payload, keep_blank_values=True)
    return {k: v[0] if len(v) == 1 else v for k, v in qs.items()}


def _route_osrm_citywide(
    orig_coord: tuple[float, float],
    dest_coord: tuple[float, float],
    vehicle_enum: Any,
    clearance: float,
    depth_on_route: Any,
    want_alt: bool,
    snapshot: dict[str, Any],
    flood_depth: float,
    veh_prof: Any,
    started: float,
) -> dict[str, Any] | None:
    """City-wide HCMC OSRM routing fallback when endpoints fall outside the loaded district graph."""
    try:
        o_lat, o_lon = orig_coord
        d_lat, d_lon = dest_coord
        url = (
            f"https://router.project-osrm.org/route/v1/driving/"
            f"{o_lon:.6f},{o_lat:.6f};{d_lon:.6f},{d_lat:.6f}"
            f"?overview=full&geometries=geojson&alternatives={'true' if want_alt else 'false'}"
        )
        req = Request(url, headers={"User-Agent": "CS252-Group6-SmartRoute/1.0"})
        with urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        routes = payload.get("routes") or []
        if not routes:
            return None
        speed_scale = 1.15 if str(getattr(vehicle_enum, "value", vehicle_enum)) in ("SCOOTER_AUTO", "MOTORBIKE_MANUAL") else 1.35

        def _fmt(r: dict[str, Any]) -> dict[str, Any]:
            coords = [[pt[1], pt[0]] for pt in r["geometry"]["coordinates"]]
            dist_m = round(float(r.get("distance", 0.0)), 1)
            dur_s = round(float(r.get("duration", 0.0)) * speed_scale, 1)
            rep_d = float(depth_on_route(coords))
            return {
                "coords": coords,
                "distance_m": dist_m,
                "total_time_s": dur_s,
                "eta_minutes": max(1, int(dur_s / 60 + 0.5)) if dist_m > 0 else 0,
                "edges": [],
                "arrival_times": [],
                "reported_depth_m": rep_d,
                "blocked": rep_d >= clearance,
                "details": {
                    "edge_count": len(coords),
                    "terrain_edges": 0,
                    "terrain_min_m": None,
                    "terrain_max_m": None,
                    "signal_count": 0,
                    "signal_s": 0.0,
                    "water_delay_s": 0.0,
                    "max_depth_cm": round(rep_d * 100.0, 1),
                    "underpasses": [],
                },
            }

        formatted = [_fmt(r) for r in routes]
        safe_routes = [r for r in formatted if not r["blocked"]]
        if not safe_routes:
            blocked_best = formatted[0]
            return {
                **snapshot,
                "coords": [],
                "distance_m": 0.0,
                "total_time_s": None,
                "eta_minutes": None,
                "edges": [],
                "arrival_times": [],
                "details": blocked_best["details"],
                "engine": "osrm_citywide",
                "status": "NO_SAFE_ROUTE",
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                "reported_depth_on_route_cm": round(blocked_best["reported_depth_m"] * 100.0, 1),
                "max_depth_m": blocked_best["reported_depth_m"],
                "margin_m": round(clearance - blocked_best["reported_depth_m"], 3),
                "is_rerouted": False,
                "comparison": None,
                "blocked_preview": {
                    **blocked_best,
                    "depth_cm": round(blocked_best["reported_depth_m"] * 100.0, 1),
                },
                "crosses_flood_zone": True,
                "flood_depth_cm": round(flood_depth * 100),
                "vehicle_safe_cm": round(veh_prof.h_safe_m * 100),
                "m5_safety": None,
                "alert": {"triggered": True, "message": "Không có tuyến an toàn ngoài vùng ngập."},
                "explanation": "City-wide HCMC routing (OSRM + live Firebase/RSS flood overlay): all candidate routes exceed vehicle clearance.",
            }
        chosen = safe_routes[0]
        alt = next((r for r in formatted if r is not chosen), None)
        rerouted = bool(formatted[0]["blocked"] and not chosen["blocked"])
        comparison = (
            {**alt, "depth_cm": round(alt["reported_depth_m"] * 100.0, 1)}
            if (want_alt and alt is not None)
            else None
        )
        return {
            **snapshot,
            "coords": chosen["coords"],
            "distance_m": chosen["distance_m"],
            "total_time_s": chosen["total_time_s"],
            "eta_minutes": chosen["eta_minutes"],
            "edges": [],
            "arrival_times": [],
            "details": chosen["details"],
            "engine": "osrm_citywide",
            "status": "OK",
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "reported_depth_on_route_cm": round(chosen["reported_depth_m"] * 100.0, 1),
            "max_depth_m": chosen["reported_depth_m"],
            "margin_m": round(clearance - chosen["reported_depth_m"], 3),
            "is_rerouted": rerouted,
            "comparison": comparison,
            "crosses_flood_zone": chosen["reported_depth_m"] > 0,
            "flood_depth_cm": round(flood_depth * 100),
            "vehicle_safe_cm": round(veh_prof.h_safe_m * 100),
            "m5_safety": None,
            "alert": {"triggered": rerouted, "message": "Đã đổi tuyến né điểm ngập." if rerouted else ""},
            "explanation": "City-wide HCMC routing (OSRM + live Firebase/RSS flood overlay).",
        }
    except Exception as exc:
        print(f"[*] Note: City-wide OSRM routing fallback skipped ({exc})")
        return None


def endpoint(params, role, key):
    lat, lon = params.get(role + "_lat"), params.get(role + "_lon")
    if lat is None and lon is None:
        if key in LANDMARKS:
            return LANDMARKS[key]
        raise ValueError("Địa điểm không hợp lệ.")
    if not lat or not lon:
        raise ValueError("Cần nhập cả vĩ độ và kinh độ.")
    y, x = float(lat[0]), float(lon[0])
    if not (-90 <= y <= 90 and -180 <= x <= 180):
        raise ValueError("Tọa độ không hợp lệ.")
    return y, x


_CONSENSUS_RATE_LOCK = threading.Lock()
_CONSENSUS_RATE_LIMIT: dict[str, list[float]] = {}
_CONSENSUS_MAX_PER_MIN = 20


class SmartRouteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ("", "/"):
            self.path = "/smartroute_demo.html" if (ROOT / "smartroute_demo.html").is_file() else "/index.html"
            return super().do_GET()
        elif url.path == "/api/route":
            self.handle_route_api(url.query)
        elif url.path == "/api/vehicles":
            self.handle_vehicles_api(url.query)
        elif url.path == "/api/consensus":
            self.send_json_response(
                {"error": "Method Not Allowed: use POST /api/consensus to submit reports."},
                status=405,
            )
        elif url.path == "/api/parse_hazard":
            self.handle_parse_hazard_api(url.query)
        elif url.path == "/api/hydrology":
            self.handle_hydrology_api(url.query)
        elif url.path == "/api/translate":
            self.handle_translate_api(url.query)
        elif url.path == "/api/parse_query":
            self.handle_parse_query_api(url.query)
        elif url.path == "/api/departure_advisor":
            self.handle_departure_advisor_api(url.query)
        elif url.path == "/api/safety_buffer":
            self.handle_safety_buffer_api(url.query)
        elif url.path == "/api/m5_forecast":
            self.handle_m5_forecast_api(url.query)
        elif url.path == "/api/m5_flood_map":
            self.handle_m5_flood_map_api(url.query)
        elif url.path == "/api/rss_flood_news":
            self.handle_rss_flood_news_api(url.query)
        elif url.path == "/api/hf_analyze":
            self.handle_hf_analyze_api(url.query)
        elif url.path == "/api/geocode":
            self.handle_geocode_api(url.query)
        elif url.path == "/api/reverse_geocode":
            self.handle_reverse_geocode_api(url.query)
        elif url.path == "/api/v1/me":
            self.handle_auth_me()
        elif url.path == "/api/v1/me/places":
            self.handle_auth_list_places()
        else:
            decoded_path = unquote(url.path)
            norm_path = posixpath.normpath(decoded_path)
            allowed_static = (
                norm_path in ("/smartroute_demo.html", "/index.html", "/favicon.ico")
                or norm_path.startswith("/assets/")
                or norm_path.startswith("/web/static/")
            )
            if not allowed_static or ".." in decoded_path or ".." in url.path or "\\" in decoded_path:
                self.send_error(404, "Not found")
                return
            try:
                resolved = (ROOT / norm_path.lstrip("/")).resolve()
                if not resolved.is_relative_to(ROOT.resolve()):
                    self.send_error(404, "Not found")
                    return
            except (OSError, ValueError):
                self.send_error(404, "Not found")
                return
            super().do_GET()

    def do_POST(self):
        url = urlsplit(self.path)
        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            self.send_json_response({"error": "Invalid Content-Length header."}, status=400)
            return
        if content_length < 0 or content_length > 1_048_576:
            self.send_json_response({"error": "Payload too large or invalid Content-Length."}, status=413)
            return
        post_data = self.rfile.read(content_length).decode("utf-8", errors="replace") if content_length > 0 else ""
        if url.path == "/api/consensus":
            payload = post_data if post_data.strip() else url.query
            self.handle_consensus_api(payload)
        elif url.path == "/api/parse_hazard":
            self.handle_parse_hazard_api(post_data)
        elif url.path == "/api/translate":
            self.handle_translate_api(post_data)
        elif url.path == "/api/parse_query":
            self.handle_parse_query_api(post_data)
        elif url.path == "/api/departure_advisor":
            self.handle_departure_advisor_api(post_data)
        elif url.path == "/api/safety_buffer":
            self.handle_safety_buffer_api(post_data)
        elif url.path == "/api/m5_forecast":
            self.handle_m5_forecast_api(post_data)
        elif url.path == "/api/m5_flood_map":
            self.handle_m5_flood_map_api(post_data)
        elif url.path == "/api/hf_analyze":
            self.handle_hf_analyze_api(post_data)
        elif url.path == "/api/v1/auth/register":
            self.handle_auth_register(post_data)
        elif url.path == "/api/v1/auth/login":
            self.handle_auth_login(post_data)
        elif url.path == "/api/v1/auth/logout":
            self.handle_auth_logout()
        elif url.path == "/api/v1/me/places":
            self.handle_auth_add_place(post_data)
        else:
            self.send_error(404, "Endpoint not found")

    def do_PUT(self):
        url = urlsplit(self.path)
        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            self.send_json_response({"error": "Invalid Content-Length header."}, status=400)
            return
        if content_length < 0 or content_length > 1_048_576:
            self.send_json_response({"error": "Payload too large or invalid Content-Length."}, status=413)
            return
        put_data = self.rfile.read(content_length).decode("utf-8", errors="replace") if content_length > 0 else ""
        if url.path == "/api/v1/me/preferences":
            self.handle_auth_update_preferences(put_data)
        else:
            self.send_error(404, "Endpoint not found")

    def do_DELETE(self):
        url = urlsplit(self.path)
        m = re.fullmatch(r"/api/v1/me/places/(\d+)", url.path)
        if m:
            self.handle_auth_delete_place(int(m.group(1)))
        else:
            self.send_error(404, "Endpoint not found")

    def _extract_session_token(self) -> str | None:
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            tok = auth[7:].strip()
            if tok:
                return tok
        raw_cookie = self.headers.get("Cookie", "")
        if raw_cookie:
            jar = SimpleCookie()
            try:
                jar.load(raw_cookie)
                if _AUTH_SESSION_COOKIE in jar:
                    return jar[_AUTH_SESSION_COOKIE].value
            except Exception:
                pass
        return None

    def _get_session_user(self) -> dict[str, Any] | None:
        repo = _get_auth_repo()
        if repo is None:
            return None
        return repo.get_user_by_session(self._extract_session_token())

    def _session_cookie_header(self, token: str, *, max_age: int = 86400 * 7) -> str:
        return f"{_AUTH_SESSION_COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}"

    def handle_auth_register(self, raw_body: str):
        repo = _get_auth_repo()
        if repo is None:
            return self.send_json_response({"detail": "Cơ sở dữ liệu tài khoản chưa sẵn sàng."}, status=503)
        try:
            body = json.loads(raw_body or "{}")
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", ""))
            preferred_lang = str(body.get("preferred_lang", "vi") or "vi")
            user = repo.create_user(username, password, role="user", preferred_lang=preferred_lang)
            token, expires_at = repo.create_session(user["id"])
        except ValueError as exc:
            return self.send_json_response({"detail": str(exc)}, status=400)
        except Exception:
            return self.send_json_response({"detail": "Dữ liệu đăng ký không hợp lệ."}, status=400)
        self.send_json_response(
            {"user": user, "token": token, "expires_at": expires_at},
            status=201,
            cookies=[self._session_cookie_header(token)],
        )

    def handle_auth_login(self, raw_body: str):
        repo = _get_auth_repo()
        if repo is None:
            return self.send_json_response({"detail": "Cơ sở dữ liệu tài khoản chưa sẵn sàng."}, status=503)
        try:
            body = json.loads(raw_body or "{}")
            username = str(body.get("username", "")).strip()
            password = str(body.get("password", ""))
        except Exception:
            return self.send_json_response({"detail": "Dữ liệu đăng nhập không hợp lệ."}, status=400)
        user = repo.authenticate(username, password)
        if user is None:
            return self.send_json_response({"detail": "Sai tên tài khoản hoặc mật khẩu."}, status=401)
        token, expires_at = repo.create_session(user["id"])
        self.send_json_response(
            {"user": user, "token": token, "expires_at": expires_at},
            status=200,
            cookies=[self._session_cookie_header(token)],
        )

    def handle_auth_logout(self):
        repo = _get_auth_repo()
        if repo is not None:
            repo.revoke_session(self._extract_session_token())
        self.send_json_response(
            {"status": "LOGGED_OUT"},
            status=200,
            cookies=[self._session_cookie_header("", max_age=0)],
        )

    def handle_auth_me(self):
        repo = _get_auth_repo()
        user = self._get_session_user()
        if user is None or repo is None:
            return self.send_json_response({"authenticated": False, "user": None, "can_access_dev": False})
        self.send_json_response({
            "authenticated": True,
            "user": user,
            "can_access_dev": False,
            "saved_places": repo.list_saved_places(user["id"]),
        })

    def handle_auth_update_preferences(self, raw_body: str):
        repo = _get_auth_repo()
        user = self._get_session_user()
        if user is None or repo is None:
            return self.send_json_response({"detail": "Cần đăng nhập để thực hiện thao tác này."}, status=401)
        try:
            body = json.loads(raw_body or "{}")
            updated = repo.update_preferences(
                user["id"],
                preferred_lang=body.get("preferred_lang"),
                default_vehicle_id=body.get("default_vehicle_id"),
            )
        except Exception as exc:
            return self.send_json_response({"detail": str(exc)}, status=400)
        self.send_json_response({"user": updated})

    def handle_auth_list_places(self):
        repo = _get_auth_repo()
        user = self._get_session_user()
        if user is None or repo is None:
            return self.send_json_response({"detail": "Cần đăng nhập để thực hiện thao tác này."}, status=401)
        self.send_json_response({"places": repo.list_saved_places(user["id"])})

    def handle_auth_add_place(self, raw_body: str):
        repo = _get_auth_repo()
        user = self._get_session_user()
        if user is None or repo is None:
            return self.send_json_response({"detail": "Cần đăng nhập để thực hiện thao tác này."}, status=401)
        try:
            body = json.loads(raw_body or "{}")
            place = repo.add_saved_place(
                user["id"],
                str(body.get("label", "")),
                str(body.get("address", "")),
                float(body["latitude"]),
                float(body["longitude"]),
            )
        except (ValueError, KeyError, TypeError) as exc:
            return self.send_json_response({"detail": str(exc)}, status=400)
        self.send_json_response({"place": place}, status=201)

    def handle_auth_delete_place(self, place_id: int):
        repo = _get_auth_repo()
        user = self._get_session_user()
        if user is None or repo is None:
            return self.send_json_response({"detail": "Cần đăng nhập để thực hiện thao tác này."}, status=401)
        if not repo.delete_saved_place(user["id"], place_id):
            return self.send_json_response({"detail": "Không tìm thấy địa điểm."}, status=404)
        self.send_json_response({"deleted": True})

    def handle_hf_analyze_api(self, raw_payload: str):
        """Analyze Vietnamese/English traffic or flood report via Hugging Face API."""
        text = ""
        mode = "auto"
        stripped = (raw_payload or "").strip()
        if stripped.startswith("{"):
            try:
                body = json.loads(stripped)
                text = str(body.get("text", "")).strip()
                mode = str(body.get("mode", "auto")).strip() or "auto"
            except json.JSONDecodeError:
                pass
        else:
            params = parse_qs(raw_payload)
            text = params.get("text", [""])[0].strip()
            mode = params.get("mode", ["auto"])[0].strip() or "auto"

        if not text:
            self.send_json_response({"status": "ERROR", "error": "Missing 'text' parameter"})
            return
        if HF_ANALYZER is None:
            self.send_json_response({"status": "UNAVAILABLE", "error": "HF_ANALYZER not initialized"})
            return
        try:
            res = HF_ANALYZER.analyze(text, mode=mode)
            payload = {"status": "OK", **res.to_dict()}
            self.send_json_response(payload)
        except Exception as exc:
            self.send_json_response({"status": "ERROR", "error": str(exc)})

    def handle_parse_hazard_api(self, query_string: str):
        raw = (query_string or "").strip()
        if raw.startswith("{"):
            try:
                body = json.loads(raw)
                text = str(body.get("text", "") or "")
                gps_lat = body.get("lat")
                gps_lon = body.get("lon")
            except (json.JSONDecodeError, AttributeError):
                text, gps_lat, gps_lon = "", None, None
        else:
            params = parse_qs(raw)
            text = params.get("text", [""])[0]
            gps_lat = params.get("lat", [None])[0]
            gps_lon = params.get("lon", [None])[0]
        if gps_lat is not None or gps_lon is not None:
            try:
                if not (-90 <= float(gps_lat) <= 90 and -180 <= float(gps_lon) <= 180):
                    raise ValueError
            except (TypeError, ValueError):
                return self.send_json_response({"text": text, "ignored": True, "verified": False, "reason": "Tọa độ không hợp lệ."})

        if PARSER:
            parsed = PARSER.parse(text)
            street_name = parsed.street_name
            hazard_type = parsed.hazard_type.value if hasattr(parsed.hazard_type, "value") else str(parsed.hazard_type)
            lower_text = (text or "").lower()
            is_here_phrase = any(p in lower_text for p in ("chỗ tôi", "chỗ này", "ở đây", "vị trí hiện tại", "ngay đây", "vị trí của tôi", "chỗ mình"))
            has_hazard_kw = any(k in lower_text for k in ("ngập", "lụt", "lũ", "nước", "triều", "ổ gà", "hố", "lô cốt", "rào", "kẹt", "tắc", "tai nạn"))

            def _infer_hazard_and_depth(raw_lower: str, parsed_obj: Any, cur_type: str) -> tuple[str, float, str]:
                ht = cur_type.upper()
                if ht in ("OTHER", "NONE"):
                    if any(k in raw_lower for k in ("ổ gà", "hố")):
                        ht = "POTHOLE"
                    elif any(k in raw_lower for k in ("kẹt", "tắc")):
                        ht = "CONGESTION"
                    elif any(k in raw_lower for k in ("lô cốt", "rào")):
                        ht = "ROADBLOCK"
                    else:
                        ht = "FLOOD"
                dm = parsed_obj.depth_m if (parsed_obj.depth_m and parsed_obj.depth_m > 0) else 0.30
                if ht == "FLOOD":
                    metric = re.search(r"(\d+(?:[.,]\d+)?)\s*(cm|phân|centimet|mét|m)\b", raw_lower)
                    number = metric or re.search(r"(?:ngập|lụt|lũ|sâu)\s*(\d+(?:[.,]\d+)?)", raw_lower)
                    if number:
                        val = float(number.group(1).replace(",", "."))
                        in_cm = metric and metric.group(2) in ("cm", "phân", "centimet")
                        dm = val / 100 if in_cm or (not metric and val > 2) else val
                    elif any(k in raw_lower for k in ("lút yên", "đầu gối", "lút bánh")):
                        dm = 0.50
                    elif any(k in raw_lower for k in ("lút bô", "ống xả", "ống bô")):
                        dm = 0.35
                    elif "nửa bánh" in raw_lower:
                        dm = 0.30
                    elif any(k in raw_lower for k in ("mắt cá", "xâm xấp")):
                        dm = 0.10
                else:
                    dm = 0.0
                sev = "CRITICAL" if dm >= 0.40 else ("HIGH" if dm >= 0.25 else "MEDIUM")
                return ht, dm, sev

            def _extract_location_query(raw_text: str) -> str:
                cleaned = re.sub(
                    r"(?:đang\s+)?(?:bị\s+)?(?:ngập|lụt|lũ|nước\s+ngập|triều\s+cường|ổ\s+gà|hố\s+sâu|lô\s+cốt|rào\s+chắn|kẹt\s+xe|tắc\s+đường|tai\s+nạn).*$",
                    "",
                    raw_text or "",
                    flags=re.IGNORECASE,
                )
                cleaned = re.sub(r"^(?:đường|tại|ở|gần|khu\s+vực|ngã\s+tư|ngã\s+ba)\s+", "", cleaned.strip(), flags=re.IGNORECASE)
                return cleaned.strip(" ,.;:-")

            needs_fallback = (
                not (parsed.confidence and parsed.confidence > 0)
                or hazard_type.upper() in ("OTHER", "NONE")
                or street_name in (None, "", "Không rõ")
                or parsed.latitude is None
                or parsed.longitude is None
            )

            if is_here_phrase and has_hazard_kw and gps_lat and gps_lon:
                street_name = "Vị trí hiện tại của bạn"
                lat = float(gps_lat)
                lon = float(gps_lon)
                hazard_type, depth_m, severity = _infer_hazard_and_depth(lower_text, parsed, hazard_type)
                conf = 0.95
            elif needs_fallback and has_hazard_kw:
                resolved_geo = None
                loc_query = _extract_location_query(text)
                if len(loc_query) >= 3 and _search_hcmc_places is not None:
                    try:
                        geo = _search_hcmc_places(loc_query, limit=1)
                        cands = (geo or {}).get("results") or []
                        if cands and cands[0].get("lat") is not None and cands[0].get("lon") is not None:
                            resolved_geo = cands[0]
                    except Exception:
                        resolved_geo = None
                if resolved_geo is not None:
                    street_name = str(resolved_geo.get("name") or loc_query)
                    lat = float(resolved_geo["lat"])
                    lon = float(resolved_geo["lon"])
                    hazard_type, depth_m, severity = _infer_hazard_and_depth(lower_text, parsed, hazard_type)
                    conf = 0.85
                elif gps_lat and gps_lon:
                    street_name = loc_query if len(loc_query) >= 3 else "Vị trí hiện tại của bạn"
                    lat = float(gps_lat)
                    lon = float(gps_lon)
                    hazard_type, depth_m, severity = _infer_hazard_and_depth(lower_text, parsed, hazard_type)
                    conf = 0.90
                else:
                    self.send_json_response({
                        "text": text,
                        "ignored": True,
                        "reason": "Chưa nhận diện được địa điểm hoặc sự cố cụ thể",
                        "verified": False,
                    })
                    return
            elif needs_fallback:
                self.send_json_response({
                    "text": text,
                    "ignored": True,
                    "reason": "Chưa nhận diện được địa điểm hoặc sự cố cụ thể",
                    "verified": False,
                })
                return
            else:
                depth_m = parsed.depth_m if hazard_type.upper() == "FLOOD" else 0.0
                depth_m = depth_m or (0.30 if hazard_type.upper() == "FLOOD" else 0.0)
                severity = parsed.severity.value if hasattr(parsed.severity, "value") else str(parsed.severity)
                conf = parsed.confidence or 0.85
                lat, lon = parsed.latitude, parsed.longitude
        else:
            return self.send_json_response({"text": text, "ignored": True, "verified": False,
                                            "reason": "Chưa thể phân tích báo cáo."})

        rep = HazardReport(
            street=street_name,
            depth_m=depth_m,
            timestamp=time.time(),
            latitude=lat,
            longitude=lon,
            confidence=conf,
            is_official_bulletin=False,
            hazard_type=hazard_type.upper(),
        )

        committed, updated, pending_count, verified_count = ingest_report(rep)
        hf_payload = None
        if HF_ANALYZER is not None and (text or "").strip():
            try:
                hf_payload = HF_ANALYZER.analyze(text, mode="auto").to_dict()
            except Exception:
                hf_payload = None

        data = {
            "text": text,
            "parsed": {
                "street": street_name,
                "hazard_type": hazard_type,
                "depth_cm": round(updated.depth_m * 100, 1),
                "severity": severity,
                "confidence": round(conf, 2),
            },
            "lat": lat,
            "lon": lon,
            "verified": committed,
            "consensus_probability": round(updated.consensus_probability, 3),
            "pending_count": pending_count,
            "verified_count": verified_count,
        }
        if hf_payload is not None:
            data["hf_analysis"] = hf_payload
        self.send_json_response(data)

    def handle_vehicles_api(self, query_string: str):
        params = parse_qs(query_string)
        q = params.get("q", [""])[0]
        chosen_tier = params.get("chosen_tier", params.get("tier", ["SCOOTER_AUTO"]))[0]
        h_safe = params.get("h_safe", [None])[0]
        h_safe_float = float(h_safe) if h_safe else DEFAULT_TIER_H_SAFE.get(chosen_tier, 0.20)
        db = VehicleDatabase()
        if q:
            prof, sugg = db.search(q)
            if not prof:
                record_unlisted_vehicle(q, chosen_tier, h_safe_float)
            data = {
                "query": q,
                "matched": prof.display_name if prof else None,
                "h_safe_m": prof.h_safe_m if prof else h_safe_float,
                "tier": prof.tier if prof else chosen_tier,
                "suggestions": sugg,
            }
        else:
            data = {"total_vehicles": db.count, "sample": [p.display_name for p in db._profiles[:15]]}
        self.send_json_response(data)

    def handle_consensus_api(self, raw_payload: str):
        # Per-IP sliding-window rate limit (N-01), Render/proxy-aware via X-Forwarded-For
        forwarded_for = (
            self.headers.get("X-Forwarded-For", "")
            if hasattr(self, "headers") and self.headers
            else ""
        ).split(",")[0].strip()
        client_ip = forwarded_for or (
            self.client_address[0]
            if hasattr(self, "client_address") and self.client_address
            else "local"
        )
        now_ts = time.time()
        with _CONSENSUS_RATE_LOCK:
            window = [t for t in _CONSENSUS_RATE_LIMIT.get(client_ip, []) if now_ts - t < 60.0]
            if len(window) >= _CONSENSUS_MAX_PER_MIN:
                _CONSENSUS_RATE_LIMIT[client_ip] = window
                self.send_json_response(
                    {"error": "Too Many Requests: consensus rate limit exceeded."},
                    status=429,
                )
                return
            window.append(now_ts)
            _CONSENSUS_RATE_LIMIT[client_ip] = window

        stripped = (raw_payload or "").strip()
        body: dict[str, Any] = {}
        if stripped.startswith("{"):
            try:
                parsed_json = json.loads(stripped)
                if not isinstance(parsed_json, dict):
                    raise ValueError("JSON body must be an object")
                body = parsed_json
            except (json.JSONDecodeError, ValueError) as exc:
                self.send_json_response({"error": f"Invalid JSON payload: {exc}"}, status=400)
                return
        else:
            qs = parse_qs(stripped)
            body = {k: v[0] for k, v in qs.items() if v}

        street = str(body.get("street", "Ung Văn Khiêm")).strip() or "Ung Văn Khiêm"

        # Explicit unit contract: depth_cm (cm) or depth_m (m); legacy depth is cm (F-0009, F-0010)
        has_cm = "depth_cm" in body and body["depth_cm"] not in (None, "")
        has_m = "depth_m" in body and body["depth_m"] not in (None, "")
        has_legacy = "depth" in body and body["depth"] not in (None, "")
        if has_cm and has_m:
            self.send_json_response(
                {"error": "Specify either depth_cm or depth_m, not both."},
                status=400,
            )
            return

        def _strict_float(val: Any) -> float:
            if isinstance(val, bool):
                raise ValueError("Boolean is not a valid numeric value")
            return float(val)

        try:
            if has_m:
                depth_m = _strict_float(body["depth_m"])
            elif has_cm:
                depth_m = _strict_float(body["depth_cm"]) / 100.0
            elif has_legacy:
                depth_m = _strict_float(body["depth"]) / 100.0
            else:
                depth_m = 0.30
            lat = _strict_float(body.get("lat", 10.8062))
            lon = _strict_float(body.get("lon", 106.7165))
        except (TypeError, ValueError):
            self.send_json_response(
                {"error": "Invalid numeric parameter for depth, lat, or lon."},
                status=400,
            )
            return

        if not (math.isfinite(depth_m) and math.isfinite(lat) and math.isfinite(lon)):
            self.send_json_response(
                {"error": "Parameters depth, lat, and lon must be finite numbers."},
                status=400,
            )
            return
        if depth_m < 0.0 or depth_m > 5.0:
            self.send_json_response(
                {"error": "Depth out of valid range (0 m to 5.0 m)."},
                status=400,
            )
            return
        if not (10.35 <= lat <= 11.17 and 106.35 <= lon <= 107.05):
            self.send_json_response(
                {"error": "Coordinates outside Ho Chi Minh City bounding box."},
                status=400,
            )
            return

        raw_official = body.get("official", False)
        requested_official = (
            raw_official
            if isinstance(raw_official, bool)
            else str(raw_official).strip().lower() == "true"
        )
        dev_key = os.environ.get("SMARTROUTE_DEV_KEY", "").strip()
        supplied_key = (
            self.headers.get("X-Dev-Key", "")
            if hasattr(self, "headers") and self.headers
            else ""
        ).strip()
        can_official = bool(dev_key) and hmac.compare_digest(supplied_key, dev_key)
        is_official = bool(requested_official and can_official)

        rep = HazardReport(
            street=street,
            depth_m=round(depth_m, 4),
            timestamp=now_ts,
            latitude=lat,
            longitude=lon,
            confidence=0.95 if is_official else 0.80,
            is_official_bulletin=is_official,
        )

        committed, updated, pending_count, verified_count = ingest_report(rep)
        data = {
            "verified": committed,
            "consensus_probability": round(updated.consensus_probability, 3),
            "depth_m": updated.depth_m,
            "depth_cm": round(updated.depth_m * 100.0, 2),
            "is_official": is_official,
            "pending_count": pending_count,
            "verified_count": verified_count,
        }
        self.send_json_response(data)

    def handle_hydrology_api(self, query_string: str):
        params = parse_qs(query_string)
        now_date, now_clock = _now_vn_date_time()
        date_str = params.get("date", [now_date])[0] or now_date
        time_str = params.get("time", [now_clock])[0] or now_clock
        self.send_json_response(compute_hydrology_snapshot(date_str, time_str))

    def handle_route_api(self, query_string: str):
        started = time.perf_counter()
        params = parse_qs(query_string, keep_blank_values=True)
        orig_key = params.get("orig", ["hang_xanh"])[0]
        dest_key = params.get("dest", ["ftu2"])[0]
        veh_str = params.get("veh", ["SCOOTER_AUTO"])[0]
        scen = params.get("scen", ["flood"])[0]
        now_date, _ = _now_vn_date_time()
        date_str = params.get("date", [now_date])[0] or now_date
        time_str = params.get("time", [""])[0]
        t_now = time.time()
        depart_at = t_now
        rain_surge_mm_h = 0.0
        surge_pre_min = 25.0
        use_m5_overlay = params.get("m5_overlay") == ["1"]
        try:
            orig_coord = endpoint(params, "orig", orig_key)
            dest_coord = endpoint(params, "dest", dest_key)
            custom_points = any(k in params for k in ("orig_lat", "dest_lat"))
            day = datetime.strptime(date_str, "%Y-%m-%d").date()
            clock = time_str or ("17:30" if scen == "flood" else "10:00")
            if time_str:
                if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", time_str):
                    raise ValueError("Giờ khởi hành phải có dạng HH:MM.")
                h, m = map(int, time_str.split(":"))
                local_day = datetime.combine(day, datetime.min.time(), tzinfo=VN_TZ)
                depart_dt = local_day.replace(hour=h, minute=m, second=0, microsecond=0)
                depart_at = depart_dt.timestamp()
            else:
                h, m = map(int, clock.split(":"))
                depart_dt = datetime(day.year, day.month, day.day, h, m, tzinfo=VN_TZ)
                depart_at = depart_dt.timestamp()
            hydro = compute_hydrology_snapshot(date_str, clock)
            modeled = hydro["zones"]
            scen = "flood" if any(z["depth_cm"] > 0 for z in modeled) else "dry"
            raw_surge = params.get("rain_surge_mm_h", [""])[0]
            if raw_surge:
                rain_surge_mm_h = float(raw_surge)
                if not math.isfinite(rain_surge_mm_h) or rain_surge_mm_h < 0.0:
                    raise ValueError("Cường độ mưa đột ngột phải là số không âm.")
            raw_pre = params.get("surge_pre_min", [""])[0]
            if raw_pre:
                surge_pre_min = float(raw_pre)
                if not math.isfinite(surge_pre_min) or surge_pre_min < 0.0:
                    raise ValueError("surge_pre_min phải là số không âm.")
            custom_h = params.get("custom_h", [""])[0]
            clearance_value = float(custom_h) if custom_h else None
            if clearance_value is not None:
                if not math.isfinite(clearance_value) or clearance_value < 0.05:
                    raise ValueError("Ngưỡng ngập cần là số hữu hạn từ 5 cm.")
                if clearance_value > 2.0:
                    clearance_value = clearance_value / 100.0
            default_tier = veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO"
            veh_prof = get_vehicle_clearance(
                query=veh_str, fallback_tier=params.get("tier", [default_tier])[0],
                custom_h_safe_m=clearance_value,
            )
            vehicle_enum = Vehicle(veh_prof.tier)
        except (TypeError, ValueError, OverflowError) as exc:
            return self.send_json_response({"status": "INVALID_INPUT", "coords": [], "explanation": str(exc)})

        tier_key = vehicle_enum.value
        clearance = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
        flood_depth = hydro["primary_depth_m"]
        is_blocked = any(z["depth_m"] >= clearance for z in modeled)
        # Evaluate community/Firebase reports against the selected departure time so
        # reports don't appear before they were filed and subside/expire over TTL.
        floods = active_floods(t_now, depart_at)
        snapshot = {
            "verified_flood_count": len(floods),
            "verified_floods": [{"lat": lat, "lon": lon, "radiusM": REPORT_RADIUS_M, "depthCm": depth * 100}
                                for (lat, lon), depth in sorted(floods.items())],
            "depart_at": depart_at,
            "observed_at": t_now,
            "hydrology": hydro,
        }
        blocked_points = [point for point, depth in floods.items() if depth >= clearance]

        def avoids_reports(coords):
            return not any(intersects_report(coords, lat, lon, REPORT_RADIUS_M) for lat, lon in blocked_points)

        def depth_on_route(coords):
            return max((depth for (lat, lon), depth in floods.items()
                        if intersects_report(coords, lat, lon, REPORT_RADIUS_M)), default=0.0)

        if ROUTER_AVAILABLE and GRAPH is not None:
            try:
                depths = dict.fromkeys(FLOOD_EDGES, flood_depth) if flood_depth else {}
                for z in modeled[1:]:
                    if z["depth_m"] > 0:
                        for edge in basin_edges(GRAPH)[z["id"]]:
                            depths[edge] = max(depths.get(edge, 0), z["depth_m"])
                for (lat, lon), depth in floods.items():
                    for edge in report_edges(GRAPH, lat, lon):
                        depths[edge] = max(depths.get(edge, 0.0), depth)
                m5_fc = None
                eval_query_dt = depart_dt
                weather_meta = None
                m5_wet_fused = 0
                if (rain_surge_mm_h > 0.0 or use_m5_overlay) and hasattr(GRAPH, "edges"):
                    m5_fc, eval_query_dt, weather_meta = resolve_m5_forecaster_with_meta(
                        depart_dt,
                        baseline_rain_mm_h=hydro["rainfall_mm"],
                        rain_surge_mm_h=rain_surge_mm_h,
                        surge_pre_minutes=surge_pre_min if rain_surge_mm_h > 0.0 else 0.0,
                        live_mode="auto",
                    )
                    if m5_fc is not None:
                        m5_wet_fused = _merge_m5_depths_into(m5_fc, eval_query_dt, depths, GRAPH)
                        if m5_wet_fused > 0:
                            is_blocked = is_blocked or any(d >= clearance for d in depths.values())
                overlay = SnapshotOverlay({edge: HazardState(depth) for edge, depth in depths.items()}, False)
                want_alt = params.get("alternatives") == ["1"]
                res = plan_route(orig_coord, dest_coord, depart_at, vehicle_enum, overlay=overlay,
                                 clearance_m=veh_prof.h_safe_m, graph=GRAPH, k_alternatives=int(want_alt))
                if custom_points and res.status.value == "INVALID_INPUT":
                    if _is_in_hcmc(orig_coord[0], orig_coord[1]) and _is_in_hcmc(dest_coord[0], dest_coord[1]):
                        city_resp = _route_osrm_citywide(
                            orig_coord, dest_coord, vehicle_enum, clearance, depth_on_route, want_alt,
                            snapshot, flood_depth, veh_prof, started,
                        )
                        if city_resp is not None:
                            return self.send_json_response(city_resp)
                    return self.send_json_response({**snapshot, "engine": "astar_offline", "status": "INVALID_INPUT",
                                                    "coords": [], "explanation": res.explanation})
                if not astar_usable(res):
                    raise RuntimeError(f"A* unusable: {res.status.value} {res.explanation[:1]}")
                if res.status.value == "NO_SAFE_ROUTE":
                    return self.send_json_response({
                        **snapshot, "engine": "astar_offline", "status": "NO_SAFE_ROUTE",
                        "coords": [], "total_time_s": None, "eta_minutes": None,
                        "distance_m": 0, "is_rerouted": False, "crosses_flood_zone": None, "explanation": res.explanation,
                    })
                reported_depth = depth_on_route(res.coords)
                if reported_depth >= clearance:
                    return self.send_json_response({**snapshot, "engine": "astar_offline", "status": "NO_SAFE_ROUTE",
                                                    "coords": [], "total_time_s": None, "eta_minutes": None})

                def route_fields(route):
                    terrain = [v for e in route.edges if (v := terrain_elevations().get(e)) is not None]
                    return {
                        "coords": route.coords, "distance_m": round(route.distance_m, 1),
                        "total_time_s": round(route.total_time_s, 1),
                        "eta_minutes": max(1, int(route.total_time_s / 60 + 0.5)) if route.edges else 0,
                        "edges": [f"{u}:{v}:{k}" for u, v, k in route.edges],
                        "arrival_times": [round(float(t), 2) for t in (route.arrival_times or ()) if math.isfinite(float(t))],
                        "details": {"edge_count": len(route.edges),
                                    "terrain_edges": len(terrain), "terrain_min_m": min(terrain, default=None),
                                    "terrain_max_m": max(terrain, default=None),
                                    "signal_count": sum(bool(GRAPH.edges[e].get("signal")) for e in route.edges),
                                    "signal_s": round(route.breakdown.signal_s, 1),
                                    "water_delay_s": round(route.breakdown.hazard_s, 1),
                                    "max_depth_cm": round(route.max_depth_m * 100, 1),
                                    "underpasses": [w["label"] for w in warnings_for_route(route.edges, underpasses(GRAPH))]},
                    }

                m5_safety = None
                if M5_AVAILABLE and res.edges and hasattr(GRAPH, "nodes") and hasattr(GRAPH, "edges"):
                    try:
                        if m5_fc is None:
                            m5_fc, eval_query_dt, weather_meta = resolve_m5_forecaster_with_meta(
                                depart_dt,
                                baseline_rain_mm_h=hydro["rainfall_mm"],
                                rain_surge_mm_h=rain_surge_mm_h,
                                surge_pre_minutes=surge_pre_min if rain_surge_mm_h > 0.0 else 0.0,
                                live_mode="auto",
                            )
                        if m5_fc is not None:
                            assessment = m5_fc.evaluate_route_result_safety(
                                res,
                                veh_prof,
                                current_edge_index=0,
                                current_time=eval_query_dt,
                                lookahead_distance_m=1500.0,
                                graph=GRAPH,
                            )
                            m5_safety = _assessment_to_payload(assessment, GRAPH, include_edges=False)
                            m5_safety["rain_surge_mm_h"] = rain_surge_mm_h
                            m5_safety["m5_wet_edges_fused"] = m5_wet_fused
                            if weather_meta is not None:
                                m5_safety["weather_forecast"] = weather_meta
                    except Exception as m5_eval_exc:
                        print(f"[*] Note: M5 route safety skipped ({m5_eval_exc})")

                comparison = None
                rerouted = False
                if (is_blocked or blocked_points) and res.edges:
                    dry = plan_route(res.nodes[0], res.nodes[-1], depart_at, vehicle_enum,
                                     clearance_m=veh_prof.h_safe_m, graph=GRAPH, k_alternatives=0)
                    dry_depth = max((depths.get(edge, 0.0) for edge in dry.edges), default=0.0)
                    rerouted = dry_depth >= clearance
                    if want_alt and rerouted:
                        comparison = {**route_fields(dry), "blocked": True, "depth_cm": dry_depth * 100}
                if comparison is None and res.alternatives:
                    comparison = {**route_fields(res.alternatives[0]), "blocked": False}
                return self.send_json_response({
                    **snapshot, **route_fields(res), "engine": "astar_offline", "status": res.status.value,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                    "reported_depth_on_route_cm": round(reported_depth * 100, 1),
                    "max_depth_m": res.max_depth_m, "margin_m": res.min_clearance_margin_m,
                    "is_rerouted": rerouted, "comparison": comparison,
                    "crosses_flood_zone": any(edge in depths for edge in res.edges),
                    "flood_depth_cm": round(flood_depth * 100), "vehicle_safe_cm": round(veh_prof.h_safe_m * 100),
                    "m5_safety": m5_safety,
                    "alert": {"triggered": rerouted, "message": "Đã đổi tuyến né điểm ngập." if rerouted else ""},
                    "explanation": res.explanation,
                })
            except Exception as exc:
                if custom_points and _is_in_hcmc(orig_coord[0], orig_coord[1]) and _is_in_hcmc(dest_coord[0], dest_coord[1]):
                    city_resp = _route_osrm_citywide(
                        orig_coord, dest_coord, vehicle_enum, clearance, depth_on_route, want_alt,
                        snapshot, flood_depth, veh_prof, started,
                    )
                    if city_resp is not None:
                        return self.send_json_response(city_resp)
                print(f"Router error: {exc}, trying fallback.")

        if params.get("client_graph") == ["1"] or custom_points:
            return self.send_json_response({**snapshot, "engine": "unavailable", "status": "ROUTING_UNAVAILABLE",
                                            "coords": [], "flood_depth_cm": round(flood_depth * 100)})
        if orig_coord == dest_coord:
            return self.send_json_response({**snapshot, "engine": "coincident_points", "status": "SAFE",
                                            "coords": [orig_coord], "total_time_s": 0, "distance_m": 0,
                                            "eta_minutes": 0, "is_rerouted": False})


        # 4. Fallback chain: precomputed OSRM matrix -> live OSRM (2 s timeout)
        def accepts_fallback(coords):
            return avoids_reports(coords) and not any(
                z["depth_m"] >= clearance and intersects_report(coords, z["lat"], z["lon"], z["radius_m"])
                for z in modeled
            )

        fb = fallback_route(PRECOMPUTED, orig_key, dest_key, orig_coord, dest_coord, tier_key, scen,
                            accept=accepts_fallback if blocked_points or is_blocked else None)
        print(f"[routing] fallback engine={fb.engine} for {orig_key}->{dest_key} {tier_key} {scen}")
        if fb.route is None or not accepts_fallback(fb.route["coords"]):
            return self.send_json_response({
                "engine": "unavailable",
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                "status": "ROUTING_UNAVAILABLE",
                **snapshot,
                "coords": [],
                "crosses_flood_zone": None,
                "flood_zone_avoided": None,
                "explanation": ("Chưa tìm được tuyến dự phòng tránh các điểm ngập đã xác thực."
                                if blocked_points else "Không tải được đồ thị offline và không kết nối được OSRM."),
            })
        pre = fb.route
        coords = pre["coords"]
        reported_depth = depth_on_route(coords)
        dist = pre.get("distance_m", 0.0)
        time_s = pre.get("total_time_s", 0.0)
        crossed = passes_zone(coords)
        avoided = not crossed
        uncertain = ((scen == "flood" or bool(floods)) and fb.engine == "osrm_live") or (is_blocked and not avoided)
        rerouted = is_blocked and avoided and (
            pre.get("status") == "REROUTED" or fb.engine == "osrm_live"
        )
        warning = "OSRM không biết độ sâu ngập thực tế; không thể xác nhận tuyến an toàn."

        response_data = {
            "engine": fb.engine,
            **snapshot,
            "reported_depth_on_route_cm": round(reported_depth * 100, 1),
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "status": "DEGRADED_DATA" if uncertain else ("REROUTED" if rerouted else "SAFE"),
            "distance_m": round(dist, 1),
            "total_time_s": round(time_s, 1),
            "eta_minutes": max(1, int(round(time_s / 60))),
            "coords": coords,
            "max_depth_m": pre.get("max_depth_m"),
            "margin_m": pre.get("margin_m"),
            "is_rerouted": rerouted,
            "crosses_flood_zone": crossed or reported_depth > 0,
            "flood_zone_avoided": avoided,
            "flood_depth_cm": int(flood_depth * 100),
            "vehicle_safe_cm": int(veh_prof.h_safe_m * 100),
            "hydrology": hydro,
            "alert": {
                "triggered": uncertain or rerouted,
                "message": warning if uncertain else (f"Điểm ngập {int(flood_depth * 100)}cm vượt ngưỡng an toàn của xe ({int(veh_prof.h_safe_m * 100)}cm)! Đã đổi tuyến né vùng ngập mô phỏng." if rerouted else ""),
            },
            "explanation": warning if uncertain else pre.get("explanation", "Tuyến đường OSRM dự phòng"),
        }
        self.send_json_response(response_data)

    def handle_translate_api(self, raw_payload: str):
        """Translate UI/hazard text via Google Translate API (Cloud v2 or gtx endpoint)."""
        params: dict[str, Any] = {}
        stripped = (raw_payload or "").strip()
        if stripped.startswith("{"):
            try:
                params = json.loads(stripped)
            except Exception:
                params = {}
        else:
            qs = parse_qs(raw_payload)
            params = {k: v[0] for k, v in qs.items() if v}

        source = str(params.get("source", "vi")).strip() or "vi"
        target = str(params.get("target", "en")).strip() or "en"
        texts = params.get("texts")
        if isinstance(texts, list):
            items = [str(t) for t in texts]
        else:
            single = str(params.get("text", ""))
            items = [single] if single else []

        results = []
        provider = "identity"
        for item in items:
            translated, used_provider = translate_via_google(item, source, target)
            results.append(translated)
            if used_provider != "identity":
                provider = used_provider

        self.send_json_response({
            "translated_text": results[0] if results else "",
            "translations": results,
            "source": source,
            "target": target,
            "provider": provider,
        })

    def handle_parse_query_api(self, query_string: str):
        params = parse_qs(query_string)
        text = params.get("text", [""])[0].strip()
        if not text:
            return self.send_json_response({"error": "Missing query text", "parsed": False})

        # Primary: Nguyen Phuc's M4/M6 parse_user_query (with Guardrails + Google Translate EN->VI)
        if M6_PARSE_USER_QUERY is not None:
            try:
                parsed = M6_PARSE_USER_QUERY(text, auto_translate=True)
                veh_map = {
                    "SCOOTER_AUTO": ("Honda Vision", "SCOOTER_AUTO"),
                    "MOTORBIKE_MANUAL": ("Honda Wave Alpha", "MOTORBIKE_MANUAL"),
                    "SEDAN": ("Toyota Vios", "SEDAN"),
                    "SUV": ("Toyota Fortuner", "SUV"),
                }
                tier = str(parsed.get("vehicle") or "SCOOTER_AUTO").upper()
                veh_name, tier = veh_map.get(tier, ("Honda Vision", "SCOOTER_AUTO"))
                h_safe_cm = round(float(parsed.get("H_safe", 0.20)) * 100.0, 1)
                _, now_clock = _now_vn_date_time()
                dep_time = parsed.get("departure_time") or now_clock
                name_to_key = [
                    ("hang_xanh", "Ngã tư Hàng Xanh", r"hàng xanh|hang xanh"),
                    ("landmark81", "Landmark 81", r"landmark\s*81|landmark|l81"),
                    ("ftu2", "ĐH Ngoại Thương CS2", r"ngoại thương|foreign trade|ftu"),
                    ("hutech", "ĐH HUTECH", r"hutech"),
                    ("ba_chieu", "Chợ Bà Chiểu", r"bà chiểu|ba chieu"),
                    ("bx_mien_dong", "Bến Xe Miền Đông", r"miền đông|mien dong|bxmd"),
                    ("binh_trieu", "Cầu Bình Triệu", r"bình triệu|binh trieu"),
                    ("thanh_da", "Bán đảo Thanh Đa (Bình Quới)", r"bình quới|thanh đa|binh quoi|thanh da"),
                    ("seg_3", "Đường Nguyễn Gia Trí (D2)", r"\bd2\b|nguyễn gia trí|nguyen gia tri"),
                    ("ung_van_khiem", "Đường Ung Văn Khiêm", r"ung văn khiêm|ung van khiem"),
                    ("seg_16", "Đường Điện Biên Phủ", r"điện biên phủ|dien bien phu"),
                    ("seg_22", "Đường Đinh Bộ Lĩnh", r"đinh bộ lĩnh|dinh bo linh"),
                    ("seg_25", "Đường Bạch Đằng", r"bạch đằng|bach dang"),
                    ("seg_13", "Đường Xô Viết Nghệ Tĩnh", r"xô viết|xo viet|xvnt"),
                    ("seg_67", "Quốc lộ 13", r"quốc lộ 13|quoc lo 13|ql13"),
                ]
                def _match_key_and_coords(
                    name: str | None, default_key: str, default_label: str
                ) -> tuple[str, str, list[float] | None]:
                    if not name:
                        return default_key, default_label, list(LANDMARKS.get(default_key, [])) or None
                    for k, lbl, pat in name_to_key:
                        if re.search(pat, name, re.IGNORECASE):
                            return k, lbl, list(LANDMARKS.get(k, [])) or None
                    if _search_hcmc_places is not None and len(name.strip()) >= 2:
                        try:
                            geo = _search_hcmc_places(name.strip(), limit=1)
                            cands = (geo or {}).get("results") or []
                            if cands and cands[0].get("lat") is not None and cands[0].get("lon") is not None:
                                return (
                                    "custom",
                                    str(cands[0].get("name") or name),
                                    [float(cands[0]["lat"]), float(cands[0]["lon"])],
                                )
                        except Exception:
                            pass
                    return default_key, name, list(LANDMARKS.get(default_key, [])) or None

                orig_key, orig_label, orig_coords = _match_key_and_coords(
                    parsed.get("origin"), "hang_xanh", "Ngã tư Hàng Xanh"
                )
                dest_key, dest_label, dest_coords = _match_key_and_coords(
                    parsed.get("destination"), "ftu2", "ĐH Ngoại Thương CS2"
                )
                return self.send_json_response({
                    "raw_text": text,
                    "translated_text": parsed.get("translated_query"),
                    "detected_lang": parsed.get("detected_lang"),
                    "origin_key": orig_key,
                    "origin_label": orig_label,
                    "origin_coords": orig_coords,
                    "dest_key": dest_key,
                    "dest_label": dest_label,
                    "dest_coords": dest_coords,
                    "vehicle_name": veh_name,
                    "vehicle_tier": tier,
                    "h_safe_cm": h_safe_cm,
                    "departure_time": dep_time,
                    "guardrails": {
                        "confidence": 0.95 if (parsed.get("origin") and parsed.get("destination")) else 0.85,
                        "intent": "ROUTING_NAVIGATION",
                        "guardrails_passed": bool(parsed.get("guardrails_passed", True)),
                        "warnings": parsed.get("warnings", []),
                        "engine": parsed.get("parser_mode", "m6_query_parser"),
                    },
                    "parsed": True,
                })
            except Exception as _qp_exc:
                print(f"[*] Note: M6 parse_user_query fallback ({_qp_exc})")

        patterns = [
            ("hang_xanh", "Ngã tư Hàng Xanh", r"hàng xanh|hang xanh"),
            ("landmark81", "Landmark 81", r"landmark\s*81|landmark|l81"),
            ("ftu2", "ĐH Ngoại Thương CS2", r"ngoại thương|ftu"),
            ("hutech", "ĐH HUTECH", r"hutech"),
            ("ba_chieu", "Chợ Bà Chiểu", r"bà chiểu|ba chieu"),
            ("bx_mien_dong", "Bến Xe Miền Đông", r"miền đông|bxmd"),
            ("binh_trieu", "Cầu Bình Triệu", r"bình triệu|binh trieu"),
            ("thanh_da", "Bán đảo Thanh Đa (Bình Quới)", r"bình quới|thanh đa|binh quoi|thanh da"),
            ("seg_3", "Đường Nguyễn Gia Trí (D2)", r"\bd2\b|nguyễn gia trí|nguyen gia tri"),
            ("ung_van_khiem", "Đường Ung Văn Khiêm", r"ung văn khiêm|ung van khiem"),
            ("seg_16", "Đường Điện Biên Phủ", r"điện biên phủ|dien bien phu"),
            ("seg_22", "Đường Đinh Bộ Lĩnh", r"đinh bộ lĩnh|dinh bo linh"),
            ("seg_25", "Đường Bạch Đằng", r"bạch đằng|bach dang"),
            ("seg_13", "Đường Xô Viết Nghệ Tĩnh", r"xô viết|xvnt"),
            ("seg_67", "Quốc lộ 13", r"quốc lộ 13|ql13"),
        ]

        found = []
        for k, label, pat in patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                found.append((m.start(), k, label))
        found.sort()

        orig_key = "hang_xanh"
        orig_label = "Ngã tư Hàng Xanh"
        dest_key = "ftu2"
        dest_label = "ĐH Ngoại Thương CS2"

        if len(found) >= 2:
            orig_key, orig_label = found[0][1], found[0][2]
            dest_key, dest_label = found[1][1], found[1][2]
        elif len(found) == 1:
            dest_key, dest_label = found[0][1], found[0][2]

        veh_name = "Honda Vision"
        tier = "SCOOTER_AUTO"
        h_safe = 20.0
        if re.search(r"wave|future|sirius|jupiter|winner|exciter|xe số", text, re.IGNORECASE):
            veh_name = "Honda Wave Alpha"
            tier = "MOTORBIKE_MANUAL"
            h_safe = 30.0
        elif re.search(r"vios|accent|city|camry|sedan|ô tô|xe hơi", text, re.IGNORECASE):
            veh_name = "Toyota Vios"
            tier = "SEDAN"
            h_safe = 25.0
        elif re.search(r"fortuner|ranger|everest|suv|bán tải", text, re.IGNORECASE):
            veh_name = "Toyota Fortuner"
            tier = "SUV"
            h_safe = 50.0
        elif re.search(r"sh|sh mode", text, re.IGNORECASE):
            veh_name = "Honda SH 125i"
            tier = "SCOOTER_AUTO"
            h_safe = 22.0

        dep_time = "17:30"
        tm_match = re.search(r"(\d{1,2})\s*(?:h|:|giờ)(\d{2})?(?:\s*(chiều|tối|sáng))?", text, re.IGNORECASE)
        if tm_match:
            hr = int(tm_match.group(1))
            mn = int(tm_match.group(2)) if tm_match.group(2) else 0
            period = (tm_match.group(3) or "").lower()
            if period in ("chiều", "tối") and hr < 12:
                hr += 12
            dep_time = f"{hr:02d}:{mn:02d}"

        confidence = 0.98 if len(found) >= 2 else (0.85 if len(found) == 1 else 0.70)
        self.send_json_response({
            "raw_text": text,
            "origin_key": orig_key,
            "origin_label": orig_label,
            "dest_key": dest_key,
            "dest_label": dest_label,
            "vehicle_name": veh_name,
            "vehicle_tier": tier,
            "h_safe_cm": h_safe,
            "departure_time": dep_time,
            "guardrails": {
                "confidence": confidence,
                "intent": "ROUTING_NAVIGATION",
                "fallback_used": False,
                "status": "PASSED" if confidence >= 0.80 else "LOW_CONFIDENCE",
            }
        })

    def handle_departure_advisor_api(self, query_string: str):
        params = parse_qs(query_string, keep_blank_values=True)
        orig_key = params.get("orig", ["hang_xanh"])[0]
        dest_key = params.get("dest", ["ftu2"])[0]
        now_date, now_clock = _now_vn_date_time()
        date_str = params.get("date", [now_date])[0] or now_date
        time_str = params.get("time", [now_clock])[0] or now_clock
        veh_str = params.get("veh", params.get("vehicle", ["Honda Vision"]))[0]
        raw_h = params.get("custom_h", params.get("h_safe", ["20.0"]))[0]
        use_live = params.get("live", ["0"])[0] == "1"

        try:
            h_val = float(raw_h)
            h_safe_m = h_val / 100.0 if h_val > 2.0 else h_val
            if not math.isfinite(h_safe_m) or h_safe_m < 0.05:
                h_safe_m = 0.20
        except (TypeError, ValueError):
            h_safe_m = 0.20

        try:
            base_dt, eff_date, eff_time = _parse_local_datetime(date_str, time_str, default_clock="17:30")
        except ValueError:
            base_dt = datetime.now(VN_TZ)
            eff_date, eff_time = base_dt.strftime("%Y-%m-%d"), base_dt.strftime("%H:%M")

        try:
            orig_coord = endpoint(params, "orig", orig_key)
            dest_coord = endpoint(params, "dest", dest_key)
        except ValueError:
            orig_coord = LANDMARKS["hang_xanh"]
            dest_coord = LANDMARKS["ftu2"]

        default_tier = veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO"
        veh_prof = get_vehicle_clearance(
            query=veh_str,
            fallback_tier=params.get("tier", [default_tier])[0],
            custom_h_safe_m=h_safe_m,
        )
        vehicle_enum = Vehicle(veh_prof.tier)
        clearance_m = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
        clearance_cm = round(clearance_m * 100.0, 1)

        try:
            horizon_min = max(15, min(240, int(params.get("horizon_min", ["120"])[0])))
            step_min = max(5, min(60, int(params.get("step_min", ["15"])[0])))
        except ValueError:
            horizon_min, step_min = 120, 15

        offsets = list(range(0, horizon_min + 1, step_min))
        slot_dts = [base_dt + timedelta(minutes=off) for off in offsets]

        # Build hourly rainfall series across the departure window for M5 FutureFloodForecaster
        hydros = [
            compute_hydrology_snapshot(dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M"))
            for dt in slot_dts
        ]
        rain_by_hour: dict[datetime, float] = {}
        base_utc = base_dt.astimezone(timezone.utc)
        for h_off in range(-3, (horizon_min // 60) + 5):
            iv_end = base_utc + timedelta(hours=h_off)
            iv_local = iv_end.astimezone(VN_TZ)
            snap = compute_hydrology_snapshot(iv_local.strftime("%Y-%m-%d"), iv_local.strftime("%H:%M"))
            rain_by_hour[iv_end] = float(snap["rainfall_mm"])

        dry_route = None
        if ROUTER_AVAILABLE and GRAPH is not None and hasattr(GRAPH, "edges"):
            try:
                dry_route = plan_route(
                    orig_coord,
                    dest_coord,
                    base_dt.timestamp(),
                    vehicle_enum,
                    clearance_m=veh_prof.h_safe_m,
                    graph=GRAPH,
                    k_alternatives=0,
                )
            except Exception:
                dry_route = None

        dry_edges = list(dry_route.edges) if (dry_route is not None and dry_route.edges) else []
        m5_fc = get_m5_forecaster_for(
            base_dt,
            rain_series=rain_by_hour,
            use_live_rain=use_live,
        )
        m5_curve: dict[datetime, dict[str, float | None]] = {}
        if m5_fc is not None and dry_edges:
            try:
                m5_curve = m5_fc.predict_edges_at(slot_dts, edge_ids=dry_edges)
            except Exception:
                m5_curve = {}

        floods = active_floods(time.time())
        slots = []
        best_slot = None
        best_key: tuple[int, float, float] | None = None

        for off, slot_dt, hydro in zip(offsets, slot_dts, hydros):
            t_str = slot_dt.strftime("%H:%M")
            tide_m = float(hydro.get("tide_phu_an_m", 0.0))
            demo_max_cm = float(hydro.get("max_flood_depth_cm", hydro.get("primary_depth_cm", 0.0)))
            eff_drain = hydro.get("effective_drainage_mm_h")

            slot_utc = slot_dt.astimezone(timezone.utc)
            m5_edge_depths = m5_curve.get(slot_utc, {})
            m5_valid = {eid: d for eid, d in m5_edge_depths.items() if d is not None}
            m5_max_m = max(m5_valid.values(), default=0.0)
            m5_wet_count = sum(1 for d in m5_valid.values() if d >= 0.05)

            dh_dt_cm_min = None
            if m5_fc is not None and m5_valid:
                try:
                    worst_eid = max(m5_valid, key=lambda k: m5_valid[k])
                    rate = m5_fc.rising_rate(worst_eid, slot_dt, window_minutes=15.0)
                    if rate.dh_dt_cm_per_min is not None and math.isfinite(rate.dh_dt_cm_per_min):
                        dh_dt_cm_min = round(float(rate.dh_dt_cm_per_min), 3)
                except Exception:
                    dh_dt_cm_min = None

            route_eta: float | None = None
            route_dist_m: float | None = None
            route_max_cm = 0.0
            n_flood: int | None = None
            rerouted = False
            no_safe = False
            baseline_depth_cm = max(demo_max_cm, round(m5_max_m * 100.0, 1))

            if ROUTER_AVAILABLE and GRAPH is not None and hasattr(GRAPH, "edges"):
                try:
                    depths: dict[tuple[int, int, int], float] = (
                        dict.fromkeys(FLOOD_EDGES, hydro["primary_depth_m"]) if hydro["primary_depth_m"] else {}
                    )
                    for z in hydro["zones"][1:]:
                        if z["depth_m"] > 0:
                            for edge in basin_edges(GRAPH)[z["id"]]:
                                depths[edge] = max(depths.get(edge, 0.0), z["depth_m"])
                    for eid, d_m in m5_valid.items():
                        if d_m > 0.0:
                            et = edge_from_string(eid)
                            if et in GRAPH.edges:
                                depths[et] = max(depths.get(et, 0.0), d_m)
                    for (lat, lon), depth in floods.items():
                        for edge in report_edges(GRAPH, lat, lon):
                            depths[edge] = max(depths.get(edge, 0.0), depth)
                    if dry_edges:
                        dry_max_m = max((depths.get(e, 0.0) for e in dry_edges), default=0.0)
                        baseline_depth_cm = max(baseline_depth_cm, round(dry_max_m * 100.0, 1))
                    overlay = SnapshotOverlay({e: HazardState(d) for e, d in depths.items()}, False)
                    res = plan_route(
                        orig_coord,
                        dest_coord,
                        slot_dt.timestamp(),
                        vehicle_enum,
                        overlay=overlay,
                        clearance_m=veh_prof.h_safe_m,
                        graph=GRAPH,
                        k_alternatives=0,
                    )
                    if res.status.value == "NO_SAFE_ROUTE" or not math.isfinite(res.total_time_s):
                        no_safe = True
                    else:
                        route_eta = round(res.total_time_s / 60.0, 1)
                        route_dist_m = round(res.distance_m, 1)
                        route_max_cm = round(res.max_depth_m * 100.0, 1)
                        # n_flood: contiguous runs of wet edges (H >= 5 cm) on the verified path.
                        n_flood, prev_wet = 0, False
                        for e in res.edges:
                            wet = depths.get(e, 0.0) >= 0.05
                            n_flood += wet and not prev_wet
                            prev_wet = wet
                        if dry_edges:
                            rerouted = max((depths.get(e, 0.0) for e in dry_edges), default=0.0) >= clearance_m
                except Exception:
                    pass

            if no_safe:
                eta = 60.0
                status = "NO_SAFE_ROUTE"
                rank_penalty = 2
            elif route_eta is not None:
                eta = route_eta
                # A verified route satisfies I1 (H < H_safe on every edge): never "danger".
                status = "REROUTED" if rerouted else "SAFE"
                rank_penalty = 0
            else:
                is_flooded = baseline_depth_cm >= clearance_cm
                eta = round(12.5 + (baseline_depth_cm - clearance_cm) * 0.45 + 10.0, 1) if is_flooded else round(12.0 + baseline_depth_cm * 0.15, 1)
                status = "DANGER_FLOOD" if is_flooded else "SAFE"
                rank_penalty = 1 if is_flooded else 0

            slot_info = {
                "offset_min": off,
                "time": t_str,
                "tide_m": round(tide_m, 2),
                "rainfall_mm": hydro["rainfall_mm"],
                "effective_drainage_mm_h": eff_drain,
                "max_flood_cm": round(baseline_depth_cm, 1),
                "route_max_depth_cm": route_max_cm,
                "m5_baseline_max_cm": round(m5_max_m * 100.0, 1),
                "m5_wet_edge_count": m5_wet_count,
                "dh_dt_cm_per_min": dh_dt_cm_min,
                "eta_minutes": eta,
                "arrive_at": slot_dt.timestamp() + route_eta * 60.0 if route_eta is not None else None,
                "arrival_time": (
                    (slot_dt + timedelta(minutes=route_eta)).strftime("%H:%M") if route_eta is not None else None
                ),
                "n_flood": n_flood,
                "distance_m": route_dist_m,
                "is_rerouted": rerouted,
                "status": status,
                "is_golden": False,
            }
            # QĐ17: recommend the earliest arrival t0 + ETA (as services._rank_departure_slots),
            # not the shortest ride; a verified route is not penalised for baseline flooding.
            rank_arrival = off + eta if eta is not None else float("inf")
            baseline_flag = 0 if route_eta is not None else (1 if baseline_depth_cm >= clearance_cm else 0)
            rank_key = (rank_penalty, baseline_flag, rank_arrival, baseline_depth_cm)
            if best_key is None or rank_key < best_key:
                best_key = rank_key
                best_slot = slot_info
            slots.append(slot_info)

        if best_slot:
            best_slot["is_golden"] = True

        base_eta = slots[0]["eta_minutes"]
        best_eta = best_slot["eta_minutes"] if best_slot else base_eta
        time_saved = (
            round(base_eta - (best_slot["offset_min"] + best_eta), 1)
            if (base_eta is not None and best_eta is not None)
            else 0.0
        )
        rec = (
            f"Khởi hành lúc {best_slot['time']}{_advisor_arrival_phrase(time_saved)} "
            f"(ngập cực đại {best_slot['max_flood_cm']} cm, C_drain {best_slot['effective_drainage_mm_h']} mm/h)."
            if best_slot and best_slot["offset_min"] > 0
            else f"Khởi hành ngay lúc {eff_time} đang tối ưu ({slots[0]['eta_minutes']} phút, ngập {slots[0]['max_flood_cm']} cm)."
        )
        self.send_json_response({
            "base_time": eff_time,
            "date": eff_date,
            "optimal_time": best_slot["time"] if best_slot else eff_time,
            "time_saved_min": max(0.0, time_saved),
            "h_safe_cm": clearance_cm,
            "m5_engine": "FutureFloodForecaster" if m5_fc is not None else "demo_hydrology_c_drain_v2",
            "model_status": m5_fc.model_status if m5_fc is not None else "DEMO",
            "drainage_model": load_demo_drainage_model().get("method", "tide_rain_regime"),
            "slots": slots,
            "recommendation": rec,
        })

    def handle_safety_buffer_api(self, raw_payload: str):
        """Evaluate real M5 dH/dt, Safety Buffer, Point of No Return & optional Rain Surge."""
        started = time.perf_counter()
        params = _parse_any_payload(raw_payload)
        if not M5_AVAILABLE or FutureFloodForecaster is None:
            return self.send_json_response({
                "status": "M5_UNAVAILABLE",
                "error": _M5_BASE_ERROR or "FutureFloodForecaster không khả dụng.",
            })

        def _get_str(key: str, default: str = "") -> str:
            val = params.get(key, default)
            if isinstance(val, list):
                return str(val[0]) if val else default
            return default if val is None else str(val)

        now_date, now_clock = _now_vn_date_time()
        date_str = _get_str("date", now_date)
        time_str = _get_str("time", now_clock)
        veh_str = _get_str("veh", _get_str("vehicle", "SCOOTER_AUTO"))
        tier_str = _get_str("tier", veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO")
        raw_h = _get_str("custom_h", _get_str("h_safe_m", _get_str("h_safe", "")))
        use_live = _get_str("live", "0") == "1"

        try:
            eval_dt, eff_date, eff_time = _parse_local_datetime(date_str, time_str, default_clock="17:30")
            rain_surge_mm_h = float(_get_str("rain_surge_mm_h", "0") or 0.0)
            default_pre = 25.0 if rain_surge_mm_h > 0.0 else 0.0
            surge_pre_min = float(_get_str("surge_pre_min", str(default_pre)) or default_pre)
            surge_duration_min = float(_get_str("surge_duration_min", "120") or 120.0)
            lookahead_m = float(_get_str("lookahead_distance_m", "1500") or 1500.0)
            horizon_min = int(float(_get_str("horizon_minutes", "120") or 120))
            current_edge_idx = int(float(_get_str("current_edge_index", "0") or 0))
            progress_ratio_raw = _get_str("progress_ratio", "")
            progress_ratio = float(progress_ratio_raw) if progress_ratio_raw != "" else None
            if raw_h:
                h_num = float(raw_h)
                clearance_value = h_num / 100.0 if h_num > 2.0 else h_num
            else:
                clearance_value = None
            veh_prof = get_vehicle_clearance(
                query=veh_str,
                fallback_tier=tier_str,
                custom_h_safe_m=clearance_value,
            )
            vehicle_enum = Vehicle(veh_prof.tier)
        except (TypeError, ValueError) as exc:
            return self.send_json_response({"status": "INVALID_INPUT", "error": str(exc)})

        hydro = compute_hydrology_snapshot(eff_date, eff_time)
        baseline_raw = _get_str("baseline_rain_mm_h", "")
        baseline_rain_mm_h = float(baseline_raw) if baseline_raw != "" else float(hydro["rainfall_mm"])

        fc = get_m5_forecaster_for(
            eval_dt,
            baseline_rain_mm_h=baseline_rain_mm_h,
            rain_surge_mm_h=rain_surge_mm_h,
            surge_pre_minutes=surge_pre_min,
            surge_duration_minutes=surge_duration_min,
            use_live_rain=use_live,
        )
        if fc is None:
            return self.send_json_response({
                "status": "M5_UNAVAILABLE",
                "error": _M5_BASE_ERROR or "Không thể khởi tạo FutureFloodForecaster.",
            })

        # Resolve route edges: either explicitly passed by frontend or planned from orig -> dest
        raw_edges = params.get("edges")
        edge_list: list[str] = []
        if isinstance(raw_edges, list):
            edge_list = [str(e).strip() for e in raw_edges if str(e).strip()]
        elif isinstance(raw_edges, str) and raw_edges.strip():
            stripped_e = raw_edges.strip()
            if stripped_e.startswith("["):
                edge_list = [str(e).strip() for e in json.loads(stripped_e) if str(e).strip()]
            else:
                edge_list = [e.strip() for e in stripped_e.split(",") if e.strip()]

        raw_arrivals = params.get("arrival_times")
        arrival_times: list[float] | None = None
        if isinstance(raw_arrivals, list) and raw_arrivals:
            arrival_times = [float(t) for t in raw_arrivals]
        elif isinstance(raw_arrivals, str) and raw_arrivals.strip().startswith("["):
            arrival_times = [float(t) for t in json.loads(raw_arrivals)]

        route_obj = None
        orig_coord = dest_coord = None
        if not edge_list and ROUTER_AVAILABLE and GRAPH is not None:
            qs_compat = {
                k: v if isinstance(v, list) else [str(v)]
                for k, v in params.items()
                if v is not None
            }
            orig_key = _get_str("orig", "hang_xanh")
            dest_key = _get_str("dest", "ftu2")
            try:
                orig_coord = endpoint(qs_compat, "orig", orig_key)
                dest_coord = endpoint(qs_compat, "dest", dest_key)
                route_obj = plan_route(
                    orig_coord,
                    dest_coord,
                    eval_dt.timestamp(),
                    vehicle_enum,
                    clearance_m=veh_prof.h_safe_m,
                    graph=GRAPH,
                    k_alternatives=0,
                )
                edge_list = [f"{u}:{v}:{k}" for u, v, k in route_obj.edges]
            except Exception as exc:
                return self.send_json_response({"status": "INVALID_INPUT", "error": str(exc)})

        if not edge_list:
            return self.send_json_response({
                "status": "NO_EDGES",
                "error": "Không có danh sách cạnh đường để đánh giá Safety Buffer.",
            })

        if progress_ratio is not None and math.isfinite(progress_ratio):
            clamped = max(0.0, min(0.95, progress_ratio))
            current_edge_idx = min(len(edge_list) - 1, int(clamped * len(edge_list)))
        else:
            current_edge_idx = max(0, min(len(edge_list) - 1, current_edge_idx))

        try:
            if route_obj is not None:
                assessment = fc.evaluate_route_result_safety(
                    route_obj,
                    veh_prof,
                    current_edge_index=current_edge_idx,
                    current_time=eval_dt,
                    lookahead_distance_m=lookahead_m,
                    horizon_minutes=horizon_min,
                    graph=GRAPH,
                )
            else:
                upcoming = edge_list[current_edge_idx:]
                sliced_arr = None
                if arrival_times and len(arrival_times) >= current_edge_idx + len(upcoming):
                    sliced_arr = arrival_times[current_edge_idx:]
                assessment = fc.evaluate_route_safety(
                    upcoming,
                    eval_dt,
                    veh_prof,
                    arrival_times=sliced_arr,
                    lookahead_distance_m=lookahead_m,
                    horizon_minutes=horizon_min,
                    graph=GRAPH,
                )
        except Exception as exc:
            return self.send_json_response({"status": "ERROR", "error": str(exc)})

        include_edges = _get_str("include_edges", "0") == "1"
        payload = _assessment_to_payload(assessment, GRAPH, include_edges=include_edges)
        forcing_now = fc._forcing.forcing_at(eval_dt.astimezone(timezone.utc))
        eff_c_drain = None
        if effective_drainage_capacity_mm_h is not None:
            defaults = fc._config.get("defaults", {})
            base_c = float(defaults.get("drainage_capacity_mm_h", 27.5))
            offset_m = float(defaults.get("tide_to_road_offset_m", 0.89))
            eff_c_drain = round(
                effective_drainage_capacity_mm_h(
                    base_drainage_mm_h=base_c,
                    tide_level_m=forcing_now.tide_level_m,
                    rainfall_mm=forcing_now.rainfall_mm,
                    duration_hours=fc.rain_window_hours,
                    basin_connected=True,
                    drainage_model=fc._store.drainage_model,
                    road_elevation_m=2.0,
                    tide_to_road_offset_m=offset_m,
                ),
                2,
            )

        payload.update({
            "status": "OK",
            "date": eff_date,
            "time": eff_time,
            "current_edge_index": current_edge_idx,
            "total_route_edges": len(edge_list),
            "baseline_rain_mm_h": baseline_rain_mm_h,
            "rain_surge_mm_h": rain_surge_mm_h,
            "surge_pre_min": surge_pre_min,
            "tide_level_m": round(forcing_now.tide_level_m, 3) if forcing_now.tide_level_m is not None else None,
            "rainfall_1h_mm": round(forcing_now.rainfall_mm, 2) if forcing_now.rainfall_mm is not None else None,
            "effective_drainage_mm_h": eff_c_drain,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        })
        self.send_json_response(payload)

    def handle_m5_forecast_api(self, raw_payload: str):
        """Direct M5 query endpoint: H_water(edge_id, t), predict_window, rising_rate, safety_buffer."""
        started = time.perf_counter()
        params = _parse_any_payload(raw_payload)
        if not M5_AVAILABLE or FutureFloodForecaster is None:
            return self.send_json_response({
                "status": "M5_UNAVAILABLE",
                "error": _M5_BASE_ERROR or "FutureFloodForecaster không khả dụng.",
            })

        def _get_str(key: str, default: str = "") -> str:
            val = params.get(key, default)
            if isinstance(val, list):
                return str(val[0]) if val else default
            return default if val is None else str(val)

        try:
            eval_dt, eff_date, eff_time = _parse_local_datetime(
                _get_str("date", ""),
                _get_str("time", ""),
            )
            horizon_min = max(15, min(360, int(float(_get_str("horizon_min", "120") or 120))))
            step_min = max(5, min(60, int(float(_get_str("step_min", "15") or 15))))
            rain_surge_mm_h = float(_get_str("rain_surge_mm_h", "0") or 0.0)
            surge_pre_min = float(_get_str("surge_pre_min", "0") or 0.0)
            veh_str = _get_str("veh", "SCOOTER_AUTO")
            raw_h = _get_str("custom_h", "")
            clearance_value = float(raw_h) if raw_h else None
            veh_prof = get_vehicle_clearance(
                query=veh_str,
                fallback_tier=veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO",
                custom_h_safe_m=clearance_value,
            )
        except (TypeError, ValueError) as exc:
            return self.send_json_response({"status": "INVALID_INPUT", "error": str(exc)})

        edge_id = _get_str("edge_id", "").strip()
        if not edge_id:
            lat_s, lon_s = _get_str("lat", ""), _get_str("lon", "")
            if lat_s and lon_s and ROUTER_AVAILABLE and GRAPH is not None:
                try:
                    nearest = flood_edge_index(GRAPH).nearest(float(lat_s), float(lon_s))
                    edge_id = nearest.edge_id if hasattr(nearest, "edge_id") else nearest["edge_id"]
                except Exception as exc:
                    return self.send_json_response({"status": "INVALID_INPUT", "error": str(exc)})
            else:
                return self.send_json_response({
                    "status": "INVALID_INPUT",
                    "error": "Cần cung cấp edge_id hoặc cặp lat/lon.",
                })

        hydro = compute_hydrology_snapshot(eff_date, eff_time)
        live_param = _get_str("live", "auto").lower()
        live_mode = "live" if live_param in ("1", "true", "live") else ("scenario" if live_param in ("0", "false", "scenario") else "auto")
        force_refresh = _get_str("force_refresh", "0") == "1"
        fc, query_dt, weather_meta = resolve_m5_forecaster_with_meta(
            eval_dt,
            baseline_rain_mm_h=float(hydro["rainfall_mm"]),
            rain_surge_mm_h=rain_surge_mm_h,
            surge_pre_minutes=surge_pre_min,
            live_mode=live_mode,
            force_refresh=force_refresh,
        )
        if fc is None or not fc.has_edge(edge_id):
            return self.send_json_response({
                "status": "NOT_FOUND",
                "error": f"Không tìm thấy cạnh {edge_id} trong đồ thị M5.",
            })

        point = fc.predict_edge(edge_id, query_dt)
        window = fc.predict_window(edge_id, query_dt, horizon_minutes=horizon_min, step_minutes=step_min)
        rate = fc.rising_rate(edge_id, query_dt)
        buf = fc.safety_buffer(edge_id, query_dt, veh_prof)
        self.send_json_response({
            "status": "OK",
            "edge_id": edge_id,
            "date": eff_date,
            "time": eff_time,
            "weather_forecast": weather_meta,
            "forecast": {
                "valid_at": point.valid_at.isoformat(),
                "h_water_m": point.h_water_m,
                "tidal_depth_m": point.tidal_depth_m,
                "rain_ponding_m": point.rain_ponding_m,
                "tide_level_m": point.tide_level_m,
                "rainfall_mm": point.rainfall_mm,
                "data_status": point.data_status,
                "model_status": point.model_status,
                "reason_codes": list(point.reason_codes),
                "h_p10_m": point.h_p10_m,
                "h_p50_m": point.h_p50_m,
                "h_p90_m": point.h_p90_m,
                "uncertainty_m": point.uncertainty_m,
            },
            "window": [
                {
                    "valid_at": item.valid_at.isoformat(),
                    "h_water_m": item.h_water_m,
                    "tide_level_m": item.tide_level_m,
                    "rainfall_mm": item.rainfall_mm,
                    "data_status": item.data_status,
                }
                for item in window
            ],
            "rising_rate": rate.to_dict(),
            "safety_buffer": buf.to_dict(),
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        })

    def handle_m5_flood_map_api(self, raw_payload: str):
        """Return M5 flood depth for every road & flooded segment within radius (default 5 km)."""
        started = time.perf_counter()
        params = _parse_any_payload(raw_payload)
        if not M5_AVAILABLE or FutureFloodForecaster is None or not ROUTER_AVAILABLE or GRAPH is None:
            return self.send_json_response({
                "status": "M5_UNAVAILABLE",
                "error": _M5_BASE_ERROR or "M5 FutureFloodForecaster hoặc đồ thị chưa sẵn sàng.",
            })

        def _get_str(key: str, default: str = "") -> str:
            val = params.get(key, default)
            if isinstance(val, list):
                return str(val[0]) if val else default
            return default if val is None else str(val)

        try:
            eval_dt, eff_date, eff_time = _parse_local_datetime(
                _get_str("date", ""),
                _get_str("time", ""),
            )
            radius_m = max(200.0, min(15000.0, float(_get_str("radius_m", "5000") or 5000.0)))
            min_depth_cm = max(0.0, float(_get_str("min_depth_cm", "1.0") or 1.0))
            max_segments = max(50, min(4000, int(float(_get_str("max_segments", "1600") or 1600))))
            rain_surge_mm_h = max(0.0, float(_get_str("rain_surge_mm_h", "0") or 0.0))
            surge_pre_min = max(0.0, float(_get_str("surge_pre_min", "25" if rain_surge_mm_h > 0 else "0") or 0.0))
            lat_raw, lon_raw = _get_str("lat", ""), _get_str("lon", "")
            if lat_raw and lon_raw:
                center_lat, center_lon = float(lat_raw), float(lon_raw)
                if not (-90.0 <= center_lat <= 90.0 and -180.0 <= center_lon <= 180.0):
                    raise ValueError("Tọa độ tâm bán kính không hợp lệ.")
            else:
                orig_key = _get_str("orig", "hang_xanh")
                center_lat, center_lon = LANDMARKS.get(orig_key, LANDMARKS["hang_xanh"])

            veh_str = _get_str("veh", "SCOOTER_AUTO")
            raw_h = _get_str("custom_h", _get_str("h_safe", ""))
            if raw_h:
                hv = float(raw_h)
                clearance_value = hv / 100.0 if hv > 2.0 else hv
            else:
                clearance_value = None
            veh_prof = get_vehicle_clearance(
                query=veh_str,
                fallback_tier=veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO",
                custom_h_safe_m=clearance_value,
            )
            clearance_m = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
            clearance_cm = round(clearance_m * 100.0, 1)
        except (TypeError, ValueError) as exc:
            return self.send_json_response({"status": "INVALID_INPUT", "error": str(exc)})

        hydro = compute_hydrology_snapshot(eff_date, eff_time)
        live_param = _get_str("live", "auto").lower()
        live_mode = "live" if live_param in ("1", "true", "live") else ("scenario" if live_param in ("0", "false", "scenario") else "auto")
        force_refresh = _get_str("force_refresh", "0") == "1"

        fc, query_dt, weather_meta = resolve_m5_forecaster_with_meta(
            eval_dt,
            baseline_rain_mm_h=float(hydro["rainfall_mm"]),
            rain_surge_mm_h=rain_surge_mm_h,
            surge_pre_minutes=surge_pre_min,
            live_mode=live_mode,
            force_refresh=force_refresh,
        )
        if fc is None:
            return self.send_json_response({"status": "M5_UNAVAILABLE", "error": "Không khởi tạo được M5 forecaster."})

        import numpy as np

        spatial = _get_m5_edge_spatial_index(fc, GRAPH)

        mid_lat = spatial["mid_lat"]
        mid_lon = spatial["mid_lon"]
        in_graph = spatial["in_graph"]
        dlat = np.radians(mid_lat - center_lat)
        dlon = np.radians(mid_lon - center_lon) * math.cos(math.radians(center_lat))
        dist_m = 6371000.0 * np.hypot(dlat, dlon)
        in_radius = in_graph & (dist_m <= radius_m)

        radius_indices = np.flatnonzero(in_radius)
        depths_m, valid_mask = fc.depth_arrays_at(query_dt, subset_indices=radius_indices)
        valid_in_radius = in_radius & valid_mask
        depths_cm = np.where(valid_in_radius, depths_m * 100.0, -1.0)
        wet_1cm_mask = valid_in_radius & (depths_cm >= 1.0)
        wet_5cm_mask = valid_in_radius & (depths_cm >= 5.0)
        blocked_mask = valid_in_radius & (depths_m >= clearance_m)

        names = spatial["names"]
        lengths_m = spatial["lengths_m"]
        elevs_m = spatial["elevs_m"]
        coords_list = spatial["coords"]
        edge_ids = spatial["edge_ids"]

        street_acc: dict[str, dict[str, Any]] = {}
        for raw_idx in radius_indices:
            idx = int(raw_idx)
            sname = names[idx]
            if not sname:
                continue
            acc = street_acc.get(sname)
            d_cm = float(depths_cm[idx]) if valid_mask[idx] else None
            e_len = float(lengths_m[idx])
            e_dist = float(dist_m[idx])
            e_elev = float(elevs_m[idx]) if math.isfinite(elevs_m[idx]) else None
            if acc is None:
                acc = {
                    "name": sname,
                    "max_depth_cm": d_cm if d_cm is not None else 0.0,
                    "sum_depth_cm": (d_cm if (d_cm is not None and d_cm >= 1.0) else 0.0),
                    "valid_segments": 1 if d_cm is not None else 0,
                    "flooded_segments": 1 if (d_cm is not None and d_cm >= 1.0) else 0,
                    "total_segments": 1,
                    "flooded_length_m": e_len if (d_cm is not None and d_cm >= 1.0) else 0.0,
                    "total_length_m": e_len,
                    "min_distance_m": e_dist,
                    "min_elev_m": e_elev,
                    "focus_lat": float(mid_lat[idx]),
                    "focus_lon": float(mid_lon[idx]),
                    "deepest_cm": d_cm if d_cm is not None else -1.0,
                }
                street_acc[sname] = acc
            else:
                acc["total_segments"] += 1
                acc["total_length_m"] += e_len
                if e_dist < acc["min_distance_m"]:
                    acc["min_distance_m"] = e_dist
                if e_elev is not None and (acc["min_elev_m"] is None or e_elev < acc["min_elev_m"]):
                    acc["min_elev_m"] = e_elev
                if d_cm is not None:
                    acc["valid_segments"] += 1
                    if d_cm >= 1.0:
                        acc["flooded_segments"] += 1
                        acc["sum_depth_cm"] += d_cm
                        acc["flooded_length_m"] += e_len
                    if d_cm > acc["deepest_cm"]:
                        acc["deepest_cm"] = d_cm
                        acc["max_depth_cm"] = d_cm
                        acc["focus_lat"] = float(mid_lat[idx])
                        acc["focus_lon"] = float(mid_lon[idx])

        streets_out: list[dict[str, Any]] = []
        for acc in street_acc.values():
            max_cm = round(max(0.0, acc["max_depth_cm"]), 1)
            avg_cm = round(acc["sum_depth_cm"] / acc["flooded_segments"], 1) if acc["flooded_segments"] > 0 else 0.0
            streets_out.append({
                "name": acc["name"],
                "max_depth_cm": max_cm,
                "avg_depth_cm": avg_cm,
                "flooded_segments": acc["flooded_segments"],
                "total_segments": acc["total_segments"],
                "valid_segments": acc["valid_segments"],
                "flooded_length_m": int(round(acc["flooded_length_m"])),
                "min_distance_m": int(round(acc["min_distance_m"])),
                "min_elev_m": round(acc["min_elev_m"], 2) if acc["min_elev_m"] is not None else None,
                "severity": _flood_severity_band(max_cm),
                "passable": max_cm < clearance_cm,
                "focus_lat": round(acc["focus_lat"], 5),
                "focus_lon": round(acc["focus_lon"], 5),
            })

        streets_out.sort(key=lambda s: (-s["max_depth_cm"], -s["flooded_length_m"], s["min_distance_m"], s["name"]))

        candidate_indices = np.flatnonzero(valid_in_radius & (depths_cm >= min_depth_cm))
        draw_threshold_cm = min_depth_cm
        if len(candidate_indices) > max_segments:
            deeper = np.flatnonzero(valid_in_radius & (depths_cm >= max(5.0, min_depth_cm)))
            if len(deeper) > 0:
                candidate_indices = deeper
                draw_threshold_cm = max(5.0, min_depth_cm)

        if len(candidate_indices) > 0:
            order = np.argsort(-depths_cm[candidate_indices])
            picked = candidate_indices[order[:max_segments]]
        else:
            picked = np.empty(0, dtype=np.int64)

        segments_out = []
        for raw_idx in picked:
            idx = int(raw_idx)
            d_cm = round(float(depths_cm[idx]), 1)
            elev_val = round(float(elevs_m[idx]), 2) if math.isfinite(elevs_m[idx]) else None
            segments_out.append({
                "edge_id": edge_ids[idx],
                "name": names[idx] or "Hẻm / đường nhánh",
                "depth_cm": d_cm,
                "severity": _flood_severity_band(d_cm),
                "passable": d_cm < clearance_cm,
                "elev_m": elev_val,
                "distance_m": int(round(float(dist_m[idx]))),
                "coords": coords_list[idx],
            })

        max_depth_cm = round(float(depths_cm[valid_in_radius].max()), 1) if np.any(valid_in_radius) else 0.0
        max_depth_cm = max(0.0, max_depth_cm)
        self.send_json_response({
            "status": "OK",
            "date": eff_date,
            "time": eff_time,
            "center": {"lat": round(center_lat, 5), "lon": round(center_lon, 5)},
            "radius_m": int(round(radius_m)),
            "h_safe_cm": clearance_cm,
            "draw_threshold_cm": draw_threshold_cm,
            "weather_forecast": weather_meta,
            "summary": {
                "total_edges_in_radius": int(len(radius_indices)),
                "valid_edges_in_radius": int(valid_in_radius.sum()),
                "no_data_edges_in_radius": int(len(radius_indices) - int(valid_in_radius.sum())),
                "flooded_edges_1cm": int(wet_1cm_mask.sum()),
                "flooded_edges_5cm": int(wet_5cm_mask.sum()),
                "blocked_edges_for_vehicle": int(blocked_mask.sum()),
                "total_named_streets": len(streets_out),
                "flooded_named_streets": sum(1 for s in streets_out if s["max_depth_cm"] >= 1.0),
                "blocked_named_streets": sum(1 for s in streets_out if not s["passable"]),
                "max_depth_cm": max_depth_cm,
                "segments_returned": len(segments_out),
            },
            "streets": streets_out,
            "segments": segments_out,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        })

    _RSS_CACHE: dict[bool, tuple[float, dict[str, Any]]] = {}
    _RSS_CACHE_LOCK = threading.Lock()
    _RSS_CACHE_TTL_S = 300.0

    def handle_rss_flood_news_api(self, query_string: str):
        params = parse_qs(query_string)
        force_fallback = params.get("fallback", ["0"])[0] == "1"
        raw_inject = params.get("inject", ["0"])[0] == "1"
        dev_key = os.environ.get("SMARTROUTE_DEV_KEY", "").strip()
        supplied_key = (self.headers.get("X-Dev-Key") or "").strip()
        explicit_inject = bool(raw_inject and dev_key and supplied_key and hmac.compare_digest(supplied_key, dev_key))
        force_refresh = params.get("force_refresh", ["0"])[0] == "1"
        if M6_FETCH_RSS_NEWS is not None:
            try:
                now_ts = time.time()
                with self._RSS_CACHE_LOCK:
                    cached = self._RSS_CACHE.get(force_fallback)
                if (
                    cached is not None
                    and not force_refresh
                    and not explicit_inject
                    and (now_ts - cached[0]) < self._RSS_CACHE_TTL_S
                ):
                    payload = dict(cached[1], cache_hit=True, injected_count=0)
                    return self.send_json_response(payload)

                res = M6_FETCH_RSS_NEWS(
                    use_fallback_if_empty=force_fallback,
                    force_fallback=force_fallback,
                    timeout_s=5.0,
                    use_llm=False,
                )
                articles = []
                injected_count = 0
                for idx, item in enumerate(res.get("hazards", []), start=1):
                    p = item.get("parsed") or {}
                    depth_m = p.get("depth_m")
                    depth_cm = round(float(depth_m) * 100.0, 1) if depth_m is not None else 30.0
                    is_fb = bool(item.get("is_fallback", False))
                    art = {
                        "id": f"rss_{idx}",
                        "source": item.get("source", "RSS"),
                        "timestamp": item.get("published") or res.get("fetched_at", ""),
                        "headline": item.get("title", ""),
                        "url": item.get("link", ""),
                        "street": p.get("street_name") or p.get("street") or "TP.HCM",
                        "depth_cm": depth_cm,
                        "hazard_type": str(p.get("hazard_type", "FLOOD")).upper(),
                        "lat": float(p["lat"]) if p.get("lat") is not None else 10.8033,
                        "lon": float(p["lon"]) if p.get("lon") is not None else 106.7161,
                        "verified": True,
                        "is_fallback": is_fb,
                    }
                    articles.append(art)
                    # Auto-inject live RSS floods directly into server overlay + Firebase RTDB;
                    # only inject historical fallback articles when explicitly requested (?inject=1).
                    # Deduplicate against active RSS bulletins within 30 min so subsiding isn't reset.
                    if (not is_fb) or explicit_inject:
                        with REPORT_LOCK:
                            already_active = any(
                                r.is_official_bulletin
                                and r.street == art["street"]
                                and (now_ts - r.timestamp) < 1800.0
                                for r in GLOBAL_VERIFIED_REPORTS
                            )
                        if not already_active:
                            rep = HazardReport(
                                street=art["street"],
                                depth_m=art["depth_cm"] / 100.0,
                                severity="high" if art["depth_cm"] >= 30.0 else "medium",
                                timestamp=now_ts,
                                latitude=art["lat"],
                                longitude=art["lon"],
                                confidence=0.95,
                                is_official_bulletin=True,
                                verified=True,
                                hazard_type=art["hazard_type"],
                                reporter_id=f"rss:{art['source']}",
                            )
                            committed, _, _, _ = ingest_report(rep)
                            if committed:
                                injected_count += 1
                payload = {
                    "articles": articles,
                    "total": len(articles),
                    "injected_count": injected_count,
                    "cache_hit": False,
                    "mode": res.get("mode", "live_rss"),
                    "feeds_checked": res.get("feeds_checked", 0),
                    "raw_entries_scanned": res.get("raw_entries_scanned", 0),
                    "fetched_at": res.get("fetched_at", ""),
                    "status": "LIVE_FEED_READY" if not force_fallback else "FALLBACK_DEMO_MODE",
                }
                with self._RSS_CACHE_LOCK:
                    self._RSS_CACHE[force_fallback] = (now_ts, payload)
                return self.send_json_response(payload)
            except Exception as _rss_exc:
                print(f"[*] Note: M6 RSS ingestor error ({_rss_exc})")

        self.send_json_response({
            "articles": [],
            "total": 0,
            "injected_count": 0,
            "mode": "live_rss",
            "feeds_checked": 0,
            "raw_entries_scanned": 0,
            "status": "LIVE_FEED_EMPTY",
        })

    def handle_geocode_api(self, query_string: str):
        params = parse_qs(query_string)
        q = params.get("q", [""])[0].strip()
        try:
            bias_lat = float(params.get("lat", [str(_HCMC_CENTER[0])])[0])
            bias_lon = float(params.get("lon", [str(_HCMC_CENTER[1])])[0])
        except ValueError:
            bias_lat, bias_lon = _HCMC_CENTER
        try:
            limit = max(1, min(15, int(params.get("limit", ["8"])[0])))
        except ValueError:
            limit = 8
        if _search_hcmc_places is None:
            return self.send_json_response({"query": q, "results": [], "provider": "unavailable", "cached": False})
        self.send_json_response(_search_hcmc_places(q, bias_lat=bias_lat, bias_lon=bias_lon, limit=limit))

    def handle_reverse_geocode_api(self, query_string: str):
        params = parse_qs(query_string)
        try:
            lat = float(params.get("lat", [""])[0])
            lon = float(params.get("lon", [""])[0])
        except ValueError:
            return self.send_json_response({"ok": False, "error": "Invalid lat/lon"})
        label = f"{lat:.5f}, {lon:.5f}"
        subtitle = "TP. Hồ Chí Minh"
        resolved = False
        if _vietmap_reverse_geocode is not None:
            try:
                vrev = _vietmap_reverse_geocode(lat, lon)
                if vrev and vrev.get("display"):
                    label = vrev.get("name") or vrev["display"]
                    subtitle = vrev.get("address") or subtitle
                    resolved = True
            except Exception:
                pass
        if not resolved and _osm_reverse_geocode is not None:
            try:
                rev = _osm_reverse_geocode(lat, lon)
                if rev is not None:
                    street = getattr(rev, "street_name", None) or (rev.get("street_name") if isinstance(rev, dict) else None)
                    parts = [
                        p for p in (
                            getattr(rev, "ward", None) if not isinstance(rev, dict) else rev.get("ward"),
                            getattr(rev, "district", None) if not isinstance(rev, dict) else rev.get("district"),
                            getattr(rev, "city", None) if not isinstance(rev, dict) else rev.get("city"),
                        ) if p
                    ]
                    if street:
                        label = str(street)
                    if parts:
                        subtitle = ", ".join(str(p) for p in parts)
            except Exception:
                pass
        self.send_json_response({"ok": True, "lat": lat, "lon": lon, "name": label, "subtitle": subtitle})

    def send_json_response(self, data: Any, *, status: int = 200, cookies: list[str] | tuple[str, ...] = ()):
        # allow_nan=False keeps the F-0010 strict-JSON fix; cookies come from the auth feature.
        encoded = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Access-Control-Allow-Origin", "*")
        for cookie_val in cookies:
            self.send_header("Set-Cookie", cookie_val)
        self.end_headers()
        self.wfile.write(encoded)


def run_server(port=5500):
    host = os.environ.get("HOST", "0.0.0.0")
    server_address = (host, port)
    httpd = ThreadingHTTPServer(server_address, SmartRouteHandler)
    print(f"\n========================================================")
    print(f"SmartRoute Live Web Visualizer is Running!")
    print(f"Open your browser at: http://localhost:{port}/")
    print(f"========================================================\n")
    httpd.serve_forever()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5500))
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            pass
    run_server(port)

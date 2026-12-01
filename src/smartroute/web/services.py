"""Domain services enforcing strict separation between User Mode (real data) and Dev Mode (simulation)."""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any
from urllib.parse import quote
from urllib.request import Request, urlopen
from weakref import WeakKeyDictionary

from flood_predictor.demo_hydrology import (
    HYDROLOGY_BASINS,
    compute_hydrology_snapshot,
    load_demo_drainage_model,
)
from input_understanding.geocoding import GeocodingError, PhotonGeocoder
from smartroute.crowd_consensus.filter import HazardReport
from smartroute.db import (
    Database,
    HazardRepository,
    RssArticleRepository,
    TripFeedbackRepository,
    UserRepository,
    VehicleRepository,
    WeatherSnapshotRepository,
)
from smartroute.routing.areas import get_area
from smartroute.routing.config import CONFIG
from smartroute.routing.fallback import (
    astar_usable,
    demo_flood_edges,
    edges_in_zone,
    fallback_route,
    intersects_report,
    passes_zone,
)
from smartroute.routing.route_details import terrain_elevations
from smartroute.routing.types import HazardState, Vehicle, edge_from_string

from .config import ROOT_DIR, WebSettings

VN_TZ = timezone(timedelta(hours=7))
REPORT_RADIUS_M = 80.0

try:
    from flood_predictor import (
        CitywideFloodForecaster,
        DEFAULT_AREA_ID,
        FutureFloodForecaster,
        effective_drainage_capacity_mm_h,
    )
    M5_AVAILABLE = True
except Exception:
    CitywideFloodForecaster = None  # type: ignore[assignment]
    DEFAULT_AREA_ID = "binh_thanh"
    FutureFloodForecaster = None  # type: ignore[assignment]
    effective_drainage_capacity_mm_h = None  # type: ignore[assignment]
    M5_AVAILABLE = False

try:
    from smartroute.hazard_parser.llm_extractor import LLMHazardParser
    PARSER_AVAILABLE = True
except Exception:
    LLMHazardParser = None  # type: ignore[assignment]
    PARSER_AVAILABLE = False

try:
    from smartroute.hazard_parser.query_parser import parse_user_query as M6_PARSE_USER_QUERY
    from smartroute.hazard_parser.rss_ingestor import fetch_and_parse_news as M6_FETCH_RSS_NEWS
    from smartroute.hazard_parser.firebase_store import FirebaseHazardStore
except Exception:
    M6_PARSE_USER_QUERY = None  # type: ignore[assignment]
    M6_FETCH_RSS_NEWS = None  # type: ignore[assignment]
    FirebaseHazardStore = None  # type: ignore[assignment]

try:
    from input_understanding.citywide_geocoder import (
        HCMC_CENTER as _HCMC_CENTER,
        _in_hcmc as _is_in_hcmc,
        reverse_geocode_hcmc as _vietmap_reverse_geocode,
        search_hcmc_places as _search_hcmc_places,
    )
    CITYWIDE_GEOCODER_AVAILABLE = True
except Exception:
    _HCMC_CENTER = (10.7769, 106.7009)
    _is_in_hcmc = lambda lat, lon: (10.35 <= lat <= 11.17 and 106.35 <= lon <= 107.05)  # noqa: E731
    _vietmap_reverse_geocode = None  # type: ignore[assignment]
    _search_hcmc_places = None  # type: ignore[assignment]
    CITYWIDE_GEOCODER_AVAILABLE = False

try:
    from smartroute.hazard_parser.osm_reverse import reverse_geocode_coords as _osm_reverse_geocode
except Exception:
    _osm_reverse_geocode = None  # type: ignore[assignment]

try:
    from smartroute.hf_analyzer.analyzer import HazardSentimentAnalyzer
    HF_ANALYZER_IMPORT_OK = True
except Exception:
    HazardSentimentAnalyzer = None  # type: ignore[assignment]
    HF_ANALYZER_IMPORT_OK = False

try:
    from smartroute.routing.api import SnapshotOverlay, default_graph, plan_route
    from smartroute.routing.departures import plan_departures
    from smartroute.routing.edge_lookup import EdgeLookup
    from smartroute.routing.multimodal import plan_multimodal
    from smartroute.routing.temporal import ForecastOverlay
    from smartroute.underpass import extract_from_graph, warnings_for_route
    ROUTING_IMPORTS_OK = True
except Exception:
    SnapshotOverlay = None  # type: ignore[assignment]
    default_graph = None  # type: ignore[assignment]
    plan_route = None  # type: ignore[assignment]
    plan_departures = None  # type: ignore[assignment]
    plan_multimodal = None  # type: ignore[assignment]
    ForecastOverlay = None  # type: ignore[assignment]
    EdgeLookup = None  # type: ignore[assignment]
    extract_from_graph = None  # type: ignore[assignment]
    warnings_for_route = None  # type: ignore[assignment]
    ROUTING_IMPORTS_OK = False

# QĐ5: the three UI modes; the colour band follows the mode (Safe green ... Urgent red).
ALPHA_MODES: dict[str, float] = {"SAFE": 0.30, "BALANCED": 0.60, "URGENT": 0.85}
ALPHA_BANDS: dict[str, str] = {"SAFE": "GREEN", "BALANCED": "YELLOW", "URGENT": "RED", "TIME_ONLY": "RED"}


def resolve_alpha(value: Any) -> tuple[float, str]:
    """Return (alpha, mode) from a mode name or a number in [0.20, 1]; default time-only 1.0."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return 1.0, "TIME_ONLY"
    if isinstance(value, str) and value.strip().upper() in ALPHA_MODES:
        mode = value.strip().upper()
        return ALPHA_MODES[mode], mode
    alpha = float(value)
    if not math.isfinite(alpha) or not 0.20 <= alpha <= 1.0:
        raise ValueError("alpha phải nằm trong [0.20, 1] hoặc là SAFE/BALANCED/URGENT.")
    mode = next((m for m, a in ALPHA_MODES.items() if abs(a - alpha) < 1e-9), None)
    return alpha, mode or ("TIME_ONLY" if alpha == 1.0 else "CUSTOM")


def data_reason_codes(meta: dict[str, Any] | None) -> list[str]:
    """QĐ11: reason codes for missing/stale hydrology inputs (empty when all fresh)."""
    if not meta:
        return []
    codes: list[str] = []
    if meta.get("mode") == "unavailable" or meta.get("model_status") == "UNAVAILABLE":
        codes.append("M5_UNAVAILABLE")
    freshness = meta.get("freshness")
    if freshness == "UNAVAILABLE":
        codes.append("RAIN_FEED_UNAVAILABLE")
    elif freshness == "STALE" or meta.get("stale"):
        codes.append("RAIN_FEED_STALE")
    if meta.get("tide_level_m") is None:
        codes.append("TIDE_MISSING")
    if meta.get("rainfall_1h_mm") is None:
        codes.append("RAIN_MISSING")
    return list(dict.fromkeys(codes))


M5_COVERAGE_CODE = "M5_COVERAGE_INCOMPLETE"
M5_COVERAGE_MESSAGE = "Chưa đủ dữ liệu ngập trên toàn tuyến để xác nhận an toàn."


def _path_coverage(
    fc: Any, edges: Sequence[Any] | None, status: str, reasons: Sequence[str] = (),
) -> dict[str, Any]:
    """Measure M5 membership along this path; external polylines have no edge IDs."""
    total = len(edges) if edges is not None else None
    mapped = sum(1 for edge in (edges or ()) if fc is not None and fc.has_edge(edge))
    level = "NONE"
    if total == 0:
        level = "NOT_APPLICABLE"
    elif total is not None and mapped == total:
        level = "FULL"
    elif mapped:
        level = "PARTIAL"
    incomplete = level in {"PARTIAL", "NONE"}
    codes = list(dict.fromkeys([*reasons, *([M5_COVERAGE_CODE] if incomplete else [])]))
    return {
        "status": "DEGRADED_DATA" if status == "OK" and codes else status,
        "reason_codes": codes,
        "flood_coverage": {
            "status": level, "mapped_edges": mapped, "total_edges": total,
            "message_vi": M5_COVERAGE_MESSAGE if incomplete else None,
        },
    }


def _qualify_safety(safety: dict[str, Any] | None, coverage: dict[str, Any]) -> None:
    """A limited look-ahead can detect a threat, but cannot clear unknown edges."""
    if safety is None or not coverage["message_vi"]:
        return
    if safety.get("alert_level") in ("WARNING", "CRITICAL"):
        safety["message_vi"] = f"{safety['message_vi']} {M5_COVERAGE_MESSAGE}"
    else:
        safety.update(threat_status="NO_DATA", min_safety_buffer_s=None, message_vi=M5_COVERAGE_MESSAGE)


def multimodal_payload(
    orig: Any, dest: Any, depart_at: float, vehicle: Any, graph: Any, overlay: Any, clearance_m: float | None
) -> dict[str, Any] | None:
    """QĐ18: two-leg V_hub transfer when the private trip has NO_SAFE_ROUTE."""
    if plan_multimodal is None:
        return None
    try:
        plan = plan_multimodal(
            orig, dest, depart_at, vehicle, graph=graph, overlay=overlay, clearance_m=clearance_m
        )
    except (ValueError, TypeError):
        return None
    if plan.get("status") == "NO_DATA":
        return plan
    if plan.get("mode") != "multimodal":
        return {"status": plan.get("status"), "mode": plan.get("mode"), "hub": None}
    for leg in plan["legs"]:
        leg["coords"] = [list(c) for c in leg.get("coords", [])]
    return plan


def flood_segment_count(depths: list[float]) -> int:
    """Number of contiguous wet runs (H >= 0.05 m) along a route (QĐ17 n_flood)."""
    count, wet = 0, False
    for depth in depths:
        now_wet = depth >= 0.05
        count += now_wet and not wet
        wet = now_wet
    return count


# Canonical landmarks aligned across backend and integrated demo UI
LANDMARKS: dict[str, tuple[float, float]] = {
    "hang_xanh": (10.8016, 106.7115),
    "ba_chieu": (10.8005, 106.6974),
    "hutech": (10.8021, 106.7145),
    "ftu2": (10.8048, 106.7176),
    "landmark81": (10.7950, 106.7218),
    "ung_van_khiem": (10.8080, 106.7180),
    "bx_mien_dong": (10.8143, 106.7117),
    "binh_trieu": (10.8183, 106.7134),
    "thanh_da": (10.8297, 106.7360),
    "cau_sai_gon": (10.7986, 106.7267),
    "nguyen_gia_tri": (10.8042, 106.7158),
    "dien_bien_phu": (10.7991, 106.7193),
    "dinh_bo_linh": (10.8106, 106.7092),
    "bach_dang": (10.8031, 106.6995),
    "xo_viet_nghe_tinh": (10.8018, 106.7113),
    "quoc_lo_13": (10.8126, 106.7126),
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

LANDMARK_LABELS: dict[str, str] = {
    "hang_xanh": "Ngã tư Hàng Xanh",
    "ba_chieu": "Chợ Bà Chiểu",
    "hutech": "ĐH HUTECH",
    "ftu2": "ĐH Ngoại Thương CS2",
    "landmark81": "Landmark 81",
    "ung_van_khiem": "Đường Ung Văn Khiêm",
    "bx_mien_dong": "Bến xe Miền Đông",
    "binh_trieu": "Cầu Bình Triệu",
    "thanh_da": "Bán đảo Thanh Đa",
    "cau_sai_gon": "Cầu Sài Gòn",
    "nguyen_gia_tri": "Đường Nguyễn Gia Trí (D2)",
    "dien_bien_phu": "Đường Điện Biên Phủ",
    "dinh_bo_linh": "Đường Đinh Bộ Lĩnh",
    "bach_dang": "Đường Bạch Đằng",
    "xo_viet_nghe_tinh": "Đường Xô Viết Nghệ Tĩnh",
    "quoc_lo_13": "Quốc lộ 13",
}

LANDMARK_ALIASES: dict[str, str] = {
    "landmark_81": "landmark81",
    "cau_binh_trieu": "binh_trieu",
    "binh_quoi": "thanh_da",
}

# Process-wide shared heavy immutable resources (graph & compiled M5 store)
_HEAVY_LOCK = threading.Lock()
_SHARED_GRAPH: Any = None
_SHARED_GRAPH_TRIED = False
_SHARED_GRAPH_AREA: str | None = None
_SHARED_FLOOD_EDGES: tuple[tuple[int, int, int], ...] = ()
_SHARED_M5_BASE: Any = None
_SHARED_M5_LAST_FAIL: float = 0.0
_SHARED_M5_ERROR: str | None = None
_SHARED_CITYWIDE_M5: Any = None
_SHARED_CITYWIDE_M5_LAST_FAIL: float = 0.0
_SHARED_SPATIAL_CACHE: WeakKeyDictionary[Any, tuple[Any, dict[str, Any]]] = WeakKeyDictionary()
_SHARED_PARSER: Any = None
_SHARED_HF_ANALYZER: Any = None
_SHARED_HF_LAST_FAIL: float = 0.0
_SHARED_FIREBASE: Any = None
_SHARED_FIREBASE_LAST_FAIL: float = 0.0
_SHARED_INIT_RETRY_S = 60.0
_SHARED_PRECOMPUTED: dict[str, dict[str, Any]] | None = None


def get_shared_graph() -> tuple[Any, tuple[tuple[int, int, int], ...]]:
    global _SHARED_GRAPH, _SHARED_GRAPH_TRIED, _SHARED_GRAPH_AREA, _SHARED_FLOOD_EDGES
    with _HEAVY_LOCK:
        area_id = get_area().area_id
        if _SHARED_GRAPH_TRIED and _SHARED_GRAPH_AREA == area_id:
            return _SHARED_GRAPH, _SHARED_FLOOD_EDGES
        graph, flood_edges = None, ()
        if ROUTING_IMPORTS_OK and default_graph is not None:
            try:
                graph = default_graph()
                flood_edges = tuple(demo_flood_edges(graph))
            except Exception:
                logging.getLogger(__name__).exception("Unable to load the %s routing graph", area_id)
                graph, flood_edges = None, ()
        _SHARED_GRAPH, _SHARED_FLOOD_EDGES = graph, flood_edges
        _SHARED_GRAPH_AREA, _SHARED_GRAPH_TRIED = area_id, True
        return graph, flood_edges


def get_shared_parser() -> Any:
    global _SHARED_PARSER
    if _SHARED_PARSER is not None:
        return _SHARED_PARSER
    with _HEAVY_LOCK:
        if _SHARED_PARSER is None and PARSER_AVAILABLE and LLMHazardParser is not None:
            try:
                _SHARED_PARSER = LLMHazardParser()
            except Exception:
                _SHARED_PARSER = None
    return _SHARED_PARSER


def get_shared_hf_analyzer() -> Any:
    global _SHARED_HF_ANALYZER, _SHARED_HF_LAST_FAIL
    if _SHARED_HF_ANALYZER is not None:
        return _SHARED_HF_ANALYZER
    now_m = time.monotonic()
    if _SHARED_HF_LAST_FAIL > 0.0 and (now_m - _SHARED_HF_LAST_FAIL) < _SHARED_INIT_RETRY_S:
        return None
    with _HEAVY_LOCK:
        if _SHARED_HF_ANALYZER is not None:
            return _SHARED_HF_ANALYZER
        now_m = time.monotonic()
        if _SHARED_HF_LAST_FAIL > 0.0 and (now_m - _SHARED_HF_LAST_FAIL) < _SHARED_INIT_RETRY_S:
            return None
        if HF_ANALYZER_IMPORT_OK and HazardSentimentAnalyzer is not None:
            try:
                _SHARED_HF_ANALYZER = HazardSentimentAnalyzer()
            except Exception:
                _SHARED_HF_ANALYZER = None
                _SHARED_HF_LAST_FAIL = now_m
    return _SHARED_HF_ANALYZER


def get_shared_firebase_store() -> Any:
    global _SHARED_FIREBASE, _SHARED_FIREBASE_LAST_FAIL
    if _SHARED_FIREBASE is not None:
        return _SHARED_FIREBASE
    now_m = time.monotonic()
    if _SHARED_FIREBASE_LAST_FAIL > 0.0 and (now_m - _SHARED_FIREBASE_LAST_FAIL) < _SHARED_INIT_RETRY_S:
        return None
    with _HEAVY_LOCK:
        if _SHARED_FIREBASE is not None:
            return _SHARED_FIREBASE
        now_m = time.monotonic()
        if _SHARED_FIREBASE_LAST_FAIL > 0.0 and (now_m - _SHARED_FIREBASE_LAST_FAIL) < _SHARED_INIT_RETRY_S:
            return None
        if FirebaseHazardStore is not None:
            try:
                _SHARED_FIREBASE = FirebaseHazardStore()
            except Exception:
                _SHARED_FIREBASE = None
                _SHARED_FIREBASE_LAST_FAIL = now_m
    return _SHARED_FIREBASE


def load_precomputed_routes() -> dict[str, dict[str, Any]]:
    global _SHARED_PRECOMPUTED
    if _SHARED_PRECOMPUTED is not None:
        return _SHARED_PRECOMPUTED
    with _HEAVY_LOCK:
        if _SHARED_PRECOMPUTED is not None:
            return _SHARED_PRECOMPUTED
        path = ROOT_DIR / "data" / "precomputed_routes.json"
        if path.is_file():
            try:
                _SHARED_PRECOMPUTED = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                _SHARED_PRECOMPUTED = {}
        else:
            _SHARED_PRECOMPUTED = {}
    return _SHARED_PRECOMPUTED


@lru_cache(maxsize=512)
def _translate_via_google_live(text: str, source: str = "vi", target: str = "en") -> tuple[str, str]:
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


def translate_via_google(
    text: str,
    source: str = "vi",
    target: str = "en",
    *,
    allow_network: bool = True,
) -> tuple[str, str]:
    clean = (text or "").strip()
    if not clean or source == target:
        return text, "identity"
    if not allow_network:
        return text, "offline_identity"
    return _translate_via_google_live(text, source, target)


def now_vn_date_time() -> tuple[str, str]:
    now = datetime.fromtimestamp(time.time(), VN_TZ)
    return now.strftime("%Y-%m-%d"), now.strftime("%H:%M")


def parse_local_datetime(
    date_str: str = "",
    time_str: str = "",
    default_clock: str | None = None,
) -> tuple[datetime, str, str]:
    now_date, now_clock = now_vn_date_time()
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
    *,
    citywide_m5: Any = None,
    depart_dt_utc: datetime | None = None,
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
            m5_poly = None
            m5_max_d = 0.0
            if citywide_m5 is not None and depart_dt_utc is not None and coords:
                try:
                    poly_res = citywide_m5.predict_polyline(
                        [(float(c[0]), float(c[1])) for c in coords],
                        depart_dt_utc,
                        h_safe_m=clearance,
                        sample_step_m=200.0,
                    )
                    if poly_res.max_depth_m is not None:
                        m5_max_d = float(poly_res.max_depth_m)
                        m5_poly = {
                            "model_status": poly_res.model_status,
                            "coverage_sources": list(poly_res.coverage_sources),
                            "max_depth_m": round(m5_max_d, 4),
                            "flooded_sample_count": poly_res.flooded_sample_count,
                            "total_sample_count": poly_res.total_sample_count,
                            "exceeds_h_safe": poly_res.exceeds_h_safe,
                            "worst_point": (
                                {
                                    "lat": poly_res.worst_point.lat,
                                    "lon": poly_res.worst_point.lon,
                                    "h_water_m": poly_res.worst_point.h_water_m,
                                    "tide_station_id": poly_res.worst_point.tide_station_id,
                                    "model_status": poly_res.worst_point.model_status,
                                }
                                if poly_res.worst_point is not None
                                else None
                            ),
                        }
                except Exception:
                    m5_poly = None
            eff_depth = max(rep_d, m5_max_d)
            return {
                **_path_coverage(None, None, "NO_SAFE_ROUTE" if eff_depth >= clearance else "OK",
                                 snapshot.get("reason_codes", [])),
                "coords": coords,
                "distance_m": dist_m,
                "total_time_s": dur_s,
                "eta_minutes": max(1, int(dur_s / 60 + 0.5)) if dist_m > 0 else 0,
                "edges": [],
                "arrival_times": [],
                "reported_depth_m": rep_d,
                "effective_depth_m": eff_depth,
                "m5_poly": m5_poly,
                "blocked": eff_depth >= clearance,
                "details": {
                    "edge_count": len(coords),
                    "terrain_edges": 0,
                    "terrain_min_m": None,
                    "terrain_max_m": None,
                    "signal_count": 0,
                    "signal_s": 0.0,
                    "water_delay_s": 0.0,
                    "max_depth_cm": round(eff_depth * 100.0, 1),
                    "underpasses": [],
                },
            }

        formatted = [_fmt(r) for r in routes]
        safe_routes = [r for r in formatted if not r["blocked"]]
        if not safe_routes:
            worst = formatted[0]
            return {
                **snapshot,
                "coords": [],
                "distance_m": 0.0,
                "total_time_s": 0.0,
                "eta_minutes": 0,
                "edges": [],
                "arrival_times": [],
                "details": worst["details"],
                "engine": "osrm_citywide",
                "status": "NO_SAFE_ROUTE",
                "reason_codes": worst["reason_codes"],
                "flood_coverage": worst["flood_coverage"],
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                "reported_depth_on_route_cm": round(worst["reported_depth_m"] * 100.0, 1),
                "max_depth_m": worst["effective_depth_m"],
                "margin_m": round(clearance - worst["effective_depth_m"], 3),
                "is_rerouted": False,
                "comparison": None,
                "crosses_flood_zone": True,
                "flood_depth_cm": round(flood_depth * 100),
                "vehicle_safe_cm": round(veh_prof.h_safe_m * 100),
                "m5_safety": worst["m5_poly"],
                "alert": {
                    "triggered": True,
                    "message": "Mọi tuyến khả dụng đều ngập vượt ngưỡng an toàn của phương tiện.",
                },
                "explanation": "Không tìm thấy tuyến đường an toàn vượt qua các vùng ngập hiện tại (NO_SAFE_ROUTE).",
            }
        chosen = safe_routes[0]
        alt = next((r for r in formatted if r is not chosen), None)
        rerouted = bool(formatted[0]["blocked"] and not chosen["blocked"])
        comparison = (
            {**alt, "depth_cm": round(alt["effective_depth_m"] * 100.0, 1)}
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
            "status": chosen["status"],
            "reason_codes": chosen["reason_codes"],
            "flood_coverage": chosen["flood_coverage"],
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "reported_depth_on_route_cm": round(chosen["reported_depth_m"] * 100.0, 1),
            "max_depth_m": chosen["effective_depth_m"],
            "margin_m": round(clearance - chosen["effective_depth_m"], 3),
            "is_rerouted": rerouted,
            "comparison": comparison,
            "crosses_flood_zone": chosen["effective_depth_m"] > 0,
            "flood_depth_cm": round(flood_depth * 100),
            "vehicle_safe_cm": round(veh_prof.h_safe_m * 100),
            "m5_safety": chosen["m5_poly"],
            "alert": {"triggered": rerouted, "message": "Đã đổi tuyến né điểm ngập." if rerouted else ""},
            "explanation": (
                "City-wide HCMC routing (OSRM + M5 multi-station/FABDEM + live Firebase/RSS overlay)."
                if chosen["m5_poly"] is not None
                else "City-wide HCMC routing (OSRM + live Firebase/RSS overlay; outside M5 DEM coverage)."
            ),
        }
    except Exception:
        return None


def get_shared_m5_base(area_id: str = DEFAULT_AREA_ID) -> tuple[Any, str | None]:
    global _SHARED_M5_BASE, _SHARED_M5_LAST_FAIL, _SHARED_M5_ERROR
    if not M5_AVAILABLE or FutureFloodForecaster is None:
        return None, "M5 FutureFloodForecaster unavailable"
    if _SHARED_M5_BASE is not None and _SHARED_M5_BASE.area_id == area_id:
        return _SHARED_M5_BASE, None
    with _HEAVY_LOCK:
        if _SHARED_M5_BASE is not None and _SHARED_M5_BASE.area_id == area_id:
            return _SHARED_M5_BASE, None
        now_m = time.monotonic()
        if area_id == DEFAULT_AREA_ID and _SHARED_M5_LAST_FAIL > 0.0 and (now_m - _SHARED_M5_LAST_FAIL) < _SHARED_INIT_RETRY_S:
            return None, _SHARED_M5_ERROR
        try:
            anchor = datetime(2026, 11, 21, 10, 0, tzinfo=VN_TZ)
            seed = {anchor + timedelta(hours=h): 0.0 for h in range(-3, 8)}
            fc = FutureFloodForecaster.for_area(
                area_id=area_id,
                as_of=anchor,
                rain_series=seed,
                preload_area=True,
                enforce_as_of_not_future=False,
            )
            if area_id == DEFAULT_AREA_ID:
                _SHARED_M5_BASE = fc
                _SHARED_M5_LAST_FAIL = 0.0
            return fc, None
        except Exception as exc:
            _SHARED_M5_ERROR = str(exc)
            if area_id == DEFAULT_AREA_ID:
                _SHARED_M5_LAST_FAIL = now_m
            return None, str(exc)


def get_shared_citywide_m5() -> Any:
    global _SHARED_CITYWIDE_M5, _SHARED_CITYWIDE_M5_LAST_FAIL
    if not M5_AVAILABLE or CitywideFloodForecaster is None:
        return None
    if _SHARED_CITYWIDE_M5 is not None:
        return _SHARED_CITYWIDE_M5
    now_m = time.monotonic()
    if _SHARED_CITYWIDE_M5_LAST_FAIL > 0.0 and (now_m - _SHARED_CITYWIDE_M5_LAST_FAIL) < _SHARED_INIT_RETRY_S:
        return None
    with _HEAVY_LOCK:
        if _SHARED_CITYWIDE_M5 is not None:
            return _SHARED_CITYWIDE_M5
        now_m = time.monotonic()
        if _SHARED_CITYWIDE_M5_LAST_FAIL > 0.0 and (now_m - _SHARED_CITYWIDE_M5_LAST_FAIL) < _SHARED_INIT_RETRY_S:
            return None
        try:
            anchor = datetime.now(timezone.utc)
            seed = {anchor + timedelta(hours=h): 0.0 for h in range(-3, 8)}
            _SHARED_CITYWIDE_M5 = CitywideFloodForecaster(
                as_of=anchor,
                rain_series=seed,
                enforce_as_of_not_future=False,
            )
            return _SHARED_CITYWIDE_M5
        except Exception:
            _SHARED_CITYWIDE_M5_LAST_FAIL = now_m
            return None


@lru_cache(maxsize=1)
def _edge_lookup(graph: Any) -> Any:
    return EdgeLookup(graph, graph_version="smartroute-prod")


@lru_cache(maxsize=256)
def report_edges(graph: Any, lat: float, lon: float) -> tuple[tuple[int, int, int], ...]:
    ids = _edge_lookup(graph).within_radius(lat, lon, REPORT_RADIUS_M * 1.01)
    hits: list[tuple[int, int, int]] = []
    for edge_id in ids:
        u, v, k = edge_from_string(edge_id)
        geom = graph.edges[u, v, k].get("geometry")
        coords = (
            [(y, x) for x, y in geom.coords]
            if geom is not None
            else [(graph.nodes[n]["y"], graph.nodes[n]["x"]) for n in (u, v)]
        )
        if intersects_report(coords, lat, lon, REPORT_RADIUS_M):
            hits.append((u, v, k))
    return tuple(hits)


@lru_cache(maxsize=1)
def _basin_edges(graph: Any) -> dict[str, tuple[tuple[int, int, int], ...]]:
    return {b["id"]: tuple(edges_in_zone(graph, b["lat"], b["lon"], b["radius_m"])) for b in HYDROLOGY_BASINS[1:]}


@lru_cache(maxsize=1)
def _underpasses(graph: Any) -> Any:
    return extract_from_graph(graph)


def _simplify_polyline(coords: list[list[float]], max_pts: int = 8) -> list[list[float]]:
    if len(coords) <= max_pts:
        return coords
    step = (len(coords) - 1) / float(max_pts - 1)
    return [coords[int(round(i * step))] for i in range(max_pts)]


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


def _get_spatial_index(fc: Any, graph: Any) -> dict[str, Any]:
    with _HEAVY_LOCK:
        cached = _SHARED_SPATIAL_CACHE.get(graph)
        if cached is not None and cached[0] is fc._store:
            return cached[1]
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
        _SHARED_SPATIAL_CACHE[graph] = (fc._store, built)
        return built


def _build_weather_meta(
    fc: Any,
    query_dt_utc: datetime,
    *,
    mode: str,
    freshness: str,
    policy: str,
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
        "data_source_policy": policy,
        "mode": mode,
        "freshness": freshness,
        "provider": capture.provider if capture is not None else ("utide_only" if policy == "REAL_ONLY" else "scenario"),
        "model_status": fc.model_status,
        "as_of_utc": fc.as_of.isoformat(),
        "valid_at_utc": query_dt_utc.isoformat(),
        "lead_hours": round(float(forcing.lead_hours), 3),
        "within_horizon": bool(forcing.within_horizon),
        "stale": bool(forcing.stale) or freshness in ("STALE", "UNAVAILABLE"),
        "tide_level_m": round(float(forcing.tide_level_m), 3) if forcing.tide_level_m is not None else None,
        "tide_method": forcing.tide_method,
        "rainfall_1h_mm": round(float(forcing.rainfall_mm), 2) if forcing.rainfall_mm is not None else None,
        "effective_drainage_mm_h": eff_c_drain,
        "capture_file": capture.path.name if capture is not None else None,
        "cache_hit": bool(capture.cache_hit) if capture is not None else None,
        "fallback_used": bool(capture.fallback_used) if capture is not None else (freshness != "LIVE"),
        "fallback_reason": fallback_reason or (capture.error if capture is not None else None),
    }


def _merge_m5_depths(
    fc: Any,
    query_dt_utc: datetime,
    depths: dict[tuple[int, int, int], float],
    graph: Any,
    *,
    min_depth_m: float = 0.01,
) -> int:
    if fc is None or graph is None:
        return 0
    arr_depths, valid_mask = fc.depth_arrays_at(query_dt_utc)
    edge_tuples = fc._store._vec_edge_tuples
    wet_added = 0
    for idx in range(len(arr_depths)):
        if not valid_mask[idx]:
            continue
        h_val = float(arr_depths[idx])
        if h_val < min_depth_m:
            continue
        et = edge_tuples[idx]
        if et is not None and et in graph.edges:
            if h_val > depths.get(et, 0.0):
                depths[et] = h_val
            wet_added += 1
    return wet_added


def resolve_endpoint(
    key: str | None,
    lat: float | None,
    lon: float | None,
) -> tuple[float, float]:
    if lat is not None or lon is not None:
        if lat is None or lon is None:
            raise ValueError("Cần nhập cả vĩ độ và kinh độ.")
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise ValueError("Tọa độ không hợp lệ.")
        return float(lat), float(lon)
    norm_key = LANDMARK_ALIASES.get((key or "").strip(), (key or "").strip())
    if norm_key in LANDMARKS:
        return LANDMARKS[norm_key]
    raise ValueError(f"Địa điểm không hợp lệ: {key}")


class RuntimeResources:
    """Container wiring DB repositories, graph, M5 forecaster, parser, and geocoder."""

    def __init__(self, settings: WebSettings, *, db: Database | None = None) -> None:
        self.settings = settings
        self.db = db if db is not None else Database(settings.db_path)
        self.users = UserRepository(self.db)
        self.vehicles = VehicleRepository(self.db)
        self.hazards = HazardRepository(
            self.db,
            quorum_count=2,
            max_distance_m=50.0,
            max_time_window_s=300.0,
            verified_ttl_s=float(CONFIG["overlay"]["ttl_s"]),
            decay_per_min=float(CONFIG["overlay"]["decay_per_min"]),
        )
        self.weather_repo = WeatherSnapshotRepository(self.db)
        self.rss_repo = RssArticleRepository(self.db)
        self.feedback_repo = TripFeedbackRepository(self.db)
        self.geocoder = PhotonGeocoder(cache_dir=str(ROOT_DIR / "data" / "geocoding"))

        self._live_lock = threading.Lock()
        self._live_fc: Any = None
        self._live_last_check: float = 0.0
        self._live_error: str | None = None
        self._rss_cache: dict[bool, tuple[float, dict[str, Any]]] = {}
        self._rss_cache_ttl_s: float = 300.0
        self._rss_lock = threading.Lock()

        # Optionally bootstrap dev admin account from env
        if settings.dev_admin_username and settings.dev_admin_password:
            if self.users.get_by_username(settings.dev_admin_username) is None:
                try:
                    self.users.create_user(
                        settings.dev_admin_username,
                        settings.dev_admin_password,
                        role="dev",
                    )
                except ValueError:
                    pass

        # Optionally hydrate active verified hazards from Firebase RTDB into prod DB
        if settings.allow_live_network:
            self._hydrate_from_firebase()

    def _hydrate_from_firebase(self) -> int:
        fb = self.firebase_store
        if fb is None or not getattr(fb, "is_configured", False):
            return 0
        hydrated = 0
        try:
            fb_res = fb.load_active_hazards()
            records = fb_res.get("hazards", []) if isinstance(fb_res, dict) else []
            existing = self.hazards.list_reports(environment="prod", status="verified", limit=200)
            for rec in records:
                lat, lon = rec.get("lat"), rec.get("lon")
                if lat is None or lon is None:
                    continue
                street = str(rec.get("street", "Unknown"))
                ts = float(rec.get("timestamp", time.time()))
                if any(
                    r.get("street_name") == street and abs(float(r.get("created_at_epoch", 0.0)) - ts) < 120.0
                    for r in existing
                ):
                    continue
                rep = HazardReport(
                    street=street,
                    depth_m=float(rec.get("depth_m", 0.30)),
                    severity=str(rec.get("severity", "medium")),
                    timestamp=ts,
                    latitude=float(lat),
                    longitude=float(lon),
                    confidence=float(rec.get("confidence", 0.85)),
                    is_official_bulletin=True,
                    verified=True,
                    hazard_type=str(rec.get("hazard_type", "FLOOD")).upper(),
                    reporter_id=str(rec.get("reporter_id", "firebase_sync")),
                )
                self.hazards.ingest_report(
                    rep,
                    environment="prod",
                    reporter_id=rep.reporter_id or "firebase_sync",
                    source_type="rss" if str(rec.get("source", "")).lower() == "rss" else "crowd",
                    require_distinct_reporters=False,
                )
                hydrated += 1
        except Exception:
            return hydrated
        return hydrated

    def sync_hazard_to_firebase(self, report: HazardReport) -> None:
        if not self.settings.allow_live_network:
            return
        fb = self.firebase_store
        if fb is None or not getattr(fb, "is_configured", False):
            return
        try:
            fb.save_hazard({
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
        except Exception:
            pass

    @property
    def graph(self) -> Any:
        g, _ = get_shared_graph()
        return g

    @property
    def flood_edges(self) -> tuple[tuple[int, int, int], ...]:
        _, fe = get_shared_graph()
        return fe

    @property
    def parser(self) -> Any:
        return get_shared_parser()

    @property
    def hf_analyzer(self) -> Any:
        return get_shared_hf_analyzer()

    @property
    def firebase_store(self) -> Any:
        return get_shared_firebase_store()

    @property
    def firebase_configured(self) -> bool:
        fb = self.firebase_store
        return bool(fb is not None and getattr(fb, "is_configured", False))

    @property
    def router_available(self) -> bool:
        return self.graph is not None and plan_route is not None

    @property
    def m5_available(self) -> bool:
        fc, _ = get_shared_m5_base()
        return fc is not None

    def list_active_floods_at(
        self,
        now: float,
        at: float | None = None,
        *,
        environment: str = "prod",
        sim_session_id: str | None = None,
        include_prod_in_dev: bool = False,
    ) -> dict[tuple[float, float], float]:
        """Return active verified floods evaluated against departure instant `at` with 15-min grace window."""
        eval_at = now if at is None else at
        rows = self.hazards.list_reports(
            now=now,
            environment=environment,
            sim_session_id=sim_session_id,
            status="verified",
            hazard_type="FLOOD",
            include_prod_in_dev=include_prod_in_dev,
        )
        ttl_s = float(CONFIG["overlay"]["ttl_s"])
        decay_per_min = float(CONFIG["overlay"]["decay_per_min"])
        depths: dict[tuple[float, float], float] = {}
        for r in rows:
            created = float(r["created_at_epoch"])
            if not (0.0 <= now - created < ttl_s):
                continue
            age = eval_at - created
            if -900.0 <= age < 0.0:
                age = 0.0
            if not (0.0 <= age < ttl_s):
                continue
            lat, lon = r["latitude"], r["longitude"]
            depth_m = float(r["depth_m"])
            if lat is None or lon is None or not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                continue
            if not math.isfinite(depth_m) or depth_m <= 0.0:
                continue
            decayed = depth_m * math.exp(-decay_per_min * age / 60.0)
            point = (float(lat), float(lon))
            depths[point] = max(depths.get(point, 0.0), decayed)
        return depths

    def resolve_m5_auto(
        self,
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
        """Integrated auto resolver: uses live Open-Meteo within 0..6h of now, else scenario."""
        base, _ = get_shared_m5_base(area_id)
        dt_utc = (
            eval_dt.astimezone(timezone.utc)
            if eval_dt.tzinfo
            else eval_dt.replace(tzinfo=VN_TZ).astimezone(timezone.utc)
        )
        if base is None:
            return None, dt_utc, None

        now_utc = datetime.now(timezone.utc)
        delta_s = (dt_utc - now_utc).total_seconds()
        in_live_window = -900.0 <= delta_s <= float(base.max_lead_hours) * 3600.0
        fallback_reason: str | None = None

        if live_mode == "live" or (live_mode == "auto" and in_live_window):
            live_fc, live_err = self.get_live_m5_forecaster(force_refresh=force_refresh)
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
                    capture = fc.last_rain_capture
                    freshness = (
                        "STALE"
                        if (capture is not None and capture.fallback_used)
                        else ("CACHED" if (capture is not None and capture.cache_hit) else "LIVE")
                    )
                    meta = _build_weather_meta(
                        fc, query_dt, mode=mode, freshness=freshness, policy="AUTO_LIVE_OR_SCENARIO"
                    )
                    if capture is not None:
                        meta["capture_available_at_utc"] = capture.available_at.isoformat()
                    self._persist_weather_snapshot(meta, query_dt)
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
        meta = _build_weather_meta(
            fc,
            dt_utc,
            mode=mode,
            freshness="SIMULATED",
            policy="AUTO_LIVE_OR_SCENARIO",
            fallback_reason=fallback_reason,
        )
        return fc, dt_utc, meta

    def get_live_m5_forecaster(
        self,
        *,
        force_refresh: bool = False,
        cache_ttl_minutes: float = 30.0,
    ) -> tuple[Any, str | None]:
        """Fetch/reuse Open-Meteo live M5 forecaster strictly for real-world forecasts."""
        base, err = get_shared_m5_base()
        if base is None:
            return None, err or "M5 unavailable"
        if not self.settings.allow_live_network:
            return None, "live_network_disabled"
        requested_at = time.monotonic()
        with self._live_lock:
            age = time.monotonic() - self._live_last_check
            # Concurrent callers share the completed attempt, including a manual refresh.
            if self._live_last_check >= requested_at or (not force_refresh and self._live_error and age < 15.0):
                return self._live_fc, self._live_error
            if (
                not force_refresh
                and self._live_fc is not None
                and age < min(300.0, cache_ttl_minutes * 60.0)
            ):
                return self._live_fc, None
            try:
                live_fc = base.for_live_rain_refresh()
                capture = live_fc.refresh_rain_forecast(
                    provider="open-meteo",
                    cache_ttl_minutes=cache_ttl_minutes,
                    force_refresh=force_refresh,
                    allow_stale_fallback=True,
                    request_timeout_s=4.0,
                )
                self._live_fc = live_fc
                self._live_error = capture.error if capture.fallback_used else None
            except Exception as exc:
                self._live_fc = None
                self._live_error = str(exc)
            self._live_last_check = time.monotonic()
            return self._live_fc, self._live_error

    def resolve_production_hydrology(
        self,
        depart_dt_vn: datetime,
        *,
        force_refresh: bool = False,
    ) -> tuple[Any, datetime, dict[str, Any]]:
        """STRICT REAL-DATA POLICY for User Mode: never falls back to synthetic demo_hydrology."""
        now_utc = datetime.now(timezone.utc)
        dt_utc = depart_dt_vn.astimezone(timezone.utc)
        delta_s = (dt_utc - now_utc).total_seconds()
        if delta_s < -900.0 or delta_s > 6.0 * 3600.0:
            raise ValueError(
                "Chế độ người dùng thực tế chỉ hỗ trợ thời gian khởi hành trong khoảng hiện tại đến +6 giờ tới."
            )

        live_fc, live_err = self.get_live_m5_forecaster(force_refresh=force_refresh)
        if live_fc is not None:
            query_dt = max(dt_utc, live_fc.as_of)
            capture = live_fc.last_rain_capture
            freshness = "STALE" if (capture is not None and capture.fallback_used) else (
                "CACHED" if (capture is not None and capture.cache_hit) else "LIVE"
            )
            meta = _build_weather_meta(
                live_fc,
                query_dt,
                mode="live_open_meteo",
                freshness=freshness,
                policy="REAL_ONLY",
            )
            self._persist_weather_snapshot(meta, query_dt)
            return live_fc, query_dt, meta

        # Live Open-Meteo unavailable: degrade honestly using astronomical tide + zero assumed rain (NEVER demo_hydrology)
        base, base_err = get_shared_m5_base()
        if base is not None:
            latest_snap = self.weather_repo.get_latest(provider="open-meteo", area_id=DEFAULT_AREA_ID)
            rain_val = float(latest_snap["rainfall_1h_mm"]) if (latest_snap and latest_snap.get("rainfall_1h_mm") is not None) else 0.0
            series = {dt_utc + timedelta(hours=h): rain_val for h in range(-3, 8)}
            degraded_fc = base.with_rain_series(series, as_of=dt_utc, apply_rain_bias=False)
            freshness = "STALE" if latest_snap else "UNAVAILABLE"
            meta = _build_weather_meta(
                degraded_fc,
                dt_utc,
                mode="degraded_real_only",
                freshness=freshness,
                policy="REAL_ONLY",
                fallback_reason=live_err or "open_meteo_unavailable",
            )
            return degraded_fc, dt_utc, meta

        meta = {
            "data_source_policy": "REAL_ONLY",
            "mode": "unavailable",
            "freshness": "UNAVAILABLE",
            "provider": "none",
            "model_status": "UNAVAILABLE",
            "valid_at_utc": dt_utc.isoformat(),
            "stale": True,
            "tide_level_m": None,
            "rainfall_1h_mm": None,
            "effective_drainage_mm_h": None,
            "fallback_used": True,
            "fallback_reason": base_err or live_err or "m5_unavailable",
        }
        return None, dt_utc, meta

    def resolve_dev_hydrology(
        self,
        depart_dt_vn: datetime,
        *,
        rain_surge_mm_h: float = 0.0,
        surge_pre_minutes: float = 25.0,
        surge_duration_minutes: float = 120.0,
        use_demo_scenario: bool = True,
    ) -> tuple[Any, datetime, dict[str, Any], dict[str, Any] | None]:
        """DEV SIMULATION POLICY: supports synthetic demo_hydrology + arbitrary dates + rain surge."""
        dt_utc = depart_dt_vn.astimezone(timezone.utc)
        hydro_demo = (
            compute_hydrology_snapshot(depart_dt_vn.strftime("%Y-%m-%d"), depart_dt_vn.strftime("%H:%M"))
            if use_demo_scenario
            else None
        )
        base_rain = float(hydro_demo["rainfall_mm"]) if hydro_demo else 0.0
        base, base_err = get_shared_m5_base()
        if base is None:
            meta = {
                "data_source_policy": "DEV_SIMULATION",
                "mode": "scenario_fallback",
                "freshness": "SIMULATED",
                "provider": "demo_hydrology",
                "valid_at_utc": dt_utc.isoformat(),
                "stale": False,
                "fallback_reason": base_err,
            }
            return None, dt_utc, meta, hydro_demo

        series = {dt_utc + timedelta(hours=h): base_rain for h in range(-3, 8)}
        fc = base.with_rain_series(series, as_of=dt_utc, apply_rain_bias=False)
        mode = "dev_scenario"
        if rain_surge_mm_h > 0.0:
            fc = fc.with_rain_surge(
                intensity_mm_h=float(rain_surge_mm_h),
                start=dt_utc - timedelta(minutes=max(0.0, float(surge_pre_minutes))),
                duration_minutes=max(1.0, float(surge_duration_minutes)),
                baseline_mm_h=base_rain,
                as_of=dt_utc,
            )
            mode = "dev_scenario_with_surge"
        meta = _build_weather_meta(
            fc,
            dt_utc,
            mode=mode,
            freshness="SIMULATED",
            policy="DEV_SIMULATION",
        )
        return fc, dt_utc, meta, hydro_demo

    def cross_check_report_anomaly(
        self,
        *,
        hazard_type: str,
        depth_m: float,
        latitude: float | None,
        longitude: float | None,
    ) -> str | None:
        """Cross-check crowd flood claim against real M5 hydrology for anomaly detection."""
        if hazard_type.upper() != "FLOOD" or depth_m < 0.25:
            return None
        if latitude is None or longitude is None:
            return None
        try:
            now_vn = datetime.now(VN_TZ)
            fc, query_dt, meta = self.resolve_production_hydrology(now_vn)
            if fc is None or meta.get("freshness") == "UNAVAILABLE":
                return None
            rain = meta.get("rainfall_1h_mm")
            tide = meta.get("tide_level_m")
            if rain is not None and tide is not None and rain < 2.0 and tide < 1.30:
                return "DRY_WEATHER_ANOMALY"
        except Exception:
            return None
        return None

    def plan_route_for_mode(
        self,
        *,
        mode: str,
        orig_coord: tuple[float, float],
        dest_coord: tuple[float, float],
        depart_dt_vn: datetime,
        veh_query: str,
        fallback_tier: str,
        custom_h_safe_m: float | None,
        user_id: str | None = None,
        want_alternatives: bool = True,
        sim_session_id: str | None = None,
        include_prod_in_dev: bool = False,
        rain_surge_mm_h: float = 0.0,
        surge_pre_min: float = 25.0,
        use_demo_scenario: bool = True,
        inspect_algo: bool = False,
        alpha: Any = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        alpha_value, alpha_mode = resolve_alpha(alpha)
        if mode not in ("prod", "dev"):
            raise ValueError("mode phải là 'prod' hoặc 'dev'.")
        if not self.router_available:
            return {
                "status": "ROUTING_UNAVAILABLE",
                "mode": mode,
                "coords": [],
                "explanation": "Đồ thị định tuyến Bình Thạnh chưa sẵn sàng.",
            }

        veh_prof = self.vehicles.resolve_clearance(
            veh_query,
            fallback_tier=fallback_tier,
            custom_h_safe_m=custom_h_safe_m,
            user_id=user_id,
            record_unlisted=(mode == "prod"),
        )
        vehicle_enum = Vehicle(veh_prof.tier)
        clearance = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])

        t_now = time.time()
        depart_at = depart_dt_vn.timestamp()
        depths: dict[tuple[int, int, int], float] = {}
        hydro_demo: dict[str, Any] | None = None

        reason_codes: list[str] = []
        if mode == "prod":
            m5_fc, query_dt, weather_meta = self.resolve_production_hydrology(depart_dt_vn)
            # QĐ11 fail-closed: missing/stale feeds keep the last hazards and degrade status.
            reason_codes = data_reason_codes(weather_meta)
            floods = self.hazards.list_active_floods(
                t_now, environment="prod", hold_last_known=bool(reason_codes)
            )
        else:
            m5_fc, query_dt, weather_meta, hydro_demo = self.resolve_dev_hydrology(
                depart_dt_vn,
                rain_surge_mm_h=rain_surge_mm_h,
                surge_pre_minutes=surge_pre_min,
                use_demo_scenario=use_demo_scenario,
            )
            floods = self.hazards.list_active_floods(
                t_now,
                environment="dev",
                sim_session_id=sim_session_id,
                include_prod_in_dev=include_prod_in_dev,
            )
            if hydro_demo is not None:
                primary_depth = float(hydro_demo.get("primary_depth_m", 0.0))
                if primary_depth > 0.0:
                    for e in self.flood_edges:
                        depths[e] = max(depths.get(e, 0.0), primary_depth)
                for z in hydro_demo.get("zones", [])[1:]:
                    if z["depth_m"] > 0.0:
                        for e in _basin_edges(self.graph)[z["id"]]:
                            depths[e] = max(depths.get(e, 0.0), float(z["depth_m"]))

        # Fuse verified crowd/official/RSS floods from the isolated DB partition
        for (lat, lon), depth in floods.items():
            for edge in report_edges(self.graph, lat, lon):
                depths[edge] = max(depths.get(edge, 0.0), depth)

        # Fuse M5 hydrology depths (always fused in prod when available, and in dev on surge/overlay)
        m5_wet_fused = 0
        if m5_fc is not None:
            m5_wet_fused = _merge_m5_depths(m5_fc, query_dt, depths, self.graph)

        pruned_edge_count = sum(1 for d in depths.values() if d >= clearance)
        overlay = SnapshotOverlay(
            {edge: HazardState(depth) for edge, depth in depths.items()}, bool(reason_codes)
        )
        res = plan_route(
            orig_coord,
            dest_coord,
            depart_at,
            vehicle_enum,
            overlay=overlay,
            clearance_m=veh_prof.h_safe_m,
            graph=self.graph,
            k_alternatives=2 if want_alternatives else 0,
            alpha=alpha_value,
            data_reason_codes=reason_codes,
        )

        snapshot = {
            "mode": mode,
            "data_source_policy": weather_meta.get("data_source_policy"),
            "weather_forecast": weather_meta,
            "verified_flood_count": len(floods),
            "verified_floods": [
                {"lat": lat, "lon": lon, "radiusM": REPORT_RADIUS_M, "depthCm": round(depth * 100.0, 1)}
                for (lat, lon), depth in sorted(floods.items())
            ],
            "depart_at": depart_at,
            "observed_at": t_now,
            "alpha": alpha_value,
            "alpha_mode": alpha_mode,
            "risk_band": ALPHA_BANDS.get(alpha_mode, "YELLOW"),
            "reason_codes": list(res.reason_codes),
            "vehicle": {
                "display_name": veh_prof.display_name,
                "tier": veh_prof.tier,
                "h_safe_m": veh_prof.h_safe_m,
                "h_safe_cm": round(veh_prof.h_safe_m * 100.0, 1),
            },
        }
        if hydro_demo is not None:
            snapshot["hydrology_scenario"] = hydro_demo

        if res.status.value == "INVALID_INPUT":
            if (
                self.settings.allow_live_network
                and _is_in_hcmc(orig_coord[0], orig_coord[1])
                and _is_in_hcmc(dest_coord[0], dest_coord[1])
            ):
                def _depth_on_route(coords: list[list[float]]) -> float:
                    return max(
                        (
                            depth
                            for (lat, lon), depth in floods.items()
                            if intersects_report(coords, lat, lon, REPORT_RADIUS_M)
                        ),
                        default=0.0,
                    )

                city_resp = _route_osrm_citywide(
                    orig_coord,
                    dest_coord,
                    vehicle_enum,
                    clearance,
                    _depth_on_route,
                    want_alternatives,
                    snapshot,
                    float(hydro_demo.get("primary_depth_m", 0.0)) if hydro_demo else 0.0,
                    veh_prof,
                    started,
                    citywide_m5=get_shared_citywide_m5(),
                    depart_dt_utc=depart_dt_vn.astimezone(timezone.utc),
                )
                if city_resp is not None:
                    return city_resp
            return {**snapshot, "engine": "astar_offline", "status": "INVALID_INPUT", "coords": [], "explanation": res.explanation}
        if not astar_usable(res) or res.status.value == "NO_SAFE_ROUTE":
            return {
                **snapshot,
                "engine": "astar_offline",
                "status": "NO_SAFE_ROUTE",
                "coords": [],
                "total_time_s": None,
                "eta_minutes": None,
                "distance_m": 0,
                "is_rerouted": False,
                "explanation": res.explanation,
                "multimodal": multimodal_payload(
                    orig_coord, dest_coord, depart_at, vehicle_enum, self.graph, overlay, veh_prof.h_safe_m
                ),
            }

        def route_fields(route: Any) -> dict[str, Any]:
            terrain = [v for e in route.edges if (v := terrain_elevations().get(e)) is not None]
            base_drive_s = max(
                0.0,
                float(route.total_time_s) - float(route.breakdown.signal_s) - float(route.breakdown.hazard_s),
            )
            return {
                **_path_coverage(m5_fc, route.edges, route.status.value, [*route.reason_codes, *reason_codes]),
                "coords": route.coords,
                "distance_m": round(route.distance_m, 1),
                "total_time_s": round(route.total_time_s, 1),
                "eta_minutes": max(1, int(route.total_time_s / 60 + 0.5)) if route.edges else 0,
                "edges": [f"{u}:{v}:{k}" for u, v, k in route.edges],
                "arrival_times": [round(float(t), 2) for t in (route.arrival_times or ()) if math.isfinite(float(t))],
                "details": {
                    "edge_count": len(route.edges),
                    "base_drive_s": round(base_drive_s, 1),
                    "signal_count": sum(bool(self.graph.edges[e].get("signal")) for e in route.edges),
                    "signal_s": round(route.breakdown.signal_s, 1),
                    "water_delay_s": round(route.breakdown.hazard_s, 1),
                    "max_depth_cm": round(route.max_depth_m * 100.0, 1),
                    "terrain_edges": len(terrain),
                    "terrain_min_m": round(min(terrain), 2) if terrain else None,
                    "terrain_max_m": round(max(terrain), 2) if terrain else None,
                    "underpasses": [
                        w["label"]
                        for w in warnings_for_route(
                            route.edges, _underpasses(self.graph), rain_mm_h=weather_meta.get("rainfall_1h_mm")
                        )
                    ],
                },
                "delta_distance_m": round(route.delta_distance_m, 1),
                "delta_eta_s": round(route.delta_eta_s, 1),
            }

        # Evaluate route-level uncertainty & M5 safety buffer
        m5_safety = None
        uncertainty_band = None
        if m5_fc is not None and res.edges:
            try:
                assessment = m5_fc.evaluate_route_result_safety(
                    res,
                    veh_prof,
                    current_edge_index=0,
                    current_time=query_dt,
                    lookahead_distance_m=1500.0,
                    graph=self.graph,
                )
                raw = assessment.to_dict()
                max_dh = raw.get("max_dh_dt_mps")
                m5_safety = {
                    "alert_level": raw["alert_level"],
                    "point_of_no_return": raw["point_of_no_return"],
                    "reroute_suggested": raw["reroute_suggested"],
                    "threat_status": raw["threat_status"],
                    "min_safety_buffer_s": round(raw["min_safety_buffer_s"], 1) if raw["min_safety_buffer_s"] is not None else None,
                    "max_dh_dt_cm_per_min": round(float(max_dh) * 6000.0, 3) if isinstance(max_dh, (int, float)) and math.isfinite(max_dh) else None,
                    "evaluated_edge_count": len(raw.get("edge_assessments", ())),
                    "message_vi": raw["message_vi"],
                }
                # Sample worst-edge P10-P50-P90 uncertainty
                worst_edge_id = raw.get("first_threat_edge_id") or f"{res.edges[0][0]}:{res.edges[0][1]}:{res.edges[0][2]}"
                if m5_fc.has_edge(worst_edge_id):
                    pt = m5_fc.predict_edge(worst_edge_id, query_dt)
                    uncertainty_band = {
                        "edge_id": worst_edge_id,
                        "h_p10_cm": round(pt.h_p10_m * 100.0, 1) if pt.h_p10_m is not None else None,
                        "h_p50_cm": round(pt.h_p50_m * 100.0, 1) if pt.h_p50_m is not None else None,
                        "h_p90_cm": round(pt.h_p90_m * 100.0, 1) if pt.h_p90_m is not None else None,
                        "uncertainty_cm": round(pt.uncertainty_m * 100.0, 1) if pt.uncertainty_m is not None else None,
                        "tidal_depth_cm": round(pt.tidal_depth_m * 100.0, 1) if pt.tidal_depth_m is not None else None,
                        "rain_ponding_cm": round(pt.rain_ponding_m * 100.0, 1) if pt.rain_ponding_m is not None else None,
                    }
            except Exception:
                m5_safety = None

        comparison = None
        rerouted = False
        if depths and res.edges:
            dry = plan_route(
                res.nodes[0],
                res.nodes[-1],
                depart_at,
                vehicle_enum,
                clearance_m=veh_prof.h_safe_m,
                graph=self.graph,
                k_alternatives=0,
            )
            dry_depth = max((depths.get(edge, 0.0) for edge in dry.edges), default=0.0)
            rerouted = dry_depth >= clearance
            if want_alternatives and rerouted:
                comparison = {**route_fields(dry), "blocked": True, "depth_cm": round(dry_depth * 100.0, 1)}
        if comparison is None and res.alternatives:
            comparison = {**route_fields(res.alternatives[0]), "blocked": False}

        primary = route_fields(res)
        _qualify_safety(m5_safety, primary["flood_coverage"])
        out: dict[str, Any] = {
            **snapshot,
            **primary,
            "engine": "astar_offline",
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
            "max_depth_m": res.max_depth_m,
            "margin_m": res.min_clearance_margin_m,
            "is_rerouted": rerouted,
            "comparison": comparison,
            "alternatives": [route_fields(alt) for alt in res.alternatives],
            "crosses_flood_zone": any(edge in depths for edge in res.edges),
            "m5_wet_edges_fused": m5_wet_fused,
            "m5_safety": m5_safety,
            "uncertainty": uncertainty_band,
            "alert": {"triggered": rerouted, "message": "Đã đổi tuyến né điểm ngập." if rerouted else ""},
            "explanation": res.explanation,
        }
        if inspect_algo:
            out["algorithm_inspector"] = {
                "graph_nodes": self.graph.number_of_nodes(),
                "graph_edges": self.graph.number_of_edges(),
                "pruned_edges_safety_gate": pruned_edge_count,
                "active_wet_edges": len(depths),
                "heuristic": "admissible_haversine_over_vmax",
                "clearance_m": clearance,
                "rerouted_vs_dry_baseline": rerouted,
            }
        return out

    def _render_flood_map(
        self,
        *,
        fc: Any,
        query_dt: datetime,
        depart_dt_vn: datetime,
        center_lat: float,
        center_lon: float,
        radius_m: float,
        min_depth_cm: float,
        max_segments: int,
        clearance_m: float,
        clearance_cm: float,
        weather_meta: dict[str, Any] | None,
        started: float,
        mode: str | None = None,
        verified_floods: dict[tuple[float, float], float] | None = None,
    ) -> dict[str, Any]:
        import numpy as np

        spatial = _get_spatial_index(fc, self.graph)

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

        segments = []
        for raw_idx in picked:
            idx = int(raw_idx)
            d_cm = round(float(depths_cm[idx]), 1)
            segments.append({
                "edge_id": edge_ids[idx],
                "name": names[idx] or "Hẻm / đường nhánh",
                "depth_cm": d_cm,
                "severity": _flood_severity_band(d_cm),
                "passable": d_cm < clearance_cm,
                "elev_m": round(float(elevs_m[idx]), 2) if math.isfinite(elevs_m[idx]) else None,
                "distance_m": int(round(float(dist_m[idx]))),
                "coords": coords_list[idx],
            })

        max_depth_cm = round(float(depths_cm[valid_in_radius].max()), 1) if np.any(valid_in_radius) else 0.0
        max_depth_cm = max(0.0, max_depth_cm)

        out: dict[str, Any] = {
            "status": "OK",
            "date": depart_dt_vn.strftime("%Y-%m-%d"),
            "time": depart_dt_vn.strftime("%H:%M"),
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
                "segments_returned": len(segments),
            },
            "streets": streets_out,
            "segments": segments,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
        }
        if mode is not None:
            out["mode"] = mode
        if verified_floods is not None:
            out["verified_floods"] = [
                {"lat": lat, "lon": lon, "depth_cm": round(d * 100.0, 1)}
                for (lat, lon), d in sorted(verified_floods.items())
            ]
        return out

    def build_flood_map(
        self,
        *,
        mode: str,
        center_lat: float,
        center_lon: float,
        depart_dt_vn: datetime,
        veh_query: str,
        fallback_tier: str,
        custom_h_safe_m: float | None,
        radius_m: float = 5000.0,
        min_depth_cm: float = 1.0,
        max_segments: int = 1600,
        sim_session_id: str | None = None,
        rain_surge_mm_h: float = 0.0,
        surge_pre_min: float = 25.0,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        if not self.router_available:
            return {"status": "M5_UNAVAILABLE", "error": "Đồ thị chưa sẵn sàng."}

        veh_prof = self.vehicles.resolve_clearance(
            veh_query,
            fallback_tier=fallback_tier,
            custom_h_safe_m=custom_h_safe_m,
            record_unlisted=False,
        )
        clearance_m = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
        clearance_cm = round(clearance_m * 100.0, 1)

        if mode == "prod":
            fc, query_dt, weather_meta = self.resolve_production_hydrology(depart_dt_vn, force_refresh=force_refresh)
            verified_floods = self.hazards.list_active_floods(time.time(), environment="prod")
        else:
            fc, query_dt, weather_meta, _ = self.resolve_dev_hydrology(
                depart_dt_vn,
                rain_surge_mm_h=rain_surge_mm_h,
                surge_pre_minutes=surge_pre_min,
            )
            verified_floods = self.hazards.list_active_floods(
                time.time(),
                environment="dev",
                sim_session_id=sim_session_id,
            )

        if fc is None:
            return {
                "status": "DEGRADED",
                "mode": mode,
                "weather_forecast": weather_meta,
                "verified_floods": [
                    {"lat": lat, "lon": lon, "depth_cm": round(d * 100.0, 1)}
                    for (lat, lon), d in verified_floods.items()
                ],
                "streets": [],
                "segments": [],
            }

        return self._render_flood_map(
            fc=fc,
            query_dt=query_dt,
            depart_dt_vn=depart_dt_vn,
            center_lat=center_lat,
            center_lon=center_lon,
            radius_m=radius_m,
            min_depth_cm=min_depth_cm,
            max_segments=max_segments,
            clearance_m=clearance_m,
            clearance_cm=clearance_cm,
            weather_meta=weather_meta,
            started=started,
            mode=mode,
            verified_floods=verified_floods,
        )

    def compute_departure_advisor(
        self,
        *,
        mode: str,
        orig_coord: tuple[float, float],
        dest_coord: tuple[float, float],
        base_dt_vn: datetime,
        veh_query: str,
        fallback_tier: str,
        custom_h_safe_m: float | None,
        horizon_min: int = 120,
        step_min: int = 15,
        sim_session_id: str | None = None,
    ) -> dict[str, Any]:
        """Evaluate departure windows using strict REAL_ONLY (prod) or scenario (dev) hydrology."""
        # QĐ17: delta = 15 min over at most Delta T = 120 min (9 departures by default).
        horizon_min = max(15, min(120, int(horizon_min)))
        step_min = max(15, min(60, int(step_min)))
        veh_prof = self.vehicles.resolve_clearance(
            veh_query,
            fallback_tier=fallback_tier,
            custom_h_safe_m=custom_h_safe_m,
            record_unlisted=False,
        )
        vehicle_enum = Vehicle(veh_prof.tier)
        clearance_m = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])

        offsets = list(range(0, horizon_min + 1, step_min))
        slot_dts = [base_dt_vn + timedelta(minutes=off) for off in offsets]

        # Resolve baseline dry route once for flood sampling
        dry_edges: list[tuple[int, int, int]] = []
        if self.router_available:
            try:
                dry = plan_route(
                    orig_coord,
                    dest_coord,
                    base_dt_vn.timestamp(),
                    vehicle_enum,
                    clearance_m=veh_prof.h_safe_m,
                    graph=self.graph,
                    k_alternatives=0,
                )
                dry_edges = list(dry.edges) if dry.edges else []
            except Exception:
                dry_edges = []

        if mode == "prod":
            m5_fc, _, weather_meta = self.resolve_production_hydrology(base_dt_vn)
            floods = self.hazards.list_active_floods(time.time(), environment="prod")
            policy = "REAL_ONLY"
        else:
            m5_fc, _, weather_meta, _ = self.resolve_dev_hydrology(base_dt_vn, use_demo_scenario=True)
            floods = self.hazards.list_active_floods(
                time.time(), environment="dev", sim_session_id=sim_session_id
            )
            policy = "DEV_SIMULATION"

        m5_curve: dict[datetime, dict[str, float | None]] = {}
        if m5_fc is not None and dry_edges:
            try:
                m5_curve = m5_fc.predict_edges_at(slot_dts, edge_ids=dry_edges)
            except Exception:
                m5_curve = {}

        slots: list[dict[str, Any]] = []
        slot_depths: list[dict[tuple[int, int, int], float]] = []
        reason_codes = data_reason_codes(weather_meta) if mode == "prod" else []

        for off, slot_dt in zip(offsets, slot_dts):
            t_str = slot_dt.strftime("%H:%M")
            slot_utc = slot_dt.astimezone(timezone.utc)
            m5_edge_depths = m5_curve.get(slot_utc, {})
            m5_valid = {eid: d for eid, d in m5_edge_depths.items() if d is not None}
            m5_max_m = max(m5_valid.values(), default=0.0)

            tide_m = weather_meta.get("tide_level_m")
            rain_mm = weather_meta.get("rainfall_1h_mm")
            eff_drain = weather_meta.get("effective_drainage_mm_h")
            demo_max_cm = 0.0
            hydro_demo = None

            if mode == "dev":
                hydro_demo = compute_hydrology_snapshot(slot_dt.strftime("%Y-%m-%d"), t_str)
                tide_m = float(hydro_demo.get("tide_phu_an_m", 0.0))
                rain_mm = float(hydro_demo.get("rainfall_mm", 0.0))
                eff_drain = hydro_demo.get("effective_drainage_mm_h")
                demo_max_cm = float(hydro_demo.get("max_flood_depth_cm", 0.0))
            elif m5_fc is not None:
                try:
                    forcing = m5_fc._forcing.forcing_at(slot_utc)
                    tide_m = round(float(forcing.tide_level_m), 2) if forcing.tide_level_m is not None else tide_m
                    rain_mm = round(float(forcing.rainfall_mm), 1) if forcing.rainfall_mm is not None else rain_mm
                except Exception:
                    pass

            baseline_depth_cm = max(demo_max_cm, round(m5_max_m * 100.0, 1))
            depths: dict[tuple[int, int, int], float] = {}
            if self.router_available:
                if hydro_demo is not None:
                    p_d = float(hydro_demo.get("primary_depth_m", 0.0))
                    if p_d > 0.0:
                        for e in self.flood_edges:
                            depths[e] = max(depths.get(e, 0.0), p_d)
                    for z in hydro_demo.get("zones", [])[1:]:
                        if z["depth_m"] > 0.0:
                            for e in _basin_edges(self.graph)[z["id"]]:
                                depths[e] = max(depths.get(e, 0.0), float(z["depth_m"]))
                if m5_fc is not None:
                    try:
                        _merge_m5_depths(m5_fc, slot_utc, depths, self.graph)
                    except Exception:
                        pass
                for eid, d_m in m5_valid.items():
                    if d_m > 0.0:
                        et = edge_from_string(eid)
                        if et in self.graph.edges:
                            depths[et] = max(depths.get(et, 0.0), d_m)
                for (lat, lon), depth in floods.items():
                    for edge in report_edges(self.graph, lat, lon):
                        depths[edge] = max(depths.get(edge, 0.0), depth)
                if dry_edges:
                    dry_max_m = max((depths.get(e, 0.0) for e in dry_edges), default=0.0)
                    baseline_depth_cm = max(baseline_depth_cm, round(dry_max_m * 100.0, 1))
            slot_depths.append(depths)
            slots.append({
                "offset_min": off,
                "time": t_str,
                "tide_m": round(float(tide_m), 2) if tide_m is not None else None,
                "rainfall_mm": round(float(rain_mm), 1) if rain_mm is not None else None,
                "effective_drainage_mm_h": eff_drain,
                "max_flood_cm": round(baseline_depth_cm, 1),
            })

        summary = self._rank_departure_slots(
            orig_coord, dest_coord, slot_dts, slots, slot_depths, vehicle_enum,
            veh_prof.h_safe_m, clearance_m, dry_edges, reason_codes, m5_fc,
        )
        return {
            "mode": mode,
            "data_source_policy": policy,
            "weather_forecast": weather_meta,
            "date": base_dt_vn.strftime("%Y-%m-%d"),
            "base_time": base_dt_vn.strftime("%H:%M"),
            **summary,
        }

    def _rank_departure_slots(
        self,
        orig_coord: tuple[float, float],
        dest_coord: tuple[float, float],
        slot_dts: list[datetime],
        slots: list[dict[str, Any]],
        slot_depths: list[dict[tuple[int, int, int], float]],
        vehicle_enum: Vehicle,
        h_safe_m: float,
        clearance_m: float,
        dry_edges: list[tuple[int, int, int]],
        reason_codes: list[str],
        m5_fc: Any,
    ) -> dict[str, Any]:
        """QĐ17: route every slot with routing.departures.plan_departures on one forecast.

        Slot depths become an immutable step ForecastOverlay (each slot's depths
        hold until the next slot), so each departure is routed time-dependently
        (V3-TD). Each slot reports t_arrival, in-vehicle ETA and the number of
        flood points on its path; the recommended slot is the earliest arrival.
        """
        clearance_cm = round(clearance_m * 100.0, 1)
        plan: dict[str, Any] | None = None
        if self.router_available and plan_departures is not None and ForecastOverlay is not None:
            try:
                edges = set().union(*slot_depths) if slot_depths else set()
                events = {
                    edge: [
                        (dt.timestamp(), HazardState(d[edge]) if d.get(edge, 0.0) > 0.0 else None)
                        for dt, d in zip(slot_dts, slot_depths)
                    ]
                    for edge in edges
                }
                step = int(round((slot_dts[1] - slot_dts[0]).total_seconds() / 60)) if len(slot_dts) > 1 else 15
                window = int(round((slot_dts[-1] - slot_dts[0]).total_seconds() / 60))
                plan = plan_departures(
                    orig_coord, dest_coord, slot_dts[0].timestamp(), vehicle_enum,
                    graph=self.graph, forecast=ForecastOverlay(events, stale=bool(reason_codes)),
                    clearance_m=h_safe_m, window_minutes=window, step_minutes=step,
                )
            except Exception:
                plan = None

        planned = plan["slots"] if plan is not None else [None] * len(slots)
        for slot, routed, depths in zip(slots, planned, slot_depths):
            dry_max = max((depths.get(e, 0.0) for e in dry_edges), default=0.0)
            rerouted = dry_max >= clearance_m
            usable = routed is not None and routed["total_time_s"] is not None
            if routed is not None and not usable:
                status = "NO_SAFE_ROUTE"
            elif usable:
                # A verified route satisfies I1 (H < H_safe on every edge): never "danger".
                status = "REROUTED" if rerouted else "SAFE"
            else:
                status = "DANGER_FLOOD" if slot["max_flood_cm"] >= clearance_cm else "SAFE"
            checked = _path_coverage(
                m5_fc, routed["edges"] if usable else None,
                routed["status"] if routed else "ROUTING_UNAVAILABLE",
                [*reason_codes, *(routed["reason_codes"] if routed else [])],
            )
            unknown = bool(checked["flood_coverage"]["message_vi"])
            if unknown and (usable or routed is None):
                status = "DEGRADED_DATA" if usable else "ROUTING_UNAVAILABLE"
            slot.update({
                "flood_coverage": checked["flood_coverage"],
                "reason_codes": checked["reason_codes"],
                "depart_at": routed["depart_at"] if routed else None,
                "eta_minutes": round(routed["total_time_s"] / 60.0, 1) if usable else None,
                "arrive_at": routed["arrive_at"] if usable else None,
                "arrival_time": (
                    datetime.fromtimestamp(routed["arrive_at"], VN_TZ).strftime("%H:%M") if usable else None
                ),
                "n_flood": routed["flood_segments"] if usable else None,
                "route_max_depth_cm": (
                    round(float(routed.get("max_depth_m") or 0.0) * 100.0, 1) if usable else None
                ),
                "distance_m": None,
                "is_rerouted": rerouted,
                "status": status,
                "route_status": checked["status"],
                "is_golden": False,
                "is_fastest": False,
            })

        # Prefer verified OK slots; with degraded inputs (QĐ11) still recommend, flagged.
        usable = [x for x in slots if x.get("arrive_at") is not None]
        pool = [x for x in usable if x.get("route_status") == "OK"] or usable
        best = min(pool, key=lambda x: (x["arrive_at"], x["offset_min"]), default=None)
        fastest = min(pool, key=lambda x: (x["eta_minutes"], x["offset_min"]), default=None)
        if best is not None:
            best["is_golden"] = True
        if fastest is not None:
            fastest["is_fastest"] = True
        first = slots[0]
        arrival_saved = (
            round((first["arrive_at"] - best["arrive_at"]) / 60.0, 1)
            if best is not None and first.get("arrive_at") is not None
            else None
        )
        eta_saved = (
            round(first["eta_minutes"] - fastest["eta_minutes"], 1)
            if fastest is not None and first.get("eta_minutes") is not None
            else None
        )
        if best is None:
            rec = "Không có mốc khởi hành nào trong 2 giờ tới có tuyến an toàn; xem phương án trung chuyển."
        elif best["flood_coverage"]["message_vi"]:
            rec = (f"Khởi hành lúc {best['time']}, dự kiến đến lúc {best['arrival_time']} "
                   f"({best['eta_minutes']} phút). {M5_COVERAGE_MESSAGE}")
        elif best["offset_min"] == 0:
            rec = (
                f"Khởi hành ngay lúc {best['time']} đến sớm nhất ({best['arrival_time']}, "
                f"{best['eta_minutes']} phút lăn bánh, {best['n_flood']} điểm ngập)."
            )
        else:
            saved_txt = f", sớm hơn {arrival_saved} phút so với đi ngay" if arrival_saved and arrival_saved > 0 else ""
            rec = (
                f"Khởi hành lúc {best['time']} đến nơi lúc {best['arrival_time']}"
                f" ({best['eta_minutes']} phút lăn bánh, {best['n_flood']} điểm ngập{saved_txt})."
            )
        return {
            "window_min": int(round((slot_dts[-1] - slot_dts[0]).total_seconds() / 60)),
            "step_min": int(round((slot_dts[1] - slot_dts[0]).total_seconds() / 60)) if len(slot_dts) > 1 else 0,
            "optimal_time": best["time"] if best else None,
            "optimal_arrival_time": best["arrival_time"] if best else None,
            "fastest_time": fastest["time"] if fastest else None,
            "arrival_saved_min": arrival_saved,
            "eta_saved_min": eta_saved,
            "time_saved_min": max(0.0, arrival_saved or 0.0),
            "h_safe_cm": clearance_cm,
            "status": best["route_status"] if best else (plan["status"] if plan else "ROUTING_UNAVAILABLE"),
            "recommendation_degraded": bool(best is not None and best.get("route_status") != "OK"),
            "reason_codes": list(dict.fromkeys(code for slot in slots for code in slot["reason_codes"])),
            "engine": "routing.departures.plan_departures (V3-TD)",
            "slots": slots,
            "recommendation": rec,
        }

    def geocode_citywide(
        self,
        query: str,
        *,
        bias_lat: float | None = None,
        bias_lon: float | None = None,
        limit: int = 8,
    ) -> dict[str, Any]:
        """2-tier HCMC city-wide geocoder (VietMap v3 / Google / Wikidata / Photon)."""
        q = (query or "").strip()
        b_lat = _HCMC_CENTER[0] if bias_lat is None else float(bias_lat)
        b_lon = _HCMC_CENTER[1] if bias_lon is None else float(bias_lon)
        clamped_limit = max(1, min(15, int(limit)))
        if _search_hcmc_places is None:
            return {"query": q, "results": [], "provider": "unavailable", "cached": False}
        return _search_hcmc_places(q, bias_lat=b_lat, bias_lon=b_lon, limit=clamped_limit)

    def geocode_address(
        self,
        query: str,
        *,
        bias_lat: float | None = None,
        bias_lon: float | None = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Resolve HCMC addresses via citywide 2-tier geocoder with Photon fallback."""
        if _search_hcmc_places is not None:
            try:
                city = self.geocode_citywide(query, bias_lat=bias_lat, bias_lon=bias_lon, limit=limit)
                results = city.get("results") or []
                if results:
                    candidates = [
                        {
                            "display_name": r.get("display") or r.get("name") or "",
                            "matched_address": r.get("display") or r.get("name") or "",
                            "name": r.get("name") or "",
                            "address": r.get("address") or r.get("subtitle") or "",
                            "lat": r.get("lat"),
                            "lon": r.get("lon"),
                            "latitude": r.get("lat"),
                            "longitude": r.get("lon"),
                            "match_quality": r.get("provider") or city.get("provider") or "address",
                            "provider": r.get("provider") or city.get("provider"),
                        }
                        for r in results
                    ]
                    return {
                        "status": "OK",
                        "query": city.get("query", query),
                        "source": city.get("provider", "citywide"),
                        "provider": city.get("provider", "citywide"),
                        "cached": bool(city.get("cached", False)),
                        "results": results,
                        "candidates": candidates,
                        "selected": candidates[0],
                    }
            except Exception:
                pass
        try:
            res = self.geocoder.geocode(query)
            raw_candidates = (res.get("candidates") or [])[:limit]
            candidates = [
                {
                    **c,
                    "display_name": c.get("display_name") or c.get("matched_address") or "",
                    "matched_address": c.get("matched_address") or c.get("display_name") or "",
                    "lat": c.get("lat") if c.get("lat") is not None else c.get("latitude"),
                    "lon": c.get("lon") if c.get("lon") is not None else c.get("longitude"),
                    "latitude": c.get("latitude") if c.get("latitude") is not None else c.get("lat"),
                    "longitude": c.get("longitude") if c.get("longitude") is not None else c.get("lon"),
                }
                for c in raw_candidates
            ]
            return {
                "status": "OK",
                "query": res.get("query", query),
                "source": res.get("source", "photon"),
                "provider": res.get("source", "photon"),
                "results": candidates,
                "candidates": candidates,
                "selected": candidates[0] if candidates else res.get("selected"),
            }
        except GeocodingError as exc:
            return {"status": "INVALID_INPUT", "error": str(exc), "candidates": [], "results": []}
        except Exception as exc:
            return {"status": "UNAVAILABLE", "error": str(exc), "candidates": [], "results": []}

    def reverse_geocode(self, lat: float, lon: float) -> dict[str, Any]:
        """Reverse geocode coordinates via VietMap v3 with OSM fallback."""
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return {"ok": False, "error": "Invalid lat/lon"}
        label = f"{lat:.5f}, {lon:.5f}"
        subtitle = "TP. Hồ Chí Minh"
        resolved = False
        if self.settings.allow_live_network and _vietmap_reverse_geocode is not None:
            try:
                vrev = _vietmap_reverse_geocode(lat, lon)
                if vrev and vrev.get("display"):
                    label = vrev.get("name") or vrev["display"]
                    subtitle = vrev.get("address") or subtitle
                    resolved = True
            except Exception:
                pass
        if not resolved and self.settings.allow_live_network and _osm_reverse_geocode is not None:
            try:
                rev = _osm_reverse_geocode(lat, lon)
                if rev is not None:
                    street = getattr(rev, "street_name", None) or (
                        rev.get("street_name") if isinstance(rev, dict) else None
                    )
                    parts = [
                        p
                        for p in (
                            getattr(rev, "ward", None) if not isinstance(rev, dict) else rev.get("ward"),
                            getattr(rev, "district", None) if not isinstance(rev, dict) else rev.get("district"),
                            getattr(rev, "city", None) if not isinstance(rev, dict) else rev.get("city"),
                        )
                        if p
                    ]
                    if street:
                        label = str(street)
                    if parts:
                        subtitle = ", ".join(str(p) for p in parts)
            except Exception:
                pass
        return {"ok": True, "lat": lat, "lon": lon, "name": label, "subtitle": subtitle}

    def analyze_hf_hazard(self, text: str, mode: str = "auto") -> dict[str, Any]:
        """Analyze Vietnamese/English traffic or flood report via Hugging Face analyzer."""
        clean = (text or "").strip()
        if not clean:
            return {"status": "ERROR", "error": "Missing 'text' parameter"}
        analyzer = self.hf_analyzer
        if analyzer is None:
            return {"status": "UNAVAILABLE", "error": "HF_ANALYZER not initialized"}
        eff_mode = (mode or "auto").strip() or "auto"
        if not self.settings.allow_live_network and eff_mode == "auto":
            eff_mode = "offline"
        try:
            res = analyzer.analyze(clean, mode=eff_mode)
            return {"status": "OK", **res.to_dict()}
        except Exception as exc:
            return {"status": "ERROR", "error": str(exc)}

    def translate_texts(
        self,
        items: list[str],
        *,
        source: str = "vi",
        target: str = "en",
    ) -> dict[str, Any]:
        results: list[str] = []
        provider = "identity"
        for item in items:
            translated, used_provider = translate_via_google(
                item, source, target, allow_network=self.settings.allow_live_network
            )
            results.append(translated)
            if used_provider != "identity":
                provider = used_provider
        return {
            "translated_text": results[0] if results else "",
            "translations": results,
            "source": source,
            "target": target,
            "provider": provider,
        }

    def parse_natural_query(
        self,
        text: str,
        *,
        user_id: str | None = None,
        prefer_m6: bool = True,
    ) -> dict[str, Any]:
        """Parse Vietnamese/English routing queries using M6 parse_user_query + canonical landmark fallback."""
        clean = (text or "").strip()
        if not clean:
            return {"parsed": False, "error": "Missing query text"}

        patterns = [
            ("hang_xanh", "Ngã tư Hàng Xanh", r"hàng xanh|hang xanh"),
            ("landmark81", "Landmark 81", r"landmark\s*81|landmark|l81"),
            ("ftu2", "ĐH Ngoại Thương CS2", r"ngoại thương|foreign trade|ftu"),
            ("hutech", "ĐH HUTECH", r"hutech"),
            ("ba_chieu", "Chợ Bà Chiểu", r"bà chiểu|ba chieu"),
            ("bx_mien_dong", "Bến Xe Miền Đông", r"miền đông|mien dong|bxmd"),
            ("binh_trieu", "Cầu Bình Triệu", r"bình triệu|binh trieu"),
            ("cau_sai_gon", "Cầu Sài Gòn", r"cầu sài gòn|cau sai gon"),
            ("thanh_da", "Bán đảo Thanh Đa (Bình Quới)", r"bình quới|thanh đa|binh quoi|thanh da"),
            ("nguyen_gia_tri", "Đường Nguyễn Gia Trí (D2)", r"\bd2\b|nguyễn gia trí|nguyen gia tri"),
            ("ung_van_khiem", "Đường Ung Văn Khiêm", r"ung văn khiêm|ung van khiem"),
            ("dien_bien_phu", "Đường Điện Biên Phủ", r"điện biên phủ|dien bien phu"),
            ("dinh_bo_linh", "Đường Đinh Bộ Lĩnh", r"đinh bộ lĩnh|dinh bo linh"),
            ("bach_dang", "Đường Bạch Đằng", r"bạch đằng|bach dang"),
            ("xo_viet_nghe_tinh", "Đường Xô Viết Nghệ Tĩnh", r"xô viết|xo viet|xvnt"),
            ("quoc_lo_13", "Quốc lộ 13", r"quốc lộ 13|quoc lo 13|ql13"),
        ]

        if prefer_m6 and M6_PARSE_USER_QUERY is not None:
            try:
                # QĐ16: LLM semantic parser when live network is allowed, regex fallback otherwise.
                parsed = M6_PARSE_USER_QUERY(
                    clean,
                    auto_translate=self.settings.allow_live_network,
                    use_llm=self.settings.allow_live_network,
                )
                veh_map = {
                    "SCOOTER_AUTO": ("Honda Vision", "SCOOTER_AUTO"),
                    "MOTORBIKE_MANUAL": ("Honda Wave Alpha", "MOTORBIKE_MANUAL"),
                    "SEDAN": ("Toyota Vios", "SEDAN"),
                    "SUV": ("Toyota Fortuner", "SUV"),
                }
                tier = str(parsed.get("vehicle") or "SCOOTER_AUTO").upper()
                veh_name, tier = veh_map.get(tier, ("Honda Vision", "SCOOTER_AUTO"))
                h_safe_cm = round(float(parsed.get("H_safe", 0.20)) * 100.0, 1)
                for kw, fallback_q, fallback_tier in (
                    (r"wave|future|sirius|jupiter|winner|exciter|xe số", "Honda Wave Alpha", "MOTORBIKE_MANUAL"),
                    (r"vios|accent|city|camry|sedan|ô tô|xe hơi", "Toyota Vios", "SEDAN"),
                    (r"fortuner|ranger|everest|suv|bán tải", "Toyota Fortuner", "SUV"),
                    (r"\bsh\b|sh mode", "Honda SH 125i", "SCOOTER_AUTO"),
                    (r"vision|lead|air\s*blade|tay ga", "Honda Vision", "SCOOTER_AUTO"),
                ):
                    if re.search(kw, clean, re.IGNORECASE):
                        prof = self.vehicles.resolve_clearance(
                            fallback_q, fallback_tier=fallback_tier, user_id=user_id, record_unlisted=False
                        )
                        veh_name = prof.display_name
                        tier = prof.tier
                        h_safe_cm = round(prof.h_safe_m * 100.0, 1)
                        break
                _, now_clock = now_vn_date_time()
                dep_time = parsed.get("departure_time") or now_clock

                def _match_key_and_coords(
                    name: str | None, default_key: str, default_label: str
                ) -> tuple[str, str, list[float]]:
                    if not name:
                        return default_key, default_label, list(LANDMARKS.get(default_key, LANDMARKS["hang_xanh"]))
                    for k, lbl, pat in patterns:
                        if re.search(pat, name, re.IGNORECASE):
                            return k, lbl, list(LANDMARKS.get(k, LANDMARKS[default_key]))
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
                    return default_key, name, list(LANDMARKS.get(default_key, LANDMARKS["hang_xanh"]))

                orig_key, orig_label, orig_coords = _match_key_and_coords(
                    parsed.get("origin"), "hang_xanh", "Ngã tư Hàng Xanh"
                )
                dest_key, dest_label, dest_coords = _match_key_and_coords(
                    parsed.get("destination"), "ftu2", "ĐH Ngoại Thương CS2"
                )
                return {
                    "parsed": True,
                    "raw_text": clean,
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
                    "alpha": parsed.get("alpha"),
                    "alpha_mode": parsed.get("alpha_mode"),
                    "guardrails": {
                        "confidence": 0.95 if (parsed.get("origin") and parsed.get("destination")) else 0.85,
                        "intent": "ROUTING_NAVIGATION",
                        "guardrails_passed": bool(parsed.get("guardrails_passed", True)),
                        "warnings": parsed.get("warnings", []),
                        "engine": parsed.get("parser_mode", "m6_query_parser"),
                        "status": "PASSED" if bool(parsed.get("guardrails_passed", True)) else "LOW_CONFIDENCE",
                    },
                }
            except Exception:
                pass

        found: list[tuple[int, str, str]] = []
        for key, label, pat in patterns:
            m = re.search(pat, clean, re.IGNORECASE)
            if m:
                found.append((m.start(), key, label))
        found.sort()

        orig_key = "hang_xanh"
        dest_key = "ftu2"
        if len(found) >= 2:
            orig_key = found[0][1]
            dest_key = found[1][1]
        elif len(found) == 1:
            dest_key = found[0][1]

        veh_name = "Honda Vision"
        tier = "SCOOTER_AUTO"
        h_safe_cm = 20.0
        for kw, fallback_q, fallback_tier in (
            (r"wave|future|sirius|jupiter|winner|exciter|xe số", "Honda Wave Alpha", "MOTORBIKE_MANUAL"),
            (r"vios|accent|city|camry|sedan|ô tô|xe hơi", "Toyota Vios", "SEDAN"),
            (r"fortuner|ranger|everest|suv|bán tải", "Toyota Fortuner", "SUV"),
            (r"\bsh\b|sh mode", "Honda SH 125i", "SCOOTER_AUTO"),
            (r"vision|lead|air\s*blade|tay ga", "Honda Vision", "SCOOTER_AUTO"),
        ):
            if re.search(kw, clean, re.IGNORECASE):
                prof = self.vehicles.resolve_clearance(
                    fallback_q, fallback_tier=fallback_tier, user_id=user_id, record_unlisted=False
                )
                veh_name = prof.display_name
                tier = prof.tier
                h_safe_cm = round(prof.h_safe_m * 100.0, 1)
                break

        dep_time_fallback: str | None = None
        tm_match = re.search(r"(\d{1,2})\s*(?:h|:|giờ)(\d{2})?(?:\s*(chiều|tối|sáng))?", clean, re.IGNORECASE)
        if tm_match:
            hr = int(tm_match.group(1))
            mn = int(tm_match.group(2)) if tm_match.group(2) else 0
            period = (tm_match.group(3) or "").lower()
            if period in ("chiều", "tối") and hr < 12:
                hr += 12
            if 0 <= hr <= 23 and 0 <= mn <= 59:
                dep_time_fallback = f"{hr:02d}:{mn:02d}"

        confidence = 0.98 if len(found) >= 2 else (0.85 if len(found) == 1 else 0.70)
        return {
            "parsed": True,
            "raw_text": clean,
            "origin_key": orig_key,
            "origin_label": LANDMARK_LABELS.get(orig_key, orig_key),
            "origin_coords": list(LANDMARKS[orig_key]),
            "dest_key": dest_key,
            "dest_label": LANDMARK_LABELS.get(dest_key, dest_key),
            "dest_coords": list(LANDMARKS[dest_key]),
            "vehicle_name": veh_name,
            "vehicle_tier": tier,
            "h_safe_cm": h_safe_cm,
            "departure_time": dep_time_fallback,
            "alpha": 0.60,
            "alpha_mode": "BALANCED",
            "guardrails": {
                "confidence": confidence,
                "intent": "ROUTING_NAVIGATION",
                "status": "PASSED" if confidence >= 0.80 else "LOW_CONFIDENCE",
            },
        }

    def parse_hazard_text(
        self,
        text: str,
        *,
        gps_lat: float | None = None,
        gps_lon: float | None = None,
    ) -> dict[str, Any]:
        """Parse free-form Vietnamese hazard report using M6 parser + GPS 'chỗ này' support."""
        if gps_lat is not None or gps_lon is not None:
            if gps_lat is None or gps_lon is None or not (-90.0 <= gps_lat <= 90.0 and -180.0 <= gps_lon <= 180.0):
                return {"ignored": True, "reason": "Tọa độ không hợp lệ."}

        parser = self.parser
        if parser is None:
            return {"ignored": True, "reason": "Chưa thể khởi tạo bộ phân tích sự cố."}

        parsed = parser.parse(text)
        street_name = parsed.street_name
        hazard_type = parsed.hazard_type.value if hasattr(parsed.hazard_type, "value") else str(parsed.hazard_type)
        lower_text = (text or "").lower()
        is_here = any(p in lower_text for p in ("chỗ tôi", "chỗ này", "ở đây", "vị trí hiện tại", "ngay đây", "vị trí của tôi", "chỗ mình"))
        has_kw = any(k in lower_text for k in ("ngập", "lụt", "lũ", "nước", "triều", "ổ gà", "hố", "lô cốt", "rào", "kẹt", "tắc", "tai nạn"))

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
                    in_cm = bool(metric and metric.group(2) in ("cm", "phân", "centimet"))
                    dm = val / 100.0 if in_cm or (not metric and val > 2.0) else val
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

        if is_here and has_kw and gps_lat is not None and gps_lon is not None:
            street_name = "Vị trí hiện tại của bạn"
            lat, lon = float(gps_lat), float(gps_lon)
            hazard_type, depth_m, severity = _infer_hazard_and_depth(lower_text, parsed, hazard_type)
            conf = 0.95
        elif needs_fallback and has_kw:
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
                lat, lon = float(resolved_geo["lat"]), float(resolved_geo["lon"])
                hazard_type, depth_m, severity = _infer_hazard_and_depth(lower_text, parsed, hazard_type)
                conf = 0.85
            elif gps_lat is not None and gps_lon is not None:
                street_name = loc_query if len(loc_query) >= 3 else "Vị trí hiện tại của bạn"
                lat, lon = float(gps_lat), float(gps_lon)
                hazard_type, depth_m, severity = _infer_hazard_and_depth(lower_text, parsed, hazard_type)
                conf = 0.90
            else:
                return {"ignored": True, "reason": "Chưa nhận diện được địa điểm hoặc sự cố cụ thể."}
        elif needs_fallback:
            return {"ignored": True, "reason": "Chưa nhận diện được địa điểm hoặc sự cố cụ thể."}
        else:
            depth_m = parsed.depth_m if hazard_type.upper() == "FLOOD" else 0.0
            depth_m = depth_m or (0.30 if hazard_type.upper() == "FLOOD" else 0.0)
            severity = parsed.severity.value if hasattr(parsed.severity, "value") else str(parsed.severity)
            conf = float(parsed.confidence or 0.85)
            lat, lon = float(parsed.latitude), float(parsed.longitude)

        return {
            "ignored": False,
            "street": street_name,
            "hazard_type": hazard_type.upper(),
            "depth_m": float(depth_m),
            "severity": severity.upper(),
            "confidence": conf,
            "latitude": lat,
            "longitude": lon,
            "edge_ids": list(getattr(parsed, "edge_ids", []) or []),
        }

    def _persist_weather_snapshot(self, meta: dict[str, Any], query_dt_utc: datetime) -> None:
        try:
            now_s = time.time()
            sig = (
                str(meta.get("provider", "open-meteo")),
                meta.get("rainfall_1h_mm"),
                meta.get("tide_level_m"),
                bool(meta.get("stale", False)),
            )
            last_t = getattr(self, "_last_weather_persist_ts", 0.0)
            last_sig = getattr(self, "_last_weather_persist_sig", None)
            if last_sig == sig and (now_s - last_t) < 60.0:
                return
            self._last_weather_persist_ts = now_s
            self._last_weather_persist_sig = sig
            self.weather_repo.save_snapshot(
                provider=sig[0],
                area_id=DEFAULT_AREA_ID,
                fetched_at_epoch=now_s,
                valid_at_epoch=query_dt_utc.timestamp(),
                rainfall_1h_mm=meta.get("rainfall_1h_mm"),
                tide_level_m=meta.get("tide_level_m"),
                effective_drainage_mm_h=meta.get("effective_drainage_mm_h"),
                model_status=meta.get("model_status"),
                is_stale=bool(meta.get("stale", False)),
                raw_payload=meta,
            )
        except Exception:
            pass

    # =========================================================================
    # INTEGRATED DEMO / FULL-PIPELINE METHODS (Parity with server.py)
    # =========================================================================

    def plan_integrated_route(
        self,
        *,
        orig_key: str = "hang_xanh",
        dest_key: str = "ftu2",
        orig_lat: float | None = None,
        orig_lon: float | None = None,
        dest_lat: float | None = None,
        dest_lon: float | None = None,
        veh_str: str = "SCOOTER_AUTO",
        tier_str: str | None = None,
        custom_h: float | None = None,
        scen: str = "flood",
        date_str: str = "",
        time_str: str = "",
        rain_surge_mm_h: float = 0.0,
        surge_pre_min: float = 25.0,
        use_m5_overlay: bool = False,
        want_alt: bool = False,
        client_graph: bool = False,
        user_id: str | None = None,
        alpha: Any = None,
    ) -> dict[str, Any]:
        """Full integrated routing pipeline matching server.py /api/route + DB-backed hazards/vehicles."""
        started = time.perf_counter()
        try:
            alpha_value, alpha_mode = resolve_alpha(alpha)
        except (TypeError, ValueError) as exc:
            return {"status": "INVALID_INPUT", "coords": [], "explanation": str(exc)}
        now_date, _ = now_vn_date_time()
        eff_date = (date_str or "").strip() or now_date
        t_now = time.time()
        try:
            orig_coord = resolve_endpoint(orig_key, orig_lat, orig_lon)
            dest_coord = resolve_endpoint(dest_key, dest_lat, dest_lon)
            custom_points = orig_lat is not None or dest_lat is not None
            day = datetime.strptime(eff_date, "%Y-%m-%d").date()
            clock = (time_str or "").strip() or ("17:30" if scen == "flood" else "10:00")
            if time_str and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", clock):
                raise ValueError("Giờ khởi hành phải có dạng HH:MM.")
            h, m = map(int, clock.split(":"))
            depart_dt = datetime(day.year, day.month, day.day, h, m, tzinfo=VN_TZ)
            depart_at = depart_dt.timestamp()
            hydro = compute_hydrology_snapshot(eff_date, clock)
            modeled = hydro["zones"]
            eff_scen = "flood" if any(z["depth_cm"] > 0 for z in modeled) else "dry"
            if not math.isfinite(rain_surge_mm_h) or rain_surge_mm_h < 0.0:
                raise ValueError("Cường độ mưa đột ngột phải là số không âm.")
            if not math.isfinite(surge_pre_min) or surge_pre_min < 0.0:
                raise ValueError("surge_pre_min phải là số không âm.")
            if custom_h is not None:
                if not math.isfinite(custom_h):
                    raise ValueError("Ngưỡng ngập cần là số hữu hạn từ 5 cm.")
                if custom_h > 2.0:
                    custom_h = custom_h / 100.0
                if custom_h < 0.05:
                    raise ValueError("Ngưỡng ngập cần là số hữu hạn từ 5 cm.")
            default_tier = veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO"
            veh_prof = self.vehicles.resolve_clearance(
                veh_str,
                fallback_tier=tier_str or default_tier,
                custom_h_safe_m=custom_h,
                user_id=user_id,
                record_unlisted=False,
            )
            vehicle_enum = Vehicle(veh_prof.tier)
        except (TypeError, ValueError, OverflowError) as exc:
            return {"status": "INVALID_INPUT", "coords": [], "explanation": str(exc)}

        tier_key = vehicle_enum.value
        clearance = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
        flood_depth = hydro["primary_depth_m"]
        is_blocked = any(z["depth_m"] >= clearance for z in modeled)
        floods = self.list_active_floods_at(t_now, depart_at, environment="prod")
        snapshot: dict[str, Any] = {
            "verified_flood_count": len(floods),
            "verified_floods": [
                {"lat": lat, "lon": lon, "radiusM": REPORT_RADIUS_M, "depthCm": round(depth * 100.0, 1)}
                for (lat, lon), depth in sorted(floods.items())
            ],
            "depart_at": depart_at,
            "observed_at": t_now,
            "hydrology": hydro,
            "alpha": alpha_value,
            "alpha_mode": alpha_mode,
            "risk_band": ALPHA_BANDS.get(alpha_mode, "YELLOW"),
        }
        blocked_points = [point for point, depth in floods.items() if depth >= clearance]

        def avoids_reports(coords: list[list[float]]) -> bool:
            return not any(intersects_report(coords, lat, lon, REPORT_RADIUS_M) for lat, lon in blocked_points)

        def depth_on_route(coords: list[list[float]]) -> float:
            return max(
                (
                    depth
                    for (lat, lon), depth in floods.items()
                    if intersects_report(coords, lat, lon, REPORT_RADIUS_M)
                ),
                default=0.0,
            )

        if self.router_available and self.graph is not None:
            graph = self.graph
            try:
                depths: dict[tuple[int, int, int], float] = (
                    dict.fromkeys(self.flood_edges, flood_depth) if flood_depth else {}
                )
                for z in modeled[1:]:
                    if z["depth_m"] > 0:
                        for edge in _basin_edges(graph)[z["id"]]:
                            depths[edge] = max(depths.get(edge, 0.0), z["depth_m"])
                for (lat, lon), depth in floods.items():
                    for edge in report_edges(graph, lat, lon):
                        depths[edge] = max(depths.get(edge, 0.0), depth)
                m5_fc = None
                eval_query_dt = depart_dt
                weather_meta = None
                m5_wet_fused = 0
                if (rain_surge_mm_h > 0.0 or use_m5_overlay) and hasattr(graph, "edges"):
                    m5_fc, eval_query_dt, weather_meta = self.resolve_m5_auto(
                        depart_dt,
                        baseline_rain_mm_h=hydro["rainfall_mm"],
                        rain_surge_mm_h=rain_surge_mm_h,
                        surge_pre_minutes=surge_pre_min if rain_surge_mm_h > 0.0 else 0.0,
                        live_mode="auto",
                    )
                    if m5_fc is not None:
                        m5_wet_fused = _merge_m5_depths(m5_fc, eval_query_dt, depths, graph)
                        if m5_wet_fused > 0:
                            is_blocked = is_blocked or any(d >= clearance for d in depths.values())
                # QĐ11: degraded M5 inputs (when requested) degrade the route status.
                reason_codes = data_reason_codes(weather_meta) if weather_meta else []
                overlay = SnapshotOverlay(
                    {edge: HazardState(depth) for edge, depth in depths.items()}, bool(reason_codes)
                )
                res = plan_route(
                    orig_coord,
                    dest_coord,
                    depart_at,
                    vehicle_enum,
                    overlay=overlay,
                    clearance_m=veh_prof.h_safe_m,
                    graph=graph,
                    k_alternatives=2 if want_alt else 0,
                    alpha=alpha_value,
                    data_reason_codes=reason_codes,
                )
                snapshot["reason_codes"] = list(res.reason_codes)
                if custom_points and res.status.value == "INVALID_INPUT":
                    if (
                        self.settings.allow_live_network
                        and _is_in_hcmc(orig_coord[0], orig_coord[1])
                        and _is_in_hcmc(dest_coord[0], dest_coord[1])
                    ):
                        city_resp = _route_osrm_citywide(
                            orig_coord,
                            dest_coord,
                            vehicle_enum,
                            clearance,
                            depth_on_route,
                            want_alt,
                            snapshot,
                            flood_depth,
                            veh_prof,
                            started,
                            citywide_m5=get_shared_citywide_m5(),
                            depart_dt_utc=depart_dt.astimezone(timezone.utc),
                        )
                        if city_resp is not None:
                            return city_resp
                    return {
                        **snapshot,
                        "engine": "astar_offline",
                        "status": "INVALID_INPUT",
                        "coords": [],
                        "explanation": res.explanation,
                    }
                if not astar_usable(res):
                    raise RuntimeError(f"A* unusable: {res.status.value}")
                if res.status.value == "NO_SAFE_ROUTE":
                    return {
                        **snapshot,
                        "engine": "astar_offline",
                        "status": "NO_SAFE_ROUTE",
                        "coords": [],
                        "total_time_s": None,
                        "eta_minutes": None,
                        "distance_m": 0,
                        "is_rerouted": False,
                        "crosses_flood_zone": None,
                        "explanation": res.explanation,
                        "multimodal": multimodal_payload(
                            orig_coord, dest_coord, depart_at, vehicle_enum, graph, overlay, veh_prof.h_safe_m
                        ),
                    }
                reported_depth = depth_on_route(res.coords)
                if reported_depth >= clearance:
                    return {
                        **snapshot,
                        "engine": "astar_offline",
                        "status": "NO_SAFE_ROUTE",
                        "coords": [],
                        "total_time_s": None,
                        "eta_minutes": None,
                    }

                def route_fields(route: Any) -> dict[str, Any]:
                    terrain = [v for e in route.edges if (v := terrain_elevations().get(e)) is not None]
                    return {
                        **_path_coverage(m5_fc, route.edges, route.status.value, [*route.reason_codes, *reason_codes]),
                        "coords": route.coords,
                        "distance_m": round(route.distance_m, 1),
                        "total_time_s": round(route.total_time_s, 1),
                        "eta_minutes": max(1, int(route.total_time_s / 60 + 0.5)) if route.edges else 0,
                        "edges": [f"{u}:{v}:{k}" for u, v, k in route.edges],
                        "arrival_times": [
                            round(float(t), 2)
                            for t in (route.arrival_times or ())
                            if math.isfinite(float(t))
                        ],
                        "details": {
                            "edge_count": len(route.edges),
                            "terrain_edges": len(terrain),
                            "terrain_min_m": min(terrain, default=None),
                            "terrain_max_m": max(terrain, default=None),
                            "signal_count": sum(bool(graph.edges[e].get("signal")) for e in route.edges),
                            "signal_s": round(route.breakdown.signal_s, 1),
                            "water_delay_s": round(route.breakdown.hazard_s, 1),
                            "max_depth_cm": round(route.max_depth_m * 100.0, 1),
                            "underpasses": [
                                w["label"]
                                for w in warnings_for_route(
                                    route.edges, _underpasses(graph), rain_mm_h=hydro.get("rainfall_mm")
                                )
                            ],
                        },
                        "delta_distance_m": round(route.delta_distance_m, 1),
                        "delta_eta_s": round(route.delta_eta_s, 1),
                    }

                m5_safety = None
                if M5_AVAILABLE and res.edges and hasattr(graph, "nodes") and hasattr(graph, "edges"):
                    try:
                        if m5_fc is None:
                            m5_fc, eval_query_dt, weather_meta = self.resolve_m5_auto(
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
                                graph=graph,
                            )
                            m5_safety = _assessment_to_payload(assessment, graph, include_edges=False)
                            m5_safety["rain_surge_mm_h"] = rain_surge_mm_h
                            m5_safety["m5_wet_edges_fused"] = m5_wet_fused
                            if weather_meta is not None:
                                m5_safety["weather_forecast"] = weather_meta
                    except Exception:
                        m5_safety = None

                comparison = None
                rerouted = False
                if (is_blocked or blocked_points) and res.edges:
                    dry = plan_route(
                        res.nodes[0],
                        res.nodes[-1],
                        depart_at,
                        vehicle_enum,
                        clearance_m=veh_prof.h_safe_m,
                        graph=graph,
                        k_alternatives=0,
                    )
                    dry_depth = max((depths.get(edge, 0.0) for edge in dry.edges), default=0.0)
                    rerouted = dry_depth >= clearance
                    if want_alt and rerouted:
                        comparison = {**route_fields(dry), "blocked": True, "depth_cm": dry_depth * 100.0}
                if comparison is None and res.alternatives:
                    comparison = {**route_fields(res.alternatives[0]), "blocked": False}

                primary = route_fields(res)
                _qualify_safety(m5_safety, primary["flood_coverage"])
                return {
                    **snapshot,
                    **primary,
                    "engine": "astar_offline",
                    "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
                    "reported_depth_on_route_cm": round(reported_depth * 100.0, 1),
                    "max_depth_m": res.max_depth_m,
                    "margin_m": res.min_clearance_margin_m,
                    "is_rerouted": rerouted,
                    "comparison": comparison,
                    "alternatives": [route_fields(alt) for alt in res.alternatives],
                    "crosses_flood_zone": any(edge in depths for edge in res.edges),
                    "flood_depth_cm": round(flood_depth * 100),
                    "vehicle_safe_cm": round(veh_prof.h_safe_m * 100),
                    "m5_safety": m5_safety,
                    "alert": {"triggered": rerouted, "message": "Đã đổi tuyến né điểm ngập." if rerouted else ""},
                    "explanation": res.explanation,
                }
            except Exception:
                if (
                    custom_points
                    and self.settings.allow_live_network
                    and _is_in_hcmc(orig_coord[0], orig_coord[1])
                    and _is_in_hcmc(dest_coord[0], dest_coord[1])
                ):
                    city_resp = _route_osrm_citywide(
                        orig_coord,
                        dest_coord,
                        vehicle_enum,
                        clearance,
                        depth_on_route,
                        want_alt,
                        snapshot,
                        flood_depth,
                        veh_prof,
                        started,
                        citywide_m5=get_shared_citywide_m5(),
                        depart_dt_utc=depart_dt.astimezone(timezone.utc),
                    )
                    if city_resp is not None:
                        return city_resp

        if client_graph or custom_points:
            return {
                **snapshot,
                "engine": "unavailable",
                "status": "ROUTING_UNAVAILABLE",
                "coords": [],
                "flood_depth_cm": round(flood_depth * 100),
            }
        if orig_coord == dest_coord:
            return {
                **snapshot,
                "engine": "coincident_points",
                "status": "SAFE",
                "coords": [orig_coord],
                "total_time_s": 0,
                "distance_m": 0,
                "eta_minutes": 0,
                "is_rerouted": False,
            }

        def accepts_fallback(coords: list[list[float]]) -> bool:
            return avoids_reports(coords) and not any(
                z["depth_m"] >= clearance and intersects_report(coords, z["lat"], z["lon"], z["radius_m"])
                for z in modeled
            )

        fb = fallback_route(
            load_precomputed_routes(),
            orig_key,
            dest_key,
            orig_coord,
            dest_coord,
            tier_key,
            eff_scen,
            accept=accepts_fallback if blocked_points or is_blocked else None,
            allow_live=self.settings.allow_live_network,
        )
        if fb.route is None or not accepts_fallback(fb.route["coords"]):
            return {
                "engine": "unavailable",
                "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
                "status": "ROUTING_UNAVAILABLE",
                **snapshot,
                "coords": [],
                "crosses_flood_zone": None,
                "flood_zone_avoided": None,
                "explanation": (
                    "Chưa tìm được tuyến dự phòng tránh các điểm ngập đã xác thực."
                    if blocked_points
                    else "Không tải được đồ thị offline và không kết nối được OSRM."
                ),
            }
        pre = fb.route
        coords = pre["coords"]
        reported_depth = depth_on_route(coords)
        dist = pre.get("distance_m", 0.0)
        time_s = pre.get("total_time_s", 0.0)
        crossed = passes_zone(coords)
        avoided = not crossed
        uncertain = ((eff_scen == "flood" or bool(floods)) and fb.engine == "osrm_live") or (is_blocked and not avoided)
        rerouted = is_blocked and avoided and (pre.get("status") == "REROUTED" or fb.engine == "osrm_live")
        warning = "OSRM không biết độ sâu ngập thực tế; không thể xác nhận tuyến an toàn."
        return {
            "engine": fb.engine,
            **snapshot,
            "reported_depth_on_route_cm": round(reported_depth * 100.0, 1),
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
            **_path_coverage(None, None, "OK", snapshot.get("reason_codes", [])),
            "distance_m": round(dist, 1),
            "total_time_s": round(time_s, 1),
            "eta_minutes": max(1, int(round(time_s / 60.0))),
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
                "message": (
                    warning
                    if uncertain
                    else (
                        f"Điểm ngập {int(flood_depth * 100)}cm vượt ngưỡng an toàn của xe ({int(veh_prof.h_safe_m * 100)}cm)! Đã đổi tuyến né vùng ngập mô phỏng."
                        if rerouted
                        else ""
                    )
                ),
            },
            "explanation": warning if uncertain else M5_COVERAGE_MESSAGE,
        }

    def build_integrated_flood_map(
        self,
        *,
        date_str: str = "",
        time_str: str = "",
        lat: float | None = None,
        lon: float | None = None,
        orig_key: str = "hang_xanh",
        veh_str: str = "SCOOTER_AUTO",
        custom_h: float | None = None,
        radius_m: float = 5000.0,
        min_depth_cm: float = 1.0,
        max_segments: int = 1600,
        rain_surge_mm_h: float = 0.0,
        surge_pre_min: float | None = None,
        live_param: str = "auto",
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        """Integrated /api/m5_flood_map supporting auto live/scenario hydrology + street summaries."""
        started = time.perf_counter()
        if not M5_AVAILABLE or FutureFloodForecaster is None or not self.router_available:
            return {
                "status": "M5_UNAVAILABLE",
                "error": _SHARED_M5_ERROR or "M5 FutureFloodForecaster hoặc đồ thị chưa sẵn sàng.",
            }
        try:
            eval_dt, eff_date, eff_time = parse_local_datetime(date_str, time_str)
            eff_radius = max(200.0, min(15000.0, float(radius_m)))
            eff_min_depth = max(0.0, float(min_depth_cm))
            eff_max_seg = max(50, min(4000, int(max_segments)))
            eff_surge = max(0.0, float(rain_surge_mm_h))
            eff_pre = max(0.0, float(surge_pre_min if surge_pre_min is not None else (25.0 if eff_surge > 0 else 0.0)))
            if lat is not None and lon is not None:
                center_lat, center_lon = float(lat), float(lon)
                if not (-90.0 <= center_lat <= 90.0 and -180.0 <= center_lon <= 180.0):
                    raise ValueError("Tọa độ tâm bán kính không hợp lệ.")
            else:
                center_lat, center_lon = LANDMARKS.get(LANDMARK_ALIASES.get(orig_key, orig_key), LANDMARKS["hang_xanh"])
            clearance_value = (custom_h / 100.0 if custom_h > 2.0 else custom_h) if custom_h is not None else None
            veh_prof = self.vehicles.resolve_clearance(
                veh_str,
                fallback_tier=veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO",
                custom_h_safe_m=clearance_value,
                record_unlisted=False,
            )
            clearance_m = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
            clearance_cm = round(clearance_m * 100.0, 1)
        except (TypeError, ValueError) as exc:
            return {"status": "INVALID_INPUT", "error": str(exc)}

        hydro = compute_hydrology_snapshot(eff_date, eff_time)
        lp = (live_param or "auto").lower()
        live_mode = "live" if lp in ("1", "true", "live") else ("scenario" if lp in ("0", "false", "scenario") else "auto")
        fc, query_dt, weather_meta = self.resolve_m5_auto(
            eval_dt,
            baseline_rain_mm_h=float(hydro["rainfall_mm"]),
            rain_surge_mm_h=eff_surge,
            surge_pre_minutes=eff_pre,
            live_mode=live_mode,
            force_refresh=force_refresh,
        )
        if fc is None:
            return {"status": "M5_UNAVAILABLE", "error": "Không khởi tạo được M5 forecaster."}

        return self._render_flood_map(
            fc=fc,
            query_dt=query_dt,
            depart_dt_vn=eval_dt,
            center_lat=center_lat,
            center_lon=center_lon,
            radius_m=eff_radius,
            min_depth_cm=eff_min_depth,
            max_segments=eff_max_seg,
            clearance_m=clearance_m,
            clearance_cm=clearance_cm,
            weather_meta=weather_meta,
            started=started,
        )

    def compute_integrated_departure_advisor(
        self,
        *,
        orig_key: str = "hang_xanh",
        dest_key: str = "ftu2",
        orig_lat: float | None = None,
        orig_lon: float | None = None,
        dest_lat: float | None = None,
        dest_lon: float | None = None,
        date_str: str = "",
        time_str: str = "",
        veh_str: str = "Honda Vision",
        tier_str: str | None = None,
        custom_h: float | None = None,
        horizon_min: int = 120,
        step_min: int = 15,
        use_live: bool = False,
    ) -> dict[str, Any]:
        """Integrated /api/departure_advisor with M5 dH/dt + demo_hydrology + A* route checks."""
        try:
            base_dt, eff_date, eff_time = parse_local_datetime(date_str, time_str, default_clock="17:30")
        except ValueError:
            base_dt = datetime.now(VN_TZ)
            eff_date, eff_time = base_dt.strftime("%Y-%m-%d"), base_dt.strftime("%H:%M")

        try:
            orig_coord = resolve_endpoint(orig_key, orig_lat, orig_lon)
            dest_coord = resolve_endpoint(dest_key, dest_lat, dest_lon)
        except ValueError:
            orig_coord = LANDMARKS["hang_xanh"]
            dest_coord = LANDMARKS["ftu2"]

        h_safe_m = 0.20
        if custom_h is not None:
            cand = custom_h / 100.0 if custom_h > 2.0 else custom_h
            if math.isfinite(cand) and cand >= 0.05:
                h_safe_m = cand

        default_tier = veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO"
        veh_prof = self.vehicles.resolve_clearance(
            veh_str,
            fallback_tier=tier_str or default_tier,
            custom_h_safe_m=h_safe_m,
            record_unlisted=False,
        )
        vehicle_enum = Vehicle(veh_prof.tier)
        clearance_m = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])

        # QĐ17: delta = 15 min over at most Delta T = 120 min (9 departures by default).
        eff_horizon = max(15, min(120, int(horizon_min)))
        eff_step = max(15, min(60, int(step_min)))
        offsets = list(range(0, eff_horizon + 1, eff_step))
        slot_dts = [base_dt + timedelta(minutes=off) for off in offsets]

        hydros = [compute_hydrology_snapshot(dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")) for dt in slot_dts]
        rain_by_hour: dict[datetime, float] = {}
        base_utc = base_dt.astimezone(timezone.utc)
        for h_off in range(-3, (eff_horizon // 60) + 5):
            iv_end = base_utc + timedelta(hours=h_off)
            iv_local = iv_end.astimezone(VN_TZ)
            snap = compute_hydrology_snapshot(iv_local.strftime("%Y-%m-%d"), iv_local.strftime("%H:%M"))
            rain_by_hour[iv_end] = float(snap["rainfall_mm"])

        dry_edges: list[tuple[int, int, int]] = []
        if self.router_available and self.graph is not None:
            try:
                dry_route = plan_route(
                    orig_coord,
                    dest_coord,
                    base_dt.timestamp(),
                    vehicle_enum,
                    clearance_m=veh_prof.h_safe_m,
                    graph=self.graph,
                    k_alternatives=0,
                )
                dry_edges = list(dry_route.edges) if dry_route.edges else []
            except Exception:
                dry_edges = []

        m5_fc, _, _ = self.resolve_m5_auto(
            base_dt,
            rain_series=rain_by_hour,
            live_mode="live" if use_live else "scenario",
        )
        m5_curve: dict[datetime, dict[str, float | None]] = {}
        if m5_fc is not None and dry_edges:
            try:
                m5_curve = m5_fc.predict_edges_at(slot_dts, edge_ids=dry_edges)
            except Exception:
                m5_curve = {}

        floods = self.list_active_floods_at(time.time(), environment="prod")
        slots: list[dict[str, Any]] = []
        slot_depths: list[dict[tuple[int, int, int], float]] = []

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

            baseline_depth_cm = max(demo_max_cm, round(m5_max_m * 100.0, 1))
            depths: dict[tuple[int, int, int], float] = {}
            if self.router_available and self.graph is not None:
                depths = dict.fromkeys(self.flood_edges, hydro["primary_depth_m"]) if hydro["primary_depth_m"] else {}
                for z in hydro["zones"][1:]:
                    if z["depth_m"] > 0:
                        for edge in _basin_edges(self.graph)[z["id"]]:
                            depths[edge] = max(depths.get(edge, 0.0), z["depth_m"])
                if m5_fc is not None:
                    try:
                        _merge_m5_depths(m5_fc, slot_utc, depths, self.graph)
                    except Exception:
                        pass
                for eid, d_m in m5_valid.items():
                    if d_m > 0.0:
                        et = edge_from_string(eid)
                        if et in self.graph.edges:
                            depths[et] = max(depths.get(et, 0.0), d_m)
                for (lat, lon), depth in floods.items():
                    for edge in report_edges(self.graph, lat, lon):
                        depths[edge] = max(depths.get(edge, 0.0), depth)
                if dry_edges:
                    dry_max_m = max((depths.get(e, 0.0) for e in dry_edges), default=0.0)
                    baseline_depth_cm = max(baseline_depth_cm, round(dry_max_m * 100.0, 1))
            slot_depths.append(depths)
            slots.append({
                "offset_min": off,
                "time": t_str,
                "tide_m": round(tide_m, 2),
                "rainfall_mm": hydro["rainfall_mm"],
                "effective_drainage_mm_h": eff_drain,
                "max_flood_cm": round(baseline_depth_cm, 1),
                "m5_baseline_max_cm": round(m5_max_m * 100.0, 1),
                "m5_wet_edge_count": m5_wet_count,
                "dh_dt_cm_per_min": dh_dt_cm_min,
            })

        summary = self._rank_departure_slots(
            orig_coord, dest_coord, slot_dts, slots, slot_depths, vehicle_enum,
            veh_prof.h_safe_m, clearance_m, dry_edges, [], m5_fc,
        )
        return {
            "base_time": eff_time,
            "date": eff_date,
            "m5_engine": "FutureFloodForecaster" if m5_fc is not None else "demo_hydrology_c_drain_v2",
            "model_status": m5_fc.model_status if m5_fc is not None else "DEMO",
            "drainage_model": load_demo_drainage_model().get("method", "tide_rain_regime"),
            **summary,
        }

    def compute_integrated_safety_buffer(self, params: dict[str, Any]) -> dict[str, Any]:
        """Integrated /api/safety_buffer evaluating M5 dH/dt, PONR, escape branches & rain surge."""
        started = time.perf_counter()
        if not M5_AVAILABLE or FutureFloodForecaster is None:
            return {"status": "M5_UNAVAILABLE", "error": _SHARED_M5_ERROR or "FutureFloodForecaster không khả dụng."}

        def _get_str(key: str, default: str = "") -> str:
            val = params.get(key, default)
            if isinstance(val, list):
                return str(val[0]) if val else default
            return default if val is None else str(val)

        now_date, now_clock = now_vn_date_time()
        date_str = _get_str("date", now_date)
        time_str = _get_str("time", now_clock)
        veh_str = _get_str("veh", _get_str("vehicle", "SCOOTER_AUTO"))
        tier_str = _get_str("tier", veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO")
        raw_h = _get_str("custom_h", _get_str("h_safe_m", _get_str("h_safe", "")))
        use_live = _get_str("live", "0") == "1"

        try:
            eval_dt, eff_date, eff_time = parse_local_datetime(date_str, time_str, default_clock="17:30")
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
            veh_prof = self.vehicles.resolve_clearance(
                veh_str,
                fallback_tier=tier_str,
                custom_h_safe_m=clearance_value,
                record_unlisted=False,
            )
            vehicle_enum = Vehicle(veh_prof.tier)
        except (TypeError, ValueError) as exc:
            return {"status": "INVALID_INPUT", "error": str(exc)}

        hydro = compute_hydrology_snapshot(eff_date, eff_time)
        baseline_raw = _get_str("baseline_rain_mm_h", "")
        baseline_rain_mm_h = float(baseline_raw) if baseline_raw != "" else float(hydro["rainfall_mm"])

        fc, query_dt, _ = self.resolve_m5_auto(
            eval_dt,
            baseline_rain_mm_h=baseline_rain_mm_h,
            rain_surge_mm_h=rain_surge_mm_h,
            surge_pre_minutes=surge_pre_min,
            surge_duration_minutes=surge_duration_min,
            live_mode="live" if use_live else "scenario",
        )
        if fc is None:
            return {"status": "M5_UNAVAILABLE", "error": _SHARED_M5_ERROR or "Không thể khởi tạo FutureFloodForecaster."}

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
        if not edge_list and self.router_available and self.graph is not None:
            orig_key = _get_str("orig", "hang_xanh")
            dest_key = _get_str("dest", "ftu2")
            o_lat = float(_get_str("orig_lat")) if _get_str("orig_lat") else None
            o_lon = float(_get_str("orig_lon")) if _get_str("orig_lon") else None
            d_lat = float(_get_str("dest_lat")) if _get_str("dest_lat") else None
            d_lon = float(_get_str("dest_lon")) if _get_str("dest_lon") else None
            try:
                orig_coord = resolve_endpoint(orig_key, o_lat, o_lon)
                dest_coord = resolve_endpoint(dest_key, d_lat, d_lon)
                route_obj = plan_route(
                    orig_coord,
                    dest_coord,
                    eval_dt.timestamp(),
                    vehicle_enum,
                    clearance_m=veh_prof.h_safe_m,
                    graph=self.graph,
                    k_alternatives=0,
                )
                edge_list = [f"{u}:{v}:{k}" for u, v, k in route_obj.edges]
            except Exception as exc:
                return {"status": "INVALID_INPUT", "error": str(exc)}

        if not edge_list:
            return {"status": "NO_EDGES", "error": "Không có danh sách cạnh đường để đánh giá Safety Buffer."}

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
                    current_time=query_dt,
                    lookahead_distance_m=lookahead_m,
                    horizon_minutes=horizon_min,
                    graph=self.graph,
                )
            else:
                upcoming = edge_list[current_edge_idx:]
                sliced_arr = None
                if arrival_times and len(arrival_times) >= current_edge_idx + len(upcoming):
                    sliced_arr = arrival_times[current_edge_idx:]
                assessment = fc.evaluate_route_safety(
                    upcoming,
                    query_dt,
                    veh_prof,
                    arrival_times=sliced_arr,
                    lookahead_distance_m=lookahead_m,
                    horizon_minutes=horizon_min,
                    graph=self.graph,
                )
        except Exception as exc:
            return {"status": "ERROR", "error": str(exc)}

        include_edges = _get_str("include_edges", "0") == "1"
        payload = _assessment_to_payload(assessment, self.graph, include_edges=include_edges)
        forcing_now = fc._forcing.forcing_at(query_dt.astimezone(timezone.utc))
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

        coverage = _path_coverage(fc, edge_list[current_edge_idx:], "OK")
        _qualify_safety(payload, coverage["flood_coverage"])
        payload.update({
            **coverage,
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
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
        })
        return payload

    def compute_m5_forecast(self, params: dict[str, Any]) -> dict[str, Any]:
        """Direct M5 query: H_water(edge_id, t), predict_window, rising_rate, safety_buffer."""
        started = time.perf_counter()
        if not M5_AVAILABLE or FutureFloodForecaster is None:
            return {"status": "M5_UNAVAILABLE", "error": _SHARED_M5_ERROR or "FutureFloodForecaster không khả dụng."}

        def _get_str(key: str, default: str = "") -> str:
            val = params.get(key, default)
            if isinstance(val, list):
                return str(val[0]) if val else default
            return default if val is None else str(val)

        try:
            eval_dt, eff_date, eff_time = parse_local_datetime(_get_str("date", ""), _get_str("time", ""))
            horizon_min = max(15, min(360, int(float(_get_str("horizon_min", "120") or 120))))
            step_min = max(5, min(60, int(float(_get_str("step_min", "15") or 15))))
            rain_surge_mm_h = float(_get_str("rain_surge_mm_h", "0") or 0.0)
            surge_pre_min = float(_get_str("surge_pre_min", "0") or 0.0)
            veh_str = _get_str("veh", "SCOOTER_AUTO")
            raw_h = _get_str("custom_h", "")
            clearance_value = float(raw_h) if raw_h else None
            if clearance_value is not None and math.isfinite(clearance_value) and clearance_value > 2.0:
                clearance_value = clearance_value / 100.0
            veh_prof = self.vehicles.resolve_clearance(
                veh_str,
                fallback_tier=veh_str if veh_str in Vehicle._value2member_map_ else "SCOOTER_AUTO",
                custom_h_safe_m=clearance_value,
                record_unlisted=False,
            )
        except (TypeError, ValueError) as exc:
            return {"status": "INVALID_INPUT", "error": str(exc)}

        edge_id = _get_str("edge_id", "").strip()
        req_lat: float | None = None
        req_lon: float | None = None
        if not edge_id:
            lat_s, lon_s = _get_str("lat", ""), _get_str("lon", "")
            if lat_s and lon_s:
                try:
                    req_lat, req_lon = float(lat_s), float(lon_s)
                except ValueError as exc:
                    return {"status": "INVALID_INPUT", "error": str(exc)}
                if self.router_available and self.graph is not None:
                    try:
                        nearest = _edge_lookup(self.graph).nearest(req_lat, req_lon)
                        cand_id = nearest.edge_id if hasattr(nearest, "edge_id") else nearest["edge_id"]
                        dist_snap = getattr(nearest, "distance_m", None)
                        if dist_snap is None or float(dist_snap) <= 300.0:
                            edge_id = cand_id
                    except Exception:
                        edge_id = ""
            else:
                return {"status": "INVALID_INPUT", "error": "Cần cung cấp edge_id hoặc cặp lat/lon."}

        # City-wide HCMC fallback when (lat, lon) lies outside the Bình Thạnh M2 graph
        if not edge_id and req_lat is not None and req_lon is not None and CitywideFloodForecaster is not None and _is_in_hcmc(req_lat, req_lon):
            hydro = compute_hydrology_snapshot(eff_date, eff_time, area_id="hcmc")
            dt_utc = eval_dt.astimezone(timezone.utc)
            base_rain = float(hydro["rainfall_mm"]) + max(0.0, rain_surge_mm_h)
            series = {dt_utc + timedelta(hours=h): base_rain for h in range(-3, 8)}
            try:
                cw = CitywideFloodForecaster(
                    as_of=dt_utc,
                    rain_series=series,
                    enforce_as_of_not_future=False,
                )
                pt = cw.predict_point(req_lat, req_lon, dt_utc)
                return {
                    "status": "OK",
                    "scope": "hcmc_citywide",
                    "edge_id": pt.edge_id,
                    "source_area_id": pt.source_area_id,
                    "date": eff_date,
                    "time": eff_time,
                    "forecast": {
                        "valid_at": pt.valid_at.isoformat(),
                        "h_water_m": pt.h_water_m,
                        "tidal_depth_m": pt.tidal_depth_m,
                        "rain_ponding_m": pt.rain_ponding_m,
                        "road_elevation_m": pt.road_elevation_m,
                        "tide_level_m": pt.tide_level_m,
                        "tide_station_id": pt.tide_station_id,
                        "rainfall_mm": pt.rainfall_mm,
                        "basin_connected": pt.basin_connected,
                        "data_status": pt.data_status,
                        "model_status": pt.model_status,
                        "reason_codes": list(pt.reason_codes),
                        "h_p10_m": pt.h_p10_m,
                        "h_p50_m": pt.h_p50_m,
                        "h_p90_m": pt.h_p90_m,
                        "uncertainty_m": pt.uncertainty_m,
                    },
                    "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
                }
            except Exception:
                pass
        if not edge_id:
            return {"status": "INVALID_INPUT", "error": "Cần cung cấp edge_id hoặc cặp lat/lon hợp lệ trong phạm vi phủ sóng."}

        hydro = compute_hydrology_snapshot(eff_date, eff_time)
        live_param = _get_str("live", "auto").lower()
        live_mode = (
            "live"
            if live_param in ("1", "true", "live")
            else ("scenario" if live_param in ("0", "false", "scenario") else "auto")
        )
        force_refresh = _get_str("force_refresh", "0") == "1"
        fc, query_dt, weather_meta = self.resolve_m5_auto(
            eval_dt,
            baseline_rain_mm_h=float(hydro["rainfall_mm"]),
            rain_surge_mm_h=rain_surge_mm_h,
            surge_pre_minutes=surge_pre_min,
            live_mode=live_mode,
            force_refresh=force_refresh,
        )
        if fc is None or not fc.has_edge(edge_id):
            return {"status": "NOT_FOUND", "error": f"Không tìm thấy cạnh {edge_id} trong đồ thị M5."}

        point = fc.predict_edge(edge_id, query_dt)
        window = fc.predict_window(edge_id, query_dt, horizon_minutes=horizon_min, step_minutes=step_min)
        rate = fc.rising_rate(edge_id, query_dt)
        buf = fc.safety_buffer(edge_id, query_dt, veh_prof)
        return {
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
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
        }

    def fetch_integrated_rss_news(
        self,
        *,
        force_fallback: bool = False,
        explicit_inject: bool = False,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        """Fetch live/fallback RSS flood news with 300s cache + SQLite/Firebase injection."""
        if M6_FETCH_RSS_NEWS is not None and (self.settings.allow_live_network or force_fallback):
            try:
                now_ts = time.time()
                with self._rss_lock:
                    cached = self._rss_cache.get(force_fallback)
                if (
                    cached is not None
                    and not force_refresh
                    and not explicit_inject
                    and (now_ts - cached[0]) < self._rss_cache_ttl_s
                ):
                    return dict(cached[1], cache_hit=True, injected_count=0)

                res = M6_FETCH_RSS_NEWS(
                    use_fallback_if_empty=force_fallback,
                    force_fallback=force_fallback,
                    timeout_s=5.0,
                    use_llm=False,
                )
                articles: list[dict[str, Any]] = []
                injected_count = 0
                existing_verified = self.hazards.list_reports(
                    now=now_ts, environment="prod", status="verified", limit=200
                )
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
                    if (not is_fb) or explicit_inject:
                        already_active = any(
                            r.get("is_official")
                            and r.get("street_name") == art["street"]
                            and (now_ts - float(r.get("created_at_epoch", 0.0))) < 1800.0
                            for r in existing_verified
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
                            ing = self.hazards.ingest_report(
                                rep,
                                environment="prod",
                                reporter_id=rep.reporter_id or "rss",
                                source_type="rss",
                                raw_text=art["headline"],
                                require_distinct_reporters=False,
                            )
                            if ing["verified"]:
                                injected_count += 1
                                self.sync_hazard_to_firebase(rep)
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
                with self._rss_lock:
                    self._rss_cache[force_fallback] = (now_ts, payload)
                return payload
            except Exception:
                pass

        return {
            "articles": [],
            "total": 0,
            "injected_count": 0,
            "mode": "live_rss",
            "feeds_checked": 0,
            "raw_entries_scanned": 0,
            "status": "LIVE_FEED_EMPTY",
        }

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

import json
import math
import os
import re
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit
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
try:
    from flood_predictor.demo_hydrology import HYDROLOGY_BASINS, compute_hydrology_snapshot
except ModuleNotFoundError:
    # Load pure-stdlib hydrology demo submodules if optional geospatial packages (e.g. pyproj) are absent.
    import importlib
    import types

    _fp_pkg = types.ModuleType("flood_predictor")
    _fp_pkg.__path__ = [str(ROOT / "src" / "flood_predictor")]
    sys.modules.setdefault("flood_predictor", _fp_pkg)
    _demo_hydro = importlib.import_module("flood_predictor.demo_hydrology")
    HYDROLOGY_BASINS = _demo_hydro.HYDROLOGY_BASINS
    compute_hydrology_snapshot = _demo_hydro.compute_hydrology_snapshot
# Thai Bao's demo-safe routing chain (stdlib only, always importable)
from smartroute.alerts import (
    estimate_rain_rising_rate_mps,
    evaluate_point_of_no_return,
    haversine_distance_m,
)
from smartroute.routing.config import CONFIG
from smartroute.routing.fallback import (
    astar_usable,
    demo_flood_edges, edges_in_zone, fallback_route, intersects_report, passes_zone,
)
from smartroute.routing.types import HazardState, Vehicle, edge_from_string
from smartroute.routing.route_details import terrain_elevations

# Import Nguyen Phuc's M6 LLM Hazard Parser
try:
    from smartroute.hazard_parser.llm_extractor import LLMHazardParser
    PARSER = LLMHazardParser()
    print("[*] Nguyen Phuc's LLM Hazard Parser loaded successfully.")
except Exception as e:
    print(f"[*] Note: LLMHazardParser fallback ({e})")
    PARSER = None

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
        return committed, updated, len(GLOBAL_PENDING_REPORTS), len(GLOBAL_VERIFIED_REPORTS)


def active_floods(now):
    """One consistent snapshot for search, verification and fallback."""
    with REPORT_LOCK:
        reports = tuple(GLOBAL_VERIFIED_REPORTS)
    depths = {}
    for report in reports:
        age = now - report.timestamp
        if report.hazard_type != "FLOOD" or not 0 <= age < CONFIG["overlay"]["ttl_s"]:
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
            self.handle_consensus_api(url.query)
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
        elif url.path == "/api/rss_flood_news":
            self.handle_rss_flood_news_api(url.query)
        elif url.path == "/api/point_of_no_return":
            self.handle_point_of_no_return_api(url.query)
        else:
            super().do_GET()

    def do_POST(self):
        url = urlsplit(self.path)
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else ""
        if url.path == "/api/parse_hazard":
            self.handle_parse_hazard_api(post_data)
        elif url.path == "/api/translate":
            self.handle_translate_api(post_data)
        elif url.path == "/api/parse_query":
            self.handle_parse_query_api(post_data)
        elif url.path == "/api/departure_advisor":
            self.handle_departure_advisor_api(post_data)
        elif url.path == "/api/point_of_no_return":
            self.handle_point_of_no_return_api(post_data)
        else:
            self.send_error(404, "Endpoint not found")

    def handle_parse_hazard_api(self, query_string: str):
        params = parse_qs(query_string)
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

            if is_here_phrase and has_hazard_kw and gps_lat and gps_lon:
                street_name = "Vị trí hiện tại của bạn"
                lat = float(gps_lat)
                lon = float(gps_lon)
                if hazard_type.upper() in ("OTHER", "NONE"):
                    if any(k in lower_text for k in ("ổ gà", "hố")):
                        hazard_type = "POTHOLE"
                    elif any(k in lower_text for k in ("kẹt", "tắc")):
                        hazard_type = "CONGESTION"
                    elif any(k in lower_text for k in ("lô cốt", "rào")):
                        hazard_type = "ROADBLOCK"
                    else:
                        hazard_type = "FLOOD"
                depth_m = parsed.depth_m if (parsed.depth_m and parsed.depth_m > 0) else 0.30
                if hazard_type == "FLOOD":
                    metric = re.search(r"(\d+(?:[.,]\d+)?)\s*(cm|phân|centimet|mét|m)\b", lower_text)
                    number = metric or re.search(r"(?:ngập|lụt|lũ|sâu)\s*(\d+(?:[.,]\d+)?)", lower_text)
                    if number:
                        val = float(number.group(1).replace(",", "."))
                        in_cm = metric and metric.group(2) in ("cm", "phân", "centimet")
                        depth_m = val / 100 if in_cm or (not metric and val > 2) else val
                else:
                    depth_m = 0.0
                severity = "CRITICAL" if depth_m >= 0.40 else ("HIGH" if depth_m >= 0.25 else "MEDIUM")
                conf = 0.95
            elif (
                not (parsed.confidence and parsed.confidence > 0)
                or hazard_type.upper() in ("OTHER", "NONE")
                or street_name in (None, "", "Không rõ")
                or parsed.latitude is None
                or parsed.longitude is None
            ):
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

    def handle_consensus_api(self, query_string: str):
        params = parse_qs(query_string)
        street = params.get("street", ["Ung Văn Khiêm"])[0]
        depth = float(params.get("depth", [30.0])[0])
        lat = float(params.get("lat", [10.8062])[0])
        lon = float(params.get("lon", [106.7165])[0])
        is_official = params.get("official", ["false"])[0].lower() == "true"

        rep = HazardReport(
            street=street,
            depth_m=depth / 100.0 if depth > 5 else depth,
            timestamp=time.time(),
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
            "pending_count": pending_count,
            "verified_count": verified_count,
        }
        self.send_json_response(data)

    def handle_hydrology_api(self, query_string: str):
        params = parse_qs(query_string)
        date_str = params.get("date", ["2026-11-21"])[0]
        time_str = params.get("time", ["17:30"])[0]
        self.send_json_response(compute_hydrology_snapshot(date_str, time_str))

    def handle_route_api(self, query_string: str):
        started = time.perf_counter()
        params = parse_qs(query_string, keep_blank_values=True)
        orig_key = params.get("orig", ["hang_xanh"])[0]
        dest_key = params.get("dest", ["ftu2"])[0]
        veh_str = params.get("veh", ["SCOOTER_AUTO"])[0]
        scen = params.get("scen", ["flood"])[0]
        date_str = params.get("date", ["2026-11-21"])[0]
        time_str = params.get("time", [""])[0]
        t_now = time.time()
        depart_at = t_now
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
                local_day = datetime.combine(day, datetime.min.time(), tzinfo=timezone(timedelta(hours=7)))
                depart_at = local_day.replace(hour=h, minute=m, second=0, microsecond=0).timestamp()
            else:
                h, m = map(int, clock.split(":"))
                depart_at = datetime(day.year, day.month, day.day, h, m, tzinfo=timezone(timedelta(hours=7))).timestamp()
            hydro = compute_hydrology_snapshot(date_str, clock)
            modeled = hydro["zones"]
            scen = "flood" if any(z["depth_cm"] > 0 for z in modeled) else "dry"
            custom_h = params.get("custom_h", [""])[0]
            clearance_value = float(custom_h) if custom_h else None
            if clearance_value is not None and (not math.isfinite(clearance_value) or clearance_value < 0.05):
                raise ValueError("Ngưỡng ngập cần là số hữu hạn từ 5 cm.")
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
        is_blocked = any(z["depth_m"] > clearance for z in modeled)
        # Departure drives the traffic forecast. Community observations come from
        # one snapshot of the live feed, aged once at request time.
        floods = active_floods(t_now)
        snapshot = {
            "verified_flood_count": len(floods),
            "verified_floods": [{"lat": lat, "lon": lon, "radiusM": REPORT_RADIUS_M, "depthCm": depth * 100}
                                for (lat, lon), depth in sorted(floods.items())],
            "depart_at": depart_at,
            "observed_at": t_now,
            "hydrology": hydro,
        }
        blocked_points = [point for point, depth in floods.items() if depth > clearance]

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
                overlay = SnapshotOverlay({edge: HazardState(depth) for edge, depth in depths.items()}, False)
                want_alt = params.get("alternatives") == ["1"]
                res = plan_route(orig_coord, dest_coord, depart_at, vehicle_enum, overlay=overlay,
                                 clearance_m=veh_prof.h_safe_m, graph=GRAPH, k_alternatives=int(want_alt))
                if custom_points and res.status.value == "INVALID_INPUT":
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
                if reported_depth > clearance:
                    return self.send_json_response({**snapshot, "engine": "astar_offline", "status": "NO_SAFE_ROUTE",
                                                    "coords": [], "total_time_s": None, "eta_minutes": None})

                def route_fields(route):
                    terrain = [v for e in route.edges if (v := terrain_elevations().get(e)) is not None]
                    return {
                        "edges": [f"{u}:{v}:{k}" for u, v, k in route.edges],
                        "coords": route.coords, "distance_m": round(route.distance_m, 1),
                        "total_time_s": round(route.total_time_s, 1),
                        "eta_minutes": max(1, int(route.total_time_s / 60 + 0.5)) if route.edges else 0,
                        "details": {"edge_count": len(route.edges),
                                    "terrain_edges": len(terrain), "terrain_min_m": min(terrain, default=None),
                                    "terrain_max_m": max(terrain, default=None),
                                    "signal_count": sum(bool(GRAPH.edges[e].get("signal")) for e in route.edges),
                                    "signal_s": round(route.breakdown.signal_s, 1),
                                    "water_delay_s": round(route.breakdown.hazard_s, 1),
                                    "max_depth_cm": round(route.max_depth_m * 100, 1),
                                    "underpasses": [w["label"] for w in warnings_for_route(route.edges, underpasses(GRAPH))]},
                    }

                comparison = None
                rerouted = False
                if (is_blocked or blocked_points) and res.edges:
                    dry = plan_route(res.nodes[0], res.nodes[-1], depart_at, vehicle_enum,
                                     clearance_m=veh_prof.h_safe_m, graph=GRAPH, k_alternatives=0)
                    dry_depth = max((depths.get(edge, 0.0) for edge in dry.edges), default=0.0)
                    rerouted = dry_depth > clearance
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
                    "alert": {"triggered": rerouted, "message": "Đã đổi tuyến né điểm ngập." if rerouted else ""},
                    "explanation": res.explanation,
                })
            except Exception as exc:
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
                z["depth_m"] > clearance and intersects_report(coords, z["lat"], z["lon"], z["radius_m"])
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

        patterns = [
            ("hang_xanh", "Ngã tư Hàng Xanh", r"hàng xanh|hang xanh"),
            ("landmark_81", "Landmark 81", r"landmark|l81"),
            ("ftu2", "ĐH Ngoại Thương CS2", r"ngoại thương|ftu"),
            ("hutech", "ĐH HUTECH", r"hutech"),
            ("bx_mien_dong", "Bến Xe Miền Đông", r"miền đông|bxmd"),
            ("cau_binh_trieu", "Cầu Bình Triệu", r"bình triệu|binh trieu"),
            ("cau_sai_gon", "Cầu Sài Gòn", r"cầu sài gòn|cau sai gon"),
            ("thao_dien", "Thảo Điền (Quận 2)", r"thảo điền|thao dien"),
            ("binh_quoi", "Bình Quới (Thanh Đa)", r"bình quới|thanh đa"),
            ("nguyen_gia_tri", "Đường Nguyễn Gia Trí (D2)", r"d2|nguyễn gia trí|nguyen gia tri"),
            ("ung_van_khiem", "Đường Ung Văn Khiêm", r"ung văn khiêm|ung van khiem"),
            ("dien_bien_phu", "Đường Điện Biên Phủ", r"điện biên phủ|dien bien phu"),
            ("dinh_bo_linh", "Đường Đinh Bộ Lĩnh", r"đinh bộ lĩnh|dinh bo linh"),
            ("bach_dang", "Đường Bạch Đằng", r"bạch đằng|bach dang"),
            ("xo_viet_nghe_tinh", "Đường Xô Viết Nghệ Tĩnh", r"xô viết|xvnt"),
            ("quoc_lo_13", "Quốc lộ 13", r"quốc lộ 13|ql13"),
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
        params = parse_qs(query_string)
        orig = params.get("orig", ["hang_xanh"])[0]
        dest = params.get("dest", ["ftu2"])[0]
        date_str = params.get("date", ["2026-11-21"])[0]
        time_str = params.get("time", ["17:30"])[0]
        veh = params.get("vehicle", ["Honda Vision"])[0]
        h_safe = float(params.get("h_safe", [20.0])[0])

        offsets = [0, 15, 30, 45, 60, 90]
        slots = []
        best_slot = None
        min_score = float("inf")

        try:
            base_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        except ValueError:
            base_dt = datetime(2026, 11, 21, 17, 30)

        for off in offsets:
            slot_dt = base_dt + timedelta(minutes=off)
            t_str = slot_dt.strftime("%H:%M")
            hydro = compute_hydrology_snapshot(date_str, t_str)
            tide_m = hydro.get("tide_phu_an_m", 1.50)
            max_flood = hydro.get("max_flood_depth_cm", 0.0)

            is_flooded = max_flood >= h_safe
            if is_flooded:
                eta = round(12.5 + (max_flood - h_safe) * 0.45 + 14.0, 1)
                status = "DANGER_FLOOD"
            else:
                eta = round(12.0 + max_flood * 0.15, 1)
                status = "SAFE"

            score = eta + (50.0 if is_flooded else 0.0)
            slot_info = {
                "offset_min": off,
                "time": t_str,
                "tide_m": round(tide_m, 2),
                "max_flood_cm": round(max_flood, 1),
                "eta_minutes": eta,
                "status": status,
                "is_golden": False,
            }
            if score < min_score:
                min_score = score
                best_slot = slot_info
            slots.append(slot_info)

        if best_slot:
            best_slot["is_golden"] = True

        time_saved = round(slots[0]["eta_minutes"] - (best_slot["eta_minutes"] if best_slot else slots[0]["eta_minutes"]), 1)
        self.send_json_response({
            "base_time": time_str,
            "optimal_time": best_slot["time"] if best_slot else time_str,
            "time_saved_min": max(0.0, time_saved),
            "slots": slots,
            "recommendation": f"Khởi hành lúc {best_slot['time']} giúp tiết kiệm {max(0.0, time_saved)} phút và né đỉnh triều cường!" if best_slot else "Thời gian hiện tại an toàn.",
        })

    def handle_rss_flood_news_api(self, query_string: str):
        articles = [
            {
                "id": "rss_1",
                "source": "Tuổi Trẻ Online",
                "timestamp": "17:15 · 21/11/2026",
                "headline": "Đường D2 (Nguyễn Gia Trí) ngập sâu hơn 30cm, sinh viên bì bõm dắt xe chết máy",
                "street": "Nguyễn Gia Trí (D2)",
                "depth_cm": 32.0,
                "hazard_type": "FLOOD",
                "lat": 10.8033,
                "lon": 106.7161,
                "verified": True,
            },
            {
                "id": "rss_2",
                "source": "VnExpress",
                "timestamp": "17:20 · 21/11/2026",
                "headline": "Tuyến Ung Văn Khiêm ngập sâu nửa bánh xe giờ tan tầm, giao thông ùn tắc kéo dài",
                "street": "Ung Văn Khiêm",
                "depth_cm": 35.0,
                "hazard_type": "FLOOD",
                "lat": 10.8068,
                "lon": 106.7180,
                "verified": True,
            },
            {
                "id": "rss_3",
                "source": "Thanh Niên",
                "timestamp": "16:50 · 21/11/2026",
                "headline": "Triều cường dâng cao gây ngập 40cm dưới chân cầu Bình Triệu (Quốc lộ 13)",
                "street": "Quốc lộ 13",
                "depth_cm": 40.0,
                "hazard_type": "FLOOD",
                "lat": 10.8166,
                "lon": 106.7118,
                "verified": True,
            },
            {
                "id": "rss_4",
                "source": "Người Lao Động",
                "timestamp": "17:05 · 21/11/2026",
                "headline": "Cầu cạn Nguyễn Hữu Cảnh ngập cục bộ trước tòa nhà The Manor",
                "street": "Nguyễn Hữu Cảnh",
                "depth_cm": 28.0,
                "hazard_type": "FLOOD",
                "lat": 10.7925,
                "lon": 106.7185,
                "verified": True,
            },
        ]
        self.send_json_response({"articles": articles, "total": len(articles), "status": "LIVE_FEED_READY"})

    def handle_point_of_no_return_api(self, raw_payload: str):
        """Evaluate live vehicle Point-of-No-Return safety buffer & last safe escape junction."""
        params: dict[str, Any] = {}
        stripped = (raw_payload or "").strip()
        if stripped.startswith("{"):
            try:
                params = json.loads(stripped)
            except Exception:
                params = {}
        else:
            qs = parse_qs(raw_payload, keep_blank_values=True)
            params = {k: v[0] for k, v in qs.items() if v}

        try:
            cur_lat = float(params.get("lat", LANDMARKS["hang_xanh"][0]))
            cur_lon = float(params.get("lon", LANDMARKS["hang_xanh"][1]))
            speed_mps = max(1.0, float(params.get("speed_mps", 8.33)))
            lookahead_m = max(100.0, float(params.get("lookahead_m", 1500.0)))
            rain_mm_h = max(0.0, float(params.get("rain_mm_h", 120.0)))
            base_depth_cm = max(0.0, float(params.get("base_depth_cm", 16.0)))
            platform = str(params.get("platform", "android")).strip().lower() or "android"

            h_safe_cm_raw = params.get("h_safe_cm")
            if h_safe_cm_raw is not None:
                h_safe_m = max(0.05, float(h_safe_cm_raw) / 100.0)
            else:
                veh_str = str(params.get("veh", params.get("tier", "SCOOTER_AUTO")))
                prof = get_vehicle_clearance(query=veh_str, fallback_tier="SCOOTER_AUTO")
                h_safe_m = prof.h_safe_m

            explicit_rate = params.get("dh_dt_cm_per_min")
            dh_dt_mps = (
                float(explicit_rate) / 6000.0
                if explicit_rate is not None
                else estimate_rain_rising_rate_mps(rain_mm_h, ponding_amplification=12.0)
            )
            dh_dt_mps = max(dh_dt_mps, 0.0004)  # Ensure clear PNR sensitivity on surge scenarios
        except (TypeError, ValueError) as exc:
            return self.send_json_response({"triggered": False, "error": str(exc), "threat_status": "INVALID_INPUT"})

        raw_edges = params.get("edges")
        upcoming_edges: list[Any] = []
        if isinstance(raw_edges, list):
            upcoming_edges = [str(e) for e in raw_edges if e]
        elif isinstance(raw_edges, str) and raw_edges.strip():
            upcoming_edges = [e.strip() for e in raw_edges.split(",") if e.strip()]

        raw_lengths = params.get("edge_lengths_m")
        parsed_lengths_m: list[float] | None = None
        if isinstance(raw_lengths, list) and raw_lengths:
            try:
                parsed_lengths_m = [max(1.0, float(x)) for x in raw_lengths]
            except (TypeError, ValueError):
                parsed_lengths_m = None

        edge_depths: dict[str, float] = {}
        edge_rates: dict[str, float] = {}
        threat_lat = params.get("threat_lat")
        threat_lon = params.get("threat_lon")

        if not upcoming_edges and ROUTER_AVAILABLE and GRAPH is not None:
            dest_key = str(params.get("dest", "ftu2"))
            dest_coord = LANDMARKS.get(dest_key, LANDMARKS["ftu2"])
            try:
                res = plan_route(
                    (cur_lat, cur_lon),
                    dest_coord,
                    time.time(),
                    Vehicle.SUV,
                    graph=GRAPH,
                    k_alternatives=0,
                )
                upcoming_edges = [f"{u}:{v}:{k}" for u, v, k in res.edges]
            except Exception:
                upcoming_edges = []

        if upcoming_edges:
            if threat_lat is not None and threat_lon is not None and ROUTER_AVAILABLE and GRAPH is not None:
                t_lat, t_lon = float(threat_lat), float(threat_lon)
                best_idx = min(
                    range(len(upcoming_edges)),
                    key=lambda idx: haversine_distance_m(
                        (
                            GRAPH.nodes[edge_from_string(upcoming_edges[idx])[0]]["y"],
                            GRAPH.nodes[edge_from_string(upcoming_edges[idx])[0]]["x"],
                        ),
                        (t_lat, t_lon),
                    ),
                )
            else:
                best_idx = min(len(upcoming_edges) - 1, max(1, len(upcoming_edges) // 3))

            threat_edge = upcoming_edges[best_idx]
            edge_depths[threat_edge] = max(base_depth_cm / 100.0, max(0.05, h_safe_m - 0.02))
            edge_rates[threat_edge] = dh_dt_mps

            alert = evaluate_point_of_no_return(
                current_coord=(cur_lat, cur_lon),
                upcoming_edges=upcoming_edges,
                vehicle_or_h_safe=h_safe_m,
                edge_depths_m=edge_depths,
                edge_rates_mps=edge_rates,
                edge_lengths_m=parsed_lengths_m,
                speed_mps=speed_mps,
                lookahead_distance_m=lookahead_m,
                graph=GRAPH if ROUTER_AVAILABLE else None,
            )
            return self.send_json_response(alert.to_dict(platform=platform))

        # Pure analytical corridor fallback when offline graph is not loaded
        synthetic_edges = ["101:102:0", "102:103:0"]
        node_coords = {
            101: (cur_lat, cur_lon),
            102: (
                float(threat_lat) if threat_lat is not None else cur_lat + 0.0012,
                float(threat_lon) if threat_lon is not None else cur_lon + 0.0012,
            ),
            103: (
                float(threat_lat) + 0.0018 if threat_lat is not None else cur_lat + 0.0030,
                float(threat_lon) + 0.0018 if threat_lon is not None else cur_lon + 0.0030,
            ),
        }
        alert = evaluate_point_of_no_return(
            current_coord=(cur_lat, cur_lon),
            upcoming_edges=synthetic_edges,
            vehicle_or_h_safe=h_safe_m,
            edge_depths_m={"102:103:0": max(base_depth_cm / 100.0, max(0.05, h_safe_m - 0.02))},
            edge_rates_mps={"102:103:0": dh_dt_mps},
            edge_lengths_m=[140.0, 260.0],
            speed_mps=speed_mps,
            lookahead_distance_m=lookahead_m,
            node_coords_map=node_coords,
        )
        self.send_json_response(alert.to_dict(platform=platform))

    def send_json_response(self, data: Any):
        encoded = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(encoded)


def run_server(port=5500):
    server_address = ("127.0.0.1", port)
    httpd = ThreadingHTTPServer(server_address, SmartRouteHandler)
    print(f"\n========================================================")
    print(f"SmartRoute Live Web Visualizer is Running!")
    print(f"Open your browser at: http://localhost:{port}/")
    print(f"========================================================\n")
    httpd.serve_forever()


if __name__ == "__main__":
    port = 5500
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            pass
    run_server(port)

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
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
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
# Thai Bao's demo-safe routing chain (stdlib only, always importable)
from smartroute.routing.config import CONFIG
from smartroute.routing.fallback import (
    FLOOD_ZONE_LAT, FLOOD_ZONE_LON, FLOOD_ZONE_RADIUS_M, astar_usable,
    demo_flood_edges, fallback_route, intersects_report, passes_zone,
)
from smartroute.routing.types import edge_from_string
from flood_predictor.water_depth import calculate_h_water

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
    from smartroute.routing.api import default_graph, plan_route, Vehicle
    from smartroute.routing.edge_lookup import EdgeLookup
    from smartroute.signals.webster import signal_delay
    from smartroute.alerts.proximity import check_route_proximity_alerts
    from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
    from flood_predictor.water_depth import calculate_h_water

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

HYDROLOGY_BASINS = [
    {
        "id": "hydro_uvk",
        "name": "Ung Văn Khiêm (Đoạn D2 – Tân Cảng)",
        "lat": 10.8059,
        "lon": 106.7160,
        "radius_m": 125,
        "z_fabdem_m": 1.92,
        "z_eff_hondau_m": 1.40,
        "drainage_mm_h": 28.0,
    },
    {
        "id": "hydro_nhc",
        "name": "Nguyễn Hữu Cảnh (Hầm chui – Cầu Sài Gòn)",
        "lat": 10.7915,
        "lon": 106.7175,
        "radius_m": 110,
        "z_fabdem_m": 0.95,
        "z_eff_hondau_m": 1.37,
        "drainage_mm_h": 25.0,
    },
    {
        "id": "hydro_ntt",
        "name": "Ngô Tất Tố (Ven rạch Văn Thánh)",
        "lat": 10.7938,
        "lon": 106.7128,
        "radius_m": 100,
        "z_fabdem_m": 2.06,
        "z_eff_hondau_m": 1.42,
        "drainage_mm_h": 28.0,
    },
    {
        "id": "hydro_rxt",
        "name": "Rạch Xuyên Tâm – Bùi Đình Túy",
        "lat": 10.8065,
        "lon": 106.7045,
        "radius_m": 100,
        "z_fabdem_m": 1.85,
        "z_eff_hondau_m": 1.44,
        "drainage_mm_h": 26.0,
    },
    {
        "id": "hydro_nxi",
        "name": "Nguyễn Xí (Đoạn giao Rạch Lăng)",
        "lat": 10.8125,
        "lon": 106.7075,
        "radius_m": 95,
        "z_fabdem_m": 1.95,
        "z_eff_hondau_m": 1.42,
        "drainage_mm_h": 27.0,
    },
]


def compute_hydrology_snapshot(date_str: str = "", time_str: str = "17:30") -> dict[str, Any]:
    """Compute Phú An tidal level, Open-Meteo rainfall, and FABDEM road water depth via M5 calculate_h_water."""
    from datetime import date as dt_date
    eff_date = date_str.strip() if date_str and date_str.strip() else "2026-11-21"
    try:
        parts_d = [int(x) for x in eff_date.split("-")]
        d_obj = dt_date(parts_d[0], parts_d[1], parts_d[2])
    except Exception:
        d_obj = dt_date(2026, 11, 21)
        eff_date = "2026-11-21"

    h, m = 17, 30
    if time_str and ":" in time_str:
        try:
            tp = time_str.split(":")
            h = int(tp[0])
            m = int(tp[1]) if len(tp) > 1 else 0
        except Exception:
            pass

    hour_float = h + m / 60.0
    ref_date = dt_date(2026, 11, 21)
    delta_days = (d_obj - ref_date).days
    # Semi-monthly spring-neap cycle (14.765-day synodic half-month anchored to Nov 6 & Nov 21 peak tides)
    spring_env = 0.5 * (1.0 + math.cos(2.0 * math.pi * delta_days / 14.765))
    peak_tide_day = 1.24 + 0.48 * spring_env  # 1.72 m on spring tide peak, 1.24 m on neap tide

    # Semi-diurnal tidal curve at Phú An (evening peak ~17:30, morning sub-peak ~05:30)
    is_evening_peak = (h >= 16 and (h < 19 or (h == 19 and m <= 15)))
    is_morning_peak = (5 <= h <= 6)
    if is_evening_peak:
        phase = 1.0 - 0.08 * abs(hour_float - 17.5) / 1.75
        tide_m = round(peak_tide_day * max(0.92, min(1.02, phase)), 2)
    elif is_morning_peak:
        tide_m = round(peak_tide_day - 0.14, 2)
    else:
        diurnal = math.cos(2.0 * math.pi * (hour_float - 17.5) / 12.42)
        tide_m = round(0.45 + 0.55 * max(-0.8, diurnal) * (0.6 + 0.4 * spring_env), 2)

    # Afternoon convective rainfall window (mm/h) modulated by spring-tide moisture cycle
    if is_evening_peak and spring_env >= 0.45:
        rain_mm = round(25.0 + 10.0 * spring_env, 1)
    else:
        rain_mm = 0.0

    if tide_m >= 1.60:
        alarm = "BĐ III (>=1.60m)"
    elif tide_m >= 1.50:
        alarm = "BĐ II (>=1.50m)"
    elif tide_m >= 1.40:
        alarm = "BĐ I (>=1.40m)"
    else:
        alarm = "An toàn (<1.40m)"

    zones_out = []
    for b in HYDROLOGY_BASINS:
        res = calculate_h_water(
            road_elevation_m=b["z_eff_hondau_m"],
            tide_level_m=tide_m,
            rainfall_mm=rain_mm,
            duration_hours=1.0,
            drainage_capacity_mm_h=b["drainage_mm_h"],
            basin_connected=True,
            tide_to_road_offset_m=0.0,
        )
        depth_m = round(res.h_water_m or 0.0, 2)
        depth_cm = int(round(depth_m * 100))
        zones_out.append({
            "id": b["id"],
            "name": b["name"],
            "lat": b["lat"],
            "lon": b["lon"],
            "radius_m": b["radius_m"],
            "z_fabdem_m": b["z_fabdem_m"],
            "z_eff_hondau_m": b["z_eff_hondau_m"],
            "tide_m": tide_m,
            "rain_mm": rain_mm,
            "tidal_depth_cm": int(round((res.tidal_depth_m or 0.0) * 100)),
            "rain_ponding_cm": int(round((res.rain_ponding_m or 0.0) * 100)),
            "depth_cm": depth_cm,
            "depth_m": depth_m,
        })

    primary_cm = zones_out[0]["depth_cm"] if zones_out else 0
    active_count = sum(1 for z in zones_out if z["depth_cm"] >= 5)
    return {
        "date": eff_date,
        "time": f"{h:02d}:{m:02d}",
        "tide_phu_an_m": tide_m,
        "tide_alarm": alarm,
        "rainfall_mm": rain_mm,
        "dem_dataset": "FABDEM V1-2 (NASA/EGM2008)",
        "datum_offset_m": -0.89,
        "primary_depth_cm": primary_cm,
        "primary_depth_m": round(primary_cm / 100.0, 2),
        "active_zone_count": active_count,
        "zones": zones_out,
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
    ids = flood_edge_index(graph).within_radius(lat, lon, REPORT_RADIUS_M)
    return tuple(edge_from_string(edge_id) for edge_id in ids)


class SmartRouteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ("", "/"):
            self.path = "/smartroute_demo.html"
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
        else:
            super().do_GET()

    def do_POST(self):
        url = urlsplit(self.path)
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else ""
        if url.path == "/api/parse_hazard":
            self.handle_parse_hazard_api(post_data)
        else:
            self.send_error(404, "Endpoint not found")

    def handle_parse_hazard_api(self, query_string: str):
        params = parse_qs(query_string)
        text = params.get("text", [""])[0]
        gps_lat = params.get("lat", [None])[0]
        gps_lon = params.get("lon", [None])[0]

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
                        depth_m = val / 100 if in_cm or val > 2 else val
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
                lat = parsed.latitude if parsed.latitude else (float(gps_lat) if gps_lat else 10.8062)
                lon = parsed.longitude if parsed.longitude else (float(gps_lon) if gps_lon else 106.7165)
        else:
            street_name = "Khu vực người dùng báo cáo"
            hazard_type = "FLOOD"
            depth_m = 0.30
            severity = "HIGH"
            conf = 0.80
            lat = float(gps_lat) if gps_lat else 10.8062
            lon = float(gps_lon) if gps_lon else 106.7165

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
        params = parse_qs(query_string)
        orig_key = params.get("orig", ["hang_xanh"])[0]
        dest_key = params.get("dest", ["ftu2"])[0]
        veh_str = params.get("veh", ["SCOOTER_AUTO"])[0]
        scen = params.get("scen", ["flood"])[0]
        date_str = params.get("date", ["2026-11-21"])[0]
        time_str = params.get("time", [""])[0]
        hydro = compute_hydrology_snapshot(date_str, time_str or "17:30")
        if time_str and ":" in time_str:
            scen = "flood" if hydro["primary_depth_cm"] >= 5 else "dry"
        custom_h = params.get("custom_h", [None])[0]
        custom_h_float = float(custom_h) if custom_h and custom_h.strip() else None

        # 1. Resolve coordinates
        orig_coord = LANDMARKS.get(orig_key, (10.8016, 106.7115))
        dest_coord = LANDMARKS.get(dest_key, (10.8048, 106.7176))

        # 2. Resolve Vehicle & Clearance using Duy's database
        veh_prof = get_vehicle_clearance(
            query=veh_str,
            fallback_tier=params.get("tier", ["SCOOTER_AUTO"])[0],
            custom_h_safe_m=custom_h_float,
        )
        tier_key = veh_prof.tier

        t_now = time.time()
        flood_depth = hydro["primary_depth_m"] if scen == "flood" else 0.0
        is_blocked = (scen == "flood" and veh_prof.h_safe_m < flood_depth)
        floods = active_floods(t_now)
        clearance = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
        blocked_points = [point for point, depth in floods.items() if depth > clearance]

        def avoids_reports(coords):
            return not any(intersects_report(coords, lat, lon, REPORT_RADIUS_M) for lat, lon in blocked_points)

        def depth_on_route(coords):
            return max((depth for (lat, lon), depth in floods.items()
                        if intersects_report(coords, lat, lon, REPORT_RADIUS_M)), default=0.0)

        # 3. If live OSMnx router is available, execute dynamic A*
        if ROUTER_AVAILABLE and GRAPH is not None:
            try:
                vehicle_enum = Vehicle(tier_key)
                depths = dict.fromkeys(FLOOD_EDGES, flood_depth) if scen == "flood" else {}
                for (lat, lon), depth in floods.items():
                    for edge in report_edges(GRAPH, lat, lon):
                        depths[edge] = max(depths.get(edge, 0.0), depth)
                overlay = None
                if depths:
                    overlay = InMemoryDeltaOverlay()
                    for edge, depth in depths.items():
                        overlay.add_hazard(
                            edge=edge,
                            hazard_type="FLOOD",
                            depth_m=depth,
                            severity="HIGH",
                            t_report=t_now,
                            closed_for_vehicle=depth > clearance,
                        )

                res = plan_route(
                    origin=orig_coord,
                    destination=dest_coord,
                    depart_at=t_now,
                    vehicle=vehicle_enum,
                    overlay=overlay,
                    graph=GRAPH,
                    k_alternatives=0,
                )

                if not astar_usable(res):
                    raise RuntimeError(f"A* unusable: {res.status.value} {res.explanation[:1]}")
                reported_depth = depth_on_route(res.coords)
                if reported_depth > clearance:
                    raise RuntimeError("Route geometry intersects an impassable verified report")
                crossed = bool(set(res.edges).intersection(depths if floods else FLOOD_EDGES))
                rerouted = False
                if (is_blocked or blocked_points) and res.coords:
                    dry = plan_route(orig_coord, dest_coord, t_now, vehicle_enum,
                                     graph=GRAPH, k_alternatives=0)
                    rerouted = any(depths.get(edge, 0) > clearance for edge in dry.edges)
                response_data = {
                    "engine": "astar_offline",
                    "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                    "status": res.status.value,
                    "verified_flood_count": len(floods),
                    "reported_depth_on_route_cm": round(reported_depth * 100, 1),
                    "distance_m": round(res.distance_m, 1),
                    "total_time_s": round(res.total_time_s, 1) if math.isfinite(res.total_time_s) else None,
                    "eta_minutes": max(1, int(round(res.total_time_s / 60))) if math.isfinite(res.total_time_s) else None,
                    "coords": res.coords,
                    "max_depth_m": res.max_depth_m,
                    "margin_m": res.min_clearance_margin_m,
                    "is_rerouted": rerouted,
                    "crosses_flood_zone": crossed,
                    "flood_depth_cm": int(flood_depth * 100),
                    "vehicle_safe_cm": int(veh_prof.h_safe_m * 100),
                    "hydrology": hydro,
                    "alert": {"triggered": is_blocked, "message": f"Cảnh báo ngập {int(flood_depth * 100)}cm vượt ngưỡng an toàn!" if is_blocked else ""},
                    "explanation": res.explanation,
                }
                return self.send_json_response(response_data)
            except Exception as exc:
                print(f"Router error: {exc}, falling back to precomputed data.")

        # 4. Fallback chain: precomputed OSRM matrix -> live OSRM (2 s timeout)
        def accepts_fallback(coords):
            return avoids_reports(coords) and not (
                is_blocked and intersects_report(coords, FLOOD_ZONE_LAT, FLOOD_ZONE_LON, FLOOD_ZONE_RADIUS_M)
            )

        fb = fallback_route(PRECOMPUTED, orig_key, dest_key, orig_coord, dest_coord, tier_key, scen,
                            accept=accepts_fallback if blocked_points else None)
        print(f"[routing] fallback engine={fb.engine} for {orig_key}->{dest_key} {tier_key} {scen}")
        if fb.route is None:
            return self.send_json_response({
                "engine": "unavailable",
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                "status": "ROUTING_UNAVAILABLE",
                "verified_flood_count": len(floods),
                "hydrology": hydro,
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
        avoided = pre.get("flood_zone_avoided", not crossed)
        uncertain = ((scen == "flood" or bool(floods)) and fb.engine == "osrm_live") or (is_blocked and not avoided)
        rerouted = is_blocked and avoided and (
            pre.get("status") == "REROUTED" or fb.engine == "osrm_live"
        )
        warning = "OSRM không biết độ sâu ngập thực tế; không thể xác nhận tuyến an toàn."

        response_data = {
            "engine": fb.engine,
            "verified_flood_count": len(floods),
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

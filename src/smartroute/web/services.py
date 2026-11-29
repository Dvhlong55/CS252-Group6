"""Domain services enforcing strict separation between User Mode (real data) and Dev Mode (simulation)."""

from __future__ import annotations

import math
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

from flood_predictor.demo_hydrology import (
    HYDROLOGY_BASINS,
    compute_hydrology_snapshot,
)
from input_understanding.geocoding import GeocodingError, PhotonGeocoder
from smartroute.db import (
    Database,
    HazardRepository,
    RssArticleRepository,
    TripFeedbackRepository,
    UserRepository,
    VehicleRepository,
    WeatherSnapshotRepository,
)
from smartroute.routing.config import CONFIG
from smartroute.routing.fallback import (
    astar_usable,
    demo_flood_edges,
    edges_in_zone,
    intersects_report,
)
from smartroute.routing.route_details import terrain_elevations
from smartroute.routing.types import HazardState, Vehicle, edge_from_string

from .config import ROOT_DIR, WebSettings

VN_TZ = timezone(timedelta(hours=7))
REPORT_RADIUS_M = 80.0

try:
    from flood_predictor import (
        DEFAULT_AREA_ID,
        FutureFloodForecaster,
        effective_drainage_capacity_mm_h,
    )
    M5_AVAILABLE = True
except Exception:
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
    from smartroute.routing.api import SnapshotOverlay, default_graph, plan_route
    from smartroute.routing.edge_lookup import EdgeLookup
    from smartroute.underpass import extract_from_graph, warnings_for_route
    ROUTING_IMPORTS_OK = True
except Exception:
    SnapshotOverlay = None  # type: ignore[assignment]
    default_graph = None  # type: ignore[assignment]
    plan_route = None  # type: ignore[assignment]
    EdgeLookup = None  # type: ignore[assignment]
    extract_from_graph = None  # type: ignore[assignment]
    warnings_for_route = None  # type: ignore[assignment]
    ROUTING_IMPORTS_OK = False


# Canonical landmarks aligned across backend and UI (fixes landmark_81 / binh_trieu mismatch)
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
_SHARED_FLOOD_EDGES: tuple[tuple[int, int, int], ...] = ()
_SHARED_M5_BASE: Any = None
_SHARED_M5_TRIED = False
_SHARED_M5_ERROR: str | None = None
_SHARED_SPATIAL_CACHE: dict[int, dict[str, Any]] = {}
_SHARED_PARSER: Any = None


def get_shared_graph() -> tuple[Any, tuple[tuple[int, int, int], ...]]:
    global _SHARED_GRAPH, _SHARED_GRAPH_TRIED, _SHARED_FLOOD_EDGES
    if _SHARED_GRAPH_TRIED:
        return _SHARED_GRAPH, _SHARED_FLOOD_EDGES
    with _HEAVY_LOCK:
        if _SHARED_GRAPH_TRIED:
            return _SHARED_GRAPH, _SHARED_FLOOD_EDGES
        _SHARED_GRAPH_TRIED = True
        if not ROUTING_IMPORTS_OK or default_graph is None:
            return None, ()
        try:
            g = default_graph()
            fe = tuple(demo_flood_edges(g))
            _SHARED_GRAPH = g
            _SHARED_FLOOD_EDGES = fe
        except Exception:
            _SHARED_GRAPH = None
            _SHARED_FLOOD_EDGES = ()
        return _SHARED_GRAPH, _SHARED_FLOOD_EDGES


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


def get_shared_m5_base(area_id: str = DEFAULT_AREA_ID) -> tuple[Any, str | None]:
    global _SHARED_M5_BASE, _SHARED_M5_TRIED, _SHARED_M5_ERROR
    if not M5_AVAILABLE or FutureFloodForecaster is None:
        return None, "M5 FutureFloodForecaster unavailable"
    if _SHARED_M5_BASE is not None and _SHARED_M5_BASE.area_id == area_id:
        return _SHARED_M5_BASE, None
    with _HEAVY_LOCK:
        if _SHARED_M5_BASE is not None and _SHARED_M5_BASE.area_id == area_id:
            return _SHARED_M5_BASE, None
        if _SHARED_M5_TRIED and area_id == DEFAULT_AREA_ID:
            return None, _SHARED_M5_ERROR
        if area_id == DEFAULT_AREA_ID:
            _SHARED_M5_TRIED = True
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
            return fc, None
        except Exception as exc:
            _SHARED_M5_ERROR = str(exc)
            return None, str(exc)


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
    cache_key = id(graph)
    cached = _SHARED_SPATIAL_CACHE.get(cache_key)
    if cached is not None:
        return cached
    with _HEAVY_LOCK:
        cached = _SHARED_SPATIAL_CACHE.get(cache_key)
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
        _SHARED_SPATIAL_CACHE[cache_key] = built
        return built


def _clone_live_forecaster(base: Any) -> Any:
    live_fc = base.__class__.__new__(base.__class__)
    live_fc._config = base._config
    live_fc._as_of = base._as_of
    live_fc._elevation_mode = base._elevation_mode
    live_fc._apply_rain_bias_arg = None
    live_fc._phu_an_csv_arg = base._phu_an_csv_arg
    live_fc._tide_source_arg = base._tide_source_arg
    live_fc._tide_model_arg = (
        base._forcing._harmonic_model
        if base._forcing._harmonic_model is not None
        else base._tide_model_arg
    )
    live_fc._enforce_as_of_not_future = False
    live_fc._last_rain_capture = None
    live_fc._live_rain_defaults = dict(base._live_rain_defaults)
    live_fc._hydrology_mode = getattr(base, "_hydrology_mode", "b0")
    live_fc._b1_warmup_hours = getattr(base, "_b1_warmup_hours", 3.0)
    live_fc._b1_step_minutes = getattr(base, "_b1_step_minutes", 15)
    live_fc._refresh_lock = threading.RLock()
    live_fc._store = base._store
    live_fc._forcing = base._forcing
    return live_fc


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
    forcing = fc._forcing.forcing_at(query_dt_utc)
    arr_depths, valid_mask = fc._store.evaluate_all_depths_vectorized(forcing, fc.rain_window_hours)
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
    def router_available(self) -> bool:
        return self.graph is not None and plan_route is not None

    @property
    def m5_available(self) -> bool:
        fc, _ = get_shared_m5_base()
        return fc is not None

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
        with self._live_lock:
            now_mono = time.perf_counter()
            if (
                not force_refresh
                and self._live_fc is not None
                and (now_mono - self._live_last_check) < min(300.0, cache_ttl_minutes * 60.0)
            ):
                return self._live_fc, None
            try:
                live_fc = self._live_fc or _clone_live_forecaster(base)
                live_fc.refresh_rain_forecast(
                    provider="open-meteo",
                    cache_ttl_minutes=cache_ttl_minutes,
                    force_refresh=force_refresh,
                    allow_stale_fallback=True,
                )
                self._live_fc = live_fc
                self._live_last_check = now_mono
                return live_fc, None
            except Exception as exc:
                return None, str(exc)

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
    ) -> dict[str, Any]:
        started = time.perf_counter()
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

        if mode == "prod":
            m5_fc, query_dt, weather_meta = self.resolve_production_hydrology(depart_dt_vn)
            floods = self.hazards.list_active_floods(t_now, environment="prod")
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

        pruned_edge_count = sum(1 for d in depths.values() if d > clearance)
        overlay = SnapshotOverlay({edge: HazardState(depth) for edge, depth in depths.items()}, False)
        res = plan_route(
            orig_coord,
            dest_coord,
            depart_at,
            vehicle_enum,
            overlay=overlay,
            clearance_m=veh_prof.h_safe_m,
            graph=self.graph,
            k_alternatives=int(want_alternatives),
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
            }

        def route_fields(route: Any) -> dict[str, Any]:
            terrain = [v for e in route.edges if (v := terrain_elevations().get(e)) is not None]
            base_drive_s = max(
                0.0,
                float(route.total_time_s) - float(route.breakdown.signal_s) - float(route.breakdown.hazard_s),
            )
            return {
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
                    "underpasses": [w["label"] for w in warnings_for_route(route.edges, _underpasses(self.graph))],
                },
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
            rerouted = dry_depth > clearance
            if want_alternatives and rerouted:
                comparison = {**route_fields(dry), "blocked": True, "depth_cm": round(dry_depth * 100.0, 1)}
        if comparison is None and res.alternatives:
            comparison = {**route_fields(res.alternatives[0]), "blocked": False}

        out: dict[str, Any] = {
            **snapshot,
            **route_fields(res),
            "engine": "astar_offline",
            "status": res.status.value,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
            "max_depth_m": res.max_depth_m,
            "margin_m": res.min_clearance_margin_m,
            "is_rerouted": rerouted,
            "comparison": comparison,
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

        import numpy as np

        spatial = _get_spatial_index(fc, self.graph)
        forcing = fc._forcing.forcing_at(query_dt)
        depths_m, valid_mask = fc._store.evaluate_all_depths_vectorized(forcing, fc.rain_window_hours)

        mid_lat = spatial["mid_lat"]
        mid_lon = spatial["mid_lon"]
        in_graph = spatial["in_graph"]
        dlat = np.radians(mid_lat - center_lat)
        dlon = np.radians(mid_lon - center_lon) * math.cos(math.radians(center_lat))
        dist_m = 6371000.0 * np.hypot(dlat, dlon)
        in_radius = in_graph & (dist_m <= radius_m)
        valid_in_radius = in_radius & valid_mask
        depths_cm = np.where(valid_in_radius, depths_m * 100.0, -1.0)

        candidate_indices = np.flatnonzero(valid_in_radius & (depths_cm >= min_depth_cm))
        if len(candidate_indices) > max_segments:
            order = np.argsort(-depths_cm[candidate_indices])
            picked = candidate_indices[order[:max_segments]]
        else:
            picked = candidate_indices

        names = spatial["names"]
        elevs_m = spatial["elevs_m"]
        coords_list = spatial["coords"]
        edge_ids = spatial["edge_ids"]

        segments = []
        for raw_idx in picked:
            idx = int(raw_idx)
            d_cm = round(float(depths_cm[idx]), 1)
            segments.append({
                "edge_id": edge_ids[idx],
                "name": names[idx] or "Hẻm / đường nhánh",
                "depth_cm": d_cm,
                "severity": _flood_severity_band(d_cm),
                "passable": d_cm <= clearance_cm,
                "elev_m": round(float(elevs_m[idx]), 2) if math.isfinite(elevs_m[idx]) else None,
                "distance_m": int(round(float(dist_m[idx]))),
                "coords": coords_list[idx],
            })

        return {
            "status": "OK",
            "mode": mode,
            "date": depart_dt_vn.strftime("%Y-%m-%d"),
            "time": depart_dt_vn.strftime("%H:%M"),
            "center": {"lat": round(center_lat, 5), "lon": round(center_lon, 5)},
            "radius_m": int(round(radius_m)),
            "h_safe_cm": clearance_cm,
            "weather_forecast": weather_meta,
            "verified_floods": [
                {"lat": lat, "lon": lon, "depth_cm": round(d * 100.0, 1)}
                for (lat, lon), d in sorted(verified_floods.items())
            ],
            "summary": {
                "total_edges_in_radius": int(in_radius.sum()),
                "flooded_edges_1cm": int((valid_in_radius & (depths_cm >= 1.0)).sum()),
                "blocked_edges_for_vehicle": int((valid_in_radius & (depths_m > clearance_m)).sum()),
                "segments_returned": len(segments),
                "max_depth_cm": round(float(depths_cm[valid_in_radius].max()), 1) if np.any(valid_in_radius) else 0.0,
            },
            "segments": segments,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
        }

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
        horizon_min = max(15, min(240, int(horizon_min)))
        step_min = max(15, min(60, int(step_min)))
        veh_prof = self.vehicles.resolve_clearance(
            veh_query,
            fallback_tier=fallback_tier,
            custom_h_safe_m=custom_h_safe_m,
            record_unlisted=False,
        )
        vehicle_enum = Vehicle(veh_prof.tier)
        clearance_m = min(veh_prof.h_safe_m, CONFIG["flood"]["universal_limit_m"])
        clearance_cm = round(clearance_m * 100.0, 1)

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
        best_slot: dict[str, Any] | None = None
        best_key: tuple[int, int, float, float] | None = None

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
            route_eta: float | None = None
            route_dist_m: float | None = None
            rerouted = False
            no_safe = False

            if self.router_available:
                try:
                    depths: dict[tuple[int, int, int], float] = {}
                    if hydro_demo is not None:
                        p_d = float(hydro_demo.get("primary_depth_m", 0.0))
                        if p_d > 0.0:
                            for e in self.flood_edges:
                                depths[e] = max(depths.get(e, 0.0), p_d)
                        for z in hydro_demo.get("zones", [])[1:]:
                            if z["depth_m"] > 0.0:
                                for e in _basin_edges(self.graph)[z["id"]]:
                                    depths[e] = max(depths.get(e, 0.0), float(z["depth_m"]))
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

                    overlay = SnapshotOverlay({e: HazardState(d) for e, d in depths.items()}, False)
                    r = plan_route(
                        orig_coord,
                        dest_coord,
                        slot_dt.timestamp(),
                        vehicle_enum,
                        overlay=overlay,
                        clearance_m=veh_prof.h_safe_m,
                        graph=self.graph,
                        k_alternatives=0,
                    )
                    if r.status.value == "NO_SAFE_ROUTE" or not math.isfinite(r.total_time_s):
                        no_safe = True
                    else:
                        route_eta = round(r.total_time_s / 60.0, 1)
                        route_dist_m = round(r.distance_m, 1)
                        if dry_edges:
                            rerouted = max((depths.get(e, 0.0) for e in dry_edges), default=0.0) > clearance_m
                except Exception:
                    pass

            if no_safe:
                eta = 60.0
                status = "NO_SAFE_ROUTE"
                rank_penalty = 2
            elif route_eta is not None:
                eta = route_eta
                if baseline_depth_cm > clearance_cm:
                    status = "REROUTED" if rerouted else "DANGER_FLOOD"
                    rank_penalty = 0 if rerouted else 1
                else:
                    status = "SAFE"
                    rank_penalty = 0
            else:
                eta = 15.0
                status = "DANGER_FLOOD" if baseline_depth_cm > clearance_cm else "SAFE"
                rank_penalty = 1 if baseline_depth_cm > clearance_cm else 0

            slot_info = {
                "offset_min": off,
                "time": t_str,
                "tide_m": round(float(tide_m), 2) if tide_m is not None else None,
                "rainfall_mm": round(float(rain_mm), 1) if rain_mm is not None else None,
                "effective_drainage_mm_h": eff_drain,
                "max_flood_cm": round(baseline_depth_cm, 1),
                "eta_minutes": eta,
                "distance_m": route_dist_m,
                "is_rerouted": rerouted,
                "status": status,
                "is_golden": False,
            }
            rank_key = (rank_penalty, 1 if baseline_depth_cm > clearance_cm else 0, eta, baseline_depth_cm)
            if best_key is None or rank_key < best_key:
                best_key = rank_key
                best_slot = slot_info
            slots.append(slot_info)

        if best_slot is not None:
            best_slot["is_golden"] = True

        time_saved = round(
            slots[0]["eta_minutes"] - (best_slot["eta_minutes"] if best_slot else slots[0]["eta_minutes"]),
            1,
        )
        rec = (
            f"Khởi hành lúc {best_slot['time']} giúp tiết kiệm {max(0.0, time_saved)} phút "
            f"(ngập cực đại {best_slot['max_flood_cm']} cm)."
            if best_slot and best_slot["offset_min"] > 0
            else f"Khởi hành ngay lúc {base_dt_vn.strftime('%H:%M')} đang tối ưu ({slots[0]['eta_minutes']} phút, ngập {slots[0]['max_flood_cm']} cm)."
        )
        return {
            "mode": mode,
            "data_source_policy": policy,
            "weather_forecast": weather_meta,
            "date": base_dt_vn.strftime("%Y-%m-%d"),
            "base_time": base_dt_vn.strftime("%H:%M"),
            "optimal_time": best_slot["time"] if best_slot else base_dt_vn.strftime("%H:%M"),
            "time_saved_min": max(0.0, time_saved),
            "h_safe_cm": clearance_cm,
            "slots": slots,
            "recommendation": rec,
        }

    def geocode_address(self, query: str, *, limit: int = 5) -> dict[str, Any]:
        """Resolve real Binh Thanh street addresses via PhotonGeocoder."""
        try:
            res = self.geocoder.geocode(query, limit=limit)
            return {
                "status": "OK",
                "query": res.get("query", query),
                "source": res.get("source", "photon"),
                "candidates": res.get("candidates", []),
                "selected": res.get("selected"),
            }
        except GeocodingError as exc:
            return {"status": "INVALID_INPUT", "error": str(exc), "candidates": []}
        except Exception as exc:
            return {"status": "UNAVAILABLE", "error": str(exc), "candidates": []}

    def parse_natural_query(self, text: str, *, user_id: str | None = None) -> dict[str, Any]:
        """Parse Vietnamese routing queries with validated canonical landmark keys."""
        clean = (text or "").strip()
        if not clean:
            return {"parsed": False, "error": "Thiếu nội dung câu lệnh."}

        patterns = [
            ("hang_xanh", r"hàng xanh|hang xanh"),
            ("landmark81", r"landmark\s*81|landmark|l81"),
            ("ftu2", r"ngoại thương|ftu"),
            ("hutech", r"hutech"),
            ("ba_chieu", r"bà chiểu|ba chieu"),
            ("bx_mien_dong", r"miền đông|bxmd"),
            ("binh_trieu", r"bình triệu|binh trieu"),
            ("cau_sai_gon", r"cầu sài gòn|cau sai gon"),
            ("thanh_da", r"bình quới|thanh đa|binh quoi|thanh da"),
            ("nguyen_gia_tri", r"\bd2\b|nguyễn gia trí|nguyen gia tri"),
            ("ung_van_khiem", r"ung văn khiêm|ung van khiem"),
            ("dien_bien_phu", r"điện biên phủ|dien bien phu"),
            ("dinh_bo_linh", r"đinh bộ lĩnh|dinh bo linh"),
            ("bach_dang", r"bạch đằng|bach dang"),
            ("xo_viet_nghe_tinh", r"xô viết|xvnt"),
            ("quoc_lo_13", r"quốc lộ 13|ql13"),
        ]

        found: list[tuple[int, str, str]] = []
        for key, pat in patterns:
            m = re.search(pat, clean, re.IGNORECASE)
            if m:
                found.append((m.start(), key, LANDMARK_LABELS[key]))
        found.sort()

        orig_key = "hang_xanh"
        dest_key = "ftu2"
        if len(found) >= 2:
            orig_key = found[0][1]
            dest_key = found[1][1]
        elif len(found) == 1:
            dest_key = found[0][1]

        # Match vehicle against DB catalog first, falling back to tier keywords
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

        dep_time: str | None = None
        tm_match = re.search(r"(\d{1,2})\s*(?:h|:|giờ)(\d{2})?(?:\s*(chiều|tối|sáng))?", clean, re.IGNORECASE)
        if tm_match:
            hr = int(tm_match.group(1))
            mn = int(tm_match.group(2)) if tm_match.group(2) else 0
            period = (tm_match.group(3) or "").lower()
            if period in ("chiều", "tối") and hr < 12:
                hr += 12
            if 0 <= hr <= 23 and 0 <= mn <= 59:
                dep_time = f"{hr:02d}:{mn:02d}"

        confidence = 0.98 if len(found) >= 2 else (0.85 if len(found) == 1 else 0.70)
        return {
            "parsed": True,
            "raw_text": clean,
            "origin_key": orig_key,
            "origin_label": LANDMARK_LABELS[orig_key],
            "origin_coords": list(LANDMARKS[orig_key]),
            "dest_key": dest_key,
            "dest_label": LANDMARK_LABELS[dest_key],
            "dest_coords": list(LANDMARKS[dest_key]),
            "vehicle_name": veh_name,
            "vehicle_tier": tier,
            "h_safe_cm": h_safe_cm,
            "departure_time": dep_time,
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

        if is_here and has_kw and gps_lat is not None and gps_lon is not None:
            street_name = "Vị trí hiện tại của bạn"
            lat, lon = float(gps_lat), float(gps_lon)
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
                    in_cm = bool(metric and metric.group(2) in ("cm", "phân", "centimet"))
                    depth_m = val / 100.0 if in_cm or (not metric and val > 2.0) else val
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
            self.weather_repo.save_snapshot(
                provider=str(meta.get("provider", "open-meteo")),
                area_id=DEFAULT_AREA_ID,
                fetched_at_epoch=time.time(),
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

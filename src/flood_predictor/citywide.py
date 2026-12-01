"""City-wide HCMC M5 flood forecaster: tiled M2 routing + FABDEM-direct fallback.

Scales M5 from a single district (Bình Thạnh) to all of Ho Chi Minh City by:
1. Discovering available M2 area tiles via a Shapely STRtree with LRU eviction
   (``SMARTROUTE_M5_MAX_LOADED_AREAS``, default 3) to bound RAM under 2 GB.
2. Sharing one city-wide ``MultiStationTideBank`` (Phú An, Nhà Bè, Thủ Dầu Một)
   and one batched multi-point Open-Meteo rainfall grid across all tiles.
3. Providing a **FABDEM-Direct fallback** (``UNCALIBRATED_FABDEM_DIRECT``) for
   any HCMC coordinate or OSRM polyline outside an enriched M2 road graph,
   evaluating B1 stateful ponding + nearest tidal station + IDW rain +
   ``subregion_overrides`` directly against a FABDEM GeoTIFF DEM.
"""

from __future__ import annotations

import math
import os
import threading
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
from shapely.geometry import Point, box, shape
from shapely.strtree import STRtree

from .area_config import (
    DEFAULT_AREA_CONFIG_DIR,
    load_area_config,
    read_json,
    resolve_area_forecast_locations,
    validate_area_config,
)
from .forecast import compute_idw_weights
from .future_forecast import (
    DEFAULT_RAIN_FORECAST_DIR,
    FutureFloodForecaster,
    RainForecastCaptureResult,
    TimestampLike,
    _ForecastForcingCache,
    ensure_rain_grid_forecast,
    normalize_timestamp,
)
from .response_groups import match_subregion_overrides
from .road_provider import M2RoadProvider
from .tide_network import MultiStationTideBank
from .water_depth import (
    _compile_drainage_params,
    calculate_h_water,
    estimate_depth_uncertainty,
    simulate_ponding_state,
)

try:
    import rasterio  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - optional runtime dependency
    rasterio = None

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HCMC_CONFIG_PATH = _REPO_ROOT / "configs/areas/hcmc_m2.json"
DEFAULT_HCMC_DEM_PATH = _REPO_ROOT / "data/elevation/hcmc_fabdem.tif"
DEFAULT_BINH_THANH_DEM_PATH = _REPO_ROOT / "data/elevation/binh_thanh_fabdem.tif"
DEFAULT_FABDEM_SIGMA_M = 0.35


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


class FABDEMSampler:
    """Thread-safe GeoTIFF DEM sampler with bounds checking and provenance metadata."""

    def __init__(self, dem_path: str | Path | None = None) -> None:
        self._path: Path | None = Path(dem_path) if dem_path is not None else self._discover_dem()
        self._lock = threading.RLock()
        self._dataset: Any = None
        self._bounds: tuple[float, float, float, float] | None = None
        self._nodata: float | None = None
        self._meta: dict[str, Any] = {}
        self._available = False
        if self._path is not None and self._path.is_file() and rasterio is not None:
            meta_path = self._path.with_suffix(".meta.json")
            if meta_path.is_file():
                try:
                    self._meta = read_json(meta_path)
                except Exception:
                    self._meta = {}
            try:
                ds = rasterio.open(self._path)
                self._dataset = ds
                self._bounds = (
                    float(ds.bounds.left),
                    float(ds.bounds.bottom),
                    float(ds.bounds.right),
                    float(ds.bounds.top),
                )
                self._nodata = float(ds.nodata) if ds.nodata is not None else None
                self._available = True
            except Exception:
                self._dataset = None
                self._available = False

    @staticmethod
    def _discover_dem() -> Path | None:
        if DEFAULT_HCMC_DEM_PATH.is_file():
            return DEFAULT_HCMC_DEM_PATH
        if DEFAULT_BINH_THANH_DEM_PATH.is_file():
            return DEFAULT_BINH_THANH_DEM_PATH
        return None

    @property
    def available(self) -> bool:
        return self._available and self._dataset is not None

    @property
    def dem_path(self) -> Path | None:
        return self._path

    @property
    def bounds(self) -> tuple[float, float, float, float] | None:
        return self._bounds

    @property
    def metadata(self) -> dict[str, Any]:
        return dict(self._meta)

    def contains(self, lat: float, lon: float) -> bool:
        if not self.available or self._bounds is None:
            return False
        left, bottom, right, top = self._bounds
        return left <= lon <= right and bottom <= lat <= top

    def sample_elevation(self, lat: float, lon: float) -> float | None:
        if not self.contains(lat, lon):
            return None
        with self._lock:
            if self._dataset is None:
                return None
            try:
                vals = list(self._dataset.sample([(float(lon), float(lat))]))
            except Exception:
                return None
        if not vals:
            return None
        val = float(vals[0][0])
        if not math.isfinite(val):
            return None
        if self._nodata is not None and math.isclose(val, self._nodata, rel_tol=0.0, abs_tol=1e-6):
            return None
        if val < -50.0 or val > 500.0:
            return None
        return val

    def sample_points(self, coords: Sequence[tuple[float, float]]) -> list[float | None]:
        """Batch-sample elevations for ``[(lat, lon), ...]`` in one rasterio pass."""
        if not coords or not self.available or self._bounds is None:
            return [None] * len(coords)
        left, bottom, right, top = self._bounds
        out: list[float | None] = [None] * len(coords)
        in_indices: list[int] = []
        xy_pairs: list[tuple[float, float]] = []
        for idx, (lat, lon) in enumerate(coords):
            if left <= lon <= right and bottom <= lat <= top:
                in_indices.append(idx)
                xy_pairs.append((float(lon), float(lat)))
        if not xy_pairs:
            return out
        with self._lock:
            if self._dataset is None:
                return out
            try:
                sampled = list(self._dataset.sample(xy_pairs))
            except Exception:
                return out
        for idx, arr in zip(in_indices, sampled):
            val = float(arr[0])
            if not math.isfinite(val):
                continue
            if self._nodata is not None and math.isclose(val, self._nodata, rel_tol=0.0, abs_tol=1e-6):
                continue
            if -50.0 <= val <= 500.0:
                out[idx] = val
        return out

    def close(self) -> None:
        with self._lock:
            if self._dataset is not None:
                try:
                    self._dataset.close()
                except Exception:
                    pass
                self._dataset = None
                self._available = False


@dataclass(frozen=True)
class PointFloodForecast:
    """Flood depth forecast at an arbitrary ``(lat, lon)`` coordinate."""

    lat: float
    lon: float
    valid_at: datetime
    as_of: datetime
    h_water_m: float | None
    tidal_depth_m: float | None
    rain_ponding_m: float | None
    road_elevation_m: float | None
    tide_level_m: float | None
    tide_station_id: str | None
    rainfall_mm: float | None
    basin_connected: bool
    drainage_capacity_mm_h: float | None
    data_status: str
    model_status: str
    source_area_id: str | None
    edge_id: str | None
    h_p10_m: float | None
    h_p50_m: float | None
    h_p90_m: float | None
    uncertainty_m: float | None
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class PolylineFloodSummary:
    """Aggregated M5 flood evaluation along a city-wide route polyline."""

    samples: tuple[PointFloodForecast, ...]
    max_depth_m: float | None
    worst_point: PointFloodForecast | None
    flooded_sample_count: int
    total_sample_count: int
    exceeds_h_safe: bool
    h_safe_m: float | None
    coverage_sources: tuple[str, ...]
    model_status: str


@dataclass(frozen=True)
class _TileRegistration:
    area_id: str
    config_path: Path | None
    config: dict[str, Any]
    polygon: Any
    area_deg2: float


@dataclass
class _TileEdgeSpatialIndex:
    edge_ids: tuple[str, ...]
    mid_lats: np.ndarray
    mid_lons: np.ndarray


class CitywideFloodForecaster:
    """City-wide HCMC flood forecaster with tiled M2 LRU cache + FABDEM-direct fallback."""

    def __init__(
        self,
        *,
        city_config: Mapping[str, Any] | str | Path | None = None,
        as_of: TimestampLike,
        config_dir: str | Path | None = None,
        road_provider: Any | None = None,
        tile_configs: Sequence[Mapping[str, Any] | str | Path] | None = None,
        rain_source: str | None = None,
        rain_forecasts: Sequence[str | Path] = (),
        rain_series: Mapping[TimestampLike, float | None] | None = None,
        rain_grid_series: Sequence[tuple[str, float, float, Mapping[TimestampLike, float | None]]] | None = None,
        apply_rain_bias: bool | None = None,
        tide_bank: MultiStationTideBank | None = None,
        dem_path: str | Path | None = None,
        max_loaded_areas: int | None = None,
        elevation_mode: str = "provided",
        output: str | Path = "data/flood/areas",
        enforce_as_of_not_future: bool = True,
        hydrology_mode: str | None = None,
    ) -> None:
        if isinstance(city_config, (str, Path)):
            loaded_city_cfg = load_area_config(city_config)
        elif isinstance(city_config, Mapping):
            loaded_city_cfg = validate_area_config(deepcopy(dict(city_config)))
        elif DEFAULT_HCMC_CONFIG_PATH.is_file():
            loaded_city_cfg = load_area_config(DEFAULT_HCMC_CONFIG_PATH)
        else:
            raise ValueError("city_config is required when configs/areas/hcmc_m2.json does not exist")

        self._city_config = loaded_city_cfg
        self._as_of = normalize_timestamp(as_of)
        self._config_dir = Path(config_dir) if config_dir is not None else DEFAULT_AREA_CONFIG_DIR
        self._road_provider = road_provider if road_provider is not None else M2RoadProvider()
        self._rain_source = rain_source
        self._rain_forecasts = tuple(rain_forecasts)
        self._rain_series = rain_series
        self._rain_grid_series = rain_grid_series
        self._apply_rain_bias = apply_rain_bias
        self._elevation_mode = elevation_mode
        self._output = Path(output)
        self._enforce_as_of_not_future = enforce_as_of_not_future

        resolved_hydro = hydrology_mode or str(self._city_config.get("hydrology_mode") or "b1_stateful")
        if resolved_hydro not in ("b0", "b1_stateful"):
            raise ValueError("hydrology_mode must be 'b0' or 'b1_stateful'")
        self._hydrology_mode: str = resolved_hydro
        self._b1_warmup_hours: float = float(self._city_config.get("b1_warmup_hours") or 3.0)
        self._b1_step_minutes: int = int(self._city_config.get("b1_step_minutes") or 15)
        raw_rec = self._city_config.get("b1_recession_scale")
        self._b1_recession_scale: float = 1.0 if raw_rec is None else float(raw_rec)
        self._drainage_model = self._city_config.get("drainage_model")
        self._compiled_drainage = _compile_drainage_params(self._drainage_model)

        env_limit = os.environ.get("SMARTROUTE_M5_MAX_LOADED_AREAS")
        if max_loaded_areas is not None:
            self._max_loaded_areas = max(1, int(max_loaded_areas))
        elif env_limit is not None and env_limit.isdigit():
            self._max_loaded_areas = max(1, int(env_limit))
        else:
            self._max_loaded_areas = 3

        self._forcing = _ForecastForcingCache(
            config=self._city_config,
            as_of=self._as_of,
            rain_source=rain_source,
            rain_forecasts=self._rain_forecasts,
            rain_series=rain_series,
            rain_grid_series=rain_grid_series,
            apply_rain_bias=apply_rain_bias,
            phu_an_csv=None,
            tide_source="harmonic",
            tide_model=None if (tide_bank is not None or self._city_config.get("tide_stations")) else FutureFloodForecaster._resolve_default_tide_model(
                self._city_config, tide_model=None, phu_an_csv=None
            ),
            tide_bank=tide_bank,
            enforce_as_of_not_future=enforce_as_of_not_future,
        )
        self._dem_sampler = FABDEMSampler(dem_path)
        self._last_rain_capture: RainForecastCaptureResult | None = None

        self._lock = threading.RLock()
        self._tiles: OrderedDict[str, FutureFloodForecaster] = OrderedDict()
        self._tile_spatial: dict[str, _TileEdgeSpatialIndex] = {}
        self._registrations: list[_TileRegistration] = []
        self._reg_by_id: dict[str, _TileRegistration] = {}
        self._tile_tree: STRtree | None = None
        self._discover_tiles(tile_configs)

    def _discover_tiles(self, explicit_configs: Sequence[Mapping[str, Any] | str | Path] | None) -> None:
        available_exports: set[str] | None = None
        if hasattr(self._road_provider, "available_areas"):
            try:
                available_exports = set(self._road_provider.available_areas())
            except Exception:
                available_exports = None

        candidates: list[tuple[Path | None, dict[str, Any]]] = []
        if explicit_configs is not None:
            for item in explicit_configs:
                if isinstance(item, (str, Path)):
                    p = Path(item)
                    candidates.append((p, load_area_config(p)))
                else:
                    candidates.append((None, validate_area_config(deepcopy(dict(item)))))
        elif self._config_dir.is_dir():
            for cfg_path in sorted(self._config_dir.glob("*_m2.json")):
                try:
                    cfg = load_area_config(cfg_path)
                except Exception:
                    continue
                if available_exports is not None and cfg["area_id"] not in available_exports:
                    continue
                candidates.append((cfg_path, cfg))

        regs: list[_TileRegistration] = []
        for cfg_path, cfg in candidates:
            poly = shape(cfg["polygon"])
            regs.append(
                _TileRegistration(
                    area_id=str(cfg["area_id"]),
                    config_path=cfg_path,
                    config=cfg,
                    polygon=poly,
                    area_deg2=float(poly.area),
                )
            )
        # Prefer smallest enclosing tile (e.g. district tile over citywide tile)
        regs.sort(key=lambda r: (r.area_deg2, r.area_id))
        self._registrations = regs
        self._reg_by_id = {r.area_id: r for r in regs}
        self._tile_tree = STRtree([r.polygon for r in regs]) if regs else None

    @classmethod
    def for_hcmc_live(
        cls,
        *,
        city_config_path: str | Path = DEFAULT_HCMC_CONFIG_PATH,
        provider: str = "open-meteo",
        cache_ttl_minutes: float = 30.0,
        force_refresh: bool = False,
        allow_stale_fallback: bool = True,
        rain_forecast_dir: str | Path = DEFAULT_RAIN_FORECAST_DIR,
        fetcher: Any = None,
        as_of: TimestampLike | None = None,
        config_dir: str | Path | None = None,
        road_provider: Any | None = None,
        dem_path: str | Path | None = None,
        max_loaded_areas: int | None = None,
        output: str | Path = "data/flood/areas",
        enforce_as_of_not_future: bool = True,
    ) -> CitywideFloodForecaster:
        """Instantiate a live HCMC forecaster with one batched multi-point Open-Meteo capture."""
        cfg = load_area_config(city_config_path)
        locs = resolve_area_forecast_locations(cfg)
        capture = ensure_rain_grid_forecast(
            locs,
            provider=provider,
            directory=rain_forecast_dir,
            cache_ttl_minutes=cache_ttl_minutes,
            force_refresh=force_refresh,
            allow_stale_fallback=allow_stale_fallback,
            now=as_of,
            fetcher=fetcher,
        )
        resolved_as_of = (
            normalize_timestamp(as_of)
            if as_of is not None
            else max(datetime.now(timezone.utc), capture.available_at)
        )
        instance = cls(
            city_config=cfg,
            as_of=resolved_as_of,
            config_dir=config_dir,
            road_provider=road_provider,
            rain_source=provider,
            rain_forecasts=[capture.path],
            dem_path=dem_path,
            max_loaded_areas=max_loaded_areas,
            output=output,
            enforce_as_of_not_future=enforce_as_of_not_future,
        )
        instance._last_rain_capture = capture
        return instance

    @property
    def as_of(self) -> datetime:
        return self._as_of

    @property
    def city_config(self) -> dict[str, Any]:
        return self._city_config

    @property
    def tide_bank(self) -> MultiStationTideBank | None:
        return self._forcing.tide_bank

    @property
    def dem_sampler(self) -> FABDEMSampler:
        return self._dem_sampler

    @property
    def available_tile_ids(self) -> tuple[str, ...]:
        return tuple(r.area_id for r in self._registrations)

    @property
    def loaded_areas(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._tiles.keys())

    @property
    def last_rain_capture(self) -> RainForecastCaptureResult | None:
        return self._last_rain_capture

    def locate_area(self, lat: float, lon: float) -> str | None:
        """Return the smallest registered M2 tile covering ``(lat, lon)``, or ``None``."""
        if self._tile_tree is None:
            return None
        pt = Point(float(lon), float(lat))
        hits = self._tile_tree.query(pt, predicate="intersects")
        if len(hits) == 0:
            return None
        best = min((self._registrations[int(idx)] for idx in hits), key=lambda r: (r.area_deg2, r.area_id))
        return best.area_id

    def get_tile(self, area_id: str) -> FutureFloodForecaster:
        """Lazy-load a tile forecaster with LRU eviction, sharing the citywide tide bank."""
        with self._lock:
            cached = self._tiles.get(area_id)
            if cached is not None:
                self._tiles.move_to_end(area_id)
                return cached
            reg = self._reg_by_id.get(area_id)
            if reg is None:
                raise KeyError(f"Unknown M2 tile area_id={area_id!r}")
            tile_cfg = deepcopy(reg.config)
            # Share citywide tide_bank when available; otherwise fall back to tile's default tide model.
            shared_bank = self._forcing.tide_bank
            tile_tide_model = (
                None
                if shared_bank is not None
                else FutureFloodForecaster._resolve_default_tide_model(
                    tile_cfg, tide_model=None, phu_an_csv=None
                )
            )
            fc = FutureFloodForecaster(
                config=tile_cfg,
                road_provider=self._road_provider,
                as_of=self._as_of,
                rain_source=self._rain_source,
                rain_forecasts=self._rain_forecasts,
                rain_series=self._rain_series,
                rain_grid_series=self._rain_grid_series,
                apply_rain_bias=self._apply_rain_bias,
                tide_source="harmonic",
                tide_model=tile_tide_model,
                tide_bank=shared_bank,
                elevation_mode=self._elevation_mode,
                output=self._output,
                preload_area=True,
                enforce_as_of_not_future=self._enforce_as_of_not_future,
                hydrology_mode=self._hydrology_mode,
            )
            self._tiles[area_id] = fc
            self._tiles.move_to_end(area_id)
            while len(self._tiles) > self._max_loaded_areas:
                evicted_id, _ = self._tiles.popitem(last=False)
                self._tile_spatial.pop(evicted_id, None)
            return fc

    def _get_tile_spatial_index(self, area_id: str, tile: FutureFloodForecaster) -> _TileEdgeSpatialIndex:
        with self._lock:
            cached = self._tile_spatial.get(area_id)
            if cached is not None:
                return cached
        store = tile._store
        store.ensure_full_area_compiled()
        edge_ids = store.edge_ids
        lats = np.full(len(edge_ids), np.nan, dtype=np.float64)
        lons = np.full(len(edge_ids), np.nan, dtype=np.float64)
        for idx, eid in enumerate(edge_ids):
            ce = store.get_compiled_edge(eid)
            if ce.mid_lat is not None and ce.mid_lon is not None:
                lats[idx] = ce.mid_lat
                lons[idx] = ce.mid_lon
        sp = _TileEdgeSpatialIndex(edge_ids=edge_ids, mid_lats=lats, mid_lons=lons)
        with self._lock:
            self._tile_spatial[area_id] = sp
        return sp

    def _nearest_edge_in_tile(
        self, area_id: str, tile: FutureFloodForecaster, lat: float, lon: float, max_snap_m: float
    ) -> str | None:
        sp = self._get_tile_spatial_index(area_id, tile)
        if len(sp.edge_ids) == 0:
            return None
        cos_lat = math.cos(math.radians(lat))
        dlat_m = (sp.mid_lats - lat) * 111320.0
        dlon_m = (sp.mid_lons - lon) * (111320.0 * cos_lat)
        dist2 = dlat_m * dlat_m + dlon_m * dlon_m
        finite = np.isfinite(dist2)
        if not np.any(finite):
            return None
        best_idx = int(np.nanargmin(dist2))
        if math.sqrt(float(dist2[best_idx])) <= max_snap_m:
            return sp.edge_ids[best_idx]
        return None

    def _evaluate_fabdem_direct(
        self,
        lat: float,
        lon: float,
        valid_at: datetime,
        *,
        elevation_m: float,
    ) -> PointFloodForecast:
        forcing = self._forcing.forcing_at(valid_at)
        params = dict(self._city_config.get("defaults", {}))
        for _, sub_params in match_subregion_overrides(
            self._city_config, lon=float(lon), lat=float(lat)
        ):
            params.update(sub_params)

        basin_connected = bool(params.get("basin_connected", True))
        raw_drain = params.get("drainage_capacity_mm_h")
        drain_cap = float(28.0 if raw_drain is None else raw_drain)
        raw_offset = params.get("tide_to_road_offset_m")
        offset_m = float(0.89 if raw_offset is None else raw_offset)
        raw_runoff = params.get("runoff_accumulation_ratio")
        runoff_ratio = float(1.0 if raw_runoff is None else raw_runoff)
        explicit_tide_id = params.get("local_tide_transfer_id")

        # Resolve local IDW rainfall (renormalizing weights across non-null stations; missing never means dry)
        use_multi_rain = bool(
            forcing.rainfall_by_point is not None
            and len(forcing.rainfall_by_point) > 1
            and len(self._forcing.rain_point_coords) == len(forcing.rainfall_by_point)
        )
        rain_weights: np.ndarray | None = None
        if use_multi_rain and forcing.rainfall_by_point is not None:
            rain_weights = compute_idw_weights(
                np.asarray([lat], dtype=np.float64),
                np.asarray([lon], dtype=np.float64),
                self._forcing.rain_point_coords,
            )[0]
            valid_pts = np.asarray([v is not None for v in forcing.rainfall_by_point], dtype=bool)
            if np.any(valid_pts):
                w_valid = np.where(valid_pts, rain_weights, 0.0)
                w_sum = float(w_valid.sum())
                if w_sum > 0.0:
                    w_valid = w_valid / w_sum
                r_vec = np.asarray(
                    [0.0 if v is None else float(v) for v in forcing.rainfall_by_point], dtype=np.float64
                )
                rain_mm: float | None = float(w_valid @ r_vec)
            else:
                rain_mm = None
        else:
            rain_mm = forcing.rainfall_mm

        # Resolve local tide station
        tide_bank = self._forcing.tide_bank
        station_idx: int | None = None
        station_id: str | None = None
        tide_m: float | None = forcing.tide_level_m
        if tide_bank is not None and forcing.tide_by_station is not None:
            station_idx = tide_bank.resolve_station_index(
                explicit_id=str(explicit_tide_id) if explicit_tide_id is not None else None,
                lat=lat,
                lon=lon,
            )
            station_id = tide_bank.station_ids[station_idx]
            tide_m = forcing.tide_by_station[station_idx]

        reasons: list[str] = []
        if not forcing.within_horizon:
            reasons.append("FORECAST_HORIZON_EXCEEDED")
        if rain_mm is None:
            reasons.append("MISSING_RAIN")
        if basin_connected and tide_m is None:
            reasons.append("MISSING_TIDE")
        if reasons:
            return PointFloodForecast(
                lat=lat,
                lon=lon,
                valid_at=valid_at,
                as_of=self._as_of,
                h_water_m=None,
                tidal_depth_m=None,
                rain_ponding_m=None,
                road_elevation_m=elevation_m,
                tide_level_m=tide_m,
                tide_station_id=station_id,
                rainfall_mm=rain_mm,
                basin_connected=basin_connected,
                drainage_capacity_mm_h=drain_cap,
                data_status="NO_DATA",
                model_status="UNCALIBRATED_FABDEM_DIRECT",
                source_area_id=None,
                edge_id=None,
                h_p10_m=None,
                h_p50_m=None,
                h_p90_m=None,
                uncertainty_m=None,
                reason_codes=tuple(sorted(set(reasons))),
            )

        assert rain_mm is not None
        if self._hydrology_mode == "b1_stateful":
            step_hours_b1 = self._b1_step_minutes / 60.0
            use_grid_b1 = bool(
                self._forcing.is_multipoint_rain
                or (tide_bank is not None and len(tide_bank.station_ids) > 1)
            )
            if use_grid_b1:
                grid_steps = self._forcing.forcing_history_grid_steps(
                    valid_at,
                    warmup_hours=self._b1_warmup_hours,
                    step_minutes=self._b1_step_minutes,
                )
                if grid_steps is not None:
                    rain_mat, step_tides_grid = grid_steps
                    if rain_weights is not None:
                        step_rains = [float(v) for v in (rain_mat @ rain_weights)]
                    else:
                        step_rains = [float(rain_mat[i, 0]) for i in range(rain_mat.shape[0])]
                    step_tides: list[float | None] = [
                        t_entry[station_idx if station_idx is not None else 0]
                        if isinstance(t_entry, tuple)
                        else t_entry
                        for t_entry in step_tides_grid
                    ]
                else:
                    step_rains, step_tides = [rain_mm], [tide_m]
                    step_hours_b1 = self._forcing.rain_window_hours
            else:
                b1 = self._forcing.forcing_history_steps(
                    valid_at,
                    warmup_hours=self._b1_warmup_hours,
                    step_minutes=self._b1_step_minutes,
                )
                if b1 is not None:
                    step_rains, step_tides = b1
                else:
                    step_rains, step_tides = [rain_mm], [tide_m]
                    step_hours_b1 = self._forcing.rain_window_hours

            tidal_m = (
                max(0.0, float(tide_m) + offset_m - elevation_m)  # type: ignore[arg-type]
                if basin_connected and tide_m is not None
                else 0.0
            )
            storage_hist = simulate_ponding_state(
                step_rain_mm=step_rains,
                step_tide_m=step_tides,
                step_hours=step_hours_b1,
                road_elevation_m=elevation_m,
                drainage_capacity_mm_h=drain_cap,
                basin_connected=basin_connected,
                tide_to_road_offset_m=offset_m,
                runoff_accumulation_ratio=runoff_ratio,
                drainage_model=self._drainage_model,
                recession_scale=self._b1_recession_scale,
                _validated=True,
                _compiled_drainage=self._compiled_drainage,
            )
            ponding_m = storage_hist[-1] if storage_hist else 0.0
            h_water_m = tidal_m + ponding_m
        else:
            res = calculate_h_water(
                road_elevation_m=elevation_m,
                tide_level_m=tide_m,
                rainfall_mm=rain_mm,
                duration_hours=self._forcing.rain_window_hours,
                drainage_capacity_mm_h=drain_cap,
                basin_connected=basin_connected,
                tide_to_road_offset_m=offset_m,
                runoff_accumulation_ratio=runoff_ratio,
                drainage_model=self._drainage_model,
                _validated=True,
            )
            h_water_m = res.h_water_m
            tidal_m = res.tidal_depth_m
            ponding_m = res.rain_ponding_m

        tide_sigma = tide_bank.holdout_rmse_m(station_id) if tide_bank is not None else 0.168
        tide_in_road = (tide_m + offset_m) if tide_m is not None else None
        unc = estimate_depth_uncertainty(
            h_water_m=h_water_m,
            tidal_depth_m=tidal_m,
            rain_ponding_m=ponding_m,
            road_elevation_m=elevation_m,
            tide_in_road_datum_m=tide_in_road,
            basin_connected=basin_connected,
            elevation_sigma_m=DEFAULT_FABDEM_SIGMA_M,
            tide_sigma_m=tide_sigma,
        )
        return PointFloodForecast(
            lat=lat,
            lon=lon,
            valid_at=valid_at,
            as_of=self._as_of,
            h_water_m=h_water_m,
            tidal_depth_m=tidal_m,
            rain_ponding_m=ponding_m,
            road_elevation_m=elevation_m,
            tide_level_m=tide_m,
            tide_station_id=station_id,
            rainfall_mm=rain_mm,
            basin_connected=basin_connected,
            drainage_capacity_mm_h=drain_cap,
            data_status="AVAILABLE" if h_water_m is not None else "NO_DATA",
            model_status="UNCALIBRATED_FABDEM_DIRECT",
            source_area_id=None,
            edge_id=None,
            h_p10_m=unc.h_p10_m,
            h_p50_m=unc.h_p50_m,
            h_p90_m=unc.h_p90_m,
            uncertainty_m=unc.sigma_m,
            reason_codes=(),
        )

    def predict_point(
        self,
        lat: float,
        lon: float,
        timestamp: TimestampLike,
        *,
        allow_fabdem_fallback: bool = True,
        max_snap_m: float = 150.0,
    ) -> PointFloodForecast:
        """Predict flood depth at any ``(lat, lon)`` using M2 tile if covered, else FABDEM-direct."""
        valid_at = normalize_timestamp(timestamp)
        area_id = self.locate_area(lat, lon)
        if area_id is not None:
            tile = self.get_tile(area_id)
            edge_id = self._nearest_edge_in_tile(area_id, tile, lat, lon, max_snap_m=max_snap_m)
            if edge_id is not None:
                fc = tile.predict_edge(edge_id, valid_at)
                compiled = tile._store.get_compiled_edge(edge_id)
                first_piece = compiled.pieces[0] if compiled.pieces else None
                station_id = None
                if tile.tide_bank is not None:
                    s_idx = tile.tide_bank.resolve_station_index(
                        explicit_id=first_piece.local_tide_transfer_id if first_piece else None,
                        lat=compiled.mid_lat,
                        lon=compiled.mid_lon,
                    )
                    station_id = tile.tide_bank.station_ids[s_idx]
                return PointFloodForecast(
                    lat=lat,
                    lon=lon,
                    valid_at=fc.valid_at,
                    as_of=fc.as_of,
                    h_water_m=fc.h_water_m,
                    tidal_depth_m=fc.tidal_depth_m,
                    rain_ponding_m=fc.rain_ponding_m,
                    road_elevation_m=compiled.road_elevation_m,
                    tide_level_m=fc.tide_level_m,
                    tide_station_id=station_id,
                    rainfall_mm=fc.rainfall_mm,
                    basin_connected=bool(first_piece.basin_connected) if first_piece else True,
                    drainage_capacity_mm_h=(
                        float(first_piece.drainage_capacity_mm_h)
                        if first_piece and first_piece.drainage_capacity_mm_h is not None
                        else None
                    ),
                    data_status=fc.data_status,
                    model_status=fc.model_status,
                    source_area_id=area_id,
                    edge_id=edge_id,
                    h_p10_m=fc.h_p10_m,
                    h_p50_m=fc.h_p50_m,
                    h_p90_m=fc.h_p90_m,
                    uncertainty_m=fc.uncertainty_m,
                    reason_codes=fc.reason_codes,
                )

        if allow_fabdem_fallback and self._dem_sampler.available:
            elev_m = self._dem_sampler.sample_elevation(lat, lon)
            if elev_m is not None:
                return self._evaluate_fabdem_direct(lat, lon, valid_at, elevation_m=elev_m)

        return PointFloodForecast(
            lat=lat,
            lon=lon,
            valid_at=valid_at,
            as_of=self._as_of,
            h_water_m=None,
            tidal_depth_m=None,
            rain_ponding_m=None,
            road_elevation_m=None,
            tide_level_m=None,
            tide_station_id=None,
            rainfall_mm=None,
            basin_connected=True,
            drainage_capacity_mm_h=None,
            data_status="NO_DATA",
            model_status="UNCALIBRATED",
            source_area_id=None,
            edge_id=None,
            h_p10_m=None,
            h_p50_m=None,
            h_p90_m=None,
            uncertainty_m=None,
            reason_codes=("OUTSIDE_COVERAGE",),
        )

    def predict_polyline(
        self,
        coords: Sequence[tuple[float, float]],
        arrival_times: TimestampLike | Sequence[TimestampLike],
        *,
        h_safe_m: float | None = None,
        sample_step_m: float = 100.0,
        allow_fabdem_fallback: bool = True,
    ) -> PolylineFloodSummary:
        """Evaluate M5 flood depth along an OSRM/citywide ``[(lat, lon), ...]`` polyline."""
        if not coords:
            return PolylineFloodSummary(
                samples=(),
                max_depth_m=None,
                worst_point=None,
                flooded_sample_count=0,
                total_sample_count=0,
                exceeds_h_safe=False,
                h_safe_m=h_safe_m,
                coverage_sources=(),
                model_status="NO_DATA",
            )

        if isinstance(arrival_times, (datetime, str, int, float)):
            base_ts = normalize_timestamp(arrival_times)
            vertex_times = [base_ts] * len(coords)
        else:
            vertex_times = [normalize_timestamp(t) for t in arrival_times]
            if len(vertex_times) == 1:
                vertex_times = vertex_times * len(coords)
            elif len(vertex_times) != len(coords):
                raise ValueError("arrival_times length must match coords length or be a single timestamp")

        # Resample polyline at sample_step_m intervals, preserving endpoints
        sampled_pts: list[tuple[float, float, datetime]] = [
            (float(coords[0][0]), float(coords[0][1]), vertex_times[0])
        ]
        step_m = max(10.0, float(sample_step_m))
        for i in range(1, len(coords)):
            lat0, lon0 = float(coords[i - 1][0]), float(coords[i - 1][1])
            lat1, lon1 = float(coords[i][0]), float(coords[i][1])
            t0 = vertex_times[i - 1]
            t1 = vertex_times[i]
            seg_len = _haversine_m(lat0, lon0, lat1, lon1)
            if seg_len > step_m:
                n_sub = int(math.ceil(seg_len / step_m))
                dt_s = (t1 - t0).total_seconds()
                for k in range(1, n_sub):
                    frac = k / n_sub
                    sampled_pts.append(
                        (
                            lat0 + (lat1 - lat0) * frac,
                            lon0 + (lon1 - lon0) * frac,
                            t0 + timedelta(seconds=dt_s * frac),
                        )
                    )
            sampled_pts.append((lat1, lon1, t1))

        # Batch-warm forcing timestamps once for fast multi-station UTide evaluation
        unique_ts = list(dict.fromkeys(pt[2] for pt in sampled_pts))
        self._forcing.forcing_for_many(unique_ts)
        if self._hydrology_mode == "b1_stateful":
            use_grid_b1 = bool(
                self._forcing.is_multipoint_rain
                or (self._forcing.tide_bank is not None and len(self._forcing.tide_bank.station_ids) > 1)
            )
            if use_grid_b1:
                self._forcing.forcing_history_grid_steps_many(
                    unique_ts,
                    warmup_hours=self._b1_warmup_hours,
                    step_minutes=self._b1_step_minutes,
                )
            else:
                self._forcing.forcing_history_steps_many(
                    unique_ts,
                    warmup_hours=self._b1_warmup_hours,
                    step_minutes=self._b1_step_minutes,
                )

        results: list[PointFloodForecast] = [
            self.predict_point(lat, lon, ts, allow_fabdem_fallback=allow_fabdem_fallback)
            for lat, lon, ts in sampled_pts
        ]
        valid = [r for r in results if r.h_water_m is not None]
        worst = max(valid, key=lambda r: float(r.h_water_m)) if valid else None  # type: ignore[arg-type]
        max_depth = worst.h_water_m if worst is not None else None
        flooded_count = sum(1 for r in valid if (r.h_water_m or 0.0) >= 0.01)
        exceeds = bool(h_safe_m is not None and max_depth is not None and max_depth >= h_safe_m)
        sources = tuple(
            sorted(
                {
                    f"m2:{r.source_area_id}" if r.source_area_id else r.model_status
                    for r in results
                    if r.data_status == "AVAILABLE"
                }
            )
        )
        statuses = {r.model_status for r in valid}
        if not valid:
            overall_status = "NO_DATA"
        elif statuses == {"UNCALIBRATED_FABDEM_DIRECT"}:
            overall_status = "UNCALIBRATED_FABDEM_DIRECT"
        elif "UNCALIBRATED_FABDEM_DIRECT" in statuses:
            overall_status = "HYBRID_M2_AND_FABDEM_DIRECT"
        else:
            overall_status = next(iter(statuses))

        return PolylineFloodSummary(
            samples=tuple(results),
            max_depth_m=max_depth,
            worst_point=worst,
            flooded_sample_count=flooded_count,
            total_sample_count=len(results),
            exceeds_h_safe=exceeds,
            h_safe_m=h_safe_m,
            coverage_sources=sources,
            model_status=overall_status,
        )

    def flood_map_in_radius(
        self,
        center_lat: float,
        center_lon: float,
        radius_m: float,
        timestamp: TimestampLike,
        *,
        min_depth_m: float = 0.01,
    ) -> dict[str, Any]:
        """Query flooded edges across all M2 tiles intersecting ``(center_lat, center_lon, radius_m)``."""
        valid_at = normalize_timestamp(timestamp)
        if self._tile_tree is None:
            return {
                "valid_at": valid_at.isoformat(),
                "areas_queried": [],
                "flooded_count": 0,
                "max_depth_m": 0.0,
                "edges": [],
            }
        deg_lat = float(radius_m) / 111320.0
        deg_lon = float(radius_m) / (111320.0 * max(0.2, math.cos(math.radians(center_lat))))
        search_box = box(
            center_lon - deg_lon,
            center_lat - deg_lat,
            center_lon + deg_lon,
            center_lat + deg_lat,
        )
        hits = self._tile_tree.query(search_box, predicate="intersects")
        queried_areas: list[str] = []
        edges_by_id: dict[str, dict[str, Any]] = {}
        max_depth = 0.0
        cos_lat = math.cos(math.radians(center_lat))

        for hit_idx in hits:
            reg = self._registrations[int(hit_idx)]
            tile = self.get_tile(reg.area_id)
            sp = self._get_tile_spatial_index(reg.area_id, tile)
            dlat_m = (sp.mid_lats - center_lat) * 111320.0
            dlon_m = (sp.mid_lons - center_lon) * (111320.0 * cos_lat)
            within = np.isfinite(dlat_m) & ((dlat_m * dlat_m + dlon_m * dlon_m) <= float(radius_m) ** 2)
            subset_idx = np.nonzero(within)[0]
            if len(subset_idx) == 0:
                continue
            queried_areas.append(reg.area_id)
            depths, valid_mask = tile.depth_arrays_at(valid_at, subset_indices=subset_idx)
            for idx in subset_idx:
                i = int(idx)
                if not valid_mask[i]:
                    continue
                d_m = float(depths[i])
                if d_m < min_depth_m:
                    continue
                if d_m > max_depth:
                    max_depth = d_m
                eid = sp.edge_ids[i]
                prev = edges_by_id.get(eid)
                if prev is None or d_m > prev["depth_m"]:
                    edges_by_id[eid] = {
                        "area_id": reg.area_id,
                        "edge_id": eid,
                        "lat": float(sp.mid_lats[i]),
                        "lon": float(sp.mid_lons[i]),
                        "depth_m": round(d_m, 4),
                    }
        edges_out: list[dict[str, Any]] = list(edges_by_id.values())

        return {
            "valid_at": valid_at.isoformat(),
            "areas_queried": queried_areas,
            "flooded_count": len(edges_out),
            "max_depth_m": round(max_depth, 4),
            "edges": edges_out,
        }

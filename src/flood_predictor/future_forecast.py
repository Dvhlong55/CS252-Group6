"""Fast internal future water-depth forecast API H_water(e, t) for routing and alerts.

Precompiles road geometry/parameters and preloads rain + tide forecast sources
once per ``as_of`` cutoff so repeated ``(edge_id, timestamp)`` lookups, multi-step
departure-time windows, and full-graph ``ForecastOverlay`` generation run in
milliseconds while maintaining exact parity with ``run_area(mode="forecast")``.
"""

from __future__ import annotations

import csv
import math
import threading
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from copy import copy, deepcopy
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pyproj import Transformer
from shapely import set_precision
from shapely.geometry import box, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

from . import harmonic_tide
from .area_config import (
    DEFAULT_AREA_ID,
    fingerprint,
    load_area_config,
    read_json,
    resolve_area_config_path,
    resolve_area_forecast_location,
    resolve_area_forecast_locations,
    validate_area_config,
    validate_b1_parameters,
)
from .forecast import (
    DEFAULT_FORECAST_MAX_LEAD_HOURS,
    FORECAST_RAIN_PROVIDERS,
    capture_rain,
    capture_rain_grid,
    compute_idw_weights,
    select_rain,
    select_rain_grid,
    validate_rain_source,
)
from .harmonic_tide import HarmonicTideModel
from .history import normalize_phu_an_events
from .open_meteo import fetch_json, fetch_multi_json
from .phu_an import LOCAL
from .rain_bias import apply_bias_correction
from .response_groups import _edge_midpoint_lonlat, effective_parameters, match_subregion_overrides
from .road_input import validate_road_input
from .road_provider import M2RoadProvider
from .tide_network import MultiStationTideBank, VALID_TRANSFER_SCHEMAS
from .water_depth import (
    DepthUncertainty as DepthUncertainty,
    HistoricalWaterEstimator,
    _compile_drainage_params,
    _utc,
    calculate_h_water,
    estimate_depth_uncertainty,
    simulate_ponding_state,
)
from .zoning import (
    LENGTH_TOLERANCE_M,
    PRECISION_M,
    build_area_mapping,
    line_parts,
    load_compact_area_mapping,
)

EdgeIdLike = str | tuple[int, int, int]
TimestampLike = datetime | str | int | float
NoDataPolicy = Literal["ignore", "block"]

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TIDE_MODEL = _REPO_ROOT / "data/flood/phu_an_2022/calibrated/model.json"
DEFAULT_RAIN_FORECAST_DIR = _REPO_ROOT / "data/flood/rain_forecasts"


def normalize_edge_id(edge_id: EdgeIdLike) -> str:
    """Normalize either an M5 string ``u:v:key`` or routing ``(u, v, key)`` tuple."""
    if isinstance(edge_id, tuple):
        if (
            len(edge_id) != 3
            or any(isinstance(part, bool) or not isinstance(part, int) for part in edge_id)
        ):
            raise ValueError("Tuple edge_id must be (u, v, key) integers")
        return f"{edge_id[0]}:{edge_id[1]}:{edge_id[2]}"
    if isinstance(edge_id, str) and edge_id.strip():
        return edge_id
    raise ValueError("edge_id must be a non-empty string or (u, v, key) integer tuple")


def normalize_timestamp(value: TimestampLike) -> datetime:
    """Normalize timezone-aware datetime, ISO-8601 string, or UTC epoch seconds."""
    if isinstance(value, bool):
        raise ValueError("Timestamp cannot be a boolean")
    if isinstance(value, (int, float)):
        numeric = float(value)
        if not math.isfinite(numeric):
            raise ValueError("Epoch timestamp must be finite")
        return datetime.fromtimestamp(numeric, tz=timezone.utc)
    return _utc(value)


def _edge_id_to_tuple(edge_id: str) -> tuple[int, int, int]:
    parts = edge_id.split(":")
    if len(parts) != 3:
        raise ValueError(
            f"ForecastOverlay requires OSM u:v:key edge IDs, got {edge_id!r}"
        )
    try:
        return int(parts[0]), int(parts[1]), int(parts[2])
    except ValueError as exc:
        raise ValueError(
            f"ForecastOverlay requires integer OSM u:v:key edge IDs, got {edge_id!r}"
        ) from exc


def _import_routing_overlay_types() -> tuple[Any, Any]:
    """Import ForecastOverlay and HazardState from whichever package root is active."""
    import sys
    from importlib import import_module

    for prefix in ("smartroute.routing", "src.smartroute.routing"):
        if f"{prefix}.temporal" in sys.modules:
            return (
                import_module(f"{prefix}.temporal").ForecastOverlay,
                import_module(f"{prefix}.types").HazardState,
            )
    for prefix in ("smartroute.routing", "src.smartroute.routing"):
        try:
            return (
                import_module(f"{prefix}.temporal").ForecastOverlay,
                import_module(f"{prefix}.types").HazardState,
            )
        except ModuleNotFoundError:
            continue
    raise ModuleNotFoundError("Could not import smartroute.routing.temporal")


@dataclass(frozen=True)
class RainForecastCaptureResult:
    """Metadata describing a live or TTL-cached Weather Forecast API capture."""

    path: Path
    provider: str
    available_at: datetime
    cache_hit: bool
    fallback_used: bool
    error: str | None = None


def ensure_rain_forecast(
    *,
    area_id: str | None = None,
    config_path: str | Path | None = None,
    config_dir: str | Path | None = None,
    provider: str = "open-meteo",
    latitude: float | None = None,
    longitude: float | None = None,
    directory: str | Path = DEFAULT_RAIN_FORECAST_DIR,
    cache_ttl_minutes: float = 30.0,
    force_refresh: bool = False,
    allow_stale_fallback: bool = True,
    now: TimestampLike | None = None,
    api_key: str | None = None,
    fetcher: Any = None,
) -> RainForecastCaptureResult:
    """Return a fresh cached Weather Forecast API JSON or fetch one via ``capture_rain``.

    If ``latitude``/``longitude`` are omitted, resolves the area's representative
    coordinate from ``config_path`` or ``area_id`` (default ``binh_thanh``).
    Only performs a single HTTP request on cache miss (at startup or once per
    ``cache_ttl_minutes``). Runtime ``H_water`` queries never touch the network.
    """
    if provider not in FORECAST_RAIN_PROVIDERS:
        raise ValueError(f"Unsupported forecast rainfall provider: {provider}")
    if (
        isinstance(cache_ttl_minutes, bool)
        or not isinstance(cache_ttl_minutes, (int, float))
        or not math.isfinite(cache_ttl_minutes)
        or cache_ttl_minutes < 0
    ):
        raise ValueError("cache_ttl_minutes must be finite and nonnegative")
    if (latitude is None) != (longitude is None):
        raise ValueError(
            "Provide both latitude and longitude together, or omit both to resolve from area config"
        )
    if latitude is None and longitude is None:
        resolved_cfg_path = (
            Path(config_path)
            if config_path is not None
            else resolve_area_config_path(
                area_id if area_id is not None else DEFAULT_AREA_ID,
                road_source="m2",
                config_dir=config_dir,
            )
        )
        latitude, longitude = resolve_area_forecast_location(load_area_config(resolved_cfg_path))
    if (
        isinstance(latitude, bool)
        or isinstance(longitude, bool)
        or not isinstance(latitude, (int, float))
        or not isinstance(longitude, (int, float))
        or not math.isfinite(latitude)
        or not math.isfinite(longitude)
        or not (-90 <= latitude <= 90 and -180 <= longitude <= 180)
    ):
        raise ValueError("Latitude/longitude out of range")

    current_time = (
        normalize_timestamp(now) if now is not None else datetime.now(timezone.utc)
    )
    dir_path = Path(directory)
    latest_path: Path | None = None
    latest_available: datetime | None = None

    # Fast path: check lightweight index.json first to avoid reading & hashing every file on disk.
    index_key = f"{provider}:{round(float(latitude), 4):.4f}:{round(float(longitude), 4):.4f}"
    index_path = dir_path / ".rain_forecast_index.json"
    if index_path.is_file():
        try:
            idx_data = read_json(index_path)
            entry = idx_data.get(index_key) if isinstance(idx_data, dict) else None
            if isinstance(entry, dict) and entry.get("filename"):
                cand = dir_path / entry["filename"]
                if cand.is_file():
                    rec = read_json(cand)
                    avail = _utc(rec["available_at"])
                    if (
                        rec.get("provider") == provider
                        and rec.get("product") == "forecast"
                        and avail <= current_time
                        and fingerprint(rec["response"]) == rec.get("response_sha256")
                    ):
                        latest_path = cand
                        latest_available = avail
        except (OSError, ValueError, KeyError, TypeError):
            pass

    if latest_path is None and dir_path.is_dir():
        for candidate in sorted(dir_path.glob("*.json")):
            if candidate.name.startswith("."):
                continue
            try:
                record = read_json(candidate)
                if (
                    not isinstance(record, dict)
                    or record.get("provider") != provider
                    or record.get("product") != "forecast"
                ):
                    continue
                req_lat = record.get("requested_latitude")
                req_lon = record.get("requested_longitude")
                if (
                    not isinstance(req_lat, (int, float))
                    or not isinstance(req_lon, (int, float))
                    or not math.isclose(float(req_lat), float(latitude), abs_tol=1e-4)
                    or not math.isclose(float(req_lon), float(longitude), abs_tol=1e-4)
                ):
                    continue
                available_at = _utc(record["available_at"])
                if available_at > current_time:
                    continue
                if fingerprint(record["response"]) != record.get("response_sha256"):
                    continue
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if latest_available is None or available_at > latest_available:
                latest_available = available_at
                latest_path = candidate

    if (
        not force_refresh
        and latest_path is not None
        and latest_available is not None
        and (current_time - latest_available).total_seconds() <= cache_ttl_minutes * 60.0
    ):
        return RainForecastCaptureResult(
            path=latest_path,
            provider=provider,
            available_at=latest_available,
            cache_hit=True,
            fallback_used=False,
        )

    try:
        captured_path = capture_rain(
            latitude,
            longitude,
            dir_path,
            fetcher=fetcher,
            provider=provider,
            api_key=api_key,
        )
        captured_record = read_json(captured_path)
        captured_available = _utc(captured_record["available_at"])
        try:
            idx_data = read_json(index_path) if index_path.is_file() else {}
            if not isinstance(idx_data, dict):
                idx_data = {}
            idx_data[index_key] = {
                "filename": captured_path.name,
                "available_at": captured_available.isoformat(),
            }
            from .area_config import atomic_json as _atomic_json
            _atomic_json(index_path, idx_data, compact=True)
        except (OSError, ValueError, TypeError):
            pass
        return RainForecastCaptureResult(
            path=captured_path,
            provider=provider,
            available_at=captured_available,
            cache_hit=False,
            fallback_used=False,
        )
    except (ValueError, OSError) as exc:
        if allow_stale_fallback and latest_path is not None and latest_available is not None:
            return RainForecastCaptureResult(
                path=latest_path,
                provider=provider,
                available_at=latest_available,
                cache_hit=True,
                fallback_used=True,
                error=str(exc),
            )
        raise


def ensure_rain_grid_forecast(
    locations: Sequence[tuple[str, float, float] | tuple[float, float]],
    *,
    provider: str = "open-meteo",
    directory: str | Path = DEFAULT_RAIN_FORECAST_DIR,
    cache_ttl_minutes: float = 30.0,
    force_refresh: bool = False,
    allow_stale_fallback: bool = True,
    now: TimestampLike | None = None,
    api_key: str | None = None,
    fetcher: Any = None,
) -> RainForecastCaptureResult:
    """Return a fresh TTL-cached multi-point rain grid capture or fetch via ``capture_rain_grid``."""
    if not locations:
        raise ValueError("locations must be non-empty")
    if provider != "open-meteo":
        raise ValueError("ensure_rain_grid_forecast currently supports provider='open-meteo'")
    norm_locs = [
        (str(item[0]), round(float(item[1]), 4), round(float(item[2]), 4))
        if len(item) == 3
        else (f"p{idx}", round(float(item[0]), 4), round(float(item[1]), 4))
        for idx, item in enumerate(locations)
    ]
    current_time = normalize_timestamp(now) if now is not None else datetime.now(timezone.utc)
    dir_path = Path(directory)
    loc_sig = fingerprint(norm_locs)[:16]
    index_key = f"grid:{provider}:{loc_sig}"
    index_path = dir_path / ".rain_forecast_index.json"

    latest_path: Path | None = None
    latest_available: datetime | None = None
    if index_path.is_file():
        try:
            idx_data = read_json(index_path)
            entry = idx_data.get(index_key) if isinstance(idx_data, dict) else None
            if isinstance(entry, dict) and entry.get("filename"):
                cand = dir_path / entry["filename"]
                if cand.is_file():
                    rec = read_json(cand)
                    avail = _utc(rec["available_at"])
                    if (
                        rec.get("provider") == provider
                        and rec.get("product") == "forecast_grid"
                        and avail <= current_time
                        and fingerprint(rec["responses"]) == rec.get("response_sha256")
                    ):
                        latest_path = cand
                        latest_available = avail
        except (OSError, ValueError, KeyError, TypeError):
            pass

    if latest_path is None and dir_path.is_dir():
        for cand in sorted(dir_path.glob("*.json")):
            if cand.name.startswith("."):
                continue
            try:
                rec = read_json(cand)
                if not isinstance(rec, dict) or rec.get("provider") != provider or rec.get("product") != "forecast_grid":
                    continue
                avail = _utc(rec["available_at"])
                if avail <= current_time and fingerprint(rec.get("responses")) == rec.get("response_sha256"):
                    rec_locs = rec.get("locations")
                    if isinstance(rec_locs, list) and len(rec_locs) == len(norm_locs):
                        if latest_available is None or avail > latest_available:
                            latest_path = cand
                            latest_available = avail
            except (OSError, ValueError, KeyError, TypeError):
                continue

    if (
        not force_refresh
        and latest_path is not None
        and latest_available is not None
        and (current_time - latest_available).total_seconds() <= cache_ttl_minutes * 60.0
    ):
        return RainForecastCaptureResult(
            path=latest_path,
            provider=provider,
            available_at=latest_available,
            cache_hit=True,
            fallback_used=False,
        )

    try:
        captured_path = capture_rain_grid(
            norm_locs, dir_path, fetcher=fetcher, provider=provider, api_key=api_key
        )
        captured_record = read_json(captured_path)
        captured_available = _utc(captured_record["available_at"])
        try:
            idx_data = read_json(index_path) if index_path.is_file() else {}
            if not isinstance(idx_data, dict):
                idx_data = {}
            idx_data[index_key] = {
                "filename": captured_path.name,
                "available_at": captured_available.isoformat(),
            }
            from .area_config import atomic_json as _atomic_json
            _atomic_json(index_path, idx_data, compact=True)
        except (OSError, ValueError, TypeError):
            pass
        return RainForecastCaptureResult(
            path=captured_path,
            provider=provider,
            available_at=captured_available,
            cache_hit=False,
            fallback_used=False,
        )
    except (ValueError, OSError) as exc:
        if allow_stale_fallback and latest_path is not None and latest_available is not None:
            return RainForecastCaptureResult(
                path=latest_path,
                provider=provider,
                available_at=latest_available,
                cache_hit=True,
                fallback_used=True,
                error=str(exc),
            )
        raise


@dataclass(frozen=True)
class EdgeWaterForecast:
    """Typed future water-depth forecast for one road edge at one UTC timestamp."""

    edge_id: str
    graph_version: str
    valid_at: datetime
    as_of: datetime
    forecast_lead_hours: float
    h_water_m: float | None
    tidal_depth_m: float | None
    rain_ponding_m: float | None
    tide_level_m: float | None
    rainfall_mm: float | None
    rain_window_hours: float
    governing_zone_id: str | None
    tide_datum_assumed: bool
    data_status: str
    model_status: str
    reason_codes: tuple[str, ...]
    h_p10_m: float | None = None
    h_p50_m: float | None = None
    h_p90_m: float | None = None
    uncertainty_m: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-safe dictionary with ISO-8601 UTC timestamps."""
        return {
            "edge_id": self.edge_id,
            "graph_version": self.graph_version,
            "valid_at": self.valid_at.isoformat(),
            "as_of": self.as_of.isoformat(),
            "forecast_lead_hours": self.forecast_lead_hours,
            "h_water_m": self.h_water_m,
            "h_telemetry_m": self.h_water_m,
            "tidal_depth_m": self.tidal_depth_m,
            "rain_ponding_m": self.rain_ponding_m,
            "tide_level_m": self.tide_level_m,
            "rainfall_mm": self.rainfall_mm,
            "rain_window_hours": self.rain_window_hours,
            "governing_zone_id": self.governing_zone_id,
            "tide_datum_assumed": self.tide_datum_assumed,
            "data_status": self.data_status,
            "model_status": self.model_status,
            "reason_codes": list(self.reason_codes),
            "h_p10_m": self.h_p10_m,
            "h_p50_m": self.h_p50_m,
            "h_p90_m": self.h_p90_m,
            "uncertainty_m": self.uncertainty_m,
        }


@dataclass(frozen=True)
class ForecastOverlayBundle:
    """Routing-ready piecewise-constant ``ForecastOverlay`` plus M5 provenance."""

    overlay: Any
    timestamps_utc: tuple[datetime, ...]
    graph_version: str
    as_of: datetime
    wet_edge_count: int
    no_data_edge_count: int
    no_data_edge_ids: tuple[str, ...]
    stale: bool
    no_data_policy: NoDataPolicy
    model_status: str


@dataclass(frozen=True)
class _ForcingPoint:
    valid_at: datetime
    lead_hours: float
    within_horizon: bool
    rainfall_mm: float | None
    rain_method: str
    tide_level_m: float | None
    tide_method: str
    tide_reason: str | None
    tide_datums: frozenset[str]
    tide_age_hours: float | None
    stale: bool
    rainfall_by_point: tuple[float | None, ...] | None = None
    tide_by_station: tuple[float | None, ...] | None = None


@dataclass(frozen=True)
class _PieceGeometry:
    edge_piece_id: str
    zone_id: str
    length_m: float


@dataclass(frozen=True)
class _CompiledPiece:
    edge_piece_id: str
    zone_id: str
    length_m: float
    road_elevation_m: float | None
    basin_connected: bool | None
    drainage_capacity_mm_h: float | None
    tide_to_road_offset_m: float | None
    runoff_accumulation_ratio: float
    check_datum: bool
    edge_vertical_datum: str
    missing_param_reasons: tuple[str, ...]
    local_tide_transfer_id: str | None = None


@dataclass(frozen=True)
class _CompiledEdge:
    edge_id: str
    name: str | None
    road_elevation_m: float | None
    elevation_source: str
    elevation_dataset: str | None
    vertical_datum: str
    elevation_reason: str | None
    total_length_m: float
    inside_length_m: float
    outside_length_m: float
    outside_area: bool
    pieces: tuple[_CompiledPiece, ...]
    edge_piece_ids: tuple[str, ...]
    elevation_uncertainty_m: float | None = None
    mid_lat: float | None = None
    mid_lon: float | None = None


@dataclass(frozen=True)
class _DayTideBulletin:
    estimator: HistoricalWaterEstimator | None
    tide_datums: frozenset[str]
    tide_age_hours: float | None
    reason: str | None
    stale: bool


class _ForecastForcingCache:
    """Preload forecast rain + tide sources once at ``as_of`` and cache by UTC ``t``."""

    def __init__(
        self,
        *,
        config: dict[str, Any],
        as_of: datetime,
        rain_source: str | None,
        rain_forecasts: Sequence[str | Path],
        rain_series: Mapping[TimestampLike, float | None] | None,
        rain_grid_series: Sequence[tuple[str, float, float, Mapping[TimestampLike, float | None]]] | None = None,
        apply_rain_bias: bool | None,
        phu_an_csv: str | Path | None,
        tide_source: str | None,
        tide_model: str | Path | HarmonicTideModel | None,
        tide_bank: MultiStationTideBank | None = None,
        enforce_as_of_not_future: bool = True,
    ) -> None:
        if enforce_as_of_not_future and as_of > datetime.now(timezone.utc):
            raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")
        if sum(bool(x) for x in (rain_series is not None, bool(rain_forecasts), rain_grid_series is not None)) > 1:
            raise ValueError("Provide only one of rain_forecasts, rain_series, or rain_grid_series, not both")

        self.as_of = as_of
        self.rain_window_hours = float(config["rain_window_hours"])
        self.max_tide_gap_hours = float(config["max_tide_gap_hours"])
        self.max_lead_hours = float(
            config.get("forecast_max_lead_hours", DEFAULT_FORECAST_MAX_LEAD_HOURS)
        )
        self.rain_age_limit = config.get("max_rain_capture_age_hours")
        self.tide_age_limit = config.get("max_tide_bulletin_age_hours")
        self.bias_cfg = config.get("rain_bias_correction")

        # --- Tide source setup (loaded once) ---
        has_tide_bank = tide_bank is not None or (
            phu_an_csv is None and tide_model is None and bool(config.get("tide_stations"))
        )
        resolved_tide_source = tide_source or (
            "harmonic" if (tide_model is not None or has_tide_bank) else "phu-an-csv"
        )
        if resolved_tide_source not in ("harmonic", "phu-an-csv"):
            raise ValueError("Area tide source must be harmonic or phu-an-csv")
        self.tide_source = resolved_tide_source
        self._tide_bank: MultiStationTideBank | None = None
        self._harmonic_model: HarmonicTideModel | None = None
        self._harmonic_unavailable_reason: str | None = None
        self._harmonic_datums: frozenset[str] = frozenset()
        self._phu_an_editions: dict[datetime, list[dict[str, str]]] = {}
        self._day_tide_cache: dict[date, _DayTideBulletin] = {}

        if resolved_tide_source == "harmonic":
            if phu_an_csv is not None:
                raise ValueError(
                    "Harmonic tide requires --tide-model and cannot be combined with --phu-an-csv"
                )
            if tide_bank is not None:
                self._tide_bank = tide_bank
            elif tide_model is None and config.get("tide_stations"):
                self._tide_bank = MultiStationTideBank.from_config(config, as_of=as_of)

            if self._tide_bank is not None:
                default_spec = self._tide_bank.default_station
                self._harmonic_model = default_spec.model
                self._harmonic_unavailable_reason = default_spec.unavailable_reason
                self._harmonic_datums = self._tide_bank.all_datums
            else:
                if tide_model is None:
                    raise ValueError(
                        "Harmonic tide requires --tide-model and cannot be combined with --phu-an-csv"
                    )
                model = (
                    tide_model
                    if isinstance(tide_model, HarmonicTideModel)
                    else harmonic_tide.load_model(tide_model)
                )
                if model.metadata.get("source_metadata", {}).get("absolute_datum_verified") is False:
                    transfer = model.metadata.get("station_transfer", {})
                    if not (
                        config.get("allow_assumed_tide_datum") is True
                        and transfer.get("schema") in VALID_TRANSFER_SCHEMAS
                        and model.metadata["vertical_datum"] == "station_datum_unspecified_in_bulletin"
                    ):
                        raise ValueError(
                            "Relative-datum tide cannot produce absolute flood depth; "
                            "a verified datum alignment and local station transfer are required. "
                            "An empirical Phu An transfer can only run as an assumed-datum scenario."
                        )
                expected_station = str(config.get("tide_station") or "Phu An")
                if model.metadata["station"] != expected_station:
                    raise ValueError(
                        f"Area identity transfer requires a {expected_station} harmonic model; "
                        f"got station={model.metadata['station']!r}"
                    )
                self._harmonic_model = model
                self._harmonic_unavailable_reason = model._unavailable_reason(as_of)
                self._harmonic_datums = frozenset(model.metadata.get("vertical_datums", ()))
        else:
            if not phu_an_csv or tide_model is not None:
                raise ValueError(
                    "CSV tide requires --phu-an-csv and cannot be combined with --tide-model"
                )
            with Path(phu_an_csv).open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            editions: dict[datetime, list[dict[str, str]]] = {}
            for row in rows:
                if row["kind"] != "forecast" or row["station"] != "Phu An":
                    raise ValueError("Expected a Phu An forecast CSV")
                issued_at = _utc(row["issued_at"])
                if issued_at <= as_of:
                    editions.setdefault(issued_at, []).append(row)
            self._phu_an_editions = editions

        # --- Rain source setup (single-point or multi-point grid, loaded once) ---
        self._rain_point_ids: tuple[str, ...] = ()
        self._rain_point_coords: tuple[tuple[float, float], ...] = ()
        self._rain_point_estimators: tuple[HistoricalWaterEstimator, ...] = ()

        if rain_grid_series is not None:
            self.rain_source = rain_source if rain_source is not None else "scenario"
            self.model_status = "SCENARIO"
            self._apply_rain_bias = bool(apply_rain_bias) if apply_rain_bias is not None else False
            p_ids, p_coords, p_ests = [], [], []
            any_data = False
            for pid, lat, lon, raw_ser in rain_grid_series:
                norm_s = {normalize_timestamp(ts): val for ts, val in raw_ser.items()}
                if norm_s:
                    any_data = True
                p_ids.append(str(pid))
                p_coords.append((float(lat), float(lon)))
                p_ests.append(HistoricalWaterEstimator.from_series(norm_s, {}))
            self._rain_point_ids = tuple(p_ids)
            self._rain_point_coords = tuple(p_coords)
            self._rain_point_estimators = tuple(p_ests)
            self._rain_has_data = any_data
            self._rain_empty_reason = "NO_SCENARIO_RAIN" if not any_data else None
            self.rain_age_hours: float | None = 0.0 if any_data else None
            self.rain_stale = False
            self._rain_estimator = p_ests[0] if p_ests else HistoricalWaterEstimator.from_series({}, {})
        elif rain_series is not None:
            self.rain_source = rain_source if rain_source is not None else "scenario"
            self.model_status = "SCENARIO"
            self._apply_rain_bias = bool(apply_rain_bias) if apply_rain_bias is not None else False
            normalized_series = {
                normalize_timestamp(ts): val for ts, val in rain_series.items()
            }
            self._rain_has_data = bool(normalized_series)
            self._rain_empty_reason = "NO_SCENARIO_RAIN" if not normalized_series else None
            self.rain_age_hours = 0.0 if normalized_series else None
            self.rain_stale = False
            self._rain_estimator = HistoricalWaterEstimator.from_series(normalized_series, {})
        else:
            resolved_rain_source = rain_source if rain_source is not None else "open-meteo"
            validate_rain_source("forecast", resolved_rain_source)
            self.rain_source = resolved_rain_source
            self.model_status = "UNCALIBRATED"
            self._apply_rain_bias = True if apply_rain_bias is None else bool(apply_rain_bias)
            is_grid_capture = False
            for rf_path in rain_forecasts:
                try:
                    rf_rec = read_json(rf_path)
                    if isinstance(rf_rec, dict) and rf_rec.get("product") == "forecast_grid":
                        is_grid_capture = True
                        break
                except (OSError, ValueError):
                    continue

            if is_grid_capture:
                grid_points, rain_metadata = select_rain_grid(
                    rain_forecasts, as_of, provider=resolved_rain_source
                )
                self.rain_age_hours = (
                    (as_of - _utc(rain_metadata["available_at"])).total_seconds() / 3600
                    if "available_at" in rain_metadata
                    else None
                )
                self.rain_stale = False
                if (
                    self.rain_age_hours is not None
                    and self.rain_age_limit is not None
                    and self.rain_age_hours > self.rain_age_limit
                ):
                    grid_points = []
                    rain_metadata["reason"] = "STALE_RAIN_FORECAST"
                    self.rain_stale = True
                if grid_points:
                    self._rain_point_ids = tuple(p[0] for p in grid_points)
                    self._rain_point_coords = tuple((p[1], p[2]) for p in grid_points)
                    self._rain_point_estimators = tuple(
                        HistoricalWaterEstimator.from_series(p[3], {}) for p in grid_points
                    )
                    self._rain_has_data = True
                    self._rain_empty_reason = None
                    self._rain_estimator = self._rain_point_estimators[0]
                else:
                    self._rain_has_data = False
                    self._rain_empty_reason = rain_metadata.get("reason")
                    self._rain_estimator = HistoricalWaterEstimator.from_series({}, {})
            else:
                rain, rain_metadata = select_rain(rain_forecasts, as_of, provider=resolved_rain_source)
                self.rain_age_hours = (
                    (as_of - _utc(rain_metadata["available_at"])).total_seconds() / 3600
                    if "available_at" in rain_metadata
                    else None
                )
                self.rain_stale = False
                if (
                    self.rain_age_hours is not None
                    and self.rain_age_limit is not None
                    and self.rain_age_hours > self.rain_age_limit
                ):
                    rain = {}
                    rain_metadata["reason"] = "STALE_RAIN_FORECAST"
                    self.rain_stale = True
                self._rain_has_data = bool(rain)
                self._rain_empty_reason = rain_metadata.get("reason")
                self._rain_estimator = HistoricalWaterEstimator.from_series(rain, {})

        self._point_cache: OrderedDict[datetime, _ForcingPoint] = OrderedDict()
        self._point_cache_maxsize = 8192
        self._b1_history_cache: OrderedDict[
            tuple[datetime, float, int], tuple[list[float], list[float | None]] | None
        ] = OrderedDict()
        self._b1_grid_history_cache: OrderedDict[
            tuple[datetime, float, int], tuple[np.ndarray, list[tuple[float | None, ...] | float | None]] | None
        ] = OrderedDict()
        self._lock = threading.RLock()

    @property
    def is_multipoint_rain(self) -> bool:
        return len(self._rain_point_estimators) > 1

    @property
    def rain_point_coords(self) -> tuple[tuple[float, float], ...]:
        return self._rain_point_coords

    @property
    def tide_bank(self) -> MultiStationTideBank | None:
        return self._tide_bank

    @property
    def fixed_tide_datums(self) -> frozenset[str] | None:
        """Return fixed tide datums if invariant across timestamps (harmonic mode)."""
        if self._tide_bank is not None or self._harmonic_model is not None:
            return self._harmonic_datums
        return None

    def _bulletin_for_day(self, target_day: date) -> _DayTideBulletin:
        cached = self._day_tide_cache.get(target_day)
        if cached is not None:
            return cached
        for issued_at in sorted(self._phu_an_editions, reverse=True):
            edition = self._phu_an_editions[issued_at]
            if not any(date.fromisoformat(row["reported_date_local"]) == target_day for row in edition):
                continue
            if len({row["source_sha256"] for row in edition}) != 1:
                raise ValueError("Conflicting tide bulletin revisions at the same issue time")
            tide_age = (self.as_of - issued_at).total_seconds() / 3600
            datums = frozenset(row["vertical_datum"] for row in edition)
            if self.tide_age_limit is not None and tide_age > self.tide_age_limit:
                result = _DayTideBulletin(
                    estimator=None,
                    tide_datums=datums,
                    tide_age_hours=tide_age,
                    reason="STALE_TIDE_BULLETIN",
                    stale=True,
                )
            else:
                _, tide = normalize_phu_an_events(edition, kind="forecast")
                result = _DayTideBulletin(
                    estimator=HistoricalWaterEstimator.from_series({}, tide),
                    tide_datums=datums,
                    tide_age_hours=tide_age,
                    reason=None,
                    stale=False,
                )
            self._day_tide_cache[target_day] = result
            return result
        empty = _DayTideBulletin(
            estimator=None,
            tide_datums=frozenset(),
            tide_age_hours=None,
            reason="NO_TIDE_BULLETIN_AS_OF",
            stale=False,
        )
        self._day_tide_cache[target_day] = empty
        return empty

    def forcing_history_steps(
        self,
        valid_at: datetime,
        *,
        warmup_hours: float = 3.0,
        step_minutes: int = 15,
    ) -> tuple[list[float], list[float | None]] | None:
        """Return sequential ``(step_rain_mm, step_tide_m)`` ending at ``valid_at`` for B1 storage."""
        cache_key = (valid_at, float(warmup_hours), int(step_minutes))
        with self._lock:
            if cache_key in self._b1_history_cache:
                self._b1_history_cache.move_to_end(cache_key)
                return self._b1_history_cache[cache_key]

        return self.forcing_history_steps_many(
            [valid_at], warmup_hours=warmup_hours, step_minutes=step_minutes
        )[valid_at]

    def forcing_history_steps_many(
        self,
        timestamps: Sequence[datetime],
        *,
        warmup_hours: float,
        step_minutes: int,
    ) -> dict[datetime, tuple[list[float], list[float | None]] | None]:
        """Evaluate each distinct warmup step once, including overlapping windows."""
        result = {}
        with self._lock:
            for ts in dict.fromkeys(timestamps):
                key = (ts, warmup_hours, step_minutes)
                if key in self._b1_history_cache:
                    result[ts] = self._b1_history_cache[key]
                    self._b1_history_cache.move_to_end(key)
        missing = [ts for ts in dict.fromkeys(timestamps) if ts not in result]
        if not missing:
            return result

        step_hours = step_minutes / 60.0
        step_count = max(1, round(warmup_hours / step_hours))
        delta = timedelta(minutes=step_minutes)
        if self._rain_has_data:
            windows = {
                ts: [ts - i * delta for i in reversed(range(step_count))]
                for ts in missing
            }
            steps = sorted({t for window in windows.values() for t in window})
            if self._harmonic_model is not None and self._harmonic_unavailable_reason is None:
                tides = dict(zip(steps, self._harmonic_model.predict(steps, as_of=self.as_of)))
            else:
                tides = {}
                for t in steps:
                    bulletin = self._bulletin_for_day(t.astimezone(LOCAL).date())
                    tides[t] = (bulletin.estimator.tide_at(t, self.max_tide_gap_hours)[0]
                                if bulletin.estimator is not None else None)
            rain = {}
            for t in steps:
                mm, _ = self._rain_estimator._rainfall(t, step_hours)
                if mm is not None and self._apply_rain_bias:
                    mm, _ = apply_bias_correction(
                        mm, self.rain_source, self.bias_cfg, duration_hours=step_hours
                    )
                rain[t] = mm
            for ts, window in windows.items():
                # Start dry for missing warmup history, but require rain at the target step.
                result[ts] = None if rain[ts] is None else (
                    [rain[t] or 0.0 for t in window], [tides[t] for t in window]
                )
        else:
            result.update(dict.fromkeys(missing))
        with self._lock:
            for ts in missing:
                self._b1_history_cache[ts, warmup_hours, step_minutes] = result[ts]
            while len(self._b1_history_cache) > self._point_cache_maxsize:
                self._b1_history_cache.popitem(last=False)
        return result

    def forcing_history_grid_steps(
        self,
        valid_at: datetime,
        *,
        warmup_hours: float = 3.0,
        step_minutes: int = 15,
    ) -> tuple[np.ndarray, list[tuple[float | None, ...] | float | None]] | None:
        """Return ``(rain_matrix [T, K], step_tides [T])`` for multi-point / multi-station B1."""
        cache_key = (valid_at, float(warmup_hours), int(step_minutes))
        with self._lock:
            if cache_key in self._b1_grid_history_cache:
                self._b1_grid_history_cache.move_to_end(cache_key)
                return self._b1_grid_history_cache[cache_key]
        return self.forcing_history_grid_steps_many(
            [valid_at], warmup_hours=warmup_hours, step_minutes=step_minutes
        )[valid_at]

    def forcing_history_grid_steps_many(
        self,
        timestamps: Sequence[datetime],
        *,
        warmup_hours: float,
        step_minutes: int,
    ) -> dict[datetime, tuple[np.ndarray, list[tuple[float | None, ...] | float | None]] | None]:
        result: dict[datetime, tuple[np.ndarray, list[tuple[float | None, ...] | float | None]] | None] = {}
        with self._lock:
            for ts in dict.fromkeys(timestamps):
                key = (ts, warmup_hours, step_minutes)
                if key in self._b1_grid_history_cache:
                    result[ts] = self._b1_grid_history_cache[key]
                    self._b1_grid_history_cache.move_to_end(key)
        missing = [ts for ts in dict.fromkeys(timestamps) if ts not in result]
        if not missing:
            return result

        step_hours = step_minutes / 60.0
        step_count = max(1, round(warmup_hours / step_hours))
        delta = timedelta(minutes=step_minutes)
        estimators = self._rain_point_estimators if self._rain_point_estimators else (self._rain_estimator,)
        k_rain = len(estimators)

        if self._rain_has_data:
            windows = {ts: [ts - i * delta for i in reversed(range(step_count))] for ts in missing}
            steps = sorted({t for window in windows.values() for t in window})
            if self._tide_bank is not None:
                tides_by_step: dict[datetime, tuple[float | None, ...] | float | None] = dict(
                    zip(steps, self._tide_bank.predict_matrix(steps, as_of=self.as_of))
                )
            elif self._harmonic_model is not None and self._harmonic_unavailable_reason is None:
                tides_by_step = dict(zip(steps, self._harmonic_model.predict(steps, as_of=self.as_of)))
            else:
                tides_by_step = {}
                for t in steps:
                    bulletin = self._bulletin_for_day(t.astimezone(LOCAL).date())
                    tides_by_step[t] = (
                        bulletin.estimator.tide_at(t, self.max_tide_gap_hours)[0]
                        if bulletin.estimator is not None
                        else None
                    )
            rain_by_step: dict[datetime, list[float | None]] = {}
            for t in steps:
                row_vals: list[float | None] = []
                for est in estimators:
                    mm, _ = est._rainfall(t, step_hours)
                    if mm is not None and self._apply_rain_bias:
                        mm, _ = apply_bias_correction(
                            mm, self.rain_source, self.bias_cfg, duration_hours=step_hours
                        )
                    row_vals.append(mm)
                rain_by_step[t] = row_vals
            for ts, window in windows.items():
                if all(v is None for v in rain_by_step[ts]):
                    result[ts] = None
                else:
                    mat = np.zeros((step_count, k_rain), dtype=np.float64)
                    for row_i, t in enumerate(window):
                        vals = rain_by_step[t]
                        for col_j, v in enumerate(vals):
                            mat[row_i, col_j] = float(v) if v is not None else 0.0
                    result[ts] = (mat, [tides_by_step[t] for t in window])
        else:
            result.update(dict.fromkeys(missing))

        with self._lock:
            for ts in missing:
                self._b1_grid_history_cache[ts, warmup_hours, step_minutes] = result[ts]
            while len(self._b1_grid_history_cache) > self._point_cache_maxsize:
                self._b1_grid_history_cache.popitem(last=False)
        return result

    def forcing_at(self, valid_at: datetime) -> _ForcingPoint:
        """Evaluate (and cache) rain + tide forcing at one UTC timestamp."""
        if valid_at < self.as_of:
            raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")
        with self._lock:
            cached = self._point_cache.get(valid_at)
            if cached is not None:
                self._point_cache.move_to_end(valid_at)
                return cached
        return self.forcing_for_many([valid_at])[0]

    def forcing_for_many(self, timestamps: Sequence[datetime]) -> list[_ForcingPoint]:
        """Evaluate rain + tide forcing across timestamps with batched UTide calls."""
        for ts in timestamps:
            if ts < self.as_of:
                raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")

        with self._lock:
            missing: list[datetime] = []
            seen_missing: set[datetime] = set()
            for ts in timestamps:
                if ts not in self._point_cache and ts not in seen_missing:
                    missing.append(ts)
                    seen_missing.add(ts)

            if missing:
                bank_matrix: list[tuple[float | None, ...]] | None = None
                harmonic_levels: list[float] | None = None
                if self._tide_bank is not None:
                    bank_matrix = self._tide_bank.predict_matrix(missing, as_of=self.as_of)
                elif self._harmonic_model is not None and self._harmonic_unavailable_reason is None:
                    harmonic_levels = self._harmonic_model.predict(missing, as_of=self.as_of)

                for idx, ts in enumerate(missing):
                    lead_hours = (ts - self.as_of).total_seconds() / 3600
                    within_horizon = 0.0 <= lead_hours <= self.max_lead_hours

                    rainfall_by_point: tuple[float | None, ...] | None = None
                    if self._rain_has_data:
                        if self.is_multipoint_rain:
                            pt_vals: list[float | None] = []
                            rain_method = "multipoint_idw"
                            for est in self._rain_point_estimators:
                                r_raw, r_meth = est.rainfall_at(ts, self.rain_window_hours)
                                if r_raw is not None and self._apply_rain_bias:
                                    r_val, _ = apply_bias_correction(
                                        r_raw,
                                        self.rain_source,
                                        self.bias_cfg,
                                        duration_hours=self.rain_window_hours,
                                    )
                                else:
                                    r_val = r_raw
                                pt_vals.append(r_val)
                                if r_raw is None:
                                    rain_method = r_meth
                            rainfall_by_point = tuple(pt_vals)
                            valid_pts = [v for v in pt_vals if v is not None]
                            rain_mm = (sum(valid_pts) / len(valid_pts)) if valid_pts else None
                        else:
                            raw_rain, rain_method = self._rain_estimator.rainfall_at(
                                ts, self.rain_window_hours
                            )
                            if self._apply_rain_bias:
                                rain_mm, _ = apply_bias_correction(
                                    raw_rain,
                                    self.rain_source,
                                    self.bias_cfg,
                                    duration_hours=self.rain_window_hours,
                                )
                            else:
                                rain_mm = raw_rain
                    else:
                        rain_mm = None
                        rain_method = self._rain_empty_reason or "NO_RAIN_CAPTURE_AS_OF"

                    tide_by_station: tuple[float | None, ...] | None = None
                    if self._tide_bank is not None:
                        assert bank_matrix is not None
                        tide_by_station = bank_matrix[idx]
                        default_spec = self._tide_bank.default_station
                        tide_method = str(default_spec.model.metadata["method"])
                        tide_datums = self._harmonic_datums
                        tide_age_hours = None
                        tide_level_m = tide_by_station[self._tide_bank._default_idx]
                        tide_reason = default_spec.unavailable_reason
                        tide_stale = False
                    elif self._harmonic_model is not None:
                        tide_method = str(self._harmonic_model.metadata["method"])
                        tide_datums = self._harmonic_datums
                        tide_age_hours = None
                        if self._harmonic_unavailable_reason is not None:
                            tide_level_m = None
                            tide_reason = self._harmonic_unavailable_reason
                        else:
                            assert harmonic_levels is not None
                            tide_level_m = harmonic_levels[idx]
                            tide_reason = None
                        tide_stale = False
                    else:
                        bulletin = self._bulletin_for_day(ts.astimezone(LOCAL).date())
                        tide_datums = bulletin.tide_datums
                        tide_age_hours = bulletin.tide_age_hours
                        tide_stale = bulletin.stale
                        if bulletin.estimator is None:
                            tide_level_m = None
                            tide_method = "unavailable"
                            tide_reason = bulletin.reason
                        else:
                            tide_level_m, tide_info = bulletin.estimator.tide_at(
                                ts, self.max_tide_gap_hours
                            )
                            tide_method = str(tide_info["method"])
                            if tide_method == "observed_extremum":
                                tide_method = "forecast_extremum"
                            tide_reason = tide_info.get("reason")

                    self._point_cache[ts] = _ForcingPoint(
                        valid_at=ts,
                        lead_hours=lead_hours,
                        within_horizon=within_horizon,
                        rainfall_mm=rain_mm,
                        rain_method=rain_method,
                        tide_level_m=tide_level_m,
                        tide_method=tide_method,
                        tide_reason=tide_reason,
                        tide_datums=tide_datums,
                        tide_age_hours=tide_age_hours,
                        stale=self.rain_stale or tide_stale,
                        rainfall_by_point=rainfall_by_point,
                        tide_by_station=tide_by_station,
                    )
                while len(self._point_cache) > self._point_cache_maxsize:
                    self._point_cache.popitem(last=False)

            return [self._point_cache[ts] for ts in timestamps]


class _CompiledEdgeStore:
    """Lazy per-edge spatial/parameter cache plus optional full-area vectorized index."""

    def __init__(
        self,
        *,
        config: dict[str, Any],
        roads: dict[str, Any],
        elevation_mode: str,
        mapping_cache_dir: Path | None,
    ) -> None:
        self.config = config
        self.roads = roads
        self.elevation_mode = elevation_mode
        self.allow_assumed = bool(config.get("allow_assumed_tide_datum", False))
        self.drainage_model: dict[str, Any] | None = config.get("drainage_model")
        self.compiled_drainage: tuple | None = _compile_drainage_params(self.drainage_model)
        self.mapping_cache_dir = mapping_cache_dir

        self.edge_index: dict[str, dict[str, Any]] = {
            edge["edge_id"]: edge for edge in roads["edges"]
        }
        self.edge_ids: tuple[str, ...] = tuple(self.edge_index.keys())
        self.graph_version: str = roads["graph_version"]

        unknown_edges = set(config.get("edge_overrides", {})) - self.edge_index.keys()
        if unknown_edges:
            raise ValueError(f"Unknown IDs in edge_overrides: {sorted(unknown_edges)}")

        # Pre-validate static overrides for all edges? Kept lightweight; exact validation
        # runs during piece compilation just like run_area().
        self._compiled_by_id: dict[str, _CompiledEdge] = {}
        self._lock = threading.RLock()
        self._grid_ready = False
        self._forward: Any = None
        self._polygon: Any = None
        self._zone_ids: list[str] = []
        self._cells: list[Any] = []
        self._tree: STRtree | None = None

        self._full_area_loaded = False
        self._vec_cache_datums: frozenset[str] | None = None
        self._vec_ready = False
        self._vec_edge_ids: tuple[str, ...] = ()
        self._vec_edge_tuples: tuple[tuple[int, int, int] | None, ...] = ()
        self._vec_valid_edge_idx: np.ndarray = np.empty(0, dtype=np.int64)
        self._vec_elev: np.ndarray = np.empty(0, dtype=np.float64)
        self._vec_offset: np.ndarray = np.empty(0, dtype=np.float64)
        self._vec_drain: np.ndarray = np.empty(0, dtype=np.float64)
        self._vec_runoff: np.ndarray = np.empty(0, dtype=np.float64)
        self._vec_basin: np.ndarray = np.empty(0, dtype=np.bool_)
        self._vec_mid_lat: np.ndarray = np.empty(0, dtype=np.float64)
        self._vec_mid_lon: np.ndarray = np.empty(0, dtype=np.float64)
        self._vec_tide_transfer_ids: tuple[str | None, ...] = ()
        self._vec_rain_weights_key: tuple[tuple[float, float], ...] | None = None
        self._vec_rain_weights: np.ndarray | None = None
        self._vec_tide_station_key: tuple[str, ...] | None = None
        self._vec_tide_station_idx: np.ndarray | None = None
        self._vec_multi_piece_edges: list[tuple[int, _CompiledEdge]] = []
        self._vec_static_no_data_indices: tuple[int, ...] = ()

    def _ensure_grid(self) -> None:
        if self._grid_ready:
            return
        forward = Transformer.from_crs(
            "EPSG:4326", self.config["projected_crs"], always_xy=True
        ).transform
        polygon = set_precision(transform(forward, shape(self.config["polygon"])), PRECISION_M)
        if polygon.is_empty or polygon.area == 0:
            raise ValueError("Area polygon collapses at mapping precision")
        xmin, ymin, xmax, ymax = polygon.bounds
        size, (ox, oy) = self.config["grid_size_m"], self.config["grid_origin_m"]
        x0, x1 = math.floor((xmin - ox) / size), math.floor((xmax - ox) / size)
        y0, y1 = math.floor((ymin - oy) / size), math.floor((ymax - oy) / size)
        max_cells = int(self.config.get("max_grid_cells") or 10000)
        if (x1 - x0 + 1) * (y1 - y0 + 1) > max_cells:
            raise ValueError(
                f"Grid exceeds {max_cells:,} cells; increase grid_size_m, set max_grid_cells, or reduce the area"
            )
        zone_ids: list[str] = []
        cells: list[Any] = []
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                cell = box(ox + x * size, oy + y * size, ox + (x + 1) * size, oy + (y + 1) * size)
                clipped = cell.intersection(polygon)
                if clipped.is_empty or clipped.area == 0:
                    continue
                zone_ids.append(f"z_{x}_{y}")
                cells.append(clipped)
        self._forward = forward
        self._polygon = polygon
        self._zone_ids = zone_ids
        self._cells = cells
        self._tree = STRtree(cells)
        self._grid_ready = True

    def _compile_edge_from_parts(
        self,
        edge: dict[str, Any],
        parts: Sequence[_PieceGeometry],
        lengths: Mapping[str, float],
    ) -> _CompiledEdge:
        compiled_pieces: list[_CompiledPiece] = []
        datum = edge["vertical_datum"]
        elev_source = edge["elevation_source"]
        mid_ll = _edge_midpoint_lonlat(edge)
        subregions = match_subregion_overrides(self.config, lon=mid_ll[0], lat=mid_ll[1]) if mid_ll else []
        for part in parts:
            params, _ = effective_parameters(
                self.config, edge, part.zone_id, self.elevation_mode, subregion_matches=subregions
            )
            check_datum = (
                self.elevation_mode == "provided"
                and params["basin_connected"] is True
                and elev_source in ("estimated", "measured")
            )
            missing_params = tuple(
                f"MISSING_{name.upper()}" for name, value in params.items() if value is None
            )
            compiled_pieces.append(
                _CompiledPiece(
                    edge_piece_id=part.edge_piece_id,
                    zone_id=part.zone_id,
                    length_m=float(part.length_m),
                    road_elevation_m=params["road_elevation_m"],
                    basin_connected=params["basin_connected"],
                    drainage_capacity_mm_h=params["drainage_capacity_mm_h"],
                    tide_to_road_offset_m=params["tide_to_road_offset_m"],
                    runoff_accumulation_ratio=float(params["runoff_accumulation_ratio"]),
                    check_datum=check_datum,
                    edge_vertical_datum=datum,
                    missing_param_reasons=missing_params,
                    local_tide_transfer_id=params.get("local_tide_transfer_id"),
                )
            )
        outside_area = lengths["outside_length_m"] > LENGTH_TOLERANCE_M or not compiled_pieces
        return _CompiledEdge(
            edge_id=edge["edge_id"],
            name=edge.get("name"),
            road_elevation_m=edge["road_elevation_m"] if self.elevation_mode == "provided" else None,
            elevation_source=elev_source if self.elevation_mode == "provided" else "assumed",
            elevation_dataset=edge.get("elevation_dataset") if self.elevation_mode == "provided" else None,
            vertical_datum=datum if self.elevation_mode == "provided" else "scenario_assumed_datum",
            elevation_reason=edge.get("elevation_reason") if self.elevation_mode == "provided" else None,
            total_length_m=float(lengths["total_length_m"]),
            inside_length_m=float(lengths["inside_length_m"]),
            outside_length_m=float(lengths["outside_length_m"]),
            outside_area=outside_area,
            pieces=tuple(compiled_pieces),
            edge_piece_ids=tuple(p.edge_piece_id for p in compiled_pieces),
            elevation_uncertainty_m=(
                float(edge["elevation_uncertainty_m"])
                if self.elevation_mode == "provided" and edge.get("elevation_uncertainty_m") is not None
                else None
            ),
            mid_lat=mid_ll[1] if mid_ll is not None else None,
            mid_lon=mid_ll[0] if mid_ll is not None else None,
        )

    def get_compiled_edge(self, edge_id: str) -> _CompiledEdge:
        compiled = self._compiled_by_id.get(edge_id)
        if compiled is not None:
            return compiled
        with self._lock:
            compiled = self._compiled_by_id.get(edge_id)
            if compiled is not None:
                return compiled
            edge = self.edge_index.get(edge_id)
            if edge is None:
                raise KeyError(f"Unknown edge_id in graph: {edge_id}")
            self._ensure_grid()
            assert self._tree is not None
            projected = set_precision(transform(self._forward, shape(edge["geometry"])), PRECISION_M)
            if projected.is_empty or projected.length == 0:
                raise ValueError(f"Road collapses at mapping precision: {edge['edge_id']}")
            inside = unary_union(list(line_parts(projected.intersection(self._polygon))))
            remaining, total = inside, 0.0
            parts: list[_PieceGeometry] = []
            for cell_index in sorted(self._tree.query(inside, predicate="intersects")):
                hit = remaining.intersection(self._cells[cell_index])
                geoms = sorted(line_parts(hit), key=lambda part: part.normalize().wkb_hex)
                for geom in geoms:
                    total += geom.length
                    parts.append(
                        _PieceGeometry(
                            edge_piece_id=f"p_{len(parts):07d}",
                            zone_id=self._zone_ids[cell_index],
                            length_m=float(geom.length),
                        )
                    )
                remaining = remaining.difference(self._cells[cell_index])
            if abs(total - inside.length) > LENGTH_TOLERANCE_M:
                raise ValueError(f"Overlay did not conserve length for {edge['edge_id']}")
            lengths = {
                "total_length_m": float(projected.length),
                "inside_length_m": float(total),
                "outside_length_m": max(0.0, float(projected.length) - float(total)),
            }
            compiled = self._compile_edge_from_parts(edge, parts, lengths)
            self._compiled_by_id[edge_id] = compiled
            return compiled

    def ensure_full_area_compiled(self) -> None:
        """Load compact or cached area mapping (or build once) and compile all graph edges."""
        if self._full_area_loaded:
            return
        with self._lock:
            if self._full_area_loaded:
                return
            compact = load_compact_area_mapping(self.config, self.roads, self.mapping_cache_dir)
            if compact is not None:
                unknown_zones = set(self.config.get("zone_overrides", {})) - set(compact["zone_ids"])
                if unknown_zones:
                    raise ValueError(f"Unknown IDs in zone_overrides: {sorted(unknown_zones)}")
                parts_by_edge: dict[str, list[_PieceGeometry]] = {}
                for parent_id, piece_id, zone_id, length_m in compact["pieces"]:
                    parts_by_edge.setdefault(parent_id, []).append(
                        _PieceGeometry(
                            edge_piece_id=piece_id,
                            zone_id=zone_id,
                            length_m=float(length_m),
                        )
                    )
                edge_lengths = compact["edge_lengths"]
            else:
                mapping = build_area_mapping(
                    self.config,
                    self.roads,
                    cache_dir=self.mapping_cache_dir,
                    trusted_roads=True,
                )
                unknown_zones = set(self.config.get("zone_overrides", {})) - {
                    z["zone_id"] for z in mapping["zones"]
                }
                if unknown_zones:
                    raise ValueError(f"Unknown IDs in zone_overrides: {sorted(unknown_zones)}")
                parts_by_edge = {}
                for piece in mapping["pieces"]:
                    parts_by_edge.setdefault(piece["parent_edge_id"], []).append(
                        _PieceGeometry(
                            edge_piece_id=piece["edge_piece_id"],
                            zone_id=piece["zone_id"],
                            length_m=float(piece["length_m"]),
                        )
                    )
                edge_lengths = mapping["edge_lengths"]
            for edge_id, edge in self.edge_index.items():
                if edge_id in self._compiled_by_id:
                    continue
                self._compiled_by_id[edge_id] = self._compile_edge_from_parts(
                    edge, parts_by_edge.get(edge_id, ()), edge_lengths[edge_id]
                )
            self._full_area_loaded = True

    def _prepare_vectorized(self, tide_datums: frozenset[str]) -> None:
        self.ensure_full_area_compiled()
        if self._vec_ready and self._vec_cache_datums == tide_datums:
            return
        valid_indices: list[int] = []
        elev_list: list[float] = []
        offset_list: list[float] = []
        drain_list: list[float] = []
        runoff_list: list[float] = []
        basin_list: list[bool] = []
        mid_lat_list: list[float] = []
        mid_lon_list: list[float] = []
        transfer_id_list: list[str | None] = []
        multi_piece: list[tuple[int, _CompiledEdge]] = []
        no_data_indices: list[int] = []

        for idx, edge_id in enumerate(self.edge_ids):
            compiled = self._compiled_by_id[edge_id]
            if compiled.outside_area:
                no_data_indices.append(idx)
                continue
            # Evaluate static eligibility of every piece for this tide_datums set.
            piece_keys: list[tuple[float, bool, float, float, float, str | None]] = []
            has_static_failure = False
            for piece in compiled.pieces:
                if piece.missing_param_reasons:
                    has_static_failure = True
                    break
                needs_alignment = piece.check_datum and (
                    piece.edge_vertical_datum == "unknown"
                    or tide_datums != {piece.edge_vertical_datum}
                )
                if (
                    self.elevation_mode == "provided"
                    and piece.basin_connected
                    and piece.edge_vertical_datum == "unknown"
                ):
                    has_static_failure = True
                    break
                if needs_alignment and not self.allow_assumed:
                    has_static_failure = True
                    break
                effective_offset = (
                    0.0
                    if (piece.check_datum and not needs_alignment)
                    else float(piece.tide_to_road_offset_m)  # type: ignore[arg-type]
                )
                piece_keys.append(
                    (
                        float(piece.road_elevation_m),  # type: ignore[arg-type]
                        bool(piece.basin_connected),
                        float(piece.drainage_capacity_mm_h),  # type: ignore[arg-type]
                        effective_offset,
                        piece.runoff_accumulation_ratio,
                        piece.local_tide_transfer_id,
                    )
                )
            if has_static_failure:
                no_data_indices.append(idx)
                continue
            unique_keys = set(piece_keys)
            if len(unique_keys) == 1:
                elev, basin, drain, offset, runoff, transfer_id = next(iter(unique_keys))
                valid_indices.append(idx)
                elev_list.append(elev)
                basin_list.append(basin)
                drain_list.append(drain)
                offset_list.append(offset)
                runoff_list.append(runoff)
                mid_lat_list.append(compiled.mid_lat if compiled.mid_lat is not None else math.nan)
                mid_lon_list.append(compiled.mid_lon if compiled.mid_lon is not None else math.nan)
                transfer_id_list.append(transfer_id)
            else:
                multi_piece.append((idx, compiled))

        self._vec_edge_ids = self.edge_ids
        parsed_tuples: list[tuple[int, int, int] | None] = []
        for edge_id in self.edge_ids:
            try:
                parsed_tuples.append(_edge_id_to_tuple(edge_id))
            except ValueError:
                parsed_tuples.append(None)
        self._vec_edge_tuples = tuple(parsed_tuples)
        self._vec_valid_edge_idx = np.asarray(valid_indices, dtype=np.int64)
        self._vec_elev = np.asarray(elev_list, dtype=np.float64)
        self._vec_offset = np.asarray(offset_list, dtype=np.float64)
        self._vec_drain = np.asarray(drain_list, dtype=np.float64)
        self._vec_runoff = np.asarray(runoff_list, dtype=np.float64)
        self._vec_basin = np.asarray(basin_list, dtype=np.bool_)
        self._vec_mid_lat = np.asarray(mid_lat_list, dtype=np.float64)
        self._vec_mid_lon = np.asarray(mid_lon_list, dtype=np.float64)
        self._vec_tide_transfer_ids = tuple(transfer_id_list)
        self._vec_rain_weights_key = None
        self._vec_rain_weights = None
        self._vec_tide_station_key = None
        self._vec_tide_station_idx = None
        self._vec_multi_piece_edges = multi_piece
        self._vec_static_no_data_indices = tuple(no_data_indices)
        self._vec_cache_datums = tide_datums
        self._vec_ready = True

    def _get_rain_weights(self, rain_point_coords: Sequence[tuple[float, float]]) -> np.ndarray:
        key = tuple((float(p[0]), float(p[1])) for p in rain_point_coords)
        if self._vec_rain_weights is not None and self._vec_rain_weights_key == key:
            return self._vec_rain_weights
        weights = compute_idw_weights(self._vec_mid_lat, self._vec_mid_lon, key)
        if weights.size > 0 and key:
            bad_rows = ~np.all(np.isfinite(weights), axis=1)
            if np.any(bad_rows):
                weights = weights.copy()
                weights[bad_rows] = 1.0 / float(len(key))
        self._vec_rain_weights_key = key
        self._vec_rain_weights = weights
        return weights

    def _get_tide_station_indices(self, tide_bank: MultiStationTideBank) -> np.ndarray:
        key = tide_bank.station_ids
        if self._vec_tide_station_idx is not None and self._vec_tide_station_key == key:
            return self._vec_tide_station_idx
        indices = tide_bank.station_indices_for_edges(
            self._vec_tide_transfer_ids, self._vec_mid_lat, self._vec_mid_lon
        )
        self._vec_tide_station_key = key
        self._vec_tide_station_idx = indices
        return indices

    def evaluate_all_depths_vectorized(
        self,
        forcing: _ForcingPoint,
        rain_window_hours: float,
        *,
        hydrology_mode: str = "b0",
        b1_steps: tuple[list[float], list[float | None]] | None = None,
        b1_grid_steps: tuple[np.ndarray, list[tuple[float | None, ...] | float | None]] | None = None,
        b1_step_hours: float = 0.25,
        b1_recession_scale: float = 1.0,
        subset_indices: np.ndarray | None = None,
        rain_point_coords: Sequence[tuple[float, float]] | None = None,
        tide_bank: MultiStationTideBank | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return ``(depths_m, valid_mask)`` aligned with ``self.edge_ids`` in < 1 ms.

        When ``subset_indices`` is provided (e.g. edges inside a 5 km flood-map radius),
        only those edges are evaluated so runtime scales with the visible window rather
        than the total city-wide graph size.
        """
        self._prepare_vectorized(forcing.tide_datums)
        total_edges = len(self._vec_edge_ids)
        depths = np.full(total_edges, np.nan, dtype=np.float64)
        valid_mask = np.zeros(total_edges, dtype=np.bool_)

        if not forcing.within_horizon or forcing.rainfall_mm is None:
            return depths, valid_mask

        subset_set: set[int] | None = None
        if subset_indices is not None:
            sub_arr = np.asarray(subset_indices, dtype=np.int64)
            if len(sub_arr) == 0:
                return depths, valid_mask
            in_sub = np.zeros(total_edges, dtype=np.bool_)
            in_sub[sub_arr] = True
            vec_sel = in_sub[self._vec_valid_edge_idx]
            edge_idx = self._vec_valid_edge_idx[vec_sel]
            vec_elev = self._vec_elev[vec_sel]
            vec_offset = self._vec_offset[vec_sel]
            vec_drain = self._vec_drain[vec_sel]
            vec_runoff = self._vec_runoff[vec_sel]
            vec_basin = self._vec_basin[vec_sel]
            subset_set = set(int(i) for i in sub_arr)
        else:
            vec_sel = None
            edge_idx = self._vec_valid_edge_idx
            vec_elev = self._vec_elev
            vec_offset = self._vec_offset
            vec_drain = self._vec_drain
            vec_runoff = self._vec_runoff
            vec_basin = self._vec_basin

        use_multi_rain = bool(
            forcing.rainfall_by_point is not None
            and len(forcing.rainfall_by_point) > 1
            and rain_point_coords is not None
            and len(rain_point_coords) == len(forcing.rainfall_by_point)
        )
        use_multi_tide = bool(
            forcing.tide_by_station is not None
            and tide_bank is not None
            and len(forcing.tide_by_station) > 1
        )

        n_vec = len(edge_idx)
        if n_vec > 0:
            rain_weights: np.ndarray | None = None
            if use_multi_rain:
                assert rain_point_coords is not None
                full_w = self._get_rain_weights(rain_point_coords)
                rain_weights = full_w[vec_sel] if vec_sel is not None else full_w

            station_idx: np.ndarray | None = None
            if use_multi_tide:
                assert tide_bank is not None
                full_s = self._get_tide_station_indices(tide_bank)
                station_idx = full_s[vec_sel] if vec_sel is not None else full_s

            if hydrology_mode == "b1_stateful" and (b1_grid_steps is not None or b1_steps is not None):
                storage = np.zeros(n_vec, dtype=np.float64)
                has_storage = False
                if (use_multi_rain or use_multi_tide) and b1_grid_steps is not None:
                    rain_mat, step_tides_grid = b1_grid_steps
                    for row_i in range(rain_mat.shape[0]):
                        r_row = rain_mat[row_i]
                        if not has_storage and not np.any(r_row > 0.0):
                            continue
                        if rain_weights is not None:
                            r_edge: float | np.ndarray = rain_weights @ r_row
                        else:
                            r_edge = float(r_row[0])
                        t_entry = step_tides_grid[row_i]
                        if isinstance(t_entry, tuple) and station_idx is not None:
                            t_vals = np.asarray(
                                [np.nan if v is None else float(v) for v in t_entry], dtype=np.float64
                            )
                            t_edge: float | np.ndarray | None = t_vals[station_idx]
                        elif isinstance(t_entry, tuple):
                            t_edge = t_entry[0]
                        else:
                            t_edge = t_entry
                        eff_c = self._effective_drainage_vectorized(
                            tide_level_m=t_edge,
                            rainfall_mm=r_edge,
                            duration_hours=b1_step_hours,
                            base=vec_drain,
                            elev=vec_elev,
                            offset=vec_offset,
                            basin=vec_basin,
                        )
                        net_mm = r_edge - eff_c * b1_step_hours
                        if b1_recession_scale != 1.0:
                            net_mm = np.where(net_mm < 0.0, net_mm * b1_recession_scale, net_mm)
                        storage += net_mm * vec_runoff / 1000.0
                        np.maximum(storage, 0.0, out=storage)
                        has_storage = bool(np.any(storage > 0.0))
                elif b1_steps is not None:
                    step_rains, step_tides = b1_steps
                    for r_mm, t_m in zip(step_rains, step_tides):
                        if not has_storage and r_mm == 0.0:
                            continue
                        eff_c = self._effective_drainage_vectorized(
                            tide_level_m=t_m,
                            rainfall_mm=r_mm,
                            duration_hours=b1_step_hours,
                            base=vec_drain,
                            elev=vec_elev,
                            offset=vec_offset,
                            basin=vec_basin,
                        )
                        net_mm = r_mm - eff_c * b1_step_hours
                        if b1_recession_scale != 1.0:
                            net_mm = np.where(net_mm < 0.0, net_mm * b1_recession_scale, net_mm)
                        storage += net_mm * vec_runoff / 1000.0
                        np.maximum(storage, 0.0, out=storage)
                        has_storage = bool(np.any(storage > 0.0))
                rain_ponding = storage
            else:
                if rain_weights is not None and forcing.rainfall_by_point is not None:
                    valid_pts = np.asarray([v is not None for v in forcing.rainfall_by_point], dtype=bool)
                    r_vec = np.asarray(
                        [0.0 if v is None else float(v) for v in forcing.rainfall_by_point], dtype=np.float64
                    )
                    if np.all(valid_pts):
                        r_cur: float | np.ndarray = rain_weights @ r_vec
                    elif np.any(valid_pts):
                        w_masked = np.where(valid_pts[None, :], rain_weights, 0.0)
                        w_sums = w_masked.sum(axis=1, keepdims=True)
                        w_norm = np.divide(w_masked, w_sums, out=np.zeros_like(w_masked), where=w_sums > 0.0)
                        r_cur = w_norm @ r_vec
                    else:
                        r_cur = np.full(rain_weights.shape[0], np.nan, dtype=np.float64)
                else:
                    r_cur = float(forcing.rainfall_mm)
                if station_idx is not None and forcing.tide_by_station is not None:
                    t_arr = np.asarray(
                        [np.nan if v is None else float(v) for v in forcing.tide_by_station], dtype=np.float64
                    )
                    t_cur: float | np.ndarray | None = t_arr[station_idx]
                else:
                    t_cur = forcing.tide_level_m
                eff_drain = self._effective_drainage_vectorized(
                    tide_level_m=t_cur,
                    rainfall_mm=r_cur,
                    duration_hours=rain_window_hours,
                    base=vec_drain,
                    elev=vec_elev,
                    offset=vec_offset,
                    basin=vec_basin,
                )
                rain_ponding = (
                    np.maximum(0.0, r_cur - eff_drain * rain_window_hours) * vec_runoff / 1000.0
                )

            if station_idx is not None and forcing.tide_by_station is not None:
                t_arr = np.asarray(
                    [np.nan if v is None else float(v) for v in forcing.tide_by_station], dtype=np.float64
                )
                edge_tide = t_arr[station_idx]
                has_tide = np.isfinite(edge_tide)
                tidal = np.where(
                    vec_basin & has_tide,
                    np.maximum(0.0, (np.where(has_tide, edge_tide, 0.0) + vec_offset) - vec_elev),
                    0.0,
                )
                edge_ok = (~vec_basin) | has_tide
                if np.all(edge_ok):
                    depths[edge_idx] = tidal + rain_ponding
                    valid_mask[edge_idx] = True
                else:
                    ok_idx = edge_idx[edge_ok]
                    depths[ok_idx] = tidal[edge_ok] + rain_ponding[edge_ok]
                    valid_mask[ok_idx] = True
            elif forcing.tide_level_m is not None:
                tidal = np.where(
                    vec_basin,
                    np.maximum(0.0, (forcing.tide_level_m + vec_offset) - vec_elev),
                    0.0,
                )
                depths[edge_idx] = tidal + rain_ponding
                valid_mask[edge_idx] = True
            else:
                disconnected = ~vec_basin
                if np.any(disconnected):
                    idx_disc = edge_idx[disconnected]
                    depths[idx_disc] = rain_ponding[disconnected]
                    valid_mask[idx_disc] = True

        for idx, compiled in self._vec_multi_piece_edges:
            if subset_set is not None and idx not in subset_set:
                continue
            evaluated = evaluate_compiled_edge(
                compiled=compiled,
                forcing=forcing,
                rain_window_hours=rain_window_hours,
                elevation_mode=self.elevation_mode,
                allow_assumed=self.allow_assumed,
                drainage_model=self.drainage_model,
                hydrology_mode=hydrology_mode,
                b1_steps=b1_steps,
                b1_grid_steps=b1_grid_steps,
                b1_step_hours=b1_step_hours,
                b1_recession_scale=b1_recession_scale,
                _compiled_drainage=self.compiled_drainage,
                rain_point_coords=rain_point_coords,
                tide_bank=tide_bank,
            )
            if evaluated["h_water_m"] is not None:
                depths[idx] = evaluated["h_water_m"]
                valid_mask[idx] = True

        return depths, valid_mask

    def _effective_drainage_vectorized(
        self,
        *,
        tide_level_m: float | np.ndarray | None,
        rainfall_mm: float | np.ndarray,
        duration_hours: float,
        base: np.ndarray | None = None,
        elev: np.ndarray | None = None,
        offset: np.ndarray | None = None,
        basin: np.ndarray | None = None,
    ) -> np.ndarray:
        """Vectorized equivalent of ``effective_drainage_capacity_mm_h`` (scalar or array forcing)."""
        dm_params = self.compiled_drainage
        vec_base = self._vec_drain if base is None else base
        if dm_params is None:
            return vec_base
        vec_elev = self._vec_elev if elev is None else elev
        vec_offset = self._vec_offset if offset is None else offset
        vec_basin = self._vec_basin if basin is None else basin

        (
            heavy_lo,
            heavy_hi,
            heavy_span,
            heavy_cap_scalar,
            tide_choke,
            tide_block,
            tide_span,
            high_max,
            high_min,
            smooth_transition,
            has_fb,
            max_fb,
            full_fb,
            fb_span,
        ) = dm_params

        # Low-tide / disconnected rain-saturation curve (supports scalar or per-edge rain array)
        if isinstance(rainfall_mm, np.ndarray):
            intensity = rainfall_mm / float(duration_hours)
            capped = np.minimum(vec_base, heavy_cap_scalar)
            if heavy_span == 0.0:
                low_tide_eff = np.where(intensity <= heavy_lo, vec_base, capped)
            else:
                frac = np.clip((intensity - heavy_lo) / heavy_span, 0.0, 1.0)
                low_tide_eff = vec_base - frac * (vec_base - capped)
        else:
            intensity_mm_h = float(rainfall_mm) / float(duration_hours)
            if intensity_mm_h <= heavy_lo:
                low_tide_eff = vec_base
            elif intensity_mm_h >= heavy_hi or heavy_span == 0.0:
                low_tide_eff = np.minimum(vec_base, heavy_cap_scalar)
            else:
                frac = (intensity_mm_h - heavy_lo) / heavy_span
                capped = np.minimum(vec_base, heavy_cap_scalar)
                low_tide_eff = vec_base - frac * (vec_base - capped)

        if isinstance(tide_level_m, np.ndarray):
            valid_t = np.isfinite(tide_level_m)
            t_safe = np.where(valid_t, tide_level_m, -1e9)
            is_choked = valid_t & (t_safe > tide_choke)
            if not np.any(is_choked):
                return low_tide_eff
            if tide_span == 0.0:
                choked = np.minimum(low_tide_eff, high_min)
            elif smooth_transition:
                t_frac = np.clip((t_safe - tide_choke) / tide_span, 0.0, 1.0)
                smooth = t_frac * t_frac * (3.0 - 2.0 * t_frac)
                min_cap = np.minimum(low_tide_eff, high_min)
                choked = low_tide_eff - smooth * (low_tide_eff - min_cap)
            else:
                t_frac = np.clip((t_safe - tide_choke) / tide_span, 0.0, 1.0)
                tide_cap = high_max - t_frac * (high_max - high_min)
                choked = np.minimum(low_tide_eff, tide_cap)
            if has_fb:
                freeboard = vec_elev - (t_safe + vec_offset)
                if fb_span == 0.0:
                    choke_weight = np.where(freeboard <= full_fb, 1.0, 0.0)
                else:
                    choke_weight = np.clip((max_fb - freeboard) / fb_span, 0.0, 1.0)
                tide_eff = low_tide_eff - choke_weight * (low_tide_eff - choked)
            else:
                tide_eff = choked
            return np.where(vec_basin & is_choked, tide_eff, low_tide_eff)

        if tide_level_m is not None and tide_level_m > tide_choke:
            if tide_level_m >= tide_block or tide_span == 0.0:
                choked = np.minimum(low_tide_eff, high_min)
            elif smooth_transition:
                t_frac = (tide_level_m - tide_choke) / tide_span
                smooth = t_frac * t_frac * (3.0 - 2.0 * t_frac)
                min_cap = np.minimum(low_tide_eff, high_min)
                choked = low_tide_eff - smooth * (low_tide_eff - min_cap)
            else:
                t_frac = (tide_level_m - tide_choke) / tide_span
                tide_cap = high_max - t_frac * (high_max - high_min)
                choked = np.minimum(low_tide_eff, tide_cap)
            if has_fb:
                freeboard = vec_elev - (float(tide_level_m) + vec_offset)
                if fb_span == 0.0:
                    choke_weight = np.where(freeboard <= full_fb, 1.0, 0.0)
                else:
                    choke_weight = np.clip((max_fb - freeboard) / fb_span, 0.0, 1.0)
                tide_eff = low_tide_eff - choke_weight * (low_tide_eff - choked)
            else:
                tide_eff = choked
            return np.where(vec_basin, tide_eff, low_tide_eff)
        return low_tide_eff


def evaluate_compiled_edge(
    *,
    compiled: _CompiledEdge,
    forcing: _ForcingPoint,
    rain_window_hours: float,
    elevation_mode: str,
    allow_assumed: bool,
    drainage_model: dict[str, Any] | None = None,
    hydrology_mode: str = "b0",
    b1_steps: tuple[list[float], list[float | None]] | None = None,
    b1_grid_steps: tuple[np.ndarray, list[tuple[float | None, ...] | float | None]] | None = None,
    b1_step_hours: float = 0.25,
    b1_recession_scale: float = 1.0,
    _compiled_drainage: tuple | None = None,
    rain_point_coords: Sequence[tuple[float, float]] | None = None,
    tide_bank: MultiStationTideBank | None = None,
) -> dict[str, Any]:
    """Evaluate one compiled edge at one forcing point with exact M5 parity."""
    known_parts: list[tuple[float, float, float, str, float, float | None, str | None]] = []
    reasons: set[str] = set()
    any_datum_assumed = False

    # Compute edge-specific IDW rainfall when multi-point forcing is present
    use_multi_rain = bool(
        forcing.rainfall_by_point is not None
        and len(forcing.rainfall_by_point) > 1
        and rain_point_coords is not None
        and len(rain_point_coords) == len(forcing.rainfall_by_point)
    )
    edge_rain_weights: np.ndarray | None = None
    edge_rainfall_mm: float | None = forcing.rainfall_mm
    if use_multi_rain and forcing.rainfall_by_point is not None and rain_point_coords is not None:
        if compiled.mid_lat is not None and compiled.mid_lon is not None:
            edge_rain_weights = compute_idw_weights(
                np.asarray([compiled.mid_lat], dtype=np.float64),
                np.asarray([compiled.mid_lon], dtype=np.float64),
                rain_point_coords,
            )[0]
        else:
            edge_rain_weights = np.full(
                len(rain_point_coords), 1.0 / len(rain_point_coords), dtype=np.float32
            )
        r_vec = np.asarray(
            [0.0 if v is None else float(v) for v in forcing.rainfall_by_point], dtype=np.float64
        )
        edge_rainfall_mm = float(edge_rain_weights @ r_vec) if forcing.rainfall_mm is not None else None

    use_multi_tide = bool(
        forcing.tide_by_station is not None
        and tide_bank is not None
        and len(forcing.tide_by_station) > 1
    )

    for piece in compiled.pieces:
        needs_alignment = piece.check_datum and (
            piece.edge_vertical_datum == "unknown"
            or forcing.tide_datums != {piece.edge_vertical_datum}
        )
        effective_offset = (
            0.0 if (piece.check_datum and not needs_alignment) else piece.tide_to_road_offset_m
        )
        datum_assumed = bool(needs_alignment and allow_assumed)
        if datum_assumed:
            any_datum_assumed = True

        missing = list(piece.missing_param_reasons)
        if (
            elevation_mode == "provided"
            and piece.basin_connected
            and piece.edge_vertical_datum == "unknown"
        ):
            missing.append("UNKNOWN_ROAD_VERTICAL_DATUM")
        elif needs_alignment and not datum_assumed:
            missing.append("UNVERIFIED_TIDE_DATUM")
        if not forcing.within_horizon:
            missing.append("FORECAST_HORIZON_EXCEEDED")

        if missing:
            reasons.update(missing)
            continue

        # Resolve piece-specific tide station when multi-station tide bank is active
        piece_station_idx: int | None = None
        piece_station_id: str | None = None
        piece_tide_m: float | None = forcing.tide_level_m
        if use_multi_tide and tide_bank is not None and forcing.tide_by_station is not None:
            piece_station_idx = tide_bank.resolve_station_index(
                explicit_id=piece.local_tide_transfer_id,
                lat=compiled.mid_lat,
                lon=compiled.mid_lon,
            )
            piece_station_id = tide_bank.station_ids[piece_station_idx]
            piece_tide_m = forcing.tide_by_station[piece_station_idx]

        if hydrology_mode == "b1_stateful" and (b1_grid_steps is not None or b1_steps is not None):
            piece_reasons: list[str] = []
            if piece.basin_connected and piece_tide_m is None:
                piece_reasons.append("MISSING_TIDE")
                if forcing.tide_reason:
                    piece_reasons.append(forcing.tide_reason)
            if edge_rainfall_mm is None:
                piece_reasons.append("MISSING_RAIN")
                piece_reasons.append(forcing.rain_method)
            if piece_reasons:
                reasons.update(piece_reasons)
                continue
            tidal_m = (
                max(0.0, float(piece_tide_m) + float(effective_offset) - float(piece.road_elevation_m))  # type: ignore[arg-type]
                if piece.basin_connected
                else 0.0
            )
            if (use_multi_rain or use_multi_tide) and b1_grid_steps is not None:
                rain_mat, step_tides_grid = b1_grid_steps
                if edge_rain_weights is not None:
                    step_rains = [float(v) for v in (rain_mat @ edge_rain_weights)]
                else:
                    step_rains = [float(rain_mat[i, 0]) for i in range(rain_mat.shape[0])]
                step_tides: list[float | None] = []
                for t_entry in step_tides_grid:
                    if isinstance(t_entry, tuple):
                        idx = piece_station_idx if piece_station_idx is not None else 0
                        step_tides.append(t_entry[idx])
                    else:
                        step_tides.append(t_entry)
            else:
                assert b1_steps is not None
                step_rains, step_tides = b1_steps
            storage_hist = simulate_ponding_state(
                step_rain_mm=step_rains,
                step_tide_m=step_tides,
                step_hours=b1_step_hours,
                road_elevation_m=float(piece.road_elevation_m),  # type: ignore[arg-type]
                drainage_capacity_mm_h=float(piece.drainage_capacity_mm_h),  # type: ignore[arg-type]
                basin_connected=bool(piece.basin_connected),
                tide_to_road_offset_m=float(effective_offset),  # type: ignore[arg-type]
                runoff_accumulation_ratio=piece.runoff_accumulation_ratio,
                drainage_model=drainage_model,
                recession_scale=b1_recession_scale,
                _validated=True,
                _compiled_drainage=_compiled_drainage,
            )
            ponding_m = storage_hist[-1] if storage_hist else 0.0
            known_parts.append(
                (
                    tidal_m + ponding_m,
                    tidal_m,
                    ponding_m,
                    piece.zone_id,
                    piece.length_m,
                    piece_tide_m,
                    piece_station_id,
                )
            )
            continue

        result = calculate_h_water(
            road_elevation_m=float(piece.road_elevation_m),  # type: ignore[arg-type]
            tide_level_m=piece_tide_m,
            rainfall_mm=edge_rainfall_mm,
            duration_hours=rain_window_hours,
            drainage_capacity_mm_h=float(piece.drainage_capacity_mm_h),  # type: ignore[arg-type]
            basin_connected=bool(piece.basin_connected),
            tide_to_road_offset_m=float(effective_offset),  # type: ignore[arg-type]
            runoff_accumulation_ratio=piece.runoff_accumulation_ratio,
            drainage_model=drainage_model,
            _validated=True,
        )
        piece_reasons = list(result.reason_codes)
        if "MISSING_RAIN" in piece_reasons:
            piece_reasons.append(forcing.rain_method)
        if "MISSING_TIDE" in piece_reasons and forcing.tide_reason:
            piece_reasons.append(forcing.tide_reason)
        if piece_reasons:
            reasons.update(piece_reasons)
        if result.h_water_m is not None:
            ponding_m = float(result.rain_ponding_m)  # type: ignore[arg-type]
            tidal_m = float(result.tidal_depth_m)  # type: ignore[arg-type]
            known_parts.append(
                (
                    tidal_m + ponding_m,
                    tidal_m,
                    ponding_m,
                    piece.zone_id,
                    piece.length_m,
                    piece_tide_m,
                    piece_station_id,
                )
            )

    if compiled.outside_area:
        reasons.add("OUTSIDE_AREA")

    known_length = sum(item[4] for item in known_parts)
    deepest = max(known_parts, key=lambda item: item[0], default=None)
    known_max = deepest[0] if deepest is not None else None
    available = bool(compiled.pieces) and len(known_parts) == len(compiled.pieces) and not reasons
    governing = deepest if available else None

    return {
        "h_water_m": known_max if available else None,
        "tidal_depth_m": governing[1] if governing is not None else None,
        "rain_ponding_m": governing[2] if governing is not None else None,
        "governing_zone_id": governing[3] if governing is not None else None,
        "known_max_depth_m": known_max,
        "known_length_fraction": min(1.0, known_length / compiled.total_length_m),
        "tide_datum_assumed": any_datum_assumed,
        "data_status": "AVAILABLE" if available else "NO_DATA",
        "reason_codes": tuple(sorted(reasons)),
        "effective_rainfall_mm": edge_rainfall_mm,
        "effective_tide_level_m": governing[5] if governing is not None else forcing.tide_level_m,
        "effective_tide_station_id": governing[6] if governing is not None else None,
    }


class FloodHazardOverlay:
    """Lazy ``smartroute.routing.types.HazardOverlay`` adapter backed by M5 forecasts."""

    def __init__(
        self,
        forecaster: FutureFloodForecaster,
        *,
        min_depth_m: float = 0.0,
        no_data_policy: NoDataPolicy = "ignore",
    ) -> None:
        if no_data_policy not in ("ignore", "block"):
            raise ValueError("no_data_policy must be 'ignore' or 'block'")
        if not math.isfinite(min_depth_m) or min_depth_m < 0:
            raise ValueError("min_depth_m must be finite and nonnegative")
        _, hazard_state_cls = _import_routing_overlay_types()
        self._forecaster = forecaster
        self._min_depth_m = float(min_depth_m)
        self._no_data_policy: NoDataPolicy = no_data_policy
        self._HazardState = hazard_state_cls
        as_of_epoch = forecaster.as_of.timestamp()
        self._as_of_epoch = as_of_epoch
        self._block_state = hazard_state_cls(
            depth_m=0.0,
            flags=frozenset({"CLOSED", "NO_DATA"}),
            t_report=as_of_epoch,
        )
        # Fast tuple -> edge index lookup when vectorized arrays are already compiled.
        self._tuple_to_idx: dict[tuple[int, int, int], int] | None = None
        self._slice_lock = threading.RLock()
        self._depth_slice_cache: OrderedDict[tuple[float, float], tuple[np.ndarray, np.ndarray]] = OrderedDict()
        self._slice_cache_maxsize = 16

    def _get_vectorized_slice(self, t: float) -> tuple[np.ndarray, np.ndarray] | None:
        store = self._forecaster._store
        if not store._vec_ready:
            return None
        if self._tuple_to_idx is None:
            self._tuple_to_idx = {
                et: i for i, et in enumerate(store._vec_edge_tuples) if et is not None
            }
        as_of_epoch = self._forecaster.as_of.timestamp()
        cache_key = (float(t), as_of_epoch)
        with self._slice_lock:
            cached = self._depth_slice_cache.get(cache_key)
            if cached is not None:
                self._depth_slice_cache.move_to_end(cache_key)
                return cached
        depths, valid_mask = self._forecaster.depth_arrays_at(t)
        with self._slice_lock:
            self._as_of_epoch = as_of_epoch
            self._depth_slice_cache[cache_key] = (depths, valid_mask)
            if len(self._depth_slice_cache) > self._slice_cache_maxsize:
                self._depth_slice_cache.popitem(last=False)
        return depths, valid_mask

    def get(self, edge: tuple[int, int, int], t: float) -> Any:
        """Return ``HazardState`` for ``(edge, epoch_s)`` or ``None`` if dry/ignored."""
        vec_slice = self._get_vectorized_slice(t)
        if vec_slice is not None and self._tuple_to_idx is not None:
            idx = self._tuple_to_idx.get(edge)
            if idx is None:
                return self._block_state if self._no_data_policy == "block" else None
            depths, valid_mask = vec_slice
            if not valid_mask[idx]:
                return self._block_state if self._no_data_policy == "block" else None
            depth = float(depths[idx])
            if depth <= self._min_depth_m:
                return None
            return self._HazardState(depth_m=depth, t_report=self._as_of_epoch)

        edge_str = normalize_edge_id(edge)
        if not self._forecaster.has_edge(edge_str):
            return self._block_state if self._no_data_policy == "block" else None
        depth = self._forecaster.h_water(edge_str, t)
        if depth is None:
            return self._block_state if self._no_data_policy == "block" else None
        if depth <= self._min_depth_m:
            return None
        return self._HazardState(depth_m=depth, t_report=self._as_of_epoch)

    def is_stale(self, now: float) -> bool:
        """Return True if the underlying forecast rain capture or tide bulletin is stale."""
        ts = normalize_timestamp(now)
        if ts < self._forecaster.as_of:
            return True
        return self._forecaster.is_stale_at(ts)


class FutureFloodForecaster:
    """Fast internal API for future flood depth ``H_water(edge_id, timestamp)``.

    Designed for Departure-Time Optimization (multiple candidate departure times
    over ``[t_now, t_now + 2h]``) and as the numerical foundation for rising-rate
    (``dH/dt``) and Safety Buffer alerts.
    """

    def __init__(
        self,
        *,
        config: Mapping[str, Any],
        road_provider: Any,
        as_of: TimestampLike,
        rain_source: str | None = None,
        rain_forecasts: Sequence[str | Path] = (),
        rain_series: Mapping[TimestampLike, float | None] | None = None,
        rain_grid_series: Sequence[tuple[str, float, float, Mapping[TimestampLike, float | None]]] | None = None,
        apply_rain_bias: bool | None = None,
        phu_an_csv: str | Path | None = None,
        tide_source: str | None = None,
        tide_model: str | Path | HarmonicTideModel | None = None,
        tide_bank: MultiStationTideBank | None = None,
        elevation_mode: str = "provided",
        output: str | Path = "data/flood/areas",
        preload_area: bool = False,
        enforce_as_of_not_future: bool = True,
        hydrology_mode: str | None = None,
    ) -> None:
        if elevation_mode not in {"provided", "assumed"}:
            raise ValueError("Invalid elevation_mode")
        self._config = validate_area_config(deepcopy(dict(config)))
        resolved_hydro = hydrology_mode or str(self._config.get("hydrology_mode") or "b0")
        if resolved_hydro not in ("b0", "b1_stateful"):
            raise ValueError("hydrology_mode must be 'b0' or 'b1_stateful'")
        self._hydrology_mode: str = resolved_hydro
        self._b1_warmup_hours: float = float(self._config.get("b1_warmup_hours") or 3.0)
        self._b1_step_minutes: int = int(self._config.get("b1_step_minutes") or 15)
        raw_rec = self._config.get("b1_recession_scale")
        self._b1_recession_scale: float = 1.0 if raw_rec is None else float(raw_rec)
        self._refresh_lock = threading.RLock()
        if isinstance(road_provider, M2RoadProvider):
            # M2RoadProvider already verified SHA-256 and validated the immutable export.
            loaded_roads = road_provider.load_edges(self._config["area_id"], read_only=True)
            roads = validate_road_input(loaded_roads, trusted=True)
        else:
            loaded_roads = road_provider.load_edges(self._config["area_id"])
            roads = validate_road_input(deepcopy(loaded_roads))
        if roads.get("area_id", self._config["area_id"]) != self._config["area_id"]:
            raise ValueError("RoadInput area_id does not match selected area")
        self._as_of = normalize_timestamp(as_of)
        self._elevation_mode = elevation_mode
        self._apply_rain_bias_arg = apply_rain_bias
        self._phu_an_csv_arg = phu_an_csv
        self._tide_source_arg = tide_source
        self._tide_model_arg = tide_model
        self._tide_bank_arg = tide_bank
        self._enforce_as_of_not_future = enforce_as_of_not_future
        self._last_rain_capture: RainForecastCaptureResult | None = None
        area_lat, area_lon = resolve_area_forecast_location(self._config)
        self._live_rain_defaults: dict[str, Any] = {
            "provider": rain_source if rain_source in FORECAST_RAIN_PROVIDERS else "open-meteo",
            "latitude": area_lat,
            "longitude": area_lon,
            "directory": DEFAULT_RAIN_FORECAST_DIR,
            "cache_ttl_minutes": 30.0,
            "allow_stale_fallback": True,
        }
        mapping_cache_dir = Path(output) / self._config["area_id"] / "mapping"

        self._forcing = _ForecastForcingCache(
            config=self._config,
            as_of=self._as_of,
            rain_source=rain_source,
            rain_forecasts=tuple(rain_forecasts),
            rain_series=rain_series,
            rain_grid_series=rain_grid_series,
            apply_rain_bias=apply_rain_bias,
            phu_an_csv=phu_an_csv,
            tide_source=tide_source,
            tide_model=tide_model,
            tide_bank=tide_bank,
            enforce_as_of_not_future=enforce_as_of_not_future,
        )
        self._store = _CompiledEdgeStore(
            config=self._config,
            roads=roads,
            elevation_mode=elevation_mode,
            mapping_cache_dir=mapping_cache_dir,
        )
        if preload_area:
            self._store.ensure_full_area_compiled()
            if self._forcing.fixed_tide_datums is not None:
                self._store._prepare_vectorized(self._forcing.fixed_tide_datums)
            # Warm up UTide coefficients & forcing cache at as_of so first query is sub-ms.
            self._forcing.forcing_at(self._as_of)

    @classmethod
    def _resolve_default_tide_model(
        cls,
        config: Mapping[str, Any],
        *,
        tide_model: str | Path | HarmonicTideModel | None,
        phu_an_csv: str | Path | None,
        tide_bank: MultiStationTideBank | None = None,
    ) -> str | Path | HarmonicTideModel | None:
        if phu_an_csv is not None or tide_bank is not None:
            return None
        if tide_model is not None:
            return tide_model
        if config.get("tide_stations"):
            # Let _ForecastForcingCache load MultiStationTideBank from config["tide_stations"].
            return None
        configured = config.get("default_tide_model")
        if configured:
            candidate = Path(configured)
            return candidate if candidate.is_absolute() else _REPO_ROOT / candidate
        if str(config.get("tide_station") or "Phu An") == "Phu An":
            return DEFAULT_TIDE_MODEL
        return None

    @classmethod
    def for_area(
        cls,
        area_id: str = DEFAULT_AREA_ID,
        *,
        as_of: TimestampLike,
        rain_forecasts: Sequence[str | Path] = (),
        rain_series: Mapping[TimestampLike, float | None] | None = None,
        rain_grid_series: Sequence[tuple[str, float, float, Mapping[TimestampLike, float | None]]] | None = None,
        rain_source: str | None = None,
        apply_rain_bias: bool | None = None,
        tide_model: str | Path | HarmonicTideModel | None = None,
        tide_bank: MultiStationTideBank | None = None,
        phu_an_csv: str | Path | None = None,
        tide_source: str | None = None,
        road_provider: Any | None = None,
        config_path: str | Path | None = None,
        config_dir: str | Path | None = None,
        elevation_mode: str = "provided",
        output: str | Path = "data/flood/areas",
        preload_area: bool = False,
        enforce_as_of_not_future: bool = True,
    ) -> FutureFloodForecaster:
        """Instantiate an M2 forecaster for any configured area (e.g. ``binh_thanh``, ``hcmc``)."""
        resolved_cfg_path = (
            Path(config_path)
            if config_path is not None
            else resolve_area_config_path(area_id, road_source="m2", config_dir=config_dir)
        )
        config = load_area_config(resolved_cfg_path)
        if config_path is None and config["area_id"] != area_id:
            raise ValueError(
                f"Config area_id={config['area_id']!r} does not match requested area_id={area_id!r}"
            )
        effective_tide_model = cls._resolve_default_tide_model(
            config, tide_model=tide_model, phu_an_csv=phu_an_csv, tide_bank=tide_bank
        )
        provider = road_provider if road_provider is not None else M2RoadProvider()
        return cls(
            config=config,
            road_provider=provider,
            as_of=as_of,
            rain_source=rain_source,
            rain_forecasts=rain_forecasts,
            rain_series=rain_series,
            rain_grid_series=rain_grid_series,
            apply_rain_bias=apply_rain_bias,
            phu_an_csv=phu_an_csv,
            tide_source=tide_source,
            tide_model=effective_tide_model,
            tide_bank=tide_bank,
            elevation_mode=elevation_mode,
            output=output,
            preload_area=preload_area,
            enforce_as_of_not_future=enforce_as_of_not_future,
        )

    @classmethod
    def for_area_live(
        cls,
        area_id: str = DEFAULT_AREA_ID,
        *,
        provider: str = "open-meteo",
        cache_ttl_minutes: float = 30.0,
        force_refresh: bool = False,
        allow_stale_fallback: bool = True,
        latitude: float | None = None,
        longitude: float | None = None,
        rain_forecast_dir: str | Path = DEFAULT_RAIN_FORECAST_DIR,
        api_key: str | None = None,
        fetcher: Any = None,
        as_of: TimestampLike | None = None,
        apply_rain_bias: bool | None = None,
        tide_model: str | Path | HarmonicTideModel | None = None,
        tide_bank: MultiStationTideBank | None = None,
        phu_an_csv: str | Path | None = None,
        tide_source: str | None = None,
        road_provider: Any | None = None,
        config_path: str | Path | None = None,
        config_dir: str | Path | None = None,
        elevation_mode: str = "provided",
        output: str | Path = "data/flood/areas",
        preload_area: bool = True,
        enforce_as_of_not_future: bool = True,
    ) -> FutureFloodForecaster:
        """Instantiate an area forecaster backed by TTL-cached Weather Forecast API."""
        resolved_cfg_path = (
            Path(config_path)
            if config_path is not None
            else resolve_area_config_path(area_id, road_source="m2", config_dir=config_dir)
        )
        config = load_area_config(resolved_cfg_path)
        if config_path is None and config["area_id"] != area_id:
            raise ValueError(
                f"Config area_id={config['area_id']!r} does not match requested area_id={area_id!r}"
            )
        if (latitude is None) != (longitude is None):
            raise ValueError(
                "Provide both latitude and longitude together, or omit both to resolve from area config"
            )
        locs = resolve_area_forecast_locations(config)
        use_grid = latitude is None and longitude is None and len(locs) > 1 and provider == "open-meteo"
        if latitude is None and longitude is None:
            resolved_lat, resolved_lon = resolve_area_forecast_location(config)
        else:
            assert latitude is not None and longitude is not None
            resolved_lat, resolved_lon = float(latitude), float(longitude)

        if use_grid:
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
        else:
            capture = ensure_rain_forecast(
                provider=provider,
                latitude=resolved_lat,
                longitude=resolved_lon,
                directory=rain_forecast_dir,
                cache_ttl_minutes=cache_ttl_minutes,
                force_refresh=force_refresh,
                allow_stale_fallback=allow_stale_fallback,
                now=as_of,
                api_key=api_key,
                fetcher=fetcher,
            )
        resolved_as_of = (
            normalize_timestamp(as_of)
            if as_of is not None
            else max(datetime.now(timezone.utc), capture.available_at)
        )
        instance = cls.for_area(
            area_id=config["area_id"],
            as_of=resolved_as_of,
            rain_source=provider,
            rain_forecasts=[capture.path],
            apply_rain_bias=apply_rain_bias,
            tide_model=tide_model,
            tide_bank=tide_bank,
            phu_an_csv=phu_an_csv,
            tide_source=tide_source,
            road_provider=road_provider,
            config_path=resolved_cfg_path,
            elevation_mode=elevation_mode,
            output=output,
            preload_area=preload_area,
            enforce_as_of_not_future=enforce_as_of_not_future,
        )
        instance._last_rain_capture = capture
        instance._live_rain_defaults = {
            "provider": provider,
            "latitude": resolved_lat,
            "longitude": resolved_lon,
            "directory": Path(rain_forecast_dir),
            "cache_ttl_minutes": cache_ttl_minutes,
            "allow_stale_fallback": allow_stale_fallback,
        }
        return instance

    def refresh_rain_forecast(
        self,
        *,
        cache_ttl_minutes: float | None = None,
        force_refresh: bool = False,
        allow_stale_fallback: bool | None = None,
        provider: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        rain_forecast_dir: str | Path | None = None,
        api_key: str | None = None,
        fetcher: Any = None,
        as_of: TimestampLike | None = None,
        request_timeout_s: float | None = None,
    ) -> RainForecastCaptureResult:
        """Refresh rain forecast in place without reloading the compiled M2 road graph."""
        defaults = self._live_rain_defaults
        resolved_provider = provider if provider is not None else defaults["provider"]
        resolved_lat = latitude if latitude is not None else defaults["latitude"]
        resolved_lon = longitude if longitude is not None else defaults["longitude"]
        resolved_dir = rain_forecast_dir if rain_forecast_dir is not None else defaults["directory"]
        resolved_ttl = (
            cache_ttl_minutes if cache_ttl_minutes is not None else defaults["cache_ttl_minutes"]
        )
        resolved_fallback = (
            allow_stale_fallback
            if allow_stale_fallback is not None
            else defaults["allow_stale_fallback"]
        )
        locs = resolve_area_forecast_locations(self._config)
        use_grid = (
            latitude is None
            and longitude is None
            and len(locs) > 1
            and resolved_provider == "open-meteo"
        )
        if request_timeout_s is not None and fetcher is None and resolved_provider == "open-meteo":
            fetcher = partial(fetch_multi_json if use_grid else fetch_json, timeout=request_timeout_s, attempts=1)
        if use_grid:
            capture = ensure_rain_grid_forecast(
                locs,
                provider=resolved_provider,
                directory=resolved_dir,
                cache_ttl_minutes=resolved_ttl,
                force_refresh=force_refresh,
                allow_stale_fallback=resolved_fallback,
                now=as_of,
                fetcher=fetcher,
            )
        else:
            capture = ensure_rain_forecast(
                provider=resolved_provider,
                latitude=resolved_lat,
                longitude=resolved_lon,
                directory=resolved_dir,
                cache_ttl_minutes=resolved_ttl,
                force_refresh=force_refresh,
                allow_stale_fallback=resolved_fallback,
                now=as_of,
                api_key=api_key,
                fetcher=fetcher,
            )
        resolved_as_of = (
            normalize_timestamp(as_of)
            if as_of is not None
            else max(datetime.now(timezone.utc), capture.available_at)
        )
        # Reuse the already-loaded HarmonicTideModel / MultiStationTideBank.
        with self._refresh_lock:
            reused_tide_bank = (
                self._forcing.tide_bank
                if self._forcing.tide_bank is not None
                else self._tide_bank_arg
            )
            reused_tide_model = (
                None
                if reused_tide_bank is not None
                else (
                    self._forcing._harmonic_model
                    if self._forcing._harmonic_model is not None
                    else self._tide_model_arg
                )
            )
            new_forcing = _ForecastForcingCache(
                config=self._config,
                as_of=resolved_as_of,
                rain_source=resolved_provider,
                rain_forecasts=(capture.path,),
                rain_series=None,
                apply_rain_bias=self._apply_rain_bias_arg,
                phu_an_csv=self._phu_an_csv_arg,
                tide_source=self._tide_source_arg,
                tide_model=reused_tide_model,
                tide_bank=reused_tide_bank,
                enforce_as_of_not_future=self._enforce_as_of_not_future,
            )
            self._forcing = new_forcing
            self._as_of = resolved_as_of
            self._last_rain_capture = capture
            self._live_rain_defaults = {
                "provider": resolved_provider,
                "latitude": resolved_lat,
                "longitude": resolved_lon,
                "directory": Path(resolved_dir),
                "cache_ttl_minutes": resolved_ttl,
                "allow_stale_fallback": resolved_fallback,
            }
            return capture

    @property
    def last_rain_capture(self) -> RainForecastCaptureResult | None:
        return self._last_rain_capture

    @property
    def area_id(self) -> str:
        return str(self._config["area_id"])

    @property
    def graph_version(self) -> str:
        return self._store.graph_version

    @property
    def as_of(self) -> datetime:
        return self._as_of

    @property
    def edge_ids(self) -> tuple[str, ...]:
        return self._store.edge_ids

    @property
    def model_status(self) -> str:
        return self._forcing.model_status

    @property
    def max_lead_hours(self) -> float:
        return self._forcing.max_lead_hours

    @property
    def rain_window_hours(self) -> float:
        return self._forcing.rain_window_hours

    @property
    def tide_bank(self) -> MultiStationTideBank | None:
        return self._forcing.tide_bank

    @property
    def tide_station_ids(self) -> tuple[str, ...]:
        if self._forcing.tide_bank is not None:
            return self._forcing.tide_bank.station_ids
        return ()

    @property
    def rain_point_coords(self) -> tuple[tuple[float, float], ...]:
        return self._forcing.rain_point_coords

    def edge_length_m(self, edge_id: EdgeIdLike) -> float:
        """Return projected length in metres for a known graph edge."""
        key = normalize_edge_id(edge_id)
        return self._store.get_compiled_edge(key).total_length_m

    def for_live_rain_refresh(self) -> FutureFloodForecaster:
        """Share the compiled model and give live rain refresh its own mutable state."""
        with self._refresh_lock:
            derived = copy(self)
            derived._refresh_lock = threading.RLock()
            derived._live_rain_defaults = dict(self._live_rain_defaults)
            derived._apply_rain_bias_arg = None
            derived._tide_bank_arg = self._forcing.tide_bank or self._tide_bank_arg
            derived._tide_model_arg = self._forcing._harmonic_model or self._tide_model_arg
            derived._enforce_as_of_not_future = False
            derived._last_rain_capture = None
        return derived

    def with_rain_series(
        self,
        rain_series: Mapping[TimestampLike, float | None],
        *,
        as_of: TimestampLike | None = None,
        apply_rain_bias: bool = False,
    ) -> FutureFloodForecaster:
        """Return a derived ``SCENARIO`` forecaster reusing the compiled road store & tide model."""
        resolved_as_of = normalize_timestamp(as_of) if as_of is not None else self._as_of
        reused_tide_bank = (
            self._forcing.tide_bank
            if self._forcing.tide_bank is not None
            else self._tide_bank_arg
        )
        reused_tide_model = (
            None
            if reused_tide_bank is not None
            else (
                self._forcing._harmonic_model
                if self._forcing._harmonic_model is not None
                else self._tide_model_arg
            )
        )
        derived = self.__class__.__new__(self.__class__)
        derived._config = self._config
        derived._as_of = resolved_as_of
        derived._elevation_mode = self._elevation_mode
        derived._apply_rain_bias_arg = apply_rain_bias
        derived._phu_an_csv_arg = self._phu_an_csv_arg
        derived._tide_source_arg = self._tide_source_arg
        derived._tide_model_arg = reused_tide_model
        derived._tide_bank_arg = reused_tide_bank
        derived._enforce_as_of_not_future = self._enforce_as_of_not_future
        derived._last_rain_capture = None
        derived._live_rain_defaults = dict(self._live_rain_defaults)
        derived._hydrology_mode = self._hydrology_mode
        derived._b1_warmup_hours = self._b1_warmup_hours
        derived._b1_step_minutes = self._b1_step_minutes
        derived._b1_recession_scale = self._b1_recession_scale
        derived._refresh_lock = threading.RLock()
        derived._store = self._store
        derived._forcing = _ForecastForcingCache(
            config=self._config,
            as_of=resolved_as_of,
            rain_source="scenario",
            rain_forecasts=(),
            rain_series=rain_series,
            apply_rain_bias=apply_rain_bias,
            phu_an_csv=self._phu_an_csv_arg,
            tide_source=self._tide_source_arg,
            tide_model=reused_tide_model,
            tide_bank=reused_tide_bank,
            enforce_as_of_not_future=self._enforce_as_of_not_future,
        )
        return derived

    def with_rain_grid_series(
        self,
        rain_grid_series: Sequence[tuple[str, float, float, Mapping[TimestampLike, float | None]]],
        *,
        as_of: TimestampLike | None = None,
        apply_rain_bias: bool = False,
    ) -> FutureFloodForecaster:
        """Return a derived multi-point ``SCENARIO`` forecaster reusing road store & tide bank."""
        resolved_as_of = normalize_timestamp(as_of) if as_of is not None else self._as_of
        reused_tide_bank = (
            self._forcing.tide_bank
            if self._forcing.tide_bank is not None
            else self._tide_bank_arg
        )
        reused_tide_model = (
            None
            if reused_tide_bank is not None
            else (
                self._forcing._harmonic_model
                if self._forcing._harmonic_model is not None
                else self._tide_model_arg
            )
        )
        derived = self.__class__.__new__(self.__class__)
        derived._config = self._config
        derived._as_of = resolved_as_of
        derived._elevation_mode = self._elevation_mode
        derived._apply_rain_bias_arg = apply_rain_bias
        derived._phu_an_csv_arg = self._phu_an_csv_arg
        derived._tide_source_arg = self._tide_source_arg
        derived._tide_model_arg = reused_tide_model
        derived._tide_bank_arg = reused_tide_bank
        derived._enforce_as_of_not_future = self._enforce_as_of_not_future
        derived._last_rain_capture = None
        derived._live_rain_defaults = dict(self._live_rain_defaults)
        derived._hydrology_mode = self._hydrology_mode
        derived._b1_warmup_hours = self._b1_warmup_hours
        derived._b1_step_minutes = self._b1_step_minutes
        derived._b1_recession_scale = self._b1_recession_scale
        derived._refresh_lock = threading.RLock()
        derived._store = self._store
        derived._forcing = _ForecastForcingCache(
            config=self._config,
            as_of=resolved_as_of,
            rain_source="scenario",
            rain_forecasts=(),
            rain_grid_series=rain_grid_series,
            apply_rain_bias=apply_rain_bias,
            phu_an_csv=self._phu_an_csv_arg,
            tide_source=self._tide_source_arg,
            tide_model=reused_tide_model,
            tide_bank=reused_tide_bank,
            enforce_as_of_not_future=self._enforce_as_of_not_future,
        )
        return derived

    def with_hydrology_mode(
        self,
        hydrology_mode: Literal["b0", "b1_stateful"],
        *,
        warmup_hours: float | None = None,
        step_minutes: int | None = None,
        recession_scale: float | None = None,
    ) -> FutureFloodForecaster:
        """Share the compiled road store and override only the specified B1 settings."""
        if hydrology_mode not in ("b0", "b1_stateful"):
            raise ValueError("hydrology_mode must be 'b0' or 'b1_stateful'")
        validate_b1_parameters(warmup_hours, step_minutes, recession_scale)
        derived = self.__class__.__new__(self.__class__)
        derived.__dict__.update(self.__dict__)
        derived._hydrology_mode = hydrology_mode
        derived._b1_warmup_hours = self._b1_warmup_hours if warmup_hours is None else float(warmup_hours)
        derived._b1_step_minutes = self._b1_step_minutes if step_minutes is None else step_minutes
        derived._b1_recession_scale = self._b1_recession_scale if recession_scale is None else float(recession_scale)
        derived._refresh_lock = threading.RLock()
        return derived

    def with_tide_residual_anchor(
        self,
        observed_at: TimestampLike,
        observed_level_m: float,
        *,
        decay_hours: float = 18.0,
    ) -> FutureFloodForecaster:
        """Assimilate a recent Phu An station reading into the harmonic tide model (< 1 ms)."""
        if self._forcing._harmonic_model is None:
            raise ValueError("Residual assimilation requires a harmonic tide model")
        anchored_tide = self._forcing._harmonic_model.with_residual_anchor(
            normalize_timestamp(observed_at),
            observed_level_m,
            decay_hours=decay_hours,
        )
        derived = self.__class__.__new__(self.__class__)
        derived.__dict__.update(self.__dict__)
        derived._tide_model_arg = anchored_tide
        derived._refresh_lock = threading.RLock()
        new_forcing = self._forcing.__class__.__new__(self._forcing.__class__)
        new_forcing.__dict__.update(self._forcing.__dict__)
        new_forcing._harmonic_model = anchored_tide
        if new_forcing._tide_bank is not None:
            # Propagate anchor to primary station in MultiStationTideBank if present
            try:
                old_bank = new_forcing._tide_bank
                new_stations = []
                for spec in old_bank._stations:
                    if spec.station_id == old_bank.primary_station_id:
                        new_spec = spec.__class__(
                            station_id=spec.station_id,
                            name=spec.name,
                            lat=spec.lat,
                            lon=spec.lon,
                            model=anchored_tide,
                            unavailable_reason=anchored_tide._unavailable_reason(self._as_of),
                        )
                        new_stations.append(new_spec)
                    else:
                        new_stations.append(spec)
                new_bank = old_bank.__class__.__new__(old_bank.__class__)
                new_bank.__dict__.update(old_bank.__dict__)
                new_bank._stations = tuple(new_stations)
                new_forcing._tide_bank = new_bank
            except Exception:
                pass
        new_forcing._point_cache = OrderedDict()
        new_forcing._b1_history_cache = OrderedDict()
        new_forcing._b1_grid_history_cache = OrderedDict()
        new_forcing._lock = threading.RLock()
        derived._forcing = new_forcing
        return derived

    def with_rain_surge(
        self,
        *,
        intensity_mm_h: float,
        start: TimestampLike | None = None,
        duration_minutes: float = 120.0,
        baseline_mm_h: float | None = None,
        as_of: TimestampLike | None = None,
    ) -> FutureFloodForecaster:
        """Spawn an instant ``SCENARIO`` forecaster with a sudden rainfall surge.

        Reuses the compiled M2 road store and loaded tide model (< 1 ms) so live
        demos (``Bơm kịch bản mưa đột ngột``) can trigger Point-of-No-Return
        alerts without reloading the district/city road graph.
        """
        if (
            isinstance(intensity_mm_h, bool)
            or not isinstance(intensity_mm_h, (int, float))
            or not math.isfinite(intensity_mm_h)
            or intensity_mm_h < 0.0
        ):
            raise ValueError("intensity_mm_h must be finite and >= 0")
        if (
            isinstance(duration_minutes, bool)
            or not isinstance(duration_minutes, (int, float))
            or not math.isfinite(duration_minutes)
            or duration_minutes <= 0.0
        ):
            raise ValueError("duration_minutes must be finite and > 0")
        if baseline_mm_h is not None and (
            isinstance(baseline_mm_h, bool)
            or not isinstance(baseline_mm_h, (int, float))
            or not math.isfinite(baseline_mm_h)
            or baseline_mm_h < 0.0
        ):
            raise ValueError("baseline_mm_h must be finite and >= 0")

        effective_as_of = normalize_timestamp(as_of) if as_of is not None else self._as_of
        surge_start = normalize_timestamp(start) if start is not None else effective_as_of
        surge_end = surge_start + timedelta(minutes=float(duration_minutes))

        back_hours = math.ceil(self._forcing.rain_window_hours) + 1
        fwd_hours = math.ceil(self._forcing.max_lead_hours) + 1
        earliest_end = min(effective_as_of, surge_start) - timedelta(hours=back_hours)
        latest_end = max(
            effective_as_of + timedelta(hours=fwd_hours),
            surge_end + timedelta(hours=1),
        )

        # Anchor contiguous 1-hour intervals at surge_start so the onset at surge_start is exact.
        interval_ends: list[datetime] = []
        cursor = surge_start
        while cursor > earliest_end:
            cursor -= timedelta(hours=1)
        while cursor <= latest_end:
            interval_ends.append(cursor)
            cursor += timedelta(hours=1)

        series: dict[datetime, float] = {}
        for iv_end in interval_ends:
            iv_start = iv_end - timedelta(hours=1)
            if baseline_mm_h is not None:
                base_mm = float(baseline_mm_h)
            elif self._forcing._rain_has_data:
                existing, _ = self._forcing._rain_estimator.rainfall_at(iv_end, window_hours=1.0)
                base_mm = float(existing) if existing is not None else 0.0
            else:
                base_mm = 0.0

            ov_start = max(iv_start, surge_start)
            ov_end = min(iv_end, surge_end)
            overlap_s = max(0.0, (ov_end - ov_start).total_seconds())
            added_mm = float(intensity_mm_h) * (overlap_s / 3600.0)
            series[iv_end] = base_mm + added_mm

        return self.with_rain_series(series, as_of=effective_as_of, apply_rain_bias=False)

    def rising_rate(
        self,
        edge_id: EdgeIdLike,
        timestamp: TimestampLike,
        *,
        window_minutes: float = 15.0,
        method: Literal["forward", "central", "backward"] = "forward",
    ) -> Any:
        """Compute local water rising rate ``dH/dt`` for one edge."""
        from .safety_buffer import compute_rising_rate

        return compute_rising_rate(
            self,
            edge_id,
            timestamp,
            window_minutes=window_minutes,
            method=method,
        )

    def safety_buffer(
        self,
        edge_id: EdgeIdLike,
        timestamp: TimestampLike,
        h_safe_m: float | Any,
        *,
        crossing_time_s: float | None = None,
        speed_mps: float | None = None,
        horizon_minutes: int = 120,
        step_minutes: int = 5,
        rate_window_minutes: float = 15.0,
        warning_buffer_s: float = 300.0,
        tolerance_s: float = 1.0,
    ) -> Any:
        """Compute remaining safe time (Safety Buffer) before an edge exceeds ``H_safe``."""
        from .safety_buffer import compute_edge_safety_buffer

        return compute_edge_safety_buffer(
            self,
            edge_id,
            timestamp,
            h_safe_m,
            crossing_time_s=crossing_time_s,
            speed_mps=speed_mps,
            horizon_minutes=horizon_minutes,
            step_minutes=step_minutes,
            rate_window_minutes=rate_window_minutes,
            warning_buffer_s=warning_buffer_s,
            tolerance_s=tolerance_s,
        )

    def evaluate_route_safety(
        self,
        upcoming_edges: Sequence[EdgeIdLike],
        current_time: TimestampLike,
        h_safe_m: float | Any,
        *,
        arrival_times: Sequence[TimestampLike] | None = None,
        edge_crossing_times_s: Sequence[float] | None = None,
        edge_lengths_m: Mapping[EdgeIdLike, float] | Sequence[float] | None = None,
        speed_mps: float = 8.33,
        lookahead_distance_m: float | None = None,
        lookahead_time_s: float | None = None,
        horizon_minutes: int = 120,
        step_minutes: int = 5,
        rate_window_minutes: float = 15.0,
        warning_buffer_s: float = 300.0,
        graph: Any = None,
        tolerance_s: float = 1.0,
    ) -> Any:
        """Evaluate rising-water Safety Buffer & Point of No Return along upcoming edges."""
        from .safety_buffer import evaluate_route_safety_buffer

        return evaluate_route_safety_buffer(
            self,
            upcoming_edges,
            current_time,
            h_safe_m,
            arrival_times=arrival_times,
            edge_crossing_times_s=edge_crossing_times_s,
            edge_lengths_m=edge_lengths_m,
            speed_mps=speed_mps,
            lookahead_distance_m=lookahead_distance_m,
            lookahead_time_s=lookahead_time_s,
            horizon_minutes=horizon_minutes,
            step_minutes=step_minutes,
            rate_window_minutes=rate_window_minutes,
            warning_buffer_s=warning_buffer_s,
            graph=graph,
            tolerance_s=tolerance_s,
        )

    def evaluate_route_result_safety(
        self,
        route: Any,
        h_safe_m: float | Any,
        *,
        current_edge_index: int = 0,
        current_time: TimestampLike | None = None,
        speed_mps: float = 8.33,
        lookahead_distance_m: float | None = None,
        lookahead_time_s: float | None = None,
        horizon_minutes: int = 120,
        step_minutes: int = 5,
        rate_window_minutes: float = 15.0,
        warning_buffer_s: float = 300.0,
        graph: Any = None,
        tolerance_s: float = 1.0,
    ) -> Any:
        """Convenience wrapper accepting a ``smartroute.routing.types.RouteResult``."""
        if (
            isinstance(current_edge_index, bool)
            or not isinstance(current_edge_index, int)
            or current_edge_index < 0
        ):
            raise ValueError("current_edge_index must be a nonnegative integer")
        edges = list(route.edges[current_edge_index:])
        raw_arrivals = getattr(route, "arrival_times", None) or []
        sliced_arrivals: list[TimestampLike] | None = None
        if raw_arrivals and len(raw_arrivals) >= current_edge_index + len(edges):
            if len(raw_arrivals) == len(route.edges) + 1:
                sliced_arrivals = list(raw_arrivals[current_edge_index:])
            elif len(raw_arrivals) == len(route.edges):
                sliced_arrivals = list(raw_arrivals[current_edge_index:])

        if current_time is not None:
            eval_time = current_time
        elif sliced_arrivals:
            eval_time = sliced_arrivals[0]
        else:
            eval_time = self._as_of

        return self.evaluate_route_safety(
            edges,
            eval_time,
            h_safe_m,
            arrival_times=sliced_arrivals,
            speed_mps=speed_mps,
            lookahead_distance_m=lookahead_distance_m,
            lookahead_time_s=lookahead_time_s,
            horizon_minutes=horizon_minutes,
            step_minutes=step_minutes,
            rate_window_minutes=rate_window_minutes,
            warning_buffer_s=warning_buffer_s,
            graph=graph,
            tolerance_s=tolerance_s,
        )

    def has_edge(self, edge_id: EdgeIdLike) -> bool:
        try:
            key = normalize_edge_id(edge_id)
        except ValueError:
            return False
        return key in self._store.edge_index

    def is_stale_at(self, timestamp: TimestampLike) -> bool:
        """Return whether rain/tide forecast inputs for ``timestamp`` are stale."""
        ts = normalize_timestamp(timestamp)
        return self._forcing.forcing_at(ts).stale

    def _tide_sigma_m(self, station_id: str | None = None) -> float:
        if self._forcing.tide_bank is not None:
            return self._forcing.tide_bank.holdout_rmse_m(station_id)
        hm = self._forcing._harmonic_model
        if hm is not None:
            holdout = hm.metadata.get("station_transfer", {}).get("holdout", {})
            rmse = holdout.get("rmse_m")
            if isinstance(rmse, (int, float)) and math.isfinite(rmse) and rmse > 0:
                return float(rmse)
        return 0.168

    def _uses_grid_b1(self) -> bool:
        return bool(
            self._forcing.is_multipoint_rain
            or (self._forcing.tide_bank is not None and len(self._forcing.tide_bank.station_ids) > 1)
        )

    def _forecast_forcings(self, timestamps: Sequence[datetime]) -> list[_ForcingPoint]:
        forcing_cache = self._forcing
        points = forcing_cache.forcing_for_many(timestamps)
        if self._hydrology_mode == "b1_stateful":
            if self._uses_grid_b1():
                forcing_cache.forcing_history_grid_steps_many(
                    timestamps,
                    warmup_hours=self._b1_warmup_hours,
                    step_minutes=self._b1_step_minutes,
                )
            else:
                forcing_cache.forcing_history_steps_many(
                    timestamps,
                    warmup_hours=self._b1_warmup_hours,
                    step_minutes=self._b1_step_minutes,
                )
        return points

    def _b1_steps_for(self, forcing: _ForcingPoint) -> tuple[list[float], list[float | None]] | None:
        if self._hydrology_mode != "b1_stateful" or self._uses_grid_b1():
            return None
        return self._forcing.forcing_history_steps(
            forcing.valid_at,
            warmup_hours=self._b1_warmup_hours,
            step_minutes=self._b1_step_minutes,
        )

    def _b1_grid_steps_for(
        self, forcing: _ForcingPoint
    ) -> tuple[np.ndarray, list[tuple[float | None, ...] | float | None]] | None:
        if self._hydrology_mode != "b1_stateful" or not self._uses_grid_b1():
            return None
        return self._forcing.forcing_history_grid_steps(
            forcing.valid_at,
            warmup_hours=self._b1_warmup_hours,
            step_minutes=self._b1_step_minutes,
        )

    def _depth_arrays(
        self,
        forcing: _ForcingPoint,
        *,
        subset_indices: np.ndarray | Sequence[int] | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        with self._refresh_lock:
            forcing_cache = self._forcing
            b1_steps = self._b1_steps_for(forcing)
            b1_grid_steps = self._b1_grid_steps_for(forcing)
            rain_coords = forcing_cache.rain_point_coords if forcing_cache.is_multipoint_rain else None
            tide_bank = forcing_cache.tide_bank
            rain_win_h = forcing_cache.rain_window_hours
        return self._store.evaluate_all_depths_vectorized(
            forcing,
            rain_win_h,
            hydrology_mode=self._hydrology_mode,
            b1_steps=b1_steps,
            b1_grid_steps=b1_grid_steps,
            b1_step_hours=self._b1_step_minutes / 60.0,
            b1_recession_scale=self._b1_recession_scale,
            subset_indices=(
                np.asarray(subset_indices, dtype=np.int64) if subset_indices is not None else None
            ),
            rain_point_coords=rain_coords,
            tide_bank=tide_bank,
        )

    def depth_arrays_at(
        self,
        timestamp: TimestampLike,
        *,
        subset_indices: np.ndarray | Sequence[int] | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return depth in metres and validity in compiled edge order for the selected model."""
        with self._refresh_lock:
            forcing_cache = self._forcing
        return self._depth_arrays(
            forcing_cache.forcing_at(normalize_timestamp(timestamp)),
            subset_indices=subset_indices,
        )

    def _build_forecast(
        self, compiled: _CompiledEdge, forcing: _ForcingPoint
    ) -> tuple[EdgeWaterForecast, dict[str, Any]]:
        with self._refresh_lock:
            forcing_cache = self._forcing
            as_of_snap = self._as_of
            b1_steps = self._b1_steps_for(forcing)
            b1_grid_steps = self._b1_grid_steps_for(forcing)
            rain_win_h = forcing_cache.rain_window_hours
            rain_coords = forcing_cache.rain_point_coords if forcing_cache.is_multipoint_rain else None
            tide_bank = forcing_cache.tide_bank
            model_status_snap = forcing_cache.model_status
        evaluated = evaluate_compiled_edge(
            compiled=compiled,
            forcing=forcing,
            rain_window_hours=rain_win_h,
            elevation_mode=self._elevation_mode,
            allow_assumed=self._store.allow_assumed,
            drainage_model=self._store.drainage_model,
            hydrology_mode=self._hydrology_mode,
            b1_steps=b1_steps,
            b1_grid_steps=b1_grid_steps,
            b1_step_hours=self._b1_step_minutes / 60.0,
            b1_recession_scale=self._b1_recession_scale,
            _compiled_drainage=self._store.compiled_drainage,
            rain_point_coords=rain_coords,
            tide_bank=tide_bank,
        )
        elev_sigma = (
            compiled.elevation_uncertainty_m
            if compiled.elevation_uncertainty_m is not None
            else 0.25
        )
        # Pick the dominant (lowest road elevation / highest risk) piece for uncertainty offset.
        dom_piece = None
        if compiled.pieces:
            dom_piece = min(
                compiled.pieces,
                key=lambda p: (
                    float(p.road_elevation_m) if p.road_elevation_m is not None else float("inf"),
                    -(float(p.tide_to_road_offset_m) if p.tide_to_road_offset_m is not None else 0.0),
                ),
            )
        offset_m = (
            float(dom_piece.tide_to_road_offset_m)
            if dom_piece is not None and dom_piece.tide_to_road_offset_m is not None
            else 0.0
        )
        eff_tide = evaluated.get("effective_tide_level_m", forcing.tide_level_m)
        eff_rain = evaluated.get("effective_rainfall_mm", forcing.rainfall_mm)
        eff_station = evaluated.get("effective_tide_station_id")
        tide_in_road = eff_tide + offset_m if eff_tide is not None else None
        unc = estimate_depth_uncertainty(
            h_water_m=evaluated["h_water_m"],
            tidal_depth_m=evaluated["tidal_depth_m"],
            rain_ponding_m=evaluated["rain_ponding_m"],
            road_elevation_m=compiled.road_elevation_m,
            tide_in_road_datum_m=tide_in_road,
            basin_connected=bool(dom_piece.basin_connected) if dom_piece is not None else True,
            elevation_sigma_m=elev_sigma,
            tide_sigma_m=self._tide_sigma_m(eff_station),
        )
        forecast = EdgeWaterForecast(
            edge_id=compiled.edge_id,
            graph_version=self.graph_version,
            valid_at=forcing.valid_at,
            as_of=as_of_snap,
            forecast_lead_hours=forcing.lead_hours,
            h_water_m=evaluated["h_water_m"],
            tidal_depth_m=evaluated["tidal_depth_m"],
            rain_ponding_m=evaluated["rain_ponding_m"],
            tide_level_m=eff_tide,
            rainfall_mm=eff_rain,
            rain_window_hours=rain_win_h,
            governing_zone_id=evaluated["governing_zone_id"],
            tide_datum_assumed=evaluated["tide_datum_assumed"],
            data_status=evaluated["data_status"],
            model_status=model_status_snap,
            reason_codes=evaluated["reason_codes"],
            h_p10_m=unc.h_p10_m,
            h_p50_m=unc.h_p50_m,
            h_p90_m=unc.h_p90_m,
            uncertainty_m=unc.sigma_m,
        )
        return forecast, evaluated

    def predict_edge(
        self, edge_id: EdgeIdLike, timestamp: TimestampLike
    ) -> EdgeWaterForecast:
        """Return structured future water-depth forecast ``H_water(edge_id, timestamp)``."""
        key = normalize_edge_id(edge_id)
        ts = normalize_timestamp(timestamp)
        compiled = self._store.get_compiled_edge(key)
        forcing = self._forcing.forcing_at(ts)
        forecast, _ = self._build_forecast(compiled, forcing)
        return forecast

    def h_water(self, edge_id: EdgeIdLike, timestamp: TimestampLike) -> float | None:
        """Return ``H_water(edge_id, timestamp)`` in metres (``None`` = ``NO_DATA``)."""
        return self.predict_edge(edge_id, timestamp).h_water_m

    def estimate_telemetry_dict(
        self, edge_id: EdgeIdLike, timestamp: TimestampLike
    ) -> dict[str, Any]:
        """Return exact legacy ``EdgeTelemetryEstimator.estimate`` dictionary schema."""
        key = normalize_edge_id(edge_id)
        ts = normalize_timestamp(timestamp)
        compiled = self._store.get_compiled_edge(key)
        forcing = self._forcing.forcing_at(ts)
        forecast, evaluated = self._build_forecast(compiled, forcing)
        valid_iso = forcing.valid_at.isoformat()
        return {
            "edge_id": compiled.edge_id,
            "name": compiled.name,
            "graph_version": self.graph_version,
            "time_utc": valid_iso,
            "valid_at": valid_iso,
            "mode": "forecast",
            "h_telemetry_m": forecast.h_water_m,
            "h_water_m": forecast.h_water_m,
            "tidal_depth_m": forecast.tidal_depth_m,
            "rain_ponding_m": forecast.rain_ponding_m,
            "governing_zone_id": forecast.governing_zone_id,
            "rain_window_hours": self._forcing.rain_window_hours,
            "as_of": self._as_of.isoformat(),
            "forecast_lead_hours": forcing.lead_hours,
            "known_max_depth_m": evaluated["known_max_depth_m"],
            "road_elevation_m": compiled.road_elevation_m,
            "elevation_source": compiled.elevation_source,
            "elevation_dataset": compiled.elevation_dataset,
            "vertical_datum": compiled.vertical_datum,
            "elevation_reason": compiled.elevation_reason,
            "tide_datum_assumed": forecast.tide_datum_assumed,
            "known_length_fraction": evaluated["known_length_fraction"],
            "total_length_m": compiled.total_length_m,
            "inside_length_m": compiled.inside_length_m,
            "outside_length_m": compiled.outside_length_m,
            "model_status": forecast.model_status,
            "data_status": forecast.data_status,
            "reason_codes": list(forecast.reason_codes),
            "edge_piece_ids": list(compiled.edge_piece_ids),
            "routing_ready": False,
            "forecast_policy": {
                "lead_hours": forcing.lead_hours,
                "max_lead_hours": self._forcing.max_lead_hours,
                "within_horizon": forcing.within_horizon,
                "rain_capture_age_hours": self._forcing.rain_age_hours,
                "max_rain_capture_age_hours": self._forcing.rain_age_limit,
                "tide_bulletin_age_hours": forcing.tide_age_hours,
                "max_tide_bulletin_age_hours": self._forcing.tide_age_limit,
            },
            "tide_method": forcing.tide_method,
        }

    def predict_edge_series(
        self, edge_id: EdgeIdLike, timestamps: Sequence[TimestampLike]
    ) -> tuple[EdgeWaterForecast, ...]:
        """Evaluate one edge across many timestamps using batched tide reconstruction."""
        key = normalize_edge_id(edge_id)
        normalized_times = [normalize_timestamp(ts) for ts in timestamps]
        compiled = self._store.get_compiled_edge(key)
        if not normalized_times:
            return ()
        forcings = self._forecast_forcings(normalized_times)
        return tuple(self._build_forecast(compiled, f)[0] for f in forcings)

    def _window_timestamps(
        self, start: TimestampLike, *, horizon_minutes: int = 120, step_minutes: int = 15
    ) -> list[datetime]:
        if (
            isinstance(horizon_minutes, bool)
            or isinstance(step_minutes, bool)
            or not isinstance(horizon_minutes, int)
            or not isinstance(step_minutes, int)
            or horizon_minutes < 0
            or step_minutes <= 0
        ):
            raise ValueError("horizon_minutes must be >= 0 and step_minutes must be > 0 integers")
        t0 = normalize_timestamp(start)
        steps = horizon_minutes // step_minutes
        return [t0 + timedelta(minutes=i * step_minutes) for i in range(steps + 1)]

    def predict_window(
        self,
        edge_id: EdgeIdLike,
        start: TimestampLike,
        *,
        horizon_minutes: int = 120,
        step_minutes: int = 15,
    ) -> tuple[EdgeWaterForecast, ...]:
        """Evaluate one edge across ``[start, start + horizon_minutes]`` every ``step_minutes``."""
        timestamps = self._window_timestamps(
            start, horizon_minutes=horizon_minutes, step_minutes=step_minutes
        )
        return self.predict_edge_series(edge_id, timestamps)

    def predict_edges_at(
        self,
        timestamps: Sequence[TimestampLike],
        *,
        edge_ids: Sequence[EdgeIdLike] | None = None,
    ) -> dict[datetime, dict[str, float | None]]:
        """Batch-evaluate ``H_water(e, t)`` across timestamps and all/selected edges."""
        normalized_times = [normalize_timestamp(ts) for ts in timestamps]
        if not normalized_times:
            return {}
        forcings = self._forecast_forcings(normalized_times)

        if edge_ids is not None:
            keys = [normalize_edge_id(e) for e in edge_ids]
            compiled_edges = [self._store.get_compiled_edge(k) for k in keys]
            output: dict[datetime, dict[str, float | None]] = {}
            for forcing in forcings:
                output[forcing.valid_at] = {
                    compiled.edge_id: self._build_forecast(compiled, forcing)[0].h_water_m
                    for compiled in compiled_edges
                }
            return output

        output = {}
        all_ids = self._store.edge_ids
        for forcing in forcings:
            depths, valid_mask = self._depth_arrays(forcing)
            depth_list = depths.tolist()
            mask_list = valid_mask.tolist()
            output[forcing.valid_at] = {
                edge_id: (depth_list[i] if mask_list[i] else None)
                for i, edge_id in enumerate(all_ids)
            }
        return output

    def as_hazard_overlay(
        self,
        *,
        min_depth_m: float = 0.0,
        no_data_policy: NoDataPolicy = "ignore",
    ) -> FloodHazardOverlay:
        """Return a lazy ``HazardOverlay`` adapter for ``plan_route(..., cost_model='V3')``."""
        return FloodHazardOverlay(
            self, min_depth_m=min_depth_m, no_data_policy=no_data_policy
        )

    def build_forecast_overlay(
        self,
        start: TimestampLike,
        *,
        horizon_minutes: int = 120,
        step_minutes: int = 15,
        edge_ids: Sequence[EdgeIdLike] | None = None,
        min_depth_m: float = 0.0,
        no_data_policy: NoDataPolicy = "ignore",
    ) -> ForecastOverlayBundle:
        """Build an immutable ``smartroute.routing.temporal.ForecastOverlay`` for ``V3``/``V3-TD``."""
        if no_data_policy not in ("ignore", "block"):
            raise ValueError("no_data_policy must be 'ignore' or 'block'")
        if not math.isfinite(min_depth_m) or min_depth_m < 0:
            raise ValueError("min_depth_m must be finite and nonnegative")

        ForecastOverlay, HazardState = _import_routing_overlay_types()

        timestamps = self._window_timestamps(
            start, horizon_minutes=horizon_minutes, step_minutes=step_minutes
        )
        forcings = self._forecast_forcings(timestamps)
        epochs = [ts.timestamp() for ts in timestamps]
        as_of_epoch = self._as_of.timestamp()
        stale = any(f.stale for f in forcings)
        block_state = HazardState(
            depth_m=0.0,
            flags=frozenset({"CLOSED", "NO_DATA"}),
            t_report=as_of_epoch,
        )

        events: dict[tuple[int, int, int], list[tuple[float, HazardState | None]]] = {}
        wet_edges: set[str] = set()
        no_data_edges: set[str] = set()

        if edge_ids is not None:
            keys = [normalize_edge_id(e) for e in edge_ids]
            tuples = [_edge_id_to_tuple(k) for k in keys]
            compiled_edges = [self._store.get_compiled_edge(k) for k in keys]
            for edge_str, edge_tuple, compiled in zip(keys, tuples, compiled_edges):
                prev: HazardState | None = None
                edge_events: list[tuple[float, HazardState | None]] = []
                for epoch, forcing in zip(epochs, forcings):
                    h = self._build_forecast(compiled, forcing)[0].h_water_m
                    if h is None:
                        no_data_edges.add(edge_str)
                        state: HazardState | None = (
                            block_state if no_data_policy == "block" else None
                        )
                    elif h > min_depth_m:
                        wet_edges.add(edge_str)
                        state = HazardState(depth_m=h, t_report=as_of_epoch)
                    else:
                        state = None
                    if state != prev:
                        edge_events.append((epoch, state))
                        prev = state
                if edge_events:
                    events[edge_tuple] = edge_events
        else:
            # Vectorized fast path across the full graph (21,928 edges in milliseconds).
            all_ids = self._store.edge_ids
            n_times = len(forcings)
            n_edges = len(all_ids)
            depth_matrix = np.empty((n_times, n_edges), dtype=np.float64)
            valid_matrix = np.empty((n_times, n_edges), dtype=np.bool_)
            for t_idx, forcing in enumerate(forcings):
                depths, valid_mask = self._depth_arrays(forcing)
                depth_matrix[t_idx] = depths
                valid_matrix[t_idx] = valid_mask

            ever_no_data = ~np.all(valid_matrix, axis=0)
            ever_wet = np.any(valid_matrix & (depth_matrix > min_depth_m), axis=0)
            no_data_indices = np.flatnonzero(ever_no_data)
            for idx in no_data_indices:
                no_data_edges.add(all_ids[int(idx)])

            active_mask = ever_wet | ever_no_data if no_data_policy == "block" else ever_wet
            active_indices = np.flatnonzero(active_mask)

            edge_tuples = self._store._vec_edge_tuples
            state_by_depth: dict[float, Any] = {}
            events_by_signature: dict[tuple[float, ...], list[tuple[float, Any]]] = {}
            block_policy = no_data_policy == "block"

            # Encode invalid entries as -1.0 and dry entries as 0.0 to share identical trajectories
            # (e.g. thousands of elevated edges experiencing the exact same ponding curve).
            encoded = np.where(
                valid_matrix,
                np.where(depth_matrix > min_depth_m, depth_matrix, 0.0),
                -1.0,
            )

            for raw_idx in active_indices:
                idx = int(raw_idx)
                edge_str = all_ids[idx]
                edge_tuple = edge_tuples[idx]
                if edge_tuple is None:
                    edge_tuple = _edge_id_to_tuple(edge_str)
                if ever_wet[idx]:
                    wet_edges.add(edge_str)
                sig = tuple(encoded[:, idx].tolist())
                cached_events = events_by_signature.get(sig)
                if cached_events is None:
                    prev = None
                    built: list[tuple[float, Any]] = []
                    for code, epoch in zip(sig, epochs):
                        if code < 0.0:
                            state = block_state if block_policy else None
                        elif code > 0.0:
                            state = state_by_depth.get(code)
                            if state is None:
                                state = HazardState(depth_m=code, t_report=as_of_epoch)
                                state_by_depth[code] = state
                        else:
                            state = None
                        if state is not prev:
                            built.append((epoch, state))
                            prev = state
                    events_by_signature[sig] = built
                    cached_events = built
                if cached_events:
                    events[edge_tuple] = cached_events

        overlay = ForecastOverlay(events, stale=stale)
        return ForecastOverlayBundle(
            overlay=overlay,
            timestamps_utc=tuple(timestamps),
            graph_version=self.graph_version,
            as_of=self._as_of,
            wet_edge_count=len(wet_edges),
            no_data_edge_count=len(no_data_edges),
            no_data_edge_ids=tuple(sorted(no_data_edges)),
            stale=stale,
            no_data_policy=no_data_policy,
            model_status=self._forcing.model_status,
        )

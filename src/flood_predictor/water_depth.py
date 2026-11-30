"""Uncalibrated M5 baseline; road elevation is supplied by M2.

Historical reconstruction from downloaded rain and Phu An observations is supported.
This module does not turn historical observations into an as-issued forecast.
"""

import argparse
import csv
import json
import math
from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .history import load_phu_an_observations


def _number(name, value, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")


def _utc(value):
    value = datetime.fromisoformat(value) if isinstance(value, str) else value
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone, e.g. 2026-02-21T07:00:00+07:00")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class WaterDepthResult:
    h_water_m: float | None
    tidal_depth_m: float | None
    rain_ponding_m: float | None
    road_elevation_m: float
    tide_level_in_road_datum_m: float | None
    rainfall_mm: float | None
    duration_hours: float
    drainage_capacity_mm_h: float
    basin_connected: bool
    tide_to_road_offset_m: float
    status: str
    reason_codes: tuple[str, ...]
    runoff_accumulation_ratio: float = 1.0


@dataclass(frozen=True)
class DepthUncertainty:
    """Propagated uncertainty quantiles (P10 / P50 / P90) in metres."""

    h_p10_m: float | None
    h_p50_m: float | None
    h_p90_m: float | None
    sigma_m: float | None


_Z90 = 1.2815515655446004


def estimate_depth_uncertainty(
    *,
    h_water_m: float | None,
    tidal_depth_m: float | None,
    rain_ponding_m: float | None,
    road_elevation_m: float | None = None,
    tide_in_road_datum_m: float | None = None,
    basin_connected: bool = True,
    elevation_sigma_m: float = 0.25,
    tide_sigma_m: float = 0.168,
    rain_rel_sigma: float = 0.25,
) -> DepthUncertainty:
    """Estimate P10/P50/P90 water depth bounds from DEM, tide, and rain errors.

    Near the tidal flooding threshold (road within +/- 2*sigma of water surface),
    tidal uncertainty contributes even when point-estimate tidal_depth_m == 0,
    preventing false confidence when H_water is just below H_safe.
    """
    if h_water_m is None:
        return DepthUncertainty(None, None, None, None)
    var = 0.0
    if rain_ponding_m is not None and rain_ponding_m > 0.0:
        rain_sig = max(0.01, rain_rel_sigma * rain_ponding_m)
        var += rain_sig * rain_sig
    tidal_var = elevation_sigma_m * elevation_sigma_m + tide_sigma_m * tide_sigma_m
    if basin_connected and tide_in_road_datum_m is not None and road_elevation_m is not None:
        freeboard = road_elevation_m - tide_in_road_datum_m
        tidal_sig = math.sqrt(tidal_var)
        if freeboard <= 0.0:
            var += tidal_var
        elif freeboard < 2.0 * tidal_sig:
            # Smoothly taper tidal variance contribution as freeboard rises above 0.
            weight = 1.0 - freeboard / (2.0 * tidal_sig)
            var += (weight * weight) * tidal_var
    elif tidal_depth_m is not None and tidal_depth_m > 0.0:
        var += tidal_var
    sigma = math.sqrt(var)
    p50 = max(0.0, float(h_water_m))
    p10 = max(0.0, p50 - _Z90 * sigma)
    p90 = max(0.0, p50 + _Z90 * sigma)
    return DepthUncertainty(round(p10, 4), round(p50, 4), round(p90, 4), round(sigma, 4))


def _compile_drainage_params(drainage_model: dict | None) -> tuple | None:
    """Pre-extract scalar parameters from a validated drainage_model dict."""
    if not drainage_model or not drainage_model.get("enabled", False):
        return None
    heavy_lo = float(drainage_model.get("heavy_rain_threshold_mm_h", 70.0))
    heavy_hi = float(drainage_model.get("heavy_rain_saturation_mm_h", 80.0))
    heavy_cap_cfg = float(drainage_model.get("heavy_rain_capacity_mm_h", 22.5))
    tide_choke = float(drainage_model.get("tide_choke_threshold_m", 1.32))
    tide_block = float(drainage_model.get("tide_full_block_m", 1.60))
    high_max = float(drainage_model.get("high_tide_max_capacity_mm_h", 10.0))
    high_min = float(drainage_model.get("high_tide_min_capacity_mm_h", 0.0))
    smooth_transition = bool(
        drainage_model.get("smooth_transition", False)
        or drainage_model.get("method") == "tide_rain_smooth"
    )
    max_fb_raw = drainage_model.get("tide_choke_max_freeboard_m")
    has_fb = max_fb_raw is not None
    max_fb = float(max_fb_raw) if has_fb else 0.0
    full_fb_raw = drainage_model.get("tide_choke_full_freeboard_m") if has_fb else None
    full_fb = 0.0 if full_fb_raw is None else float(full_fb_raw)
    return (
        heavy_lo,
        heavy_hi,
        heavy_hi - heavy_lo,
        heavy_cap_cfg,
        tide_choke,
        tide_block,
        tide_block - tide_choke,
        high_max,
        high_min,
        smooth_transition,
        has_fb,
        max_fb,
        full_fb,
        max_fb - full_fb,
    )


def simulate_ponding_state(
    *,
    step_rain_mm: list[float] | tuple[float, ...],
    step_tide_m: list[float | None] | tuple[float | None, ...],
    step_hours: float = 0.25,
    road_elevation_m: float,
    drainage_capacity_mm_h: float = 0.0,
    basin_connected: bool = True,
    tide_to_road_offset_m: float = 0.0,
    runoff_accumulation_ratio: float = 1.0,
    drainage_model: dict | None = None,
    initial_storage_m: float = 0.0,
    recession_scale: float = 1.0,
    _validated: bool = False,
    _compiled_drainage: tuple | None = None,
) -> list[float]:
    """B1 stateful street-ponding balance across sequential steps of ``step_hours``.

    S_{k+1} = max(0, S_k + (P_k - C_drain_eff * dt) * alpha / 1000) during accumulation,
    and drains standing water during recession proportional to ``C_drain_eff`` so
    water recedes gradually after heavy rain and stays trapped while tide chokes outfalls.
    """
    if not _validated:
        _number("step_hours", step_hours, minimum=0)
        if step_hours == 0:
            raise ValueError("step_hours must be positive")
        _number("initial_storage_m", initial_storage_m, minimum=0)
        _number("recession_scale", recession_scale, minimum=0)
    if len(step_rain_mm) != len(step_tide_m):
        raise ValueError("step_rain_mm and step_tide_m must have equal length")

    if _compiled_drainage is not None:
        dm_params = _compiled_drainage
    else:
        dm_enabled = bool(drainage_model and drainage_model.get("enabled", False))
        if dm_enabled and not _validated:
            validate_drainage_model(drainage_model)
        dm_params = _compile_drainage_params(drainage_model) if dm_enabled else None

    storage = float(initial_storage_m)
    history: list[float] = []
    normal_cap = float(drainage_capacity_mm_h)
    inv_step_h = 1.0 / float(step_hours)
    accum_factor = float(runoff_accumulation_ratio) / 1000.0
    recess_factor = accum_factor * float(recession_scale)

    if dm_params is None or normal_cap == 0.0:
        drain_step = normal_cap * step_hours
        for rain_mm in step_rain_mm:
            r_val = float(rain_mm)
            if storage == 0.0 and r_val == 0.0:
                history.append(0.0)
                continue
            net_mm = r_val - drain_step
            if net_mm >= 0.0:
                storage += net_mm * accum_factor
            else:
                storage = max(0.0, storage + net_mm * recess_factor)
            history.append(storage)
        return history

    (
        heavy_lo,
        heavy_hi,
        heavy_span,
        heavy_cap_cfg,
        tide_choke,
        tide_block,
        tide_span,
        high_max,
        high_min,
        smooth_transition,
        has_fb_cfg,
        max_fb,
        full_fb,
        fb_span,
    ) = dm_params
    heavy_cap = normal_cap if normal_cap < heavy_cap_cfg else heavy_cap_cfg
    has_fb = has_fb_cfg and road_elevation_m is not None
    road_elev_minus_offset = float(road_elevation_m) - float(tide_to_road_offset_m) if has_fb else 0.0

    for rain_mm, tide_m in zip(step_rain_mm, step_tide_m):
        r_val = float(rain_mm)
        if storage == 0.0 and r_val == 0.0:
            history.append(0.0)
            continue
        intensity_mm_h = r_val * inv_step_h
        if intensity_mm_h <= heavy_lo:
            low_tide_eff = normal_cap
        elif intensity_mm_h >= heavy_hi or heavy_span == 0.0:
            low_tide_eff = heavy_cap
        else:
            low_tide_eff = normal_cap - ((intensity_mm_h - heavy_lo) / heavy_span) * (normal_cap - heavy_cap)

        if basin_connected and tide_m is not None and tide_m > tide_choke:
            if tide_m >= tide_block or tide_span == 0.0:
                tide_cap = high_min
            elif smooth_transition:
                frac = (tide_m - tide_choke) / tide_span
                smooth = frac * frac * (3.0 - 2.0 * frac)
                min_cap = min(low_tide_eff, high_min)
                tide_cap = low_tide_eff - smooth * (low_tide_eff - min_cap)
            else:
                frac = (tide_m - tide_choke) / tide_span
                tide_cap = high_max - frac * (high_max - high_min)
            choked_cap = min(low_tide_eff, tide_cap)
            if has_fb:
                freeboard = road_elev_minus_offset - float(tide_m)
                if freeboard <= full_fb:
                    eff_c = choked_cap
                elif freeboard >= max_fb:
                    eff_c = low_tide_eff
                else:
                    w = (max_fb - freeboard) / fb_span
                    eff_c = low_tide_eff - w * (low_tide_eff - choked_cap)
            else:
                eff_c = choked_cap
        else:
            eff_c = low_tide_eff

        net_mm = r_val - eff_c * step_hours
        if net_mm >= 0.0:
            storage += net_mm * accum_factor
        else:
            storage = max(0.0, storage + net_mm * recess_factor)
        history.append(storage)
    return history


def validate_drainage_model(cfg):
    """Validate optional dynamic C_drain regime configuration.

    Models urban sewer capacity across three physical operating regimes:
    1. Low tide (``tide <= tide_choke_threshold_m``) & normal rain: base capacity (~25-30 mm/h).
    2. Heavy rain exceeding design frequency (``> 70-80 mm/h``): saturated capacity (~20-25 mm/h).
    3. High tide (``tide > tide_choke_threshold_m``): outfall backwater drops capacity to
       ``high_tide_max_capacity_mm_h`` (~10 mm/h) down to ``high_tide_min_capacity_mm_h`` (0 mm/h)
       at ``tide >= tide_full_block_m``.
    """
    if cfg is None:
        return None
    if not isinstance(cfg, dict):
        raise ValueError("drainage_model must be a JSON object")
    if not isinstance(cfg.get("enabled", True), bool):
        raise ValueError("drainage_model.enabled must be boolean")
    if not cfg.get("enabled", True):
        return cfg
    method = cfg.get("method", "tide_rain_regime")
    if method not in ("tide_rain_regime", "tide_rain_smooth"):
        raise ValueError("drainage_model.method must be 'tide_rain_regime' or 'tide_rain_smooth'")
    if "smooth_transition" in cfg and not isinstance(cfg["smooth_transition"], bool):
        raise ValueError("drainage_model.smooth_transition must be boolean")
    low_cap = cfg.get("low_tide_capacity_mm_h", 27.5)
    heavy_lo = cfg.get("heavy_rain_threshold_mm_h", 70.0)
    heavy_hi = cfg.get("heavy_rain_saturation_mm_h", 80.0)
    heavy_cap = cfg.get("heavy_rain_capacity_mm_h", 22.5)
    tide_choke = cfg.get("tide_choke_threshold_m", 1.32)
    tide_block = cfg.get("tide_full_block_m", 1.60)
    high_max = cfg.get("high_tide_max_capacity_mm_h", 10.0)
    high_min = cfg.get("high_tide_min_capacity_mm_h", 0.0)
    for name, val, minimum in (
        ("drainage_model.low_tide_capacity_mm_h", low_cap, 0),
        ("drainage_model.heavy_rain_threshold_mm_h", heavy_lo, 0),
        ("drainage_model.heavy_rain_saturation_mm_h", heavy_hi, 0),
        ("drainage_model.heavy_rain_capacity_mm_h", heavy_cap, 0),
        ("drainage_model.tide_choke_threshold_m", tide_choke, None),
        ("drainage_model.tide_full_block_m", tide_block, None),
        ("drainage_model.high_tide_max_capacity_mm_h", high_max, 0),
        ("drainage_model.high_tide_min_capacity_mm_h", high_min, 0),
    ):
        _number(name, val, minimum=minimum)
    if heavy_hi < heavy_lo:
        raise ValueError("drainage_model.heavy_rain_saturation_mm_h must be >= heavy_rain_threshold_mm_h")
    if tide_block < tide_choke:
        raise ValueError("drainage_model.tide_full_block_m must be >= tide_choke_threshold_m")
    if high_min > high_max:
        raise ValueError("drainage_model.high_tide_min_capacity_mm_h must be <= high_tide_max_capacity_mm_h")
    full_fb = cfg.get("tide_choke_full_freeboard_m")
    max_fb = cfg.get("tide_choke_max_freeboard_m")
    if full_fb is not None and max_fb is None:
        raise ValueError("drainage_model.tide_choke_max_freeboard_m must be set when tide_choke_full_freeboard_m is specified")
    if max_fb is not None:
        resolved_full = 0.0 if full_fb is None else full_fb
        _number("drainage_model.tide_choke_full_freeboard_m", resolved_full, minimum=None)
        _number("drainage_model.tide_choke_max_freeboard_m", max_fb, minimum=None)
        if max_fb < resolved_full:
            raise ValueError("drainage_model.tide_choke_max_freeboard_m must be >= tide_choke_full_freeboard_m")
    return cfg


def effective_drainage_capacity_mm_h(
    *,
    base_drainage_mm_h: float,
    tide_level_m: float | None,
    rainfall_mm: float | None,
    duration_hours: float = 1.0,
    basin_connected: bool = True,
    drainage_model: dict | None = None,
    road_elevation_m: float | None = None,
    tide_to_road_offset_m: float = 0.0,
    _validated: bool = False,
) -> float:
    """Resolve effective C_drain (mm/h) for the current tide and rainfall regime.

    When ``drainage_model`` is omitted or disabled, returns ``base_drainage_mm_h``
    unchanged. When enabled, never exceeds ``base_drainage_mm_h`` so clogged edge/zone
    overrides remain respected. When ``smooth_transition=True`` (or
    ``method='tide_rain_smooth'``), high-tide outfall choking transitions C1-smoothly
    from ``low_tide_eff`` at ``tide_choke_threshold_m`` down to
    ``high_tide_min_capacity_mm_h`` at ``tide_full_block_m``, eliminating step-jump
    discontinuities in ``dH/dt``. When ``road_elevation_m`` and
    ``tide_choke_max_freeboard_m`` are provided, high-tide outfall choking
    attenuates smoothly to zero as road freeboard increases.
    """
    if not _validated:
        _number("base_drainage_mm_h", base_drainage_mm_h, minimum=0)
        if road_elevation_m is not None:
            _number("road_elevation_m", road_elevation_m)
        _number("tide_to_road_offset_m", tide_to_road_offset_m)
    if not drainage_model or not drainage_model.get("enabled", False):
        return float(base_drainage_mm_h)
    if not _validated:
        validate_drainage_model(drainage_model)

    normal_cap = float(base_drainage_mm_h)
    if normal_cap == 0.0:
        return 0.0

    # Regime 1 & 2: Low tide (or basin-disconnected) with heavy-rain inlet saturation.
    if rainfall_mm is None:
        low_tide_eff = normal_cap
    else:
        intensity_mm_h = float(rainfall_mm) / float(duration_hours)
        heavy_lo = float(drainage_model.get("heavy_rain_threshold_mm_h", 70.0))
        heavy_hi = float(drainage_model.get("heavy_rain_saturation_mm_h", 80.0))
        heavy_cap = min(normal_cap, float(drainage_model.get("heavy_rain_capacity_mm_h", 22.5)))
        if intensity_mm_h <= heavy_lo:
            low_tide_eff = normal_cap
        elif intensity_mm_h >= heavy_hi or heavy_hi == heavy_lo:
            low_tide_eff = heavy_cap
        else:
            frac = (intensity_mm_h - heavy_lo) / (heavy_hi - heavy_lo)
            low_tide_eff = normal_cap - frac * (normal_cap - heavy_cap)

    # Regime 3: High tide (> 1.32 m) backwater chokes sewer outfalls down to 0-10 mm/h,
    # attenuated by road freeboard above local water level when configured.
    tide_choke = float(drainage_model.get("tide_choke_threshold_m", 1.32))
    tide_block = float(drainage_model.get("tide_full_block_m", 1.60))
    high_max = float(drainage_model.get("high_tide_max_capacity_mm_h", 10.0))
    high_min = float(drainage_model.get("high_tide_min_capacity_mm_h", 0.0))
    smooth_transition = bool(
        drainage_model.get("smooth_transition", False)
        or drainage_model.get("method") == "tide_rain_smooth"
    )
    if basin_connected and tide_level_m is not None and tide_level_m > tide_choke:
        if tide_level_m >= tide_block or tide_block == tide_choke:
            tide_cap = high_min
        elif smooth_transition:
            frac = (tide_level_m - tide_choke) / (tide_block - tide_choke)
            smooth = frac * frac * (3.0 - 2.0 * frac)
            tide_cap = low_tide_eff - smooth * (low_tide_eff - min(low_tide_eff, high_min))
        else:
            frac = (tide_level_m - tide_choke) / (tide_block - tide_choke)
            tide_cap = high_max - frac * (high_max - high_min)
        choked_cap = min(low_tide_eff, tide_cap)
        max_fb_raw = drainage_model.get("tide_choke_max_freeboard_m")
        if road_elevation_m is not None and max_fb_raw is not None:
            max_fb = float(max_fb_raw)
            full_fb_raw = drainage_model.get("tide_choke_full_freeboard_m")
            full_fb = 0.0 if full_fb_raw is None else float(full_fb_raw)
            freeboard = float(road_elevation_m) - (float(tide_level_m) + float(tide_to_road_offset_m))
            if freeboard <= full_fb:
                w = 1.0
            elif freeboard >= max_fb:
                w = 0.0
            else:
                w = (max_fb - freeboard) / (max_fb - full_fb)
            return low_tide_eff - w * (low_tide_eff - choked_cap)
        return choked_cap

    return low_tide_eff


def calculate_h_water(*, road_elevation_m: float, tide_level_m: float | None,
                      rainfall_mm: float | None, duration_hours: float = 1.0,
                      drainage_capacity_mm_h: float = 0.0, basin_connected: bool = True,
                      tide_to_road_offset_m: float = 0.0,
                      runoff_accumulation_ratio: float = 1.0,
                      drainage_model: dict | None = None,
                      _validated: bool = False) -> WaterDepthResult:
    """Calculate the report's B0 baseline, in metres above the road.

    H = I_basin * max(0, tide + offset - road_elevation)
        + max(0, rainfall_mm - C_drain_eff * duration_hours) * runoff_accumulation_ratio / 1000

    `rainfall_mm` is the TOTAL over the window, not mm/h or rain probability.
    Offset converts the tide's datum to M2's road datum; default 0 assumes agreement.
    When `drainage_model` is provided and enabled, `C_drain_eff` adjusts dynamically
    for tidal outfall choking (> 1.32 m) and heavy-rain inlet saturation (> 70-80 mm/h).
    No ponding state is carried between calls. Missing inputs never mean dry.
    """
    if not _validated:
        _number("road_elevation_m", road_elevation_m)
        _number("tide_to_road_offset_m", tide_to_road_offset_m)
        _number("duration_hours", duration_hours, minimum=0)
        _number("drainage_capacity_mm_h", drainage_capacity_mm_h, minimum=0)
        _number("runoff_accumulation_ratio", runoff_accumulation_ratio, minimum=0)
        if duration_hours == 0:
            raise ValueError("duration_hours must be positive")
        if not isinstance(basin_connected, bool):
            raise ValueError("basin_connected must be bool")
        if tide_level_m is not None:
            _number("tide_level_m", tide_level_m)
        if rainfall_mm is not None:
            _number("rainfall_mm", rainfall_mm, minimum=0)
    eff_drainage = effective_drainage_capacity_mm_h(
        base_drainage_mm_h=drainage_capacity_mm_h,
        tide_level_m=tide_level_m,
        rainfall_mm=rainfall_mm,
        duration_hours=duration_hours,
        basin_connected=basin_connected,
        drainage_model=drainage_model,
        road_elevation_m=road_elevation_m,
        tide_to_road_offset_m=tide_to_road_offset_m,
        _validated=_validated,
    )
    tide = tide_level_m + tide_to_road_offset_m if tide_level_m is not None else None
    tidal_depth = (max(0.0, tide - road_elevation_m) if tide is not None else None) if basin_connected else 0.0
    ponding = max(0.0, rainfall_mm - eff_drainage * duration_hours) * runoff_accumulation_ratio / 1000 if rainfall_mm is not None else None
    reasons = []
    if basin_connected and tide is None:
        reasons.append("MISSING_TIDE")
    if ponding is None:
        reasons.append("MISSING_RAIN")
    total = tidal_depth + ponding if not reasons else None
    if any(value is not None and not math.isfinite(value) for value in (tide, tidal_depth, ponding, total)):
        raise ValueError("Inputs overflowed the water depth calculation")
    return WaterDepthResult(total, tidal_depth, ponding, road_elevation_m, tide, rainfall_mm,
                            duration_hours, eff_drainage, basin_connected, tide_to_road_offset_m,
                            "NO_DATA" if reasons else "UNCALIBRATED", tuple(reasons),
                            runoff_accumulation_ratio)


class HistoricalWaterEstimator:
    """Load files once, then estimate many M2 road edges without web access.

    Linear interpolation of alternating extrema is a configurable approximation.
    No extrapolation, gap filling in rainfall, or mixing forecasts with observations.
    """

    def __init__(self, hourly_csv, phu_an_csv):
        self.hourly_csv = str(Path(hourly_csv).resolve())
        self.phu_an_csv = str(Path(phu_an_csv).resolve())
        _, self._tide = load_phu_an_observations(phu_an_csv)
        self._tide_times = sorted(self._tide)
        rainfall = {}
        with Path(hourly_csv).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not {"time_utc", "precipitation_mm"}.issubset(reader.fieldnames or []):
                raise ValueError("Rain CSV needs time_utc and precipitation_mm columns")
            for row in reader:
                end = _utc(row["time_utc"])
                start = _utc(row["precipitation_interval_start_utc"]) if row.get("precipitation_interval_start_utc") else end - timedelta(hours=1)
                if end - start != timedelta(hours=1):
                    raise ValueError("Expected one-hour precipitation intervals")
                if end in rainfall:
                    raise ValueError("Duplicate rainfall interval")
                amount = float(row["precipitation_mm"]) if row["precipitation_mm"].strip() else None
                if amount is not None:
                    _number("precipitation_mm", amount, minimum=0)
                rainfall[end] = (start, amount)
        self._rain = rainfall
        self._rain_times = sorted(rainfall)
        for left, right in zip(self._rain_times, self._rain_times[1:]):
            if rainfall[right][0] < left:
                raise ValueError("Overlapping rainfall intervals")

    @classmethod
    def from_series(cls, rainfall, tide):
        """Reuse normalized series in batch pipelines; no repeated CSV reads per edge.

        rainfall maps UTC hourly interval ends to precipitation totals (mm or None).
        tide uses the normalized load_phu_an_observations result.
        """
        instance = cls.__new__(cls)
        instance.hourly_csv = instance.phu_an_csv = "in_memory"
        instance._tide = {_utc(t): row for t, row in tide.items()}
        instance._tide_times = sorted(instance._tide)
        instance._rain = {}
        for timestamp, amount in rainfall.items():
            end = _utc(timestamp)
            if amount is not None:
                _number("precipitation_mm", amount, minimum=0)
            if end in instance._rain:
                raise ValueError("Duplicate rainfall interval")
            instance._rain[end] = (end - timedelta(hours=1), amount)
        instance._rain_times = sorted(instance._rain)
        if any((right - left).total_seconds() < 3600 for left, right in
               zip(instance._rain_times, instance._rain_times[1:])):
            raise ValueError("Overlapping rainfall intervals")
        return instance

    def rainfall_at(self, at, window_hours=1):
        _number("window_hours", window_hours, minimum=0)
        if not window_hours:
            raise ValueError("window_hours must be positive")
        return self._rainfall(_utc(at), window_hours)

    def tide_at(self, at, max_gap_hours=12, interpolate=True, *, method="linear", harmonic_guide=None):
        _number("max_gap_hours", max_gap_hours, minimum=0)
        if not max_gap_hours:
            raise ValueError("max_gap_hours must be positive")
        if method not in ("linear", "cosine", "harmonic_residual"):
            raise ValueError("Tide interpolation method must be 'linear', 'cosine', or 'harmonic_residual'")
        return self._tide_at(_utc(at), max_gap_hours, interpolate, method=method, harmonic_guide=harmonic_guide)

    def _rainfall(self, at, window_hours):
        beginning = at - timedelta(hours=window_hours)
        cursor, total, partial = beginning, 0.0, False
        index = bisect_right(self._rain_times, beginning)
        for end in self._rain_times[index:]:
            start, amount = self._rain[end]
            if start >= at:
                break
            left, right = max(start, beginning), min(end, at)
            if left != cursor or amount is None:
                return None, "MISSING_RAIN_INTERVAL"
            seconds = (right - left).total_seconds()
            total += amount * seconds / 3600
            partial = partial or seconds < 3600
            cursor = right
            if cursor == at:
                return total, "uniform_within_hour" if partial else "hourly_total"
        return None, "MISSING_RAIN_INTERVAL"

    def _tide_at(self, at, max_gap_hours, interpolate, *, method="linear", harmonic_guide=None):
        index = bisect_left(self._tide_times, at)
        if index < len(self._tide_times) and self._tide_times[index] == at:
            row = self._tide[at]
            return row["phu_an_level_m"], {"method": "observed_extremum", "points": [dict(time_utc=at.isoformat(), **row)]}
        if not interpolate:
            return None, {"method": "unavailable", "reason": "NO_EXACT_TIDE_OBSERVATION"}
        if index == 0 or index == len(self._tide_times):
            return None, {"method": "unavailable", "reason": "TIDE_NOT_BRACKETED"}
        left, right = self._tide_times[index - 1:index + 1]
        a, b = self._tide[left], self._tide[right]
        gap = (right - left).total_seconds() / 3600
        if gap > max_gap_hours:
            return None, {"method": "unavailable", "reason": "TIDE_GAP_TOO_LARGE", "gap_hours": gap}
        if a["phu_an_event_type"] == b["phu_an_event_type"]:
            return None, {"method": "unavailable", "reason": "NON_ALTERNATING_EXTREMA"}
        fraction = (at - left).total_seconds() / (right - left).total_seconds()
        if method == "harmonic_residual" and harmonic_guide is not None:
            h_left, h_at, h_right = harmonic_guide.predict([left, at, right])
            res_left = a["phu_an_level_m"] - h_left
            res_right = b["phu_an_level_m"] - h_right
            level = h_at + res_left + fraction * (res_right - res_left)
            method_name = "harmonic_residual_between_extrema"
        elif method == "cosine":
            weight = 0.5 * (1.0 - math.cos(math.pi * fraction))
            level = a["phu_an_level_m"] + weight * (b["phu_an_level_m"] - a["phu_an_level_m"])
            method_name = "cosine_between_extrema"
        else:
            level = a["phu_an_level_m"] + fraction * (b["phu_an_level_m"] - a["phu_an_level_m"])
            method_name = "linear_between_extrema"
        return level, {"method": method_name, "gap_hours": gap,
                       "points": [dict(time_utc=left.isoformat(), **a), dict(time_utc=right.isoformat(), **b)]}

    def estimate(self, *, at: datetime | str, road_elevation_m: float,
                 rain_window_hours: float = 1.0, drainage_capacity_mm_h: float = 0.0,
                 basin_connected: bool = True, tide_to_road_offset_m: float = 0.0,
                 max_tide_gap_hours: float = 12.0, interpolate_tide: bool = True,
                 runoff_accumulation_ratio: float = 1.0) -> dict:
        """Historical B0 estimate at t0; elevation/basin mask come from M2.

        Uses the latest bulletin revisions, including observations published after t0.
        Therefore the result is a historical reconstruction, not a live prediction.
        """
        at = _utc(at)
        for name, value in (("rain_window_hours", rain_window_hours), ("max_tide_gap_hours", max_tide_gap_hours)):
            _number(name, value, minimum=0)
            if value == 0:
                raise ValueError(f"{name} must be positive")
        if not isinstance(interpolate_tide, bool):
            raise ValueError("interpolate_tide must be bool")
        rain, rain_method = self._rainfall(at, rain_window_hours)
        tide, provenance = self._tide_at(at, max_tide_gap_hours, interpolate_tide) if basin_connected else (None, {"method": "not_required"})
        result = asdict(calculate_h_water(
            road_elevation_m=road_elevation_m, tide_level_m=tide, rainfall_mm=rain,
            duration_hours=rain_window_hours, drainage_capacity_mm_h=drainage_capacity_mm_h,
            basin_connected=basin_connected, tide_to_road_offset_m=tide_to_road_offset_m,
            runoff_accumulation_ratio=runoff_accumulation_ratio))
        result.update(time_utc=at.isoformat(), mode="historical_reconstruction", model_version="b0-v1",
                      tide_input=provenance, rain_method=rain_method,
                      rain_window_start_utc=(at - timedelta(hours=rain_window_hours)).isoformat(),
                      sources={"hourly_csv": self.hourly_csv, "phu_an_csv": self.phu_an_csv},
                      assumptions=["Phu An level represents the edge's local tide before applying the datum offset.",
                                   "Datum offset, basin connectivity and drainage are supplied assumptions, not calibrated parameters.",
                                   "Additive tide plus excess rainfall; no carried ponding state or hydraulic simulation."])
        return result


def main():
    parser = argparse.ArgumentParser(description="Estimate historical H_water from rain, Phu An and an M2 road elevation")
    parser.add_argument("--hourly-csv", required=True)
    parser.add_argument("--phu-an-csv", required=True, help="Observed extrema CSV (not forecasts)")
    parser.add_argument("--at", required=True, help="ISO timestamp including timezone")
    parser.add_argument("--road-elevation-m", type=float, required=True)
    parser.add_argument("--rain-window-hours", type=float, default=1)
    parser.add_argument("--drainage-capacity-mm-h", type=float, default=0)
    parser.add_argument("--tide-to-road-offset-m", type=float, default=0)
    parser.add_argument("--max-tide-gap-hours", type=float, default=12)
    parser.add_argument("--no-tidal-connection", action="store_true")
    parser.add_argument("--no-interpolation", action="store_true")
    parser.add_argument("--output", help="Optional JSON output file")
    args = parser.parse_args()
    try:
        estimator = HistoricalWaterEstimator(args.hourly_csv, args.phu_an_csv)
        result = estimator.estimate(
            at=args.at, road_elevation_m=args.road_elevation_m,
            rain_window_hours=args.rain_window_hours, drainage_capacity_mm_h=args.drainage_capacity_mm_h,
            basin_connected=not args.no_tidal_connection, tide_to_road_offset_m=args.tide_to_road_offset_m,
            max_tide_gap_hours=args.max_tide_gap_hours, interpolate_tide=not args.no_interpolation)
        output = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        if args.output:
            path = Path(args.output)
            if path.resolve() in (Path(args.hourly_csv).resolve(), Path(args.phu_an_csv).resolve()):
                raise ValueError("Output cannot overwrite an input CSV")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(output, encoding="utf-8")
        print(output)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    return 2 if result["status"] == "NO_DATA" else 0


if __name__ == "__main__":
    raise SystemExit(main())

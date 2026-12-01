"""Water rising rate (dH/dt), Safety Buffer, and Point-of-No-Return assessment (M5).

Builds on ``FutureFloodForecaster`` to compute:
1. Local water rising rate ``dH/dt`` (m/s, m/h, cm/min) decomposed into tidal
   and rainfall-ponding components.
2. Exact time-to-unsafe (when ``H_water(e, t) >= H_safe``, QĐ3C/QĐ18) via lookahead sampling
   plus bisection refinement on the true M5 forecast curve, and remaining
   ``Safety Buffer = time_to_unsafe_s - crossing_time_s``.
3. Route-level **Point of No Return** scan identifying the first threatened
   low-lying segment and the last safe escape junction upstream for alert
   modules (``smartroute.alerts``) and live sudden-rain-surge demos.

Preserves M5 scientific invariants: ``None`` means ``NO_DATA`` and is never
silently treated as dry or safe.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import TYPE_CHECKING, Any, Literal

from .future_forecast import (
    EdgeIdLike,
    TimestampLike,
    normalize_edge_id,
    normalize_timestamp,
)

if TYPE_CHECKING:
    from .future_forecast import EdgeWaterForecast, FutureFloodForecaster

RateMethod = Literal["forward", "central", "backward"]
RouteAlertLevel = Literal["NONE", "WARNING", "CRITICAL"]

# Rates with |dH/dt| <= 1e-7 m/s (~0.36 mm/h) are classified as STEADY to avoid
# floating-point noise on flat dry or constant-ponding curves.
STEADY_RATE_TOL_MPS: float = 1e-7
DEFAULT_RATE_WINDOW_MINUTES: float = 15.0
DEFAULT_HORIZON_MINUTES: int = 120
DEFAULT_STEP_MINUTES: int = 5
DEFAULT_WARNING_BUFFER_S: float = 300.0
DEFAULT_BISECTION_TOLERANCE_S: float = 1.0
DEFAULT_SPEED_MPS: float = 8.33


class WaterTrend(str, Enum):
    """Direction of predicted water depth change."""

    RISING = "RISING"
    FALLING = "FALLING"
    STEADY = "STEADY"
    NO_DATA = "NO_DATA"


class SafetyBufferStatus(str, Enum):
    """Deontic safety classification of a road edge against ``H_safe``."""

    SAFE = "SAFE"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    UNSAFE_NOW = "UNSAFE_NOW"
    NO_DATA = "NO_DATA"


_STATUS_SEVERITY: dict[SafetyBufferStatus, int] = {
    SafetyBufferStatus.UNSAFE_NOW: 4,
    SafetyBufferStatus.CRITICAL: 3,
    SafetyBufferStatus.WARNING: 2,
    SafetyBufferStatus.SAFE: 1,
    SafetyBufferStatus.NO_DATA: 0,
}


def resolve_h_safe_m(value: float | Any) -> float:
    """Resolve vehicle clearance threshold ``H_safe`` in metres (inclusive).

    Accepts a nonnegative finite float, a ``smartroute.routing.types.Vehicle``
    enum (``.h_safe``), or a ``VehicleProfile`` object (``.h_safe_m``).
    """
    raw = value
    if not isinstance(raw, (int, float)) or isinstance(raw, bool):
        if hasattr(raw, "h_safe") and not callable(raw.h_safe):
            raw = raw.h_safe
        elif hasattr(raw, "h_safe_m") and not callable(raw.h_safe_m):
            raw = raw.h_safe_m
        else:
            raise ValueError(
                "h_safe_m must be a finite nonnegative number or a Vehicle/VehicleProfile"
            )
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("h_safe_m must be a finite nonnegative number")
    numeric = float(raw)
    if not math.isfinite(numeric) or numeric < 0.0:
        raise ValueError("h_safe_m must be finite and >= 0")
    return numeric


def _validate_positive_finite(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite positive number")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0.0:
        raise ValueError(f"{name} must be finite and > 0")
    return numeric


def _validate_nonnegative_finite(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite nonnegative number")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        raise ValueError(f"{name} must be finite and >= 0")
    return numeric


def _classify_trend(dh_dt_mps: float | None) -> WaterTrend:
    if dh_dt_mps is None:
        return WaterTrend.NO_DATA
    if dh_dt_mps > STEADY_RATE_TOL_MPS:
        return WaterTrend.RISING
    if dh_dt_mps < -STEADY_RATE_TOL_MPS:
        return WaterTrend.FALLING
    return WaterTrend.STEADY


def _parse_osm_edge_nodes(edge_id: str) -> tuple[int, int] | None:
    parts = edge_id.split(":")
    if len(parts) != 3:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


def _water_drag_multiplier(depth_m: float | None, h_safe_m: float, *, threshold_m: float = 0.05) -> float:
    """Dimensionless V3 travel-time drag multiplier (>= 1.0) for standing water."""
    if depth_m is None or not math.isfinite(depth_m) or depth_m <= threshold_m:
        return 1.0
    if h_safe_m <= threshold_m:
        return 3.0
    ratio = min(1.0, (depth_m - threshold_m) / (h_safe_m - threshold_m))
    return 1.0 + 2.0 * ratio


def _format_duration_vi(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    if total < 60:
        return f"{total} giây"
    minutes, rem = divmod(total, 60)
    if rem == 0:
        return f"{minutes} phút"
    return f"{minutes} phút {rem} giây"


@dataclass(frozen=True)
class WaterRisingRate:
    """Predicted local water rising rate ``dH/dt`` for one road edge."""

    edge_id: str
    graph_version: str
    valid_at: datetime
    as_of: datetime
    sample_start_utc: datetime
    sample_end_utc: datetime
    window_seconds: float
    method_used: RateMethod
    h_start_m: float | None
    h_end_m: float | None
    dh_dt_mps: float | None
    dh_dt_m_per_h: float | None
    dh_dt_cm_per_min: float | None
    tidal_dh_dt_mps: float | None
    rain_dh_dt_mps: float | None
    trend: WaterTrend
    data_status: str
    model_status: str
    reason_codes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-safe dictionary with ISO-8601 UTC timestamps."""
        return {
            "edge_id": self.edge_id,
            "graph_version": self.graph_version,
            "valid_at": self.valid_at.isoformat(),
            "as_of": self.as_of.isoformat(),
            "sample_start_utc": self.sample_start_utc.isoformat(),
            "sample_end_utc": self.sample_end_utc.isoformat(),
            "window_seconds": self.window_seconds,
            "method_used": self.method_used,
            "h_start_m": self.h_start_m,
            "h_end_m": self.h_end_m,
            "dh_dt_mps": self.dh_dt_mps,
            "dh_dt_m_per_h": self.dh_dt_m_per_h,
            "dh_dt_cm_per_min": self.dh_dt_cm_per_min,
            "tidal_dh_dt_mps": self.tidal_dh_dt_mps,
            "rain_dh_dt_mps": self.rain_dh_dt_mps,
            "trend": self.trend.value,
            "data_status": self.data_status,
            "model_status": self.model_status,
            "reason_codes": list(self.reason_codes),
        }


@dataclass(frozen=True)
class EdgeSafetyBuffer:
    """Remaining safe time (Safety Buffer) before an edge exceeds ``H_safe``."""

    edge_id: str
    graph_version: str
    valid_at: datetime
    as_of: datetime
    h_safe_m: float
    current_depth_m: float | None
    depth_at_exit_m: float | None
    clearance_margin_m: float | None
    crossing_time_s: float
    dh_dt_mps: float | None
    dh_dt_cm_per_min: float | None
    trend: WaterTrend
    time_to_unsafe_s: float | None
    unsafe_at_utc: datetime | None
    linear_time_to_unsafe_s: float | None
    safety_buffer_s: float | None
    exceeds_horizon: bool
    search_horizon_s: float
    horizon_truncated: bool
    peak_depth_m: float | None
    peak_at_utc: datetime | None
    can_enter_safely: bool | None
    status: SafetyBufferStatus
    data_status: str
    model_status: str
    reason_codes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-safe dictionary with ISO-8601 UTC timestamps."""
        return {
            "edge_id": self.edge_id,
            "graph_version": self.graph_version,
            "valid_at": self.valid_at.isoformat(),
            "as_of": self.as_of.isoformat(),
            "h_safe_m": self.h_safe_m,
            "current_depth_m": self.current_depth_m,
            "depth_at_exit_m": self.depth_at_exit_m,
            "clearance_margin_m": self.clearance_margin_m,
            "crossing_time_s": self.crossing_time_s,
            "dh_dt_mps": self.dh_dt_mps,
            "dh_dt_cm_per_min": self.dh_dt_cm_per_min,
            "trend": self.trend.value,
            "time_to_unsafe_s": self.time_to_unsafe_s,
            "unsafe_at_utc": self.unsafe_at_utc.isoformat() if self.unsafe_at_utc else None,
            "linear_time_to_unsafe_s": self.linear_time_to_unsafe_s,
            "safety_buffer_s": self.safety_buffer_s,
            "exceeds_horizon": self.exceeds_horizon,
            "search_horizon_s": self.search_horizon_s,
            "horizon_truncated": self.horizon_truncated,
            "peak_depth_m": self.peak_depth_m,
            "peak_at_utc": self.peak_at_utc.isoformat() if self.peak_at_utc else None,
            "can_enter_safely": self.can_enter_safely,
            "status": self.status.value,
            "data_status": self.data_status,
            "model_status": self.model_status,
            "reason_codes": list(self.reason_codes),
        }


@dataclass(frozen=True)
class RouteEdgeSafetyEntry:
    """Safety Buffer evaluation for one upcoming edge along an active route."""

    edge_index: int
    edge_id: str
    entry_time_utc: datetime
    exit_time_utc: datetime
    distance_from_start_m: float
    edge_length_m: float
    buffer: EdgeSafetyBuffer

    def to_dict(self) -> dict[str, Any]:
        return {
            "edge_index": self.edge_index,
            "edge_id": self.edge_id,
            "entry_time_utc": self.entry_time_utc.isoformat(),
            "exit_time_utc": self.exit_time_utc.isoformat(),
            "distance_from_start_m": self.distance_from_start_m,
            "edge_length_m": self.edge_length_m,
            "buffer": self.buffer.to_dict(),
        }


@dataclass(frozen=True)
class RouteSafetyAssessment:
    """Point-of-No-Return safety assessment across upcoming edges of a route."""

    area_id: str
    graph_version: str
    evaluated_at_utc: datetime
    as_of: datetime
    h_safe_m: float
    alert_level: RouteAlertLevel
    point_of_no_return: bool
    reroute_suggested: bool
    threat_status: SafetyBufferStatus
    first_threat_edge_index: int | None
    first_threat_edge_id: str | None
    first_threat: EdgeSafetyBuffer | None
    distance_to_threat_m: float | None
    time_to_threat_s: float | None
    last_safe_edge_id: str | None
    decision_node_id: int | None
    distance_to_decision_node_m: float | None
    decision_window_s: float | None
    escape_edge_ids: tuple[str, ...]
    min_safety_buffer_s: float | None
    max_dh_dt_mps: float | None
    no_data_edge_ids: tuple[str, ...]
    edge_assessments: tuple[RouteEdgeSafetyEntry, ...]
    message_vi: str
    model_status: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-safe dictionary for alerts, server APIs, and UI."""
        return {
            "area_id": self.area_id,
            "graph_version": self.graph_version,
            "evaluated_at_utc": self.evaluated_at_utc.isoformat(),
            "as_of": self.as_of.isoformat(),
            "h_safe_m": self.h_safe_m,
            "alert_level": self.alert_level,
            "point_of_no_return": self.point_of_no_return,
            "reroute_suggested": self.reroute_suggested,
            "threat_status": self.threat_status.value,
            "first_threat_edge_index": self.first_threat_edge_index,
            "first_threat_edge_id": self.first_threat_edge_id,
            "first_threat": self.first_threat.to_dict() if self.first_threat else None,
            "distance_to_threat_m": self.distance_to_threat_m,
            "time_to_threat_s": self.time_to_threat_s,
            "last_safe_edge_id": self.last_safe_edge_id,
            "decision_node_id": self.decision_node_id,
            "distance_to_decision_node_m": self.distance_to_decision_node_m,
            "decision_window_s": self.decision_window_s,
            "escape_edge_ids": list(self.escape_edge_ids),
            "min_safety_buffer_s": self.min_safety_buffer_s,
            "max_dh_dt_mps": self.max_dh_dt_mps,
            "no_data_edge_ids": list(self.no_data_edge_ids),
            "edge_assessments": [entry.to_dict() for entry in self.edge_assessments],
            "message_vi": self.message_vi,
            "model_status": self.model_status,
        }


def _resolve_rate_bracket(
    *,
    t: datetime,
    as_of: datetime,
    max_valid: datetime,
    window_s: float,
    method: RateMethod,
) -> tuple[datetime, datetime, RateMethod]:
    """Choose finite-difference sample endpoints ``[t1, t2]`` inside ``[as_of, max_valid]``."""
    if method not in ("forward", "central", "backward"):
        raise ValueError("method must be 'forward', 'central', or 'backward'")
    if t < as_of:
        raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")
    delta = timedelta(seconds=window_s)
    min_span_s = min(60.0, window_s)

    if t > max_valid:
        # Beyond forecast horizon; keep requested direction so caller receives
        # honest FORECAST_HORIZON_EXCEEDED from the underlying forecaster.
        if method == "backward":
            return max(as_of, t - delta), t, "backward"
        if method == "central":
            half = timedelta(seconds=window_s / 2.0)
            return max(as_of, t - half), t + half, "central"
        return t, t + delta, "forward"

    if method == "forward":
        t2 = min(t + delta, max_valid)
        if (t2 - t).total_seconds() >= min_span_s:
            return t, t2, "forward"
        t1 = max(as_of, t - delta)
        if (t - t1).total_seconds() > 0.0:
            return t1, t, "backward"
        return t, t + delta, "forward"

    if method == "backward":
        t1 = max(as_of, t - delta)
        if (t - t1).total_seconds() <= 0.0:
            raise ValueError("Cannot compute backward difference at valid_at == as_of")
        return t1, t, "backward"

    # method == "central"
    half = timedelta(seconds=window_s / 2.0)
    if t == as_of:
        t2 = min(t + delta, max_valid)
        return t, t2 if t2 > t else t + delta, "forward"
    if t == max_valid:
        t1 = max(as_of, t - delta)
        return t1, t, "backward"
    t1 = max(as_of, t - half)
    t2 = min(max_valid, t + half)
    if t2 <= t1:
        t2 = t + delta
    used: RateMethod = "central" if (t1 < t < t2) else ("forward" if t1 == t else "backward")
    return t1, t2, used


def compute_rising_rate(
    forecaster: FutureFloodForecaster,
    edge_id: EdgeIdLike,
    timestamp: TimestampLike,
    *,
    window_minutes: float = DEFAULT_RATE_WINDOW_MINUTES,
    method: RateMethod = "forward",
) -> WaterRisingRate:
    """Compute local water rising rate ``dH/dt`` for one edge at ``timestamp``."""
    window_min = _validate_positive_finite("window_minutes", window_minutes)
    window_s = window_min * 60.0
    key = normalize_edge_id(edge_id)
    t = normalize_timestamp(timestamp)
    as_of = forecaster.as_of
    max_valid = as_of + timedelta(hours=forecaster.max_lead_hours)

    t1, t2, used_method = _resolve_rate_bracket(
        t=t,
        as_of=as_of,
        max_valid=max_valid,
        window_s=window_s,
        method=method,
    )
    f1, f2 = forecaster.predict_edge_series(key, [t1, t2])
    span_s = (t2 - t1).total_seconds()

    if f1.h_water_m is None or f2.h_water_m is None or span_s <= 0.0:
        reasons = tuple(sorted(set(f1.reason_codes) | set(f2.reason_codes)))
        return WaterRisingRate(
            edge_id=key,
            graph_version=forecaster.graph_version,
            valid_at=t,
            as_of=as_of,
            sample_start_utc=t1,
            sample_end_utc=t2,
            window_seconds=span_s,
            method_used=used_method,
            h_start_m=f1.h_water_m,
            h_end_m=f2.h_water_m,
            dh_dt_mps=None,
            dh_dt_m_per_h=None,
            dh_dt_cm_per_min=None,
            tidal_dh_dt_mps=None,
            rain_dh_dt_mps=None,
            trend=WaterTrend.NO_DATA,
            data_status="NO_DATA",
            model_status=forecaster.model_status,
            reason_codes=reasons,
        )

    dh_dt_mps = (f2.h_water_m - f1.h_water_m) / span_s
    tidal_rate = (
        (f2.tidal_depth_m - f1.tidal_depth_m) / span_s
        if f1.tidal_depth_m is not None and f2.tidal_depth_m is not None
        else None
    )
    rain_rate = (
        (f2.rain_ponding_m - f1.rain_ponding_m) / span_s
        if f1.rain_ponding_m is not None and f2.rain_ponding_m is not None
        else None
    )
    return WaterRisingRate(
        edge_id=key,
        graph_version=forecaster.graph_version,
        valid_at=t,
        as_of=as_of,
        sample_start_utc=t1,
        sample_end_utc=t2,
        window_seconds=span_s,
        method_used=used_method,
        h_start_m=f1.h_water_m,
        h_end_m=f2.h_water_m,
        dh_dt_mps=dh_dt_mps,
        dh_dt_m_per_h=dh_dt_mps * 3600.0,
        dh_dt_cm_per_min=dh_dt_mps * 6000.0,
        tidal_dh_dt_mps=tidal_rate,
        rain_dh_dt_mps=rain_rate,
        trend=_classify_trend(dh_dt_mps),
        data_status="AVAILABLE",
        model_status=forecaster.model_status,
        reason_codes=(),
    )


def _refine_crossing_time(
    forecaster: FutureFloodForecaster,
    edge_id: str,
    lo: datetime,
    hi: datetime,
    h_safe_m: float,
    tolerance_s: float,
) -> datetime:
    """Refine crossing bracket ``[lo, hi]`` on the true M5 curve to ``<= tolerance_s``.

    Uses batched 20-ary subdivision so each round evaluates all interior probes in
    one vectorized UTide call (typically 1-2 calls total instead of ~9 scalar calls).
    """
    left, right = lo, hi
    max_subdivisions = 20
    while (right - left).total_seconds() > tolerance_s:
        span_s = (right - left).total_seconds()
        # Choose enough subdivisions to hit tolerance_s in 1 round when close, else 20-ary.
        segments = min(max_subdivisions, max(2, math.ceil(span_s / tolerance_s)))
        step_s = span_s / segments
        probes = [left + timedelta(seconds=step_s * i) for i in range(1, segments)]
        forecasts = forecaster.predict_edge_series(edge_id, probes)

        found_unsafe = False
        prev_t = left
        for probe_t, fc in zip(probes, forecasts):
            if fc.h_water_m is None:
                # Stop conservatively at the known-unsafe upper bound if a gap appears.
                return right
            if fc.h_water_m >= h_safe_m:
                left, right = prev_t, probe_t
                found_unsafe = True
                break
            prev_t = probe_t
        if not found_unsafe:
            left = probes[-1]
    return right


def _build_edge_sample_times(
    *,
    t: datetime,
    t_end: datetime,
    crossing_time_s: float,
    max_valid: datetime,
    step_minutes: int,
    shared_grid: Sequence[datetime] | None = None,
) -> list[datetime]:
    times: set[datetime] = {t}
    if crossing_time_s > 0.0:
        t_exit = t + timedelta(seconds=crossing_time_s)
        if t_exit <= max_valid:
            times.add(t_exit)
        if crossing_time_s > 60.0:
            t_mid = t + timedelta(seconds=crossing_time_s / 2.0)
            if t_mid <= max_valid:
                times.add(t_mid)

    if shared_grid is not None:
        for tick in shared_grid:
            if t < tick <= t_end:
                times.add(tick)
        if t_end > t:
            times.add(t_end)
    else:
        step = timedelta(minutes=step_minutes)
        cursor = t + step
        while cursor < t_end:
            times.add(cursor)
            cursor += step
        if t_end > t:
            times.add(t_end)

    return sorted(times)


def compute_edge_safety_buffer(
    forecaster: FutureFloodForecaster,
    edge_id: EdgeIdLike,
    timestamp: TimestampLike,
    h_safe_m: float | Any,
    *,
    crossing_time_s: float | None = None,
    speed_mps: float | None = None,
    horizon_minutes: int = DEFAULT_HORIZON_MINUTES,
    step_minutes: int = DEFAULT_STEP_MINUTES,
    rate_window_minutes: float = DEFAULT_RATE_WINDOW_MINUTES,
    warning_buffer_s: float = DEFAULT_WARNING_BUFFER_S,
    tolerance_s: float = DEFAULT_BISECTION_TOLERANCE_S,
    _shared_grid: Sequence[datetime] | None = None,
) -> EdgeSafetyBuffer:
    """Compute remaining safe time (Safety Buffer) before an edge exceeds ``H_safe``.

    ``safety_buffer_s = time_to_unsafe_s - crossing_time_s``:
    - ``UNSAFE_NOW``: already ``H(t) >= H_safe`` at entry time.
    - ``CRITICAL``: ``H(t) <= H_safe`` now, but water exceeds ``H_safe`` before
      the vehicle finishes traversing the segment (``safety_buffer_s <= 0``).
    - ``WARNING``: passable through crossing, but ``0 < safety_buffer_s <= warning_buffer_s``.
    - ``SAFE``: stays passable through crossing with ``safety_buffer_s > warning_buffer_s``
      (or never exceeds ``H_safe`` in the lookahead window).
    - ``NO_DATA``: forecast depth unavailable at ``timestamp`` or crossing extends
      past available forecast data.
    """
    clearance = resolve_h_safe_m(h_safe_m)
    if (
        isinstance(horizon_minutes, bool)
        or isinstance(step_minutes, bool)
        or not isinstance(horizon_minutes, int)
        or not isinstance(step_minutes, int)
        or horizon_minutes < 0
        or step_minutes <= 0
    ):
        raise ValueError("horizon_minutes must be >= 0 and step_minutes must be > 0 integers")
    warn_buf = _validate_nonnegative_finite("warning_buffer_s", warning_buffer_s)
    tol_s = _validate_positive_finite("tolerance_s", tolerance_s)
    rate_win = _validate_positive_finite("rate_window_minutes", rate_window_minutes)

    key = normalize_edge_id(edge_id)
    t = normalize_timestamp(timestamp)
    as_of = forecaster.as_of
    if t < as_of:
        raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")
    max_valid = as_of + timedelta(hours=forecaster.max_lead_hours)

    if crossing_time_s is not None and speed_mps is not None:
        raise ValueError("Specify either crossing_time_s or speed_mps, not both")
    derived_from_speed = False
    if crossing_time_s is not None:
        cross_s = _validate_nonnegative_finite("crossing_time_s", crossing_time_s)
    elif speed_mps is not None:
        spd = _validate_positive_finite("speed_mps", speed_mps)
        cross_s = forecaster.edge_length_m(key) / spd
        derived_from_speed = True
    else:
        cross_s = 0.0

    # Evaluate entry point first so NO_DATA / out-of-horizon returns honestly.
    requested_end = t + timedelta(minutes=horizon_minutes)
    t_end = min(requested_end, max_valid) if t <= max_valid else t
    horizon_truncated = t_end < requested_end

    # Include rate bracket timestamps so everything comes from one batched query.
    rate_t1, rate_t2, _ = _resolve_rate_bracket(
        t=t,
        as_of=as_of,
        max_valid=max_valid,
        window_s=rate_win * 60.0,
        method="forward",
    )

    sample_times = _build_edge_sample_times(
        t=t,
        t_end=t_end,
        crossing_time_s=cross_s,
        max_valid=max_valid,
        step_minutes=step_minutes,
        shared_grid=_shared_grid,
    )
    query_times = sorted(set(sample_times) | {rate_t1, rate_t2})
    series = forecaster.predict_edge_series(key, query_times)
    by_time: dict[datetime, EdgeWaterForecast] = {item.valid_at: item for item in series}

    f0 = by_time[t]
    f_r1 = by_time[rate_t1]
    f_r2 = by_time[rate_t2]
    rate_span_s = (rate_t2 - rate_t1).total_seconds()
    if f_r1.h_water_m is not None and f_r2.h_water_m is not None and rate_span_s > 0.0:
        dh_dt_mps: float | None = (f_r2.h_water_m - f_r1.h_water_m) / rate_span_s
        dh_dt_cm_min: float | None = dh_dt_mps * 6000.0
    else:
        dh_dt_mps = None
        dh_dt_cm_min = None
    trend = _classify_trend(dh_dt_mps)

    if f0.h_water_m is None:
        return EdgeSafetyBuffer(
            edge_id=key,
            graph_version=forecaster.graph_version,
            valid_at=t,
            as_of=as_of,
            h_safe_m=clearance,
            current_depth_m=None,
            depth_at_exit_m=None,
            clearance_margin_m=None,
            crossing_time_s=cross_s,
            dh_dt_mps=dh_dt_mps,
            dh_dt_cm_per_min=dh_dt_cm_min,
            trend=trend,
            time_to_unsafe_s=None,
            unsafe_at_utc=None,
            linear_time_to_unsafe_s=None,
            safety_buffer_s=None,
            exceeds_horizon=False,
            search_horizon_s=0.0,
            horizon_truncated=horizon_truncated,
            peak_depth_m=None,
            peak_at_utc=None,
            can_enter_safely=None,
            status=SafetyBufferStatus.NO_DATA,
            data_status="NO_DATA",
            model_status=forecaster.model_status,
            reason_codes=f0.reason_codes,
        )

    h0 = f0.h_water_m
    # When crossing time was derived from dry speed_mps, account for water drag slowdown
    # on passable wet segments (0.05 < h0 < clearance) so safety_buffer_s is not optimistic;
    # already-impassable edges (h0 >= clearance) are UNSAFE_NOW without extra unbatched lookups.
    if derived_from_speed and 0.05 < h0 < clearance:
        drag = _water_drag_multiplier(h0, clearance)
        if drag > 1.0:
            cross_s = cross_s * drag
            t_exit_drag = t + timedelta(seconds=cross_s)
            if t_exit_drag <= max_valid:
                if t_exit_drag not in by_time:
                    by_time[t_exit_drag] = forecaster.predict_edge(key, t_exit_drag)
                if t_exit_drag not in sample_times:
                    sample_times = sorted(set(sample_times) | {t_exit_drag})
    margin = clearance - h0
    t_exit = t + timedelta(seconds=cross_s)
    f_exit = by_time.get(t_exit)
    depth_at_exit = f_exit.h_water_m if f_exit is not None else None

    # Compute peak depth over all available lookahead samples.
    peak_depth: float | None = h0
    peak_at: datetime | None = t
    last_valid_time = t
    gap_reasons: set[str] = set()
    first_crossing_bracket: tuple[datetime, datetime] | None = None
    hit_gap_before_crossing = False

    prev_time = t
    for ts in sample_times[1:]:
        fc = by_time[ts]
        if fc.h_water_m is None:
            gap_reasons.update(fc.reason_codes)
            if first_crossing_bracket is None:
                hit_gap_before_crossing = True
            continue
        if not hit_gap_before_crossing:
            last_valid_time = ts
        if peak_depth is None or fc.h_water_m > peak_depth:
            peak_depth = fc.h_water_m
            peak_at = ts
        if (
            first_crossing_bracket is None
            and not hit_gap_before_crossing
            and h0 < clearance
            and fc.h_water_m >= clearance
        ):
            first_crossing_bracket = (prev_time, ts)
        prev_time = ts

    search_horizon_s = max(0.0, (last_valid_time - t).total_seconds())
    truncated = horizon_truncated or hit_gap_before_crossing

    # Case 1: Already flooded above H_safe at entry time.
    if h0 >= clearance:
        return EdgeSafetyBuffer(
            edge_id=key,
            graph_version=forecaster.graph_version,
            valid_at=t,
            as_of=as_of,
            h_safe_m=clearance,
            current_depth_m=h0,
            depth_at_exit_m=depth_at_exit,
            clearance_margin_m=margin,
            crossing_time_s=cross_s,
            dh_dt_mps=dh_dt_mps,
            dh_dt_cm_per_min=dh_dt_cm_min,
            trend=trend,
            time_to_unsafe_s=0.0,
            unsafe_at_utc=t,
            linear_time_to_unsafe_s=0.0,
            safety_buffer_s=-cross_s,
            exceeds_horizon=False,
            search_horizon_s=search_horizon_s,
            horizon_truncated=truncated,
            peak_depth_m=peak_depth,
            peak_at_utc=peak_at,
            can_enter_safely=False,
            status=SafetyBufferStatus.UNSAFE_NOW,
            data_status="AVAILABLE",
            model_status=forecaster.model_status,
            reason_codes=(),
        )

    linear_ttu_s: float | None = (
        margin / dh_dt_mps
        if dh_dt_mps is not None and dh_dt_mps > STEADY_RATE_TOL_MPS
        else None
    )

    # Case 2: Crosses H_safe within searched horizon -> bisect to exact second.
    if first_crossing_bracket is not None:
        lo_t, hi_t = first_crossing_bracket
        unsafe_at = _refine_crossing_time(forecaster, key, lo_t, hi_t, clearance, tol_s)
        time_to_unsafe_s = max(0.0, (unsafe_at - t).total_seconds())
        safety_buf_s = time_to_unsafe_s - cross_s

        if safety_buf_s <= 0.0:
            status = SafetyBufferStatus.CRITICAL
            can_enter = False
        elif safety_buf_s <= warn_buf:
            status = SafetyBufferStatus.WARNING
            can_enter = True
        else:
            status = SafetyBufferStatus.SAFE
            can_enter = True

        return EdgeSafetyBuffer(
            edge_id=key,
            graph_version=forecaster.graph_version,
            valid_at=t,
            as_of=as_of,
            h_safe_m=clearance,
            current_depth_m=h0,
            depth_at_exit_m=depth_at_exit,
            clearance_margin_m=margin,
            crossing_time_s=cross_s,
            dh_dt_mps=dh_dt_mps,
            dh_dt_cm_per_min=dh_dt_cm_min,
            trend=trend,
            time_to_unsafe_s=time_to_unsafe_s,
            unsafe_at_utc=unsafe_at,
            linear_time_to_unsafe_s=linear_ttu_s,
            safety_buffer_s=safety_buf_s,
            exceeds_horizon=False,
            search_horizon_s=search_horizon_s,
            horizon_truncated=truncated,
            peak_depth_m=peak_depth,
            peak_at_utc=peak_at,
            can_enter_safely=can_enter,
            status=status,
            data_status="AVAILABLE",
            model_status=forecaster.model_status,
            reason_codes=(),
        )

    # Case 3: Never crossed before forecast coverage ended, AND crossing itself
    # extends past the known forecast coverage -> cannot guarantee safe traversal.
    if cross_s > search_horizon_s and (truncated or t_exit > max_valid):
        reasons = set(gap_reasons)
        if t_exit > max_valid:
            reasons.add("FORECAST_HORIZON_EXCEEDED")
        return EdgeSafetyBuffer(
            edge_id=key,
            graph_version=forecaster.graph_version,
            valid_at=t,
            as_of=as_of,
            h_safe_m=clearance,
            current_depth_m=h0,
            depth_at_exit_m=depth_at_exit,
            clearance_margin_m=margin,
            crossing_time_s=cross_s,
            dh_dt_mps=dh_dt_mps,
            dh_dt_cm_per_min=dh_dt_cm_min,
            trend=trend,
            time_to_unsafe_s=None,
            unsafe_at_utc=None,
            linear_time_to_unsafe_s=linear_ttu_s,
            safety_buffer_s=None,
            exceeds_horizon=False,
            search_horizon_s=search_horizon_s,
            horizon_truncated=True,
            peak_depth_m=peak_depth,
            peak_at_utc=peak_at,
            can_enter_safely=None,
            status=SafetyBufferStatus.NO_DATA,
            data_status="NO_DATA",
            model_status=forecaster.model_status,
            reason_codes=tuple(sorted(reasons)),
        )

    # Case 4: Remains <= H_safe throughout the entire searched horizon.
    return EdgeSafetyBuffer(
        edge_id=key,
        graph_version=forecaster.graph_version,
        valid_at=t,
        as_of=as_of,
        h_safe_m=clearance,
        current_depth_m=h0,
        depth_at_exit_m=depth_at_exit,
        clearance_margin_m=margin,
        crossing_time_s=cross_s,
        dh_dt_mps=dh_dt_mps,
        dh_dt_cm_per_min=dh_dt_cm_min,
        trend=trend,
        time_to_unsafe_s=None,
        unsafe_at_utc=None,
        linear_time_to_unsafe_s=linear_ttu_s,
        safety_buffer_s=None,
        exceeds_horizon=True,
        search_horizon_s=search_horizon_s,
        horizon_truncated=truncated,
        peak_depth_m=peak_depth,
        peak_at_utc=peak_at,
        can_enter_safely=True,
        status=SafetyBufferStatus.SAFE,
        data_status="AVAILABLE",
        model_status=forecaster.model_status,
        reason_codes=tuple(sorted(gap_reasons)),
    )


def _find_last_safe_escape_junction(
    *,
    forecaster: FutureFloodForecaster,
    entries: Sequence[RouteEdgeSafetyEntry],
    threat_idx: int,
    t_now: datetime,
    h_safe_m: float,
    speed_mps: float,
    horizon_minutes: int,
    step_minutes: int,
    rate_window_minutes: float,
    warning_buffer_s: float,
    tolerance_s: float,
    shared_grid: Sequence[datetime],
    graph: Any,
) -> tuple[int | None, str | None, float | None, float | None, tuple[str, ...]]:
    """Locate the last upstream junction with an escape turnoff before ``threat_idx``.

    Returns ``(decision_node_id, last_safe_edge_id, dist_m, window_s, escape_edge_ids)``.
    """
    threat_entry = entries[threat_idx]
    threat_nodes = _parse_osm_edge_nodes(threat_entry.edge_id)
    fallback_node = threat_nodes[0] if threat_nodes is not None else None
    fallback_last_safe = entries[threat_idx - 1].edge_id if threat_idx > 0 else None
    fallback_dist = threat_entry.distance_from_start_m
    fallback_window = max(0.0, (threat_entry.entry_time_utc - t_now).total_seconds())

    if graph is None or not hasattr(graph, "out_edges"):
        return fallback_node, fallback_last_safe, fallback_dist, fallback_window, ()

    # Pre-batch all candidate escape edges' entry/exit timestamps in one UTide pass.
    candidate_groups: list[tuple[int, int, list[tuple[str, bool, float]]]] = []
    escape_batch_times: set[datetime] = set()
    max_valid = forecaster.as_of + timedelta(hours=forecaster.max_lead_hours)
    rate_win_s = rate_window_minutes * 60.0

    for j in range(threat_idx, -1, -1):
        entry = entries[j]
        parsed = _parse_osm_edge_nodes(entry.edge_id)
        if parsed is None:
            continue
        node_u, _ = parsed
        if node_u not in graph:
            continue
        prev_u: int | None = None
        if j > 0:
            prev_parsed = _parse_osm_edge_nodes(entries[j - 1].edge_id)
            if prev_parsed is not None:
                prev_u = prev_parsed[0]

        cands: list[tuple[str, bool, float]] = []
        for u, v, k in graph.out_edges(node_u, keys=True):
            cand_id = f"{u}:{v}:{k}"
            if cand_id == entry.edge_id or not forecaster.has_edge(cand_id):
                continue
            cross_s = forecaster.edge_length_m(cand_id) / speed_mps
            is_uturn = prev_u is not None and v == prev_u
            cands.append((cand_id, is_uturn, cross_s))
            t_exit = entry.entry_time_utc + timedelta(seconds=cross_s)
            if t_exit <= max_valid:
                escape_batch_times.add(t_exit)
            if cross_s > 60.0:
                t_mid = entry.entry_time_utc + timedelta(seconds=cross_s / 2.0)
                if t_mid <= max_valid:
                    escape_batch_times.add(t_mid)
            r1, r2, _ = _resolve_rate_bracket(
                t=entry.entry_time_utc,
                as_of=forecaster.as_of,
                max_valid=max_valid,
                window_s=rate_win_s,
                method="forward",
            )
            escape_batch_times.add(r1)
            escape_batch_times.add(r2)
        if cands:
            candidate_groups.append((j, node_u, cands))

    if escape_batch_times:
        forecaster._forecast_forcings(sorted(escape_batch_times))

    # Walk backwards from the threatened edge's entry node to the vehicle's current
    # position to find the closest upstream intersection offering a safe turnoff.
    for j, node_u, cands in candidate_groups:
        entry = entries[j]
        verified_turnoffs: list[str] = []
        deadend_turnoffs: list[str] = []
        safe_uturns: list[str] = []
        for cand_id, is_uturn, cross_s in cands:
            if _is_escape_edge_safe(
                forecaster=forecaster,
                edge_id=cand_id,
                entry_time=entry.entry_time_utc,
                h_safe_m=h_safe_m,
                crossing_time_s=cross_s,
                horizon_minutes=horizon_minutes,
                step_minutes=step_minutes,
                warning_buffer_s=warning_buffer_s,
                tolerance_s=tolerance_s,
                shared_grid=shared_grid,
            ):
                if is_uturn:
                    safe_uturns.append(cand_id)
                    continue
                # 2-hop continuity check: reject OSM dead-end alleys (only reverse edge back
                # to node_u) and 1-edge traps whose onward continuations are all flooded.
                parsed_cand = _parse_osm_edge_nodes(cand_id)
                is_deadend_or_trap = False
                if parsed_cand is not None and parsed_cand[1] in graph:
                    cand_v = parsed_cand[1]
                    next_edges = list(graph.out_edges(cand_v, keys=True))
                    if next_edges:
                        onward = [(nu, nv, nk) for nu, nv, nk in next_edges if nv != node_u]
                        if not onward:
                            is_deadend_or_trap = True
                        else:
                            exit_t = entry.entry_time_utc + timedelta(seconds=cross_s)
                            known_onward = [f"{nu}:{nv}:{nk}" for nu, nv, nk in onward if forecaster.has_edge(f"{nu}:{nv}:{nk}")]
                            if known_onward and exit_t <= max_valid:
                                any_passable = False
                                for next_id in known_onward:
                                    nh = forecaster.h_water(next_id, exit_t)
                                    if nh is not None and nh < h_safe_m:
                                        any_passable = True
                                        break
                                if not any_passable:
                                    is_deadend_or_trap = True
                if is_deadend_or_trap:
                    deadend_turnoffs.append(cand_id)
                else:
                    verified_turnoffs.append(cand_id)

        if verified_turnoffs:
            escapes = tuple(sorted(verified_turnoffs))
        elif safe_uturns:
            escapes = tuple(sorted(safe_uturns))
        else:
            escapes = ()
        if escapes:
            last_safe = entries[j - 1].edge_id if j > 0 else None
            dist_to_node = entry.distance_from_start_m
            window_s = max(0.0, (entry.entry_time_utc - t_now).total_seconds())
            return node_u, last_safe, dist_to_node, window_s, escapes

    return fallback_node, fallback_last_safe, fallback_dist, fallback_window, ()


def _is_escape_edge_safe(
    *,
    forecaster: FutureFloodForecaster,
    edge_id: str,
    entry_time: datetime,
    h_safe_m: float,
    crossing_time_s: float,
    horizon_minutes: int,
    step_minutes: int,
    warning_buffer_s: float,
    tolerance_s: float,
    shared_grid: Sequence[datetime],
) -> bool:
    """Fast exact check for whether an escape edge qualifies as ``SafetyBufferStatus.SAFE``.

    Avoids sub-second crossing refinement whenever the coarse bracket already proves
    ``safety_buffer_s <= warning_buffer_s`` or ``safety_buffer_s > warning_buffer_s``.
    """
    max_valid = forecaster.as_of + timedelta(hours=forecaster.max_lead_hours)
    if entry_time > max_valid:
        return False
    req_end = entry_time + timedelta(minutes=horizon_minutes)
    t_end = min(req_end, max_valid)
    sample_times = _build_edge_sample_times(
        t=entry_time,
        t_end=t_end,
        crossing_time_s=crossing_time_s,
        max_valid=max_valid,
        step_minutes=step_minutes,
        shared_grid=shared_grid,
    )
    series = forecaster.predict_edge_series(edge_id, sample_times)
    if not series or series[0].h_water_m is None or series[0].h_water_m >= h_safe_m:
        return False

    prev_t = sample_times[0]
    last_valid = prev_t
    hit_gap = False
    for ts, fc in zip(sample_times[1:], series[1:]):
        if fc.h_water_m is None:
            hit_gap = True
            break
        last_valid = ts
        if fc.h_water_m >= h_safe_m:
            # True crossing is strictly inside (prev_t, ts].
            max_possible_buf = (ts - entry_time).total_seconds() - crossing_time_s
            if max_possible_buf <= warning_buffer_s:
                return False
            min_possible_buf = (prev_t - entry_time).total_seconds() - crossing_time_s
            if min_possible_buf > warning_buffer_s:
                return True
            unsafe_at = _refine_crossing_time(
                forecaster, edge_id, prev_t, ts, h_safe_m, tolerance_s
            )
            return ((unsafe_at - entry_time).total_seconds() - crossing_time_s) > warning_buffer_s
        prev_t = ts

    search_horizon_s = (last_valid - entry_time).total_seconds()
    t_exit = entry_time + timedelta(seconds=crossing_time_s)
    if crossing_time_s > search_horizon_s and (hit_gap or t_end < req_end or t_exit > max_valid):
        return False
    return True


def _build_route_message_vi(
    *,
    alert_level: RouteAlertLevel,
    threat_status: SafetyBufferStatus,
    first_threat: EdgeSafetyBuffer | None,
    distance_to_threat_m: float | None,
    distance_to_decision_node_m: float | None,
    decision_node_id: int | None,
    escape_edge_ids: tuple[str, ...],
    h_safe_m: float,
    no_data_edge_ids: tuple[str, ...],
) -> str:
    if alert_level == "NONE":
        if threat_status == SafetyBufferStatus.NO_DATA:
            return (
                "THIẾU DỮ LIỆU DỰ BÁO: Không đủ dữ liệu cao độ/mưa/triều cho đoạn đường "
                "phía trước; không thể xác nhận an toàn."
            )
        if no_data_edge_ids:
            return (
                "Lộ trình phía trước chưa phát hiện ngập vượt ngưỡng an toàn "
                f"(lưu ý có {len(no_data_edge_ids)} đoạn thiếu dữ liệu cao độ/dự báo)."
            )
        return "Lộ trình phía trước an toàn trong cửa sổ dự báo, mực nước dưới ngưỡng gầm xe."

    assert first_threat is not None
    dist_m = int(round(distance_to_threat_m or 0.0))
    depth_cm = (first_threat.current_depth_m or 0.0) * 100.0
    h_safe_cm = h_safe_m * 100.0
    rate_cm_min = first_threat.dh_dt_cm_per_min

    junction_clause = ""
    if distance_to_decision_node_m is not None:
        j_dist = int(round(distance_to_decision_node_m))
        if escape_edge_ids:
            junction_clause = f" tại ngã tư phía trước {j_dist}m (có {len(escape_edge_ids)} hướng rẽ khô ráo)"
        elif decision_node_id is not None:
            junction_clause = f" tại ngã tư phía trước {j_dist}m"

    rate_clause = ""
    if rate_cm_min is not None and first_threat.trend == WaterTrend.RISING:
        rate_clause = f", nước đang dâng {rate_cm_min:.1f}cm/phút"

    if first_threat.status == SafetyBufferStatus.UNSAFE_NOW:
        return (
            f"NGUY HIỂM (POINT OF NO RETURN): Phía trước {dist_m}m đã ngập {depth_cm:.0f}cm "
            f"(vượt gầm xe {h_safe_cm:.0f}cm{rate_clause})! Rẽ thoát hiểm ngay{junction_clause}!"
        )

    if first_threat.status == SafetyBufferStatus.CRITICAL:
        ttu_str = (
            _format_duration_vi(first_threat.time_to_unsafe_s)
            if first_threat.time_to_unsafe_s is not None
            else "ít phút nữa"
        )
        return (
            f"NGUY HIỂM (POINT OF NO RETURN): Phía trước {dist_m}m hiện ngập {depth_cm:.0f}cm"
            f"{rate_clause}, sẽ vượt gầm xe {h_safe_cm:.0f}cm sau {ttu_str} — không đủ thời gian vượt qua! "
            f"Rẽ thoát hiểm ngay{junction_clause}!"
        )

    # WARNING
    buf_str = (
        _format_duration_vi(first_threat.safety_buffer_s)
        if first_threat.safety_buffer_s is not None
        else "ít phút"
    )
    return (
        f"CẢNH BÁO AN TOÀN: Phía trước {dist_m}m hiện ngập {depth_cm:.0f}cm{rate_clause}, "
        f"thời gian an toàn dự phòng (Safety Buffer) chỉ còn {buf_str}. "
        f"Cân nhắc rẽ nhánh thoát hiểm sớm{junction_clause}."
    )


def evaluate_route_safety_buffer(
    forecaster: FutureFloodForecaster,
    upcoming_edges: Sequence[EdgeIdLike],
    current_time: TimestampLike,
    h_safe_m: float | Any,
    *,
    arrival_times: Sequence[TimestampLike] | None = None,
    edge_crossing_times_s: Sequence[float] | None = None,
    edge_lengths_m: Mapping[EdgeIdLike, float] | Sequence[float] | None = None,
    speed_mps: float = DEFAULT_SPEED_MPS,
    lookahead_distance_m: float | None = None,
    lookahead_time_s: float | None = None,
    horizon_minutes: int = DEFAULT_HORIZON_MINUTES,
    step_minutes: int = DEFAULT_STEP_MINUTES,
    rate_window_minutes: float = DEFAULT_RATE_WINDOW_MINUTES,
    warning_buffer_s: float = DEFAULT_WARNING_BUFFER_S,
    graph: Any = None,
    tolerance_s: float = DEFAULT_BISECTION_TOLERANCE_S,
) -> RouteSafetyAssessment:
    """Scan upcoming route edges for rising-water threats and Point-of-No-Return alerts.

    Timing inputs support three modes (for seamless integration with ``RouteResult``
    and ``smartroute.alerts.proximity``):
    1. ``arrival_times`` with ``len == len(upcoming_edges) + 1`` (exact
       ``RouteResult.arrival_times`` format): entry is ``arrival_times[i]``,
       exit is ``arrival_times[i + 1]``.
    2. ``arrival_times`` with ``len == len(upcoming_edges)``: entry is
       ``arrival_times[i]``, crossing time uses ``edge_crossing_times_s[i]`` or
       ``edge_length_m / speed_mps``.
    3. ``arrival_times=None``: propagates sequentially from ``current_time`` using
       ``edge_crossing_times_s[i]`` or ``edge_length_m / speed_mps``.
    """
    clearance = resolve_h_safe_m(h_safe_m)
    spd = _validate_positive_finite("speed_mps", speed_mps)
    if lookahead_distance_m is not None:
        look_dist = _validate_nonnegative_finite("lookahead_distance_m", lookahead_distance_m)
    else:
        look_dist = None
    if lookahead_time_s is not None:
        look_time = _validate_nonnegative_finite("lookahead_time_s", lookahead_time_s)
    else:
        look_time = None
    if (
        isinstance(horizon_minutes, bool)
        or isinstance(step_minutes, bool)
        or not isinstance(horizon_minutes, int)
        or not isinstance(step_minutes, int)
        or horizon_minutes < 0
        or step_minutes <= 0
    ):
        raise ValueError("horizon_minutes must be >= 0 and step_minutes must be > 0 integers")
    warn_buf = _validate_nonnegative_finite("warning_buffer_s", warning_buffer_s)
    tol_s = _validate_positive_finite("tolerance_s", tolerance_s)
    rate_win = _validate_positive_finite("rate_window_minutes", rate_window_minutes)

    t_now = normalize_timestamp(current_time)
    as_of = forecaster.as_of
    if t_now < as_of:
        raise ValueError("Forecast requires as_of <= now and valid_at >= as_of")

    normalized_edges = [normalize_edge_id(e) for e in upcoming_edges]
    n_edges = len(normalized_edges)

    if edge_crossing_times_s is not None and len(edge_crossing_times_s) != n_edges:
        raise ValueError("edge_crossing_times_s length must match upcoming_edges")

    normalized_arrivals: list[datetime] | None = None
    if arrival_times is not None:
        if len(arrival_times) not in (n_edges, n_edges + 1):
            raise ValueError(
                "arrival_times length must equal len(upcoming_edges) or len(upcoming_edges) + 1"
            )
        normalized_arrivals = [normalize_timestamp(ts) for ts in arrival_times]

    # Resolve edge lengths (explicit mapping/sequence overrides compiled geometry length).
    length_lookup: dict[str, float] | None = None
    length_seq: list[float] | None = None
    if isinstance(edge_lengths_m, Mapping):
        length_lookup = {
            normalize_edge_id(k): _validate_nonnegative_finite("edge_length_m", v)
            for k, v in edge_lengths_m.items()
        }
    elif edge_lengths_m is not None:
        if len(edge_lengths_m) != n_edges:
            raise ValueError("edge_lengths_m sequence length must match upcoming_edges")
        length_seq = [_validate_nonnegative_finite("edge_length_m", v) for v in edge_lengths_m]

    if n_edges == 0:
        return RouteSafetyAssessment(
            area_id=forecaster.area_id,
            graph_version=forecaster.graph_version,
            evaluated_at_utc=t_now,
            as_of=as_of,
            h_safe_m=clearance,
            alert_level="NONE",
            point_of_no_return=False,
            reroute_suggested=False,
            threat_status=SafetyBufferStatus.SAFE,
            first_threat_edge_index=None,
            first_threat_edge_id=None,
            first_threat=None,
            distance_to_threat_m=None,
            time_to_threat_s=None,
            last_safe_edge_id=None,
            decision_node_id=None,
            distance_to_decision_node_m=None,
            decision_window_s=None,
            escape_edge_ids=(),
            min_safety_buffer_s=None,
            max_dh_dt_mps=None,
            no_data_edge_ids=(),
            edge_assessments=(),
            message_vi="Lộ trình phía trước an toàn trong cửa sổ dự báo, mực nước dưới ngưỡng gầm xe.",
            model_status=forecaster.model_status,
        )

    # 1. Resolve per-edge schedule & trim to optional lookahead bounds.
    schedule: list[tuple[int, str, datetime, datetime, float, float, float]] = []
    cum_dist = 0.0
    cursor_time = t_now
    for idx, edge_str in enumerate(normalized_edges):
        if length_seq is not None:
            edge_len = length_seq[idx]
        elif length_lookup is not None and edge_str in length_lookup:
            edge_len = length_lookup[edge_str]
        elif forecaster.has_edge(edge_str):
            edge_len = forecaster.edge_length_m(edge_str)
        else:
            edge_len = 30.0

        if normalized_arrivals is not None:
            entry_t = normalized_arrivals[idx]
            if len(normalized_arrivals) == n_edges + 1:
                exit_t = normalized_arrivals[idx + 1]
                cross_s = max(0.0, (exit_t - entry_t).total_seconds())
            else:
                cross_s = (
                    _validate_nonnegative_finite("edge_crossing_times_s", edge_crossing_times_s[idx])
                    if edge_crossing_times_s is not None
                    else edge_len / spd
                )
                exit_t = entry_t + timedelta(seconds=cross_s)
        else:
            entry_t = cursor_time
            cross_s = (
                _validate_nonnegative_finite("edge_crossing_times_s", edge_crossing_times_s[idx])
                if edge_crossing_times_s is not None
                else edge_len / spd
            )
            exit_t = entry_t + timedelta(seconds=cross_s)
            cursor_time = exit_t

        if idx > 0 and look_dist is not None and cum_dist > look_dist:
            break
        if idx > 0 and look_time is not None and (entry_t - t_now).total_seconds() > look_time:
            break

        schedule.append((idx, edge_str, entry_t, exit_t, cum_dist, edge_len, cross_s))
        cum_dist += edge_len

    # 2. Pre-batch all forcing timestamps across the scheduled edges into ONE UTide pass.
    # Include 1-minute resolution for the first 10 minutes so imminent crossings share
    # identical tight brackets across consecutive route edges (cache-friendly!).
    max_valid = as_of + timedelta(hours=forecaster.max_lead_hours)
    last_entry = schedule[-1][2]
    grid_end = min(last_entry + timedelta(minutes=horizon_minutes), max_valid)
    shared_grid_set: set[datetime] = set()
    if grid_end > t_now:
        near_end = min(t_now + timedelta(minutes=10), grid_end)
        near_tick = t_now + timedelta(minutes=1)
        while near_tick <= near_end:
            shared_grid_set.add(near_tick)
            near_tick += timedelta(minutes=1)
        step = timedelta(minutes=step_minutes)
        tick = t_now + step
        while tick <= grid_end:
            shared_grid_set.add(tick)
            tick += step
    shared_grid = sorted(shared_grid_set)

    batch_times: set[datetime] = set(shared_grid)
    for _, _, entry_t, _, _, _, cross_s in schedule:
        req_end = entry_t + timedelta(minutes=horizon_minutes)
        t_end = min(req_end, max_valid) if entry_t <= max_valid else entry_t
        batch_times.update(
            _build_edge_sample_times(
                t=entry_t,
                t_end=t_end,
                crossing_time_s=cross_s,
                max_valid=max_valid,
                step_minutes=step_minutes,
                shared_grid=shared_grid,
            )
        )
        r1, r2, _ = _resolve_rate_bracket(
            t=entry_t,
            as_of=as_of,
            max_valid=max_valid,
            window_s=rate_win * 60.0,
            method="forward",
        )
        batch_times.add(r1)
        batch_times.add(r2)
    forecaster._forecast_forcings(sorted(batch_times))

    # 3. Evaluate each scheduled edge.
    entries: list[RouteEdgeSafetyEntry] = []
    no_data_edges: list[str] = []
    min_buffer_s: float | None = None
    max_dh_dt_mps: float | None = None
    worst_status = SafetyBufferStatus.NO_DATA
    first_threat_pos: int | None = None

    for pos, (orig_idx, edge_str, entry_t, exit_t, dist_start, edge_len, cross_s) in enumerate(
        schedule
    ):
        if not forecaster.has_edge(edge_str):
            buf = EdgeSafetyBuffer(
                edge_id=edge_str,
                graph_version=forecaster.graph_version,
                valid_at=entry_t,
                as_of=as_of,
                h_safe_m=clearance,
                current_depth_m=None,
                depth_at_exit_m=None,
                clearance_margin_m=None,
                crossing_time_s=cross_s,
                dh_dt_mps=None,
                dh_dt_cm_per_min=None,
                trend=WaterTrend.NO_DATA,
                time_to_unsafe_s=None,
                unsafe_at_utc=None,
                linear_time_to_unsafe_s=None,
                safety_buffer_s=None,
                exceeds_horizon=False,
                search_horizon_s=0.0,
                horizon_truncated=False,
                peak_depth_m=None,
                peak_at_utc=None,
                can_enter_safely=None,
                status=SafetyBufferStatus.NO_DATA,
                data_status="NO_DATA",
                model_status=forecaster.model_status,
                reason_codes=("UNKNOWN_EDGE_ID",),
            )
        else:
            use_speed_drag = (
                edge_crossing_times_s is None
                and (normalized_arrivals is None or len(normalized_arrivals) == n_edges)
            )
            buf = compute_edge_safety_buffer(
                forecaster,
                edge_str,
                entry_t,
                clearance,
                crossing_time_s=None if use_speed_drag else cross_s,
                speed_mps=spd if use_speed_drag else None,
                horizon_minutes=horizon_minutes,
                step_minutes=step_minutes,
                rate_window_minutes=rate_win,
                warning_buffer_s=warn_buf,
                tolerance_s=tol_s,
                _shared_grid=shared_grid,
            )

        entries.append(
            RouteEdgeSafetyEntry(
                edge_index=orig_idx,
                edge_id=edge_str,
                entry_time_utc=entry_t,
                exit_time_utc=exit_t,
                distance_from_start_m=dist_start,
                edge_length_m=edge_len,
                buffer=buf,
            )
        )

        if buf.status == SafetyBufferStatus.NO_DATA:
            no_data_edges.append(edge_str)
        if _STATUS_SEVERITY[buf.status] > _STATUS_SEVERITY[worst_status]:
            worst_status = buf.status
        if buf.safety_buffer_s is not None and (
            min_buffer_s is None or buf.safety_buffer_s < min_buffer_s
        ):
            min_buffer_s = buf.safety_buffer_s
        if buf.dh_dt_mps is not None and (
            max_dh_dt_mps is None or buf.dh_dt_mps > max_dh_dt_mps
        ):
            max_dh_dt_mps = buf.dh_dt_mps
        if first_threat_pos is None and buf.status in (
            SafetyBufferStatus.UNSAFE_NOW,
            SafetyBufferStatus.CRITICAL,
            SafetyBufferStatus.WARNING,
        ):
            first_threat_pos = pos

    # Prefer the first UNSAFE_NOW/CRITICAL edge over an earlier WARNING if both exist?
    # Keep first_threat_pos as the earliest threat encountered along the route, EXCEPT
    # if alert_level is CRITICAL, point the driver to the first CRITICAL/UNSAFE_NOW edge
    # so the Point-of-No-Return decision node is anchored right before the unpassable zone.
    primary_pos = first_threat_pos
    if worst_status in (SafetyBufferStatus.UNSAFE_NOW, SafetyBufferStatus.CRITICAL):
        for pos, entry in enumerate(entries):
            if entry.buffer.status in (SafetyBufferStatus.UNSAFE_NOW, SafetyBufferStatus.CRITICAL):
                primary_pos = pos
                break

    if worst_status in (SafetyBufferStatus.UNSAFE_NOW, SafetyBufferStatus.CRITICAL):
        alert_level: RouteAlertLevel = "CRITICAL"
        point_of_no_return = True
        reroute_suggested = True
    elif worst_status == SafetyBufferStatus.WARNING:
        alert_level = "WARNING"
        point_of_no_return = False
        reroute_suggested = True
    else:
        alert_level = "NONE"
        point_of_no_return = False
        reroute_suggested = False

    first_threat_idx: int | None = None
    first_threat_edge_id: str | None = None
    first_threat_buf: EdgeSafetyBuffer | None = None
    dist_to_threat: float | None = None
    time_to_threat: float | None = None
    decision_node_id: int | None = None
    last_safe_edge_id: str | None = None
    dist_to_decision: float | None = None
    decision_window_s: float | None = None
    escape_edge_ids: tuple[str, ...] = ()

    if primary_pos is not None:
        primary_entry = entries[primary_pos]
        first_threat_idx = primary_entry.edge_index
        first_threat_edge_id = primary_entry.edge_id
        first_threat_buf = primary_entry.buffer
        dist_to_threat = primary_entry.distance_from_start_m
        time_to_threat = max(0.0, (primary_entry.entry_time_utc - t_now).total_seconds())
        (
            decision_node_id,
            last_safe_edge_id,
            dist_to_decision,
            decision_window_s,
            escape_edge_ids,
        ) = _find_last_safe_escape_junction(
            forecaster=forecaster,
            entries=entries,
            threat_idx=primary_pos,
            t_now=t_now,
            h_safe_m=clearance,
            speed_mps=spd,
            horizon_minutes=horizon_minutes,
            step_minutes=step_minutes,
            rate_window_minutes=rate_win,
            warning_buffer_s=warn_buf,
            tolerance_s=tol_s,
            shared_grid=shared_grid,
            graph=graph,
        )

    message_vi = _build_route_message_vi(
        alert_level=alert_level,
        threat_status=worst_status,
        first_threat=first_threat_buf,
        distance_to_threat_m=dist_to_threat,
        distance_to_decision_node_m=dist_to_decision,
        decision_node_id=decision_node_id,
        escape_edge_ids=escape_edge_ids,
        h_safe_m=clearance,
        no_data_edge_ids=tuple(no_data_edges),
    )

    return RouteSafetyAssessment(
        area_id=forecaster.area_id,
        graph_version=forecaster.graph_version,
        evaluated_at_utc=t_now,
        as_of=as_of,
        h_safe_m=clearance,
        alert_level=alert_level,
        point_of_no_return=point_of_no_return,
        reroute_suggested=reroute_suggested,
        threat_status=worst_status,
        first_threat_edge_index=first_threat_idx,
        first_threat_edge_id=first_threat_edge_id,
        first_threat=first_threat_buf,
        distance_to_threat_m=dist_to_threat,
        time_to_threat_s=time_to_threat,
        last_safe_edge_id=last_safe_edge_id,
        decision_node_id=decision_node_id,
        distance_to_decision_node_m=dist_to_decision,
        decision_window_s=decision_window_s,
        escape_edge_ids=escape_edge_ids,
        min_safety_buffer_s=min_buffer_s,
        max_dh_dt_mps=max_dh_dt_mps,
        no_data_edge_ids=tuple(no_data_edges),
        edge_assessments=tuple(entries),
        message_vi=message_vi,
        model_status=forecaster.model_status,
    )

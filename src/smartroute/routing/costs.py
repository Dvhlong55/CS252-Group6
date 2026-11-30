"""Report reference formulas. Raw dynamic costs can violate FIFO: see DECISIONS.

V1's callable still returns seconds; objective_unit='m' tells search to minimize
edge length. V2/V3 use seconds for both objective and arrival-time advancement.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import timedelta, timezone
from typing import Any

from .access import FORBIDDEN, road_access
from .adapters import Integrations
from .config import CONFIG, gaussian_traffic_factor
from .types import CostBreakdown, EdgeId, HazardOverlay, HazardState, Vehicle

ICT = timezone(timedelta(hours=7))
_FORBIDDEN = math.inf, CostBreakdown(hazard_s=math.inf)
_FLOOD_THRESHOLD = float(CONFIG["flood"]["threshold_m"])
_FLOOD_LIMIT = float(CONFIG["flood"]["universal_limit_m"])
_FLOOD_MULTIPLIER = float(CONFIG["flood"]["tier_multiplier"])


def speed_mps(
    highway: str | list[str], vehicle: Vehicle, maxspeed: Any = None
) -> float:
    """Conservative speed in m/s: road table capped by recognized OSM km/h or mph."""
    classes = highway if isinstance(highway, list) else [highway]
    table = CONFIG["speed_kph"]
    speed = (
        min(
            float(table.get(h.removesuffix("_link"), table["default"])) for h in classes
        )
        / 3.6
    )
    limits = maxspeed if isinstance(maxspeed, list) else [maxspeed]
    for limit in limits:
        match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(mph|km/h|kph)?\s*", str(limit))
        if match and float(match[1]) > 0:
            speed = min(
                speed, float(match[1]) * (0.44704 if match[2] == "mph" else 1 / 3.6)
            )
    return speed * float(CONFIG["vehicles"][vehicle.value]["speed_factor"])


def traffic_speed_factor(epoch_s: float) -> float:
    """Daily Gaussian speed reduction at the nearest rush-hour peak (ICT)."""
    hour = (epoch_s / 3600 + 7) % 24
    return gaussian_traffic_factor(hour, CONFIG["traffic"])


def water_drag_factor(depth_m: float, h_safe_m: float) -> float:
    """Dimensionless resistance. Depth at or above clearance (QĐ2: H >= H_safe) is impassable."""
    if (
        not math.isfinite(depth_m)
        or depth_m < 0
        or depth_m >= min(h_safe_m, _FLOOD_LIMIT)
    ):
        return math.inf
    if depth_m <= _FLOOD_THRESHOLD:
        return 1.0
    return (
        1
        + _FLOOD_MULTIPLIER
        * (depth_m - _FLOOD_THRESHOLD)
        / (h_safe_m - _FLOOD_THRESHOLD)
    )


def flood_cost(base_s: float, depth_m: float, h_safe_m: float) -> float:
    """Rolling time in seconds after applying water drag at a fixed traffic speed."""
    drag = water_drag_factor(depth_m, h_safe_m)
    return math.inf if math.isinf(drag) else base_s * drag


def pothole_delay_s(length_m: float, real_speed_mps: float, state: HazardState) -> float:
    """Extra rolling seconds on the affected part of a passable, flagged edge."""
    settings = CONFIG["pothole"]
    # Older overlays expose only flags and sometimes severity.
    diameter = getattr(state, "pothole_diameter_m", None)
    if diameter is None:
        estimates = settings["estimated_diameter_m"]
        severity = getattr(state, "severity", None) or "MEDIUM"
        diameter = estimates.get(severity.upper(), estimates["MEDIUM"])
    if not math.isfinite(diameter) or diameter < 0:
        raise ValueError("Pothole diameter must be finite and nonnegative (metres)")
    affected_m = min(length_m, settings["affected_length_factor"] * diameter)
    crossing_speed = settings["crossing_speed_mps"]
    return affected_m * max(0.0, 1.0 / crossing_speed - 1.0 / real_speed_mps)


def signal_delay_s(data: Mapping[str, Any], integrations: Integrations) -> float:
    """Expected incoming-edge signal delay in seconds, using the bound integration."""
    if not data.get("signal", False):
        return 0.0
    defaults = CONFIG["signal"]
    road_class = data.get("highway", "default")
    if isinstance(road_class, list):
        road_class = sorted(road_class)[0]
    cycle = CONFIG["signal_by_highway"].get(road_class, defaults)
    signal = integrations.signal(
        float(data.get("red_s", cycle["red_s"])),
        float(data.get("green_s", cycle["green_s"])),
        float(data.get("signal_cf", defaults["congestion_multiplier"])),
    )
    if not math.isfinite(signal) or signal < 0:
        raise ValueError("Signal adapter must return finite nonnegative seconds")
    return signal


class ReferenceCost:
    """Immutable-in-use request model, optional explicit departure snapshot."""

    def __init__(
        self,
        model: str = "V3",
        *,
        overlay: HazardOverlay | None = None,
        snapshot_at: float | None = None,
        congestion_factor: float | None = None,
        integrations: Integrations | None = None,
        clearance_m: float | None = None,
    ) -> None:
        """snapshot_at: epoch seconds. Congestion is a speed factor in (0,1]."""
        if model not in {"V1", "V2", "V3"}:
            raise ValueError("Unknown cost model")
        if congestion_factor is not None and not 0 < congestion_factor <= 1:
            raise ValueError("Congestion speed factor must be in (0,1]")
        if clearance_m is not None and (not math.isfinite(clearance_m) or clearance_m <= 0):
            raise ValueError("Vehicle clearance must be positive and finite")
        self.clearance_m = clearance_m
        self.model = model
        self.integrations = integrations or Integrations()
        self.overlay = overlay if overlay is not None else self.integrations.overlay
        self.snapshot_at = snapshot_at
        self.congestion_factor = congestion_factor
        if model == "V3" and snapshot_at is not None and congestion_factor is None:
            self.congestion_factor = traffic_speed_factor(snapshot_at)
        self.objective_unit = "m" if model == "V1" else "s"
        self.label = f"{model}[{self.integrations.label}{',snapshot' if snapshot_at is not None else ',arrival-time'}]"

    def __call__(
        self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
    ) -> tuple[float, CostBreakdown]:
        """Seconds at edge arrival (epoch s); entering-node signals folded into edges."""
        if road_access(data, vehicle) == FORBIDDEN:
            return _FORBIDDEN
        length = float(data["length"])
        speed = float(
            data.get(f"speed_{vehicle.value}_mps", data.get("speed_base_mps", 0))
        )
        if (
            not math.isfinite(length)
            or length <= 0
            or not math.isfinite(speed)
            or speed <= 0
        ):
            raise ValueError("Edge length and speed must be positive and finite")
        t = t_arrival if self.snapshot_at is None else self.snapshot_at
        cf = 1.0
        if self.model == "V3":
            cf = (
                self.congestion_factor
                if self.congestion_factor is not None
                else traffic_speed_factor(t)
            )
        traffic_speed = speed * cf
        drive = length / traffic_speed
        transit = drive
        if self.model == "V3" and self.overlay is not None:
            state = self.overlay.get(edge, t)
            if state is not None:
                drag = water_drag_factor(state.depth_m, self.clearance_m or vehicle.h_safe)
                if "CLOSED" in state.flags or math.isinf(drag):
                    return _FORBIDDEN
                real_speed = traffic_speed / drag
                transit = length / real_speed
                if "POTHOLE" in state.flags:
                    transit += pothole_delay_s(length, real_speed, state)
        signal = 0.0 if self.model == "V1" else signal_delay_s(data, self.integrations)
        total = transit + signal
        if not math.isfinite(total):
            return _FORBIDDEN
        if self.model == "V3" and self.integrations.weff is not None:
            value, breakdown = self.integrations.weff(edge, data, t, vehicle)
            if (
                math.isnan(value)
                or value < length / speed
                or any(
                    math.isnan(x) or x < 0
                    for x in (breakdown.drive_s, breakdown.signal_s, breakdown.hazard_s)
                )
                or not (
                    value == breakdown.total
                    or math.isclose(value, breakdown.total, abs_tol=1e-9)
                )
            ):
                raise ValueError(
                    "Adapter violates nonnegative seconds/lower-bound contract"
                )
            return value, breakdown
        return total, CostBreakdown(drive, signal, transit - drive)

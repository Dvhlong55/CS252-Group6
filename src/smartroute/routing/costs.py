"""Report reference formulas. Raw dynamic costs can violate FIFO: see DECISIONS.

V1's callable still returns seconds; objective_unit='m' tells search to minimize
edge length. V2/V3 use seconds for both objective and arrival-time advancement.
"""

from __future__ import annotations

import math
import re
import weakref
from collections.abc import Mapping
from datetime import timedelta, timezone
from typing import Any

from .access import FORBIDDEN, road_access
from .adapters import Integrations
from .config import CONFIG, gaussian_queue_factor, gaussian_traffic_factor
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


_WATER_DRAG_STEP_M = 0.04
_WATER_DRAG_DEADZONE_M = 0.04
# Static 4 cm non-linear lookup table (D13): damp, ankle, lower-wheel, floorboard, exhaust, crawl
_WATER_DRAG_LUT: tuple[float, ...] = (1.00, 1.15, 1.40, 2.10, 3.50, 6.00)


def water_drag_factor(depth_m: float, h_safe_m: float) -> float:
    """O(1) static 4 cm lookup table (D13). Depth >= min(H_safe, limit) is impassable."""
    if (
        not math.isfinite(depth_m)
        or depth_m < 0
        or depth_m >= min(h_safe_m, _FLOOD_LIMIT)
    ):
        return math.inf
    if depth_m <= _WATER_DRAG_DEADZONE_M:
        return _WATER_DRAG_LUT[0]
    quantized_m = math.floor((depth_m + 1e-9) / _WATER_DRAG_STEP_M) * _WATER_DRAG_STEP_M
    span_m = max(_WATER_DRAG_STEP_M, h_safe_m - _WATER_DRAG_DEADZONE_M)
    ratio = max(0.0, (quantized_m - _WATER_DRAG_DEADZONE_M) / span_m)
    idx = 1 + min(len(_WATER_DRAG_LUT) - 2, int(ratio * (len(_WATER_DRAG_LUT) - 1) + 1e-9))
    return _WATER_DRAG_LUT[idx]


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


def queue_factor(epoch_s: float) -> float:
    """C_queue(t) in [0.4, 1] at a junction arrival epoch (ICT daily profile, QĐ8)."""
    hour = (epoch_s / 3600 + 7) % 24
    return gaussian_queue_factor(hour, CONFIG["queue"])


_c_queue_at = queue_factor


_HIGHWAY_RANK = ("trunk", "primary", "secondary", "tertiary")


def node_cycle(graph: Any, node: int) -> tuple[float, float]:
    """(R, G) seconds for a signalised node: the cycle of its most important road."""
    classes: list[str] = []
    for _, _, data in (*graph.in_edges(node, data=True), *graph.out_edges(node, data=True)):
        highway = data.get("highway", "default")
        for item in highway if isinstance(highway, list) else [highway]:
            classes.append(str(item).removesuffix("_link"))
    ranked = sorted(classes, key=lambda h: (_HIGHWAY_RANK.index(h) if h in _HIGHWAY_RANK else 99, h))
    table = CONFIG["signal_by_highway"]
    cycle = next((table[h] for h in ranked if h in table), CONFIG["signal"])
    return float(cycle["red_s"]), float(cycle["green_s"])


_SIGNAL_TABLES: weakref.WeakKeyDictionary[Any, dict[int, float]] = weakref.WeakKeyDictionary()


def signal_delay_table(graph: Any) -> dict[int, float]:
    """QĐ2 memoization: D_base[v] = R_v^2 / (2(R_v + G_v)) seconds per signalised node.

    Built once per loaded graph and reused by every query, so the A* inner loop
    does one O(1) dict lookup instead of reading node/edge tags and recomputing.
    """
    table = _SIGNAL_TABLES.get(graph)
    if table is None:
        table = {}
        for node, data in graph.nodes(data=True):
            if data.get("signal") or data.get("highway") == "traffic_signals":
                red, green = node_cycle(graph, node)
                table[int(node)] = red * red / (2 * (red + green))
        _SIGNAL_TABLES[graph] = table
    return table


def signal_delay_s(
    data: Mapping[str, Any],
    integrations: Integrations,
    *,
    c_queue: float = 1.0,
    d_base: float | None = None,
) -> float:
    """Expected signal delay T_signal = D_base[v] / C_queue(t_arr), seconds (QĐ2, QĐ8).

    d_base: memoized D_base[v] for the edge's head node; when absent the cycle is
    read from the edge tags (on-the-fly option). An explicit per-edge
    ``signal_cf`` (legacy fixture) replaces 1 / C_queue.
    """
    if not data.get("signal", False):
        return 0.0
    if not math.isfinite(c_queue) or not 0 < c_queue <= 1:
        raise ValueError("C_queue must be in (0, 1]")
    multiplier = float(data["signal_cf"]) if "signal_cf" in data else 1.0 / c_queue
    explicit = "red_s" in data or "green_s" in data
    if d_base is not None and not explicit:
        # Memoized uniform term (QĐ2); identical to the bound R^2/(2C)·CF bridges.
        signal = d_base * multiplier
    else:
        defaults = CONFIG["signal"]
        road_class = data.get("highway", "default")
        if isinstance(road_class, list):
            road_class = sorted(road_class)[0]
        cycle = CONFIG["signal_by_highway"].get(road_class, defaults)
        signal = integrations.signal(
            float(data.get("red_s", cycle["red_s"])),
            float(data.get("green_s", cycle["green_s"])),
            multiplier,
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
        queue_factor: float | None = None,
        signal_table: Mapping[int, float] | None = None,
    ) -> None:
        """snapshot_at: epoch seconds. Congestion is a speed factor in (0,1].

        queue_factor pins C_queue in (0, 1]; otherwise V3 evaluates C_queue at the
        junction arrival time t + T_transit (QĐ6, QĐ8). signal_table is the
        memoized D_base[v] (QĐ2); without it the cycle is read per edge.
        """
        if model not in {"V1", "V2", "V3"}:
            raise ValueError("Unknown cost model")
        if congestion_factor is not None and not 0 < congestion_factor <= 1:
            raise ValueError("Congestion speed factor must be in (0,1]")
        if queue_factor is not None and not 0 < queue_factor <= 1:
            raise ValueError("Queue factor must be in (0,1]")
        self.queue_factor = queue_factor
        self.signal_table = signal_table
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
        if model == "V3" and snapshot_at is not None and queue_factor is None:
            self.queue_factor = _c_queue_at(snapshot_at)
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
        signal = 0.0
        if self.model != "V1":
            # V2 has no time-of-day queue model unless one is pinned explicitly.
            c_queue = self.queue_factor if self.queue_factor is not None else 1.0
            if self.model == "V3" and self.queue_factor is None:
                c_queue = _c_queue_at(t + transit)
            d_base = None
            if self.signal_table is not None:
                d_base = self.signal_table.get(int(edge[1]))
            signal = signal_delay_s(data, self.integrations, c_queue=c_queue, d_base=d_base)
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


ALPHA_MIN = 0.20
ALPHA_MODES = {"SAFE": 0.30, "BALANCED": 0.60, "URGENT": 0.85}
_RISK_SLOPE = 4.0  # RiskPenalty seconds per dry-drive second at the clearance edge.


def risk_penalty_s(length_m: float, speed_mps: float, depth_m: float, h_safe_m: float) -> float:
    """QĐ5 RiskPenalty in seconds: 0 when dry (< threshold), linear up to H_safe.

    RiskPenalty = (length / V_base) * 4.0 * (H - 0.05) / (H_safe - 0.05). It is a
    non-time cost (wear, splash, exposure), separate from the drag already in
    Φwater. Only defined for passable depths; H >= H_safe is the +inf gate.
    """
    if depth_m <= _FLOOD_THRESHOLD:
        return 0.0
    ratio = (depth_m - _FLOOD_THRESHOLD) / (h_safe_m - _FLOOD_THRESHOLD)
    return length_m / speed_mps * _RISK_SLOPE * min(1.0, max(0.0, ratio))


class AlphaObjective:
    """Search objective W_eff = alpha*T_travel + (1-alpha)*RiskPenalty (QĐ5).

    Wraps a departure-snapshot ReferenceCost: edge durations, verification and
    displayed ETA stay pure seconds; only the A* ordering uses W_eff. The hard
    gate is unchanged because forbidden edges still cost +inf. alpha = 1 is
    exactly the time-only router.
    """

    def __init__(self, base: ReferenceCost, alpha: float) -> None:
        if not math.isfinite(alpha) or not ALPHA_MIN <= alpha <= 1.0:
            raise ValueError(f"alpha must be in [{ALPHA_MIN}, 1]")
        if base.snapshot_at is None:
            raise ValueError("alpha needs a departure snapshot cost")
        self.base, self.alpha = base, alpha
        self.snapshot_at: float = base.snapshot_at
        self.heuristic_scale = alpha
        self.objective_unit = base.objective_unit
        self.clearance_m = base.clearance_m
        self.label = f"{base.label},alpha={alpha:g}"
        self._vehicle: Vehicle | None = None

    def __call__(
        self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
    ) -> tuple[float, CostBreakdown]:
        self._vehicle = vehicle
        return self.base(edge, data, t_arrival, vehicle)

    def objective_weight(self, edge: EdgeId, data: Mapping[str, Any], duration_s: float) -> float:
        risk = 0.0
        state = (
            self.base.overlay.get(edge, self.snapshot_at)
            if self.base.overlay is not None and self._vehicle is not None
            else None
        )
        if state is not None and state.depth_m > _FLOOD_THRESHOLD:
            vehicle = self._vehicle
            assert vehicle is not None
            speed = float(data.get(f"speed_{vehicle.value}_mps", data.get("speed_base_mps", 0)))
            risk = risk_penalty_s(
                float(data["length"]), speed, state.depth_m, self.clearance_m or vehicle.h_safe
            )
        return self.alpha * duration_s + (1.0 - self.alpha) * risk

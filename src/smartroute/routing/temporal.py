"""Exact FIFO upper envelope for declared piecewise-constant forecasts.

Domain: [request departure, departure + horizon). For raw duration w_i on
[b_i,b_{i+1}), A(t)=max(t+w_i, max_{j<i}(b_{j+1}+w_j)). A is nondecreasing,
including jumps; A(t)-t >= w_i >= free-flow. An infinite interval remains
infinite for this request even after recession. A fresh request can reopen it.
This conservative model adds queue padding, not an implicit unsafe waiting move.
Arbitrary decaying/TTL overlays and time-varying W_eff bridges are rejected.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from .adapters import Integrations
from .costs import ReferenceCost, queue_factor, traffic_speed_factor
from .types import CostBreakdown, EdgeId, HazardState, Vehicle


@dataclass(frozen=True, init=False)
class ForecastOverlay:
    """Immutable exact step forecasts; metres and epoch seconds, no hidden TTL."""

    events: Mapping[EdgeId, tuple[tuple[float, HazardState | None], ...]]
    times: Mapping[EdgeId, tuple[float, ...]]
    stale: bool

    def __init__(
        self,
        events: Mapping[EdgeId, Sequence[tuple[float, HazardState | None]]],
        *,
        stale: bool = False,
    ) -> None:
        copied: dict[EdgeId, tuple[tuple[float, HazardState | None], ...]] = {}
        times: dict[EdgeId, tuple[float, ...]] = {}
        first_edge: dict[int, EdgeId] = {}
        for edge, values in events.items():
            # M5 shares one change list across roads with the same forecast.
            # Copy and validate that list once before publishing the snapshot.
            shared = first_edge.get(id(values))
            if shared is not None and events[shared] is values:
                copied[edge], times[edge] = copied[shared], times[shared]
                continue
            series = tuple(sorted(values, key=lambda pair: pair[0]))
            epochs = tuple(t for t, _ in series)
            if not all(map(math.isfinite, epochs)) or len(set(epochs)) != len(epochs):
                raise ValueError("Forecast change times must be finite and unique")
            copied[edge], times[edge] = series, epochs
            first_edge[id(values)] = edge
        object.__setattr__(self, "events", MappingProxyType(copied))
        object.__setattr__(self, "times", MappingProxyType(times))
        object.__setattr__(self, "stale", stale)

    def get(self, edge: EdgeId, t: float) -> HazardState | None:
        """Return the exact right-continuous forecast at edge entry."""
        index = bisect_right(self.times.get(edge, ()), t) - 1
        return None if index < 0 else self.events[edge][index][1]

    def is_stale(self, now: float) -> bool:
        """Staleness is a versioned request attribute, independent of event times."""
        return self.stale


class FIFOEnvelopeCost:
    """Lazy per-edge envelope; exact breakpoints, immutable request context."""

    objective_unit = "s"
    label = "V3-TD[reference,FIFO-upper-envelope]"

    def __init__(
        self,
        depart_at: float,
        *,
        overlay: ForecastOverlay | None = None,
        horizon_s: float = 7200,
        congestion_factor: float | None = None,
        integrations: Integrations | None = None,
        clearance_m: float | None = None,
        signal_table: Mapping[int, float] | None = None,
    ) -> None:
        """clearance_m: optional vehicle clearance in metres (overrides H_safe)."""
        if (
            not math.isfinite(depart_at)
            or not math.isfinite(horizon_s)
            or horizon_s <= 0
        ):
            raise ValueError("Finite departure and positive forecast horizon required")
        if integrations is not None and integrations.weff is not None:
            raise ValueError(
                "TD requires a declared piecewise model; arbitrary W_eff has no FIFO proof"
            )
        self.depart_at, self.end = depart_at, depart_at + horizon_s
        self.overlay = overlay
        self.clearance_m = clearance_m
        self.hours = (
            tuple(
                float(t)
                for t in range(
                    (math.floor(depart_at / 3600) + 1) * 3600, math.ceil(self.end), 3600
                )
            )
            if congestion_factor is None
            else ()
        )
        # Sample traffic at departure and hourly. Water can change independently
        # between samples. Each interval then has an exact step-cost FIFO envelope.
        self.cost_by_interval = [
            ReferenceCost(
                "V3",
                overlay=overlay,
                congestion_factor=(
                    traffic_speed_factor(t)
                    if congestion_factor is None
                    else congestion_factor
                ),
                integrations=integrations,
                clearance_m=clearance_m,
                # C_queue is sampled like C_edge so each interval stays a step cost.
                queue_factor=queue_factor(t) if congestion_factor is None else 1.0,
                signal_table=signal_table,
            )
            for t in (depart_at, *self.hours)
        ]
        self.cache: dict[
            tuple[EdgeId, Vehicle],
            tuple[list[float], list[tuple[float, CostBreakdown]], list[float]],
        ] = {}

    def __call__(
        self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
    ) -> tuple[float, CostBreakdown]:
        """Arrival-dependent seconds; infinity beyond the forecast horizon."""
        if not math.isfinite(t_arrival) or t_arrival < self.depart_at:
            raise ValueError("Arrival outside forecast departure domain")
        if t_arrival >= self.end:
            return math.inf, CostBreakdown(hazard_s=math.inf)
        key = edge, vehicle
        if key not in self.cache:
            changes = () if self.overlay is None else self.overlay.times.get(edge, ())
            times = sorted(
                {
                    self.depart_at,
                    *self.hours,
                    *(t for t in changes if self.depart_at < t < self.end),
                }
            )
            values = [
                self.cost_by_interval[bisect_right(self.hours, t)](
                    edge, data, t, vehicle
                )
                for t in times
            ]
            prefix = [-math.inf]
            for i in range(1, len(times)):
                prefix.append(max(prefix[-1], times[i] + values[i - 1][0]))
            self.cache[key] = times, values, prefix
        times, values, prefix = self.cache[key]
        i = bisect_right(times, t_arrival) - 1
        raw, part = values[i]
        duration = max(raw, prefix[i] - t_arrival)
        if not math.isfinite(duration):
            return math.inf, CostBreakdown(hazard_s=math.inf)
        return duration, CostBreakdown(
            part.drive_s, part.signal_s, part.hazard_s + duration - raw
        )

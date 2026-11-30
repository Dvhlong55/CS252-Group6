"""Compare departures on one forecast. All times are Unix seconds."""

from collections.abc import Iterator
from itertools import groupby
from typing import Any

import networkx as nx

from .api import plan_route, snap_endpoints
from .temporal import ForecastOverlay
from .types import RouteResult, RouteStatus, Vehicle

WINDOW_MINUTES = 120
STEP_MINUTES = 15


def depths_on_path(route: RouteResult, forecast: ForecastOverlay) -> Iterator[float]:
    """Yield modelled depth in metres at the entry time of each directed edge."""
    for edge, timestamp in zip(route.edges, route.arrival_times):
        state = forecast.get(edge, timestamp)
        yield state.depth_m if state is not None else 0.0


def plan_departures(
    origin: tuple[float, float] | int,
    destination: tuple[float, float] | int,
    depart_at: float,
    vehicle: Vehicle,
    *,
    graph: nx.MultiDiGraph,
    forecast: ForecastOverlay,
    clearance_m: float | None = None,
) -> dict[str, Any]:
    """Plan nine departures, including both ends of the two-hour window.

    A flood segment is a contiguous run of wet edges on the verified path.
    Failed slots retain their time and status. Only OK routes are recommended.
    """
    source, target = snap_endpoints(origin, destination, graph, vehicle)
    slots: list[dict[str, Any]] = []
    for offset in range(0, WINDOW_MINUTES + 1, STEP_MINUTES):
        start = depart_at + offset * 60
        route = plan_route(
            source, target, start, vehicle, graph=graph, overlay=forecast,
            cost_model="V3-TD", clearance_m=clearance_m, k_alternatives=0,
        )
        if route.status == RouteStatus.INVALID_INPUT:
            raise ValueError(" ".join(route.explanation) or "Invalid departure request")
        usable = route.status in (RouteStatus.OK, RouteStatus.DEGRADED_DATA)
        wet = (depth > 0 for depth in depths_on_path(route, forecast))
        slots.append({
            "depart_at": start,
            "status": route.status.value,
            "total_time_s": route.total_time_s if usable else None,
            "arrive_at": start + route.total_time_s if usable else None,
            "flood_segments": sum(1 for is_wet, _ in groupby(wet) if is_wet) if usable else None,
            "coords": route.coords if usable else [],
        })
    ok = [slot for slot in slots if slot["status"] == RouteStatus.OK.value]
    fastest = min(ok, key=lambda slot: slot["total_time_s"], default=None)
    earliest = min(ok, key=lambda slot: slot["arrive_at"], default=None)
    return {
        "status": RouteStatus.OK.value if ok else (
            RouteStatus.DEGRADED_DATA.value if any(s["coords"] for s in slots) else RouteStatus.NO_SAFE_ROUTE.value
        ),
        "slots": slots,
        "fastest_depart_at": fastest["depart_at"] if fastest else None,
        "earliest_arrival_depart_at": earliest["depart_at"] if earliest else None,
    }

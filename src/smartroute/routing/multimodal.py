"""QĐ18: two-leg transfer through a fixed hub when the private trip is cut off.

All times are Unix seconds and durations seconds. Leg 1 uses the traveller's
vehicle and clearance; leg 2 models a high-clearance transfer (bus / service
vehicle, H_safe 0.50 m by default). Hub coordinates reuse the verified pilot
landmarks; transfer times are design assumptions, not measured dwell times.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import networkx as nx
from shapely import intersects_xy

from .api import plan_route
from .boundary import load_boundary
from .types import HazardOverlay, RouteResult, RouteStatus, Vehicle

_USABLE = (RouteStatus.OK, RouteStatus.DEGRADED_DATA)


@dataclass(frozen=True)
class Hub:
    """A transfer point: location in degrees, transfer time in seconds."""

    key: str
    name: str
    lat: float
    lon: float
    transfer_s: float


# Pilot V_hub set (5 points). Assumption: 10 min to park and board.
HUBS: tuple[Hub, ...] = (
    Hub("hang_xanh", "Trạm xe buýt Hàng Xanh", 10.8016, 106.7115, 600.0),
    Hub("ba_chieu", "Trạm xe buýt Bà Chiểu", 10.8005, 106.6974, 600.0),
    Hub("bx_mien_dong", "Bến xe Miền Đông cũ", 10.8143, 106.7117, 600.0),
    Hub("landmark81", "Khu Landmark 81 / Metro Tân Cảng", 10.7950, 106.7218, 600.0),
    Hub("binh_trieu", "Trạm xe buýt Bình Triệu", 10.8183, 106.7134, 600.0),
)


@lru_cache(maxsize=1)
def _pilot_district() -> Any:
    return load_boundary(area="binh_thanh")[0]


def _leg(route: RouteResult) -> dict[str, Any]:
    return {
        "status": route.status.value,
        "total_time_s": route.total_time_s,
        "distance_m": route.distance_m,
        "max_depth_m": route.max_depth_m,
        "coords": route.coords,
    }


def plan_multimodal(
    origin: tuple[float, float] | int,
    destination: tuple[float, float] | int,
    depart_at: float,
    vehicle: Vehicle,
    *,
    graph: nx.MultiDiGraph | None = None,
    overlay: HazardOverlay | None = None,
    hubs: tuple[Hub, ...] = HUBS,
    transit_vehicle: Vehicle = Vehicle.SUV,
    clearance_m: float | None = None,
) -> dict[str, Any]:
    """Return the direct route if usable, else the cheapest verified hub transfer.

    Every hub is evaluated (not the nearest one greedily). Each leg is a full
    plan_route call, so both legs keep the hard gate and independent
    verification. Leg 2 departs at depart_at + leg1 + transfer_s.
    """
    def run(
        a: tuple[float, float] | int, b: tuple[float, float] | int, t: float,
        v: Vehicle, clearance: float | None,
    ) -> RouteResult:
        return plan_route(a, b, t, v, graph=graph, overlay=overlay, k_alternatives=0, clearance_m=clearance)

    direct = run(origin, destination, depart_at, vehicle, clearance_m)
    if direct.status == RouteStatus.INVALID_INPUT:
        raise ValueError(" ".join(direct.explanation) or "Invalid request")
    if direct.status in _USABLE:
        return {"status": direct.status.value, "mode": "direct", "direct": _leg(direct), "hub": None}
    # The bundled transfer timetable only describes the pilot. A custom hub set
    # can have its own extent. Use snapped graph nodes when callers pass IDs.
    active_graph = graph
    if active_graph is None and hubs is HUBS:
        from .api import default_graph
        active_graph = default_graph()
    if hubs is HUBS and active_graph is not None and active_graph.graph.get("area_id") == "hcmc":
        for point in (origin, destination):
            if isinstance(point, int):
                lat, lon = active_graph.nodes[point]["y"], active_graph.nodes[point]["x"]
            else:
                lat, lon = point
            if not intersects_xy(_pilot_district(), lon, lat):
                return {"status": "NO_DATA", "mode": "none", "hub": None,
                        "message_vi": "Chưa có dữ liệu điểm trung chuyển ngoài Bình Thạnh."}
    best: dict[str, Any] | None = None
    for hub in hubs:
        first = run(origin, (hub.lat, hub.lon), depart_at, vehicle, clearance_m)
        if first.status not in _USABLE:
            continue
        second_start = depart_at + first.total_time_s + hub.transfer_s
        second = run((hub.lat, hub.lon), destination, second_start, transit_vehicle, None)
        if second.status not in _USABLE:
            continue
        total = first.total_time_s + hub.transfer_s + second.total_time_s
        if math.isfinite(total) and (best is None or total < best["total_time_s"]):
            combined_status = (
                RouteStatus.DEGRADED_DATA.value
                if RouteStatus.DEGRADED_DATA in (first.status, second.status)
                else RouteStatus.OK.value
            )
            best = {
                "status": combined_status,
                "mode": "multimodal",
                "hub": {"key": hub.key, "name": hub.name, "transfer_s": hub.transfer_s},
                "total_time_s": total,
                "arrive_at": depart_at + total,
                "legs": [_leg(first), _leg(second)],
                "transit_vehicle": transit_vehicle.value,
            }
    if best is None:
        return {"status": RouteStatus.NO_SAFE_ROUTE.value, "mode": "none", "direct": _leg(direct), "hub": None}
    return best

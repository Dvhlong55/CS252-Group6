"""Independent re-walk: never trust search's path, timestamps or cost totals."""

from __future__ import annotations

import logging
import math
from dataclasses import replace

import networkx as nx

from .access import advance_access, road_access
from .config import CONFIG
from .fallback import MAX_GAP_M
from .search import great_circle_m
from .types import (
    CostBreakdown,
    CostFunction,
    EdgeId,
    HazardOverlay,
    RouteResult,
    RouteStatus,
    Vehicle,
)

LOG = logging.getLogger(__name__)


def live_hazard_limit(cost_fn: CostFunction, vehicle: Vehicle) -> float:
    """Depth in metres at or above which the verifier forbids an edge (QĐ2)."""
    clearance = getattr(cost_fn, "clearance_m", None) or vehicle.h_safe
    return min(clearance, float(CONFIG["flood"]["universal_limit_m"]))


def live_forbidden(state: object, limit: float) -> bool:
    """True when a live hazard state blocks an edge: CLOSED, invalid or H >= limit."""
    depth = getattr(state, "depth_m", 0.0)
    return (
        "CLOSED" in getattr(state, "flags", ())
        or not math.isfinite(depth)
        or depth < 0
        or depth >= limit
    )


def first_live_hazard_edge(
    route: RouteResult,
    overlay: HazardOverlay | None,
    limit: float,
) -> EdgeId | None:
    """First edge of a searched route that the live overlay blocks at its arrival time.

    Uses the search's own arrival times (epoch s), which the verifier reproduces
    with the same cost function, so this names the edge verify_route rejected.
    """
    if overlay is None or len(route.arrival_times) != len(route.edges) + 1:
        return None
    for edge, t in zip(route.edges, route.arrival_times):
        state = overlay.get(edge, t)
        if state is not None and live_forbidden(state, limit):
            return edge
    return None


def verify_route(
    graph: nx.MultiDiGraph,
    route: RouteResult,
    cost_fn: CostFunction,
    depart_at: float,
    vehicle: Vehicle,
    *,
    overlay: HazardOverlay | None = None,
) -> RouteResult:
    """Recompute seconds/metres, recheck live hazards at edge arrivals, fail closed."""
    if route.status not in (RouteStatus.OK, RouteStatus.DEGRADED_DATA):
        return route
    try:
        if not math.isfinite(depart_at) or any(
            not math.isfinite(t) for t in route.arrival_times
        ):
            raise ValueError("Nonfinite arrival time")
        if not route.nodes or len(route.edges) + 1 != len(route.nodes):
            raise ValueError("Malformed node/edge path")
        elapsed = distance = drive = signal = hazard = max_depth = 0.0
        seen_depth = False
        limit = live_hazard_limit(cost_fn, vehicle)
        arrival = [depart_at]
        first = graph.nodes[route.nodes[0]]
        coords = [(float(first["y"]), float(first["x"]))]
        signal_count = 0
        access_phase = 0
        city_geometry = graph.graph.get("area_id") == "hcmc"
        for index, (u, v, key) in enumerate(route.edges):
            if [u, v] != route.nodes[index : index + 2]:
                raise ValueError("Disconnected or reordered path")
            data = graph.get_edge_data(u, v, key)
            if data is None:
                raise ValueError("Missing directed edge")
            access_phase = advance_access(access_phase, road_access(data, vehicle))
            if access_phase < 0:
                raise ValueError("Vehicle access prohibits this traversal")
            t = depart_at + elapsed
            w, part = cost_fn((u, v, key), data, t, vehicle)
            if (
                not math.isfinite(w)
                or w < 0
                or not math.isclose(part.total, w, rel_tol=0, abs_tol=1e-6)
            ):
                raise ValueError("Forbidden edge or inconsistent cost breakdown")
            if any(
                not math.isfinite(x) or x < -1e-9
                for x in (part.drive_s, part.signal_s, part.hazard_s)
            ):
                raise ValueError("Invalid breakdown components")
            if overlay is not None:
                state = overlay.get((u, v, key), t)
                if state is not None:
                    if live_forbidden(state, limit):
                        raise ValueError("Live arrival-time hazard forbids edge")
                    seen_depth = True
                    max_depth = max(max_depth, state.depth_m)
            elapsed += w
            arrival.append(depart_at + elapsed)
            drive += part.drive_s
            signal += part.signal_s
            hazard += part.hazard_s
            distance += float(data["length"])
            signal_count += part.signal_s > 0
            geometry = data.get("geometry")
            if geometry is None:
                segment = [
                    (graph.nodes[u]["x"], graph.nodes[u]["y"]),
                    (graph.nodes[v]["x"], graph.nodes[v]["y"]),
                ]
            else:
                segment = list(geometry.coords)
                if len(segment) < 2 or any(
                    not math.isfinite(value) for point in segment for value in point
                ):
                    raise ValueError("Invalid edge geometry")
                a = graph.nodes[u]
                if great_circle_m(
                    a["y"], a["x"], segment[-1][1], segment[-1][0]
                ) < great_circle_m(a["y"], a["x"], segment[0][1], segment[0][0]):
                    segment.reverse()
            # Long straight OSM segments (e.g. bridges) can have sparse source
            # vertices. Interpolate only along this edge, never across an edge join.
            for j, (lon, lat) in enumerate(segment):
                point = (float(lat), float(lon))
                prev_lat, prev_lon = coords[-1]
                if point == (prev_lat, prev_lon):
                    continue
                if (
                    city_geometry
                    and j
                    and (abs(lat - prev_lat) + abs(lon - prev_lon)) * 112_000
                    > MAX_GAP_M
                ):
                    steps = math.ceil(
                        great_circle_m(prev_lat, prev_lon, lat, lon) / MAX_GAP_M
                    )
                    for k in range(1, steps):
                        fraction = k / steps
                        coords.append(
                            (
                                prev_lat + (lat - prev_lat) * fraction,
                                prev_lon + (lon - prev_lon) * fraction,
                            )
                        )
                coords.append(point)
        if len(arrival) != len(route.arrival_times) or any(
            abs(a - b) > 1e-6 for a, b in zip(arrival, route.arrival_times)
        ):
            raise ValueError("Arrival times disagree with independent traversal")
        if any(
            not math.isclose(a, b, rel_tol=0, abs_tol=1e-6)
            for a, b in (
                (elapsed, route.total_time_s),
                (drive + signal + hazard, route.breakdown.total),
                (distance, route.distance_m),
            )
        ):
            raise ValueError("Route totals disagree with independent traversal")
        stale = overlay is not None and overlay.is_stale(depart_at)
        explanation = [
            f"{signal:.1f} s expected waiting at {signal_count} signalised junctions."
        ]
        if stale:
            explanation.append(
                "Hazard feed is stale; verified against available arrival-time reports."
            )
        codes = [c for c in route.reason_codes if c != "HAZARD_FEED_STALE"]
        if stale:
            codes.append("HAZARD_FEED_STALE")
        return replace(
            route,
            status=RouteStatus.DEGRADED_DATA if stale else RouteStatus.OK,
            reason_codes=codes,
            coords=coords,
            arrival_times=arrival,
            total_time_s=elapsed,
            distance_m=distance,
            breakdown=CostBreakdown(drive, signal, hazard),
            max_depth_m=max_depth,
            min_clearance_margin_m=limit - max_depth if seen_depth else None,
            explanation=explanation,
        )
    except (ValueError, KeyError, TypeError, OverflowError) as error:
        LOG.error("Route verification failed: %s", error)
        return RouteResult(
            RouteStatus.NO_SAFE_ROUTE,
            total_time_s=math.inf,
            algorithm=route.algorithm,
            cost_model=route.cost_model,
            nodes_expanded=route.nodes_expanded,
            explanation=[f"Independent verification rejected route: {error}"],
            reason_codes=["VERIFICATION_REJECTED"],
        )

"""UI facade: validation, immutable request snapshot, search, verification, explain."""

from __future__ import annotations

import math
import weakref
from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import lru_cache
from threading import Lock
from time import perf_counter
from typing import Any, cast

import networkx as nx
import numpy as np
from shapely import intersects_xy

from .access import PUBLIC, road_access
from .adapters import load_integrations
from .alternatives import alternatives
from .areas import get_area
from .boundary import load_boundary
from .config import CONFIG
from .costs import ALPHA_MODES, AlphaObjective, ReferenceCost, signal_delay_table
from .graph_builder import load_graph
from .search import astar, dijkstra, great_circle_m
from .temporal import FIFOEnvelopeCost, ForecastOverlay
from .types import (
    CostBreakdown,
    CostFunction,
    EdgeId,
    HazardOverlay,
    HazardState,
    RouteResult,
    RouteStatus,
    Vehicle,
)
from .verify import first_live_hazard_edge, live_hazard_limit, verify_route

# F-0004: how many times to search again after the verifier rejects a route
# because a live/forecast hazard blocks one of its edges at arrival time.
MAX_VERIFIER_REROUTES = 3
# F-0011: nearby-node fallback when the nearest snapped nodes are disconnected.
SNAP_CANDIDATES = 6
SNAP_PAIR_ATTEMPTS = 12


class _Excluding:
    """Search-only wrapper: forbid edges the arrival-time verifier rejected."""

    def __init__(self, base: CostFunction, banned: set[EdgeId]) -> None:
        self.base, self.banned = base, banned
        for name in ("objective_unit", "clearance_m", "label", "objective_weight", "heuristic_scale"):
            if hasattr(base, name):
                setattr(self, name, getattr(base, name))

    def __call__(
        self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
    ) -> tuple[float, CostBreakdown]:
        if edge in self.banned:
            return math.inf, CostBreakdown(hazard_s=math.inf)
        return self.base(edge, data, t_arrival, vehicle)


@dataclass(frozen=True)
class SnapshotOverlay:
    """Copied states in metres, resolved once per request at departure epoch."""

    states: dict[EdgeId, HazardState]
    stale: bool

    def get(self, edge: EdgeId, t: float) -> HazardState | None:
        """Return the frozen state; t is epoch seconds (intentionally unused)."""
        return self.states.get(edge)

    def is_stale(self, now: float) -> bool:
        """Return staleness sampled at request departure, epoch seconds."""
        return self.stale


_GRAPH_LOAD_LOCK = Lock()


@lru_cache(maxsize=1)
def _load_area_graph(area_id: str) -> nx.MultiDiGraph:
    return load_graph(get_area(area_id).motorbike_graph)


def default_graph() -> nx.MultiDiGraph:
    """Lazily load the currently configured area's checksum-validated graph."""
    with _GRAPH_LOAD_LOCK:
        return _load_area_graph(get_area().area_id)


# Existing callers clear the lazy graph (e.g. when replacing a cache file).
default_graph.cache_clear = _load_area_graph.cache_clear  # type: ignore[attr-defined]


def _snap(
    value: tuple[float, float] | int, graph: nx.MultiDiGraph,
    *, vehicle: Vehicle = Vehicle.SCOOTER_AUTO, destination: bool = False,
) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        if value not in graph:
            raise ValueError("Unknown OSM node")
        return value
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        raise ValueError("Coordinates must be (latitude, longitude)")
    lat, lon = float(value[0]), float(value[1])
    if not all(math.isfinite(x) for x in (lat, lon)) or not (
        -90 <= lat <= 90 and -180 <= lon <= 180
    ):
        raise ValueError("Invalid coordinates")
    bbox = graph.graph.get("bbox")
    if bbox is not None:
        west, south, east, north = bbox
        clipped_lat, clipped_lon = (
            min(north, max(south, lat)),
            min(east, max(west, lon)),
        )
        if great_circle_m(lat, lon, clipped_lat, clipped_lon) > float(
            CONFIG["bbox_tolerance_m"]
        ):
            raise ValueError("Coordinates outside routing area")
    incident = graph.in_edges if destination else graph.out_edges

    def eligible(n: int) -> bool:
        return any(road_access(d, vehicle) for _, _, d in incident(n, data=True))

    ids, tree = _node_index(graph)
    if tree is not None:
        point = np.radians([[lat, lon]])
        distances, indices = tree.query(point, k=1)
        nearest = ids[int(indices[0, 0])]
        limit = float(CONFIG["snap_limit_m"])
        if distances[0, 0] * CONFIG["earth_radius_m"] <= limit:
            if eligible(nearest):
                return nearest
            # The pilot breaks ties by node ID when the global nearest is ineligible.
            for _, candidate in _nodes_near(graph, lat, lon, limit):
                if eligible(candidate):
                    return candidate
    raise ValueError("Nearest road node is more than 300 m away")


_NODE_INDEX_LOCK = Lock()
_NODE_INDEX: weakref.WeakKeyDictionary[nx.MultiDiGraph, tuple[list[int], Any]] = (
    weakref.WeakKeyDictionary()
)


def _node_index(graph: nx.MultiDiGraph) -> tuple[list[int], Any]:
    """Reuse the pilot's geographic BallTree, including its nearest-node tie order."""
    from sklearn.neighbors import BallTree

    with _NODE_INDEX_LOCK:
        cached = _NODE_INDEX.get(graph)
        if cached is None or len(cached[0]) != len(graph):
            ids = list(graph)
            coords = np.array([(graph.nodes[n]["y"], graph.nodes[n]["x"]) for n in ids])
            tree = BallTree(np.radians(coords), metric="haversine") if ids else None
            cached = ids, tree
            _NODE_INDEX[graph] = cached
        return cached


def _nodes_near(
    graph: nx.MultiDiGraph, lat: float, lon: float, radius_m: float | None = None
) -> list[tuple[float, int]]:
    """Return candidates inside the spherical snap radius ordered by metres and ID."""
    ids, tree = _node_index(graph)
    if tree is None:
        return []
    radius = float(CONFIG["snap_limit_m"]) if radius_m is None else radius_m
    # Include metre-boundary roundoff in preselection, then enforce the exact limit.
    hits = tree.query_radius(np.radians([[lat, lon]]), (radius + 1e-6) / CONFIG["earth_radius_m"])[0]
    found = []
    for idx in hits:
        node = ids[idx]
        attrs = graph.nodes[node]
        distance = great_circle_m(lat, lon, attrs["y"], attrs["x"])
        if distance <= radius:
            found.append((distance, node))
    return sorted(found)


_CORE_CACHE_LOCK = Lock()
_CORE_CACHE: weakref.WeakKeyDictionary[nx.MultiDiGraph, dict[bool, frozenset[int]]] = (
    weakref.WeakKeyDictionary()
)


def _public_core(graph: nx.MultiDiGraph, vehicle: Vehicle) -> frozenset[int]:
    """Largest strongly connected set of nodes over this vehicle's public roads.

    Snapping into a dead-end stub, one-way spur or gated compound leaves the
    trip unroutable; candidates from this core can always reach each other.
    """
    with _CORE_CACHE_LOCK:
        per_graph = _CORE_CACHE.setdefault(graph, {})
        if vehicle.car_like not in per_graph:
            public = [
                (u, v, k)
                for u, v, k, d in graph.edges(keys=True, data=True)
                if road_access(d, vehicle) == PUBLIC
            ]
            # MultiDiGraph.edge_subgraph takes (u, v, key); the stubs only know 2-tuples.
            components = nx.strongly_connected_components(graph.edge_subgraph(public))  # type: ignore[arg-type]
            per_graph[vehicle.car_like] = frozenset(max(components, key=len, default=()))
        return per_graph[vehicle.car_like]


@lru_cache(maxsize=1)
def _city_district() -> Any:
    return load_boundary(area="hcmc")[0]


def snap_endpoints(
    origin: tuple[float, float] | int, destination: tuple[float, float] | int,
    graph: nx.MultiDiGraph, vehicle: Vehicle,
) -> tuple[int, int]:
    """Snap a request's origin/destination to vehicle-eligible node ids."""
    source = _snap(origin, graph, vehicle=vehicle)
    target = source if origin == destination else _snap(
        destination, graph, vehicle=vehicle, destination=True
    )
    # Buffer roads remain available for through travel. Public coordinate
    # requests must start and end in the published 19-unit footprint.
    if graph.graph.get("area_id") == "hcmc":
        for point in (origin, destination):
            if not isinstance(point, int) and not intersects_xy(_city_district(), float(point[1]), float(point[0])):
                raise ValueError("Coordinates outside routing area")
    return source, target


def _snap_pairs(
    origin: tuple[float, float],
    destination: tuple[float, float],
    graph: nx.MultiDiGraph,
    vehicle: Vehicle,
) -> list[tuple[int, int, float, float]]:
    """Candidate (source, target, metres, metres) pairs within the snap limit.

    Up to SNAP_CANDIDATES nodes per side from the vehicle's public core,
    ordered by total snap distance; at most SNAP_PAIR_ATTEMPTS pairs.
    """
    limit = float(CONFIG["snap_limit_m"])
    core = _public_core(graph, vehicle)

    def near(point: tuple[float, float], destination_side: bool) -> list[tuple[float, int]]:
        lat, lon = float(point[0]), float(point[1])
        found = [(dist, n) for dist, n in _nodes_near(graph, lat, lon, limit) if n in core]
        return found[:SNAP_CANDIDATES]

    pairs = sorted(
        (a + b, s, t, a, b)
        for a, s in near(origin, False)
        for b, t in near(destination, True)
        if s != t
    )
    return [(s, t, a, b) for _, s, t, a, b in pairs[:SNAP_PAIR_ATTEMPTS]]


def plan_route(
    origin: tuple[float, float] | int,
    destination: tuple[float, float] | int,
    depart_at: float,
    vehicle: Vehicle,
    *,
    cost_model: str = "V3",
    algorithm: str = "astar",
    overlay: HazardOverlay | None = None,
    k_alternatives: int = 2,
    graph: nx.MultiDiGraph | None = None,
    clearance_m: float | None = None,
    alpha: float = 1.0,
    data_reason_codes: tuple[str, ...] | list[str] = (),
) -> RouteResult:
    """Plan a verified route. Coordinates degrees; departure epoch s; costs s.

    Reference V3 resolves feeds at departure into a static FIFO snapshot, matching
    this repository's milestone report. Core search still evaluates its callable at
    actual edge-arrival times. The verifier also rechecks the original live overlay
    at those times. Optimality is with respect to the labelled snapshot, not future
    unobserved conditions. For reproducibility, callers must version external feeds.
    alpha (QĐ5, in [0.20, 1]) orders the search by alpha*T_travel +
    (1-alpha)*RiskPenalty seconds on the V3 snapshot; alpha=1 is time-only. The
    returned ETA and breakdown are always pure seconds (docs/routing/DECISIONS.md).
    data_reason_codes (QĐ11 fail-closed): caller-detected missing or stale inputs
    (e.g. TIDE_MISSING, RAIN_FEED_STALE). Any code turns an OK result into
    DEGRADED_DATA; missing data is never treated as a dry road.
    """
    started = perf_counter()
    try:
        if (
            not isinstance(vehicle, Vehicle)
            or not isinstance(depart_at, (int, float))
            or not math.isfinite(depart_at)
        ):
            raise ValueError("Vehicle and finite departure epoch required")
        if algorithm not in {"astar", "dijkstra"} or cost_model not in {
            "V1",
            "V2",
            "V3",
            "V3-TD",
        }:
            raise ValueError("Unknown algorithm/cost model")
        if not isinstance(k_alternatives, int) or k_alternatives < 0:
            raise ValueError("Alternative count must be a nonnegative integer")
        if isinstance(alpha, str) and alpha.strip().upper() in ALPHA_MODES:
            alpha = ALPHA_MODES[alpha.strip().upper()]
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)):
            raise ValueError("alpha must be a number in [0.20, 1]")
        if alpha != 1.0 and cost_model != "V3":
            raise ValueError("alpha < 1 is defined for the V3 departure snapshot only")
        graph = default_graph() if graph is None else graph
        source, target = snap_endpoints(origin, destination, graph, vehicle)
        bindings = load_integrations()
        live_overlay = overlay if overlay is not None else bindings.overlay
        frozen = None
        if isinstance(live_overlay, SnapshotOverlay):
            frozen = live_overlay
        elif live_overlay is not None and cost_model != "V3-TD":
            states = {}
            for edge in sorted(graph.edges(keys=True)):
                state = live_overlay.get(edge, depart_at)
                if state is not None:
                    states[edge] = state
            frozen = SnapshotOverlay(states, live_overlay.is_stale(depart_at))
        table = signal_delay_table(graph)
        cost: ReferenceCost | FIFOEnvelopeCost
        if cost_model == "V3-TD":
            if live_overlay is not None and type(live_overlay) is not ForecastOverlay:
                raise ValueError("V3-TD requires an explicit immutable ForecastOverlay")
            cost = FIFOEnvelopeCost(
                depart_at,
                overlay=cast(ForecastOverlay | None, live_overlay),
                integrations=bindings,
                clearance_m=clearance_m,
                signal_table=table,
            )
        else:
            cost = ReferenceCost(
                cost_model,
                overlay=frozen,
                snapshot_at=depart_at,
                integrations=bindings,
                clearance_m=clearance_m,
                signal_table=table,
            )
        search = astar if algorithm == "astar" else dijkstra
        objective: CostFunction = (
            cost if alpha == 1.0 else AlphaObjective(cast(ReferenceCost, cost), float(alpha))
        )
        limit = live_hazard_limit(cost, vehicle)

        def verified(src: int, dst: int) -> tuple[RouteResult, set[EdgeId]]:
            banned: set[EdgeId] = set()
            rejected: RouteResult | None = None
            while True:
                search_cost = _Excluding(objective, banned) if banned else objective
                searched = search(graph, src, dst, search_cost, depart_at, vehicle)
                searched = replace(searched, cost_model=cost.label)
                checked = verify_route(
                    graph, searched, cost, depart_at, vehicle, overlay=live_overlay
                )
                if rejected is not None and searched.status == RouteStatus.NO_SAFE_ROUTE:
                    # No detour exists: keep the verifier's reason, not an empty result.
                    return rejected, set()
                if (
                    checked.status != RouteStatus.NO_SAFE_ROUTE
                    or searched.status not in (RouteStatus.OK, RouteStatus.DEGRADED_DATA)
                    or len(banned) >= MAX_VERIFIER_REROUTES
                ):
                    return checked, banned
                # The departure snapshot missed a hazard that blocks this edge at
                # its arrival time: exclude it and search again (F-0004).
                blocked = first_live_hazard_edge(searched, live_overlay, limit)
                if blocked is None or blocked in banned:
                    return checked, banned
                rejected = rejected or checked
                banned.add(blocked)

        result, banned = verified(source, target)
        snap_note = None
        if (
            result.status == RouteStatus.NO_SAFE_ROUTE
            and not isinstance(origin, int)
            and not isinstance(destination, int)
            and source != target
            and search(
                graph, source, target, ReferenceCost("V2", integrations=bindings),
                depart_at, vehicle,
            ).status == RouteStatus.NO_SAFE_ROUTE
        ):
            # F-0011: the nearest nodes are not connected even with no hazards
            # (dead-end/one-way stub). Try other road nodes within the snap
            # limit; a hazard-blocked trip never reaches this branch.
            for src, dst, d_src, d_dst in _snap_pairs(origin, destination, graph, vehicle):
                if (src, dst) == (source, target):
                    continue
                candidate, candidate_banned = verified(src, dst)
                if candidate.status in (RouteStatus.OK, RouteStatus.DEGRADED_DATA):
                    result, banned = candidate, candidate_banned
                    snap_note = (
                        f"Nearest road nodes were not connected; snapped origin "
                        f"{d_src:.1f} m and destination {d_dst:.1f} m to nodes {src}->{dst}."
                    )
                    break
        if result.status in (RouteStatus.OK, RouteStatus.DEGRADED_DATA):
            alt_search_cost = _Excluding(objective, banned) if banned else objective
            others = (
                []
                if cost_model == "V3-TD"
                else alternatives(
                    graph,
                    result,
                    cost,
                    depart_at,
                    vehicle,
                    k=k_alternatives,
                    overlay=live_overlay,
                    search_cost=alt_search_cost,
                )
            )
            reasons = list(result.explanation)
            if snap_note is not None:
                reasons.append(snap_note)
            for edge in sorted(banned):
                name = graph.get_edge_data(*edge).get("name", str(edge))
                reasons.append(
                    f"Rerouted around {name}: blocked at arrival time by a live/forecast hazard."
                )
            reasons.append(
                "FIFO conservative forecast; closures persist within this request; TD alternatives are deferred."
                if cost_model == "V3-TD"
                else "Optimal for the departure snapshot; in-transit conditions may change."
            )
            if frozen is not None:
                for edge, state in sorted(frozen.states.items()):
                    limit = min(clearance_m or vehicle.h_safe, CONFIG["flood"]["universal_limit_m"])
                    if state.depth_m >= limit or "CLOSED" in state.flags:
                        data = graph.get_edge_data(*edge)
                        if data is None:
                            continue
                        name = data.get("name", str(edge))
                        reason = (
                            "CLOSED"
                            if "CLOSED" in state.flags
                            else f"estimated depth {state.depth_m:.2f} m >= {vehicle.value} limit {limit:.2f} m"
                        )
                        reasons.append(f"Excluded {name}: {reason}.")
                        if len(reasons) >= 6:
                            break
            result = replace(result, alternatives=others, explanation=reasons)
        codes = list(dict.fromkeys([*result.reason_codes, *data_reason_codes]))
        if result.status == RouteStatus.NO_SAFE_ROUTE and not codes:
            codes = ["NO_SAFE_ROUTE_HARD_GATE"]
        if data_reason_codes and result.status == RouteStatus.OK:
            degraded_alts = [
                replace(
                    alt,
                    status=RouteStatus.DEGRADED_DATA if alt.status == RouteStatus.OK else alt.status,
                    reason_codes=list(dict.fromkeys([*alt.reason_codes, *data_reason_codes])),
                )
                for alt in result.alternatives
            ]
            result = replace(
                result,
                status=RouteStatus.DEGRADED_DATA,
                alternatives=degraded_alts,
                explanation=[
                    *result.explanation,
                    "Input data missing or stale ("
                    + ", ".join(data_reason_codes)
                    + "); last known hazards kept, roads are not assumed dry.",
                ],
            )
        return replace(result, reason_codes=codes, latency_ms=(perf_counter() - started) * 1000)
    except (ValueError, TypeError, OverflowError) as error:
        return RouteResult(
            RouteStatus.INVALID_INPUT,
            algorithm=algorithm,
            cost_model=cost_model,
            explanation=[str(error)],
            latency_ms=(perf_counter() - started) * 1000,
        )
    except OSError as error:
        return RouteResult(
            RouteStatus.NO_SAFE_ROUTE,
            total_time_s=math.inf,
            explanation=[f"Offline graph unavailable: {error}"],
            latency_ms=(perf_counter() - started) * 1000,
        )

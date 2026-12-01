"""Hand-written label-setting search; optimal only for FIFO nonnegative costs.

A* uses great-circle distance / graph v_max. If each edge length dominates
straight-line endpoint distance and each duration >= length / v_max, triangle
inequality gives h(u) <= w(u,v,t) + h(v). Nonnegative penalties preserve this.
For a distance objective, h is in metres and the same triangle proof applies.
Missing coordinates disable the heuristic. A caller supplying arbitrary costs
must establish FIFO and this lower bound; debug sampling detects violations
but is not a proof for arbitrary functions between samples.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Iterable
from typing import Any, cast

import networkx as nx

from .access import DESTINATION, advance_access, road_access
from .config import CONFIG
from .types import (
    CostBreakdown,
    CostFunction,
    EdgeId,
    RouteResult,
    RouteStatus,
    Vehicle,
)


def great_circle_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Spherical distance in metres for coordinates in degrees."""
    a, b = math.radians(lat1), math.radians(lat2)
    dlat, dlon = b - a, math.radians(lon2 - lon1)
    q = math.sin(dlat / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(dlon / 2) ** 2
    return (
        2
        * float(CONFIG["earth_radius_m"])
        * math.asin(math.sqrt(min(1.0, max(0.0, q))))
    )


def check_fifo(
    cost_fn: CostFunction,
    graph: nx.MultiDiGraph,
    vehicle: Vehicle,
    times: Iterable[float],
) -> list[tuple[EdgeId, float, float]]:
    """Sample nondecreasing arrival epoch t+w(t); includes inf-to-finite drops."""
    samples = sorted(set(times))
    violations = []
    for u, v, k, data in sorted(graph.edges(keys=True, data=True)):
        previous = -math.inf
        previous_t = -math.inf
        for t in samples:
            w, _ = cost_fn((u, v, k), data, t, vehicle)
            if math.isnan(w) or w < 0 or t + w < previous - 1e-9:
                violations.append(((u, v, k), previous_t, t))
            previous, previous_t = t + w, t
    return violations


def _search(
    graph: nx.MultiDiGraph,
    source: int,
    target: int,
    cost_fn: CostFunction,
    depart_at: float,
    vehicle: Vehicle,
    *,
    algorithm: str,
    debug: bool,
) -> RouteResult:
    distance_objective = getattr(cost_fn, "objective_unit", "s") == "m"
    unit = "m" if distance_objective else "s"
    if source not in graph or target not in graph or not math.isfinite(depart_at):
        return RouteResult(RouteStatus.INVALID_INPUT, algorithm=algorithm)
    if debug and check_fifo(
        cost_fn, graph, vehicle, [depart_at + dt for dt in (0, 1, 60, 600, 3600, 7200)]
    ):
        raise ValueError(
            "Cost function violates sampled FIFO; use an explicit snapshot"
        )
    vmax = float(graph.graph.get("v_max_mps", 16.67))
    if not math.isfinite(vmax) or vmax <= 0:
        raise ValueError("v_max_mps must be positive and finite")
    heuristics: dict[int, float] = {}
    # QĐ5: an alpha-weighted objective scales travel seconds by alpha, so the
    # time heuristic must shrink by the same factor to stay admissible.
    scale = float(getattr(cost_fn, "heuristic_scale", 1.0))
    if not math.isfinite(scale) or not 0 < scale <= 1:
        raise ValueError("heuristic_scale must be in (0, 1]")

    def h(node: int) -> float:
        if node not in heuristics:
            a, b = graph.nodes[node], graph.nodes[target]
            value = 0.0
            if algorithm == "astar" and all("x" in p and "y" in p for p in (a, b)):
                value = great_circle_m(a["y"], a["x"], b["y"], b["x"])
                if not distance_objective:
                    value = value / vmax * scale
            heuristics[node] = value
        return heuristics[node]

    # Keep separate labels before, on, and after the public portion of a trip.
    # A cheap arrival through a destination-only suffix cannot continue on a public road.
    start = (source, 0)
    can_finish_restricted = any(road_access(d, vehicle) == DESTINATION
                                for _, _, d in graph.in_edges(target, data=True))
    labels = {start: 0.0}
    elapsed = {start: 0.0}
    predecessors: dict[tuple[int, int], tuple[tuple[int, int], EdgeId]] = {}
    parts: dict[tuple[int, int], CostBreakdown] = {}
    heap = [(h(source), 0.0, start)]
    closed: set[tuple[int, int]] = set()
    while heap:
        _, g, state = heapq.heappop(heap)
        u, phase = state
        if state in closed or g != labels[state]:
            continue
        closed.add(state)
        if u == target:
            edges: list[EdgeId] = []
            chain = [state]
            while chain[-1] != start:
                previous, edge = predecessors[chain[-1]]
                edges.append(edge)
                chain.append(previous)
            chain.reverse()
            edges.reverse()
            nodes = [source] + [e[1] for e in edges]
            breakdown = CostBreakdown(
                sum(parts[v].drive_s for v in chain[1:]),
                sum(parts[v].signal_s for v in chain[1:]),
                sum(parts[v].hazard_s for v in chain[1:]),
            )
            return RouteResult(
                RouteStatus.OK,
                nodes=nodes,
                edges=edges,
                total_time_s=elapsed[state],
                breakdown=breakdown,
                distance_m=sum(
                    float(graph.get_edge_data(a, b, k).get("length", 0))
                    for a, b, k in edges
                ),
                arrival_times=[depart_at + elapsed[n] for n in chain],
                algorithm=algorithm,
                nodes_expanded=len(closed),
                objective_cost=g,
                objective_unit=unit,
            )
        for v in sorted(graph.adj[u]):
            parallel = cast(dict[int, dict[str, Any]], graph.get_edge_data(u, v))
            for key in sorted(parallel):
                data = parallel[key]
                next_phase = advance_access(phase, road_access(data, vehicle))
                nxt = (v, next_phase)
                if next_phase < 0 or (next_phase == 2 and not can_finish_restricted):
                    continue
                if nxt in closed and not debug:
                    continue
                edge = (u, v, key)
                w, breakdown = cost_fn(edge, data, depart_at + elapsed[state], vehicle)
                if math.isnan(w) or w < 0:
                    raise ValueError(f"Invalid cost on {edge}: {w}")
                if math.isinf(w):
                    continue  # Never enqueue infinity, irrespective of detour cost.
                step = float(data["length"]) if distance_objective else w
                objective = getattr(cost_fn, "objective_weight", None)
                if objective is not None:
                    step = float(objective(edge, data, w))
                if not math.isfinite(step) or step < 0:
                    raise ValueError("Invalid objective weight")
                if debug:
                    assert h(u) <= step + h(v) + 1e-7, "Heuristic is not consistent"
                if nxt in closed:
                    continue
                candidate = g + step
                if candidate < labels.get(nxt, math.inf):
                    labels[nxt] = candidate
                    elapsed[nxt] = elapsed[state] + w
                    predecessors[nxt] = state, edge
                    parts[nxt] = breakdown
                    heapq.heappush(heap, (candidate + h(v), candidate, nxt))
    return RouteResult(
        RouteStatus.NO_SAFE_ROUTE,
        total_time_s=math.inf,
        algorithm=algorithm,
        nodes_expanded=len(closed),
        objective_unit=unit,
    )


def dijkstra(
    graph: nx.MultiDiGraph,
    source: int,
    target: int,
    cost_fn: CostFunction,
    depart_at: float,
    vehicle: Vehicle,
    *,
    debug: bool = False,
) -> RouteResult:
    """Earliest-arrival FIFO Dijkstra, epoch seconds; O((V+E) log V) on road graphs."""
    return _search(
        graph,
        source,
        target,
        cost_fn,
        depart_at,
        vehicle,
        algorithm="dijkstra",
        debug=debug,
    )


def astar(
    graph: nx.MultiDiGraph,
    source: int,
    target: int,
    cost_fn: CostFunction,
    depart_at: float,
    vehicle: Vehicle,
    *,
    debug: bool = False,
) -> RouteResult:
    """FIFO A*, epoch seconds, deterministic (f, g, node_id) priority order."""
    return _search(
        graph,
        source,
        target,
        cost_fn,
        depart_at,
        vehicle,
        algorithm="astar",
        debug=debug,
    )

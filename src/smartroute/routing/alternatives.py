"""Bounded penalty-method alternatives, independently verified with true costs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import networkx as nx

from .config import CONFIG
from .search import astar, dijkstra
from .types import (
    CostBreakdown,
    CostFunction,
    EdgeId,
    HazardOverlay,
    RouteResult,
    RouteStatus,
    Vehicle,
)
from .verify import verify_route


def overlap_fraction(graph: nx.MultiDiGraph, a: RouteResult, b: RouteResult) -> float:
    """Shared directed-edge length divided by shorter route length (metres)."""
    denominator = min(a.distance_m, b.distance_m)
    if denominator == 0:
        return 1.0
    shared = set(a.edges) & set(b.edges)
    return (
        sum(float(graph.get_edge_data(*e)["length"]) for e in sorted(shared))
        / denominator
    )


class _Penalized:
    def __init__(self, base: CostFunction, factors: dict[EdgeId, float]) -> None:
        self.base, self.factors = base, factors
        self.objective_unit = getattr(base, "objective_unit", "s")
        self.heuristic_scale = float(getattr(base, "heuristic_scale", 1.0))

    def __call__(
        self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
    ) -> tuple[float, CostBreakdown]:
        return self.base(edge, data, t_arrival, vehicle)

    def objective_weight(
        self, edge: EdgeId, data: Mapping[str, Any], duration_s: float
    ) -> float:
        base_fn = getattr(self.base, "objective_weight", None)
        if callable(base_fn):
            base = float(base_fn(edge, data, duration_s))
        else:
            base = float(data["length"]) if self.objective_unit == "m" else duration_s
        return base * self.factors.get(edge, 1.0)


def alternatives(
    graph: nx.MultiDiGraph,
    best: RouteResult,
    cost_fn: CostFunction,
    depart_at: float,
    vehicle: Vehicle,
    *,
    k: int = 2,
    overlay: HazardOverlay | None = None,
    search_cost: CostFunction | None = None,
) -> list[RouteResult]:
    """Up to two routes: <70% overlap, ETA <=1.5x best, true seconds/metres."""
    if (
        k <= 0
        or not best.edges
        or best.status not in (RouteStatus.OK, RouteStatus.DEGRADED_DATA)
    ):
        return []
    settings = CONFIG["alternatives"]
    factors: dict[EdgeId, float] = {}
    found: list[RouteResult] = []
    previous = best
    search = dijkstra if best.algorithm == "dijkstra" else astar
    effective_search_cost = search_cost or cost_fn
    for _ in range(int(settings["attempts"])):
        for edge in previous.edges:
            factors[edge] = factors.get(edge, 1.0) * float(settings["penalty"])
        candidate = search(
            graph,
            best.nodes[0],
            best.nodes[-1],
            _Penalized(effective_search_cost, factors),
            depart_at,
            vehicle,
        )
        if candidate.status != RouteStatus.OK:
            break
        previous = candidate
        candidate = verify_route(
            graph, candidate, cost_fn, depart_at, vehicle, overlay=overlay
        )
        if candidate.status not in (RouteStatus.OK, RouteStatus.DEGRADED_DATA):
            continue
        if candidate.total_time_s > best.total_time_s * float(
            settings["max_eta_ratio"]
        ):
            continue
        if any(
            overlap_fraction(graph, candidate, other) >= float(settings["max_overlap"])
            for other in [best, *found]
        ):
            continue
        found.append(
            replace(
                candidate,
                cost_model=best.cost_model,
                objective_cost=candidate.distance_m
                if candidate.objective_unit == "m"
                else candidate.total_time_s,
                delta_distance_m=candidate.distance_m - best.distance_m,
                delta_eta_s=candidate.total_time_s - best.total_time_s,
            )
        )
        if len(found) >= min(k, 2):
            break
    return sorted(found, key=lambda r: (r.total_time_s, r.edges))

"""UI facade: validation, immutable request snapshot, search, verification, explain."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import datetime
from functools import lru_cache
from time import perf_counter
from typing import cast

import networkx as nx
import osmnx as ox

from .adapters import load_integrations
from .alternatives import alternatives
from .config import CONFIG
from .costs import ICT, ReferenceCost
from .graph_builder import load_graph
from .search import astar, dijkstra, great_circle_m
from .temporal import FIFOEnvelopeCost, ForecastOverlay
from .types import EdgeId, HazardOverlay, HazardState, RouteResult, RouteStatus, Vehicle
from .verify import verify_route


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


@lru_cache(maxsize=1)
def default_graph() -> nx.MultiDiGraph:
    """Lazily load the checksum-validated offline graph; no download fallback."""
    return load_graph()


def _snap(value: tuple[float, float] | int, graph: nx.MultiDiGraph) -> int:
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
            raise ValueError("Coordinates outside pilot area")
    node, distance = ox.distance.nearest_nodes(graph, X=lon, Y=lat, return_dist=True)
    if float(distance) > float(CONFIG["snap_limit_m"]):
        raise ValueError("Nearest road node is more than 300 m away")
    return int(node)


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
) -> RouteResult:
    """Plan a verified route. Coordinates degrees; departure epoch s; costs s.

    Reference V3 resolves feeds at departure into a static FIFO snapshot, matching
    this repository's milestone report. Core search still evaluates its callable at
    actual edge-arrival times. The verifier also rechecks the original live overlay
    at those times. Optimality is with respect to the labelled snapshot, not future
    unobserved conditions. For reproducibility, callers must version external feeds.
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
        graph = default_graph() if graph is None else graph
        source, target = _snap(origin, graph), _snap(destination, graph)
        bindings = load_integrations()
        live_overlay = overlay if overlay is not None else bindings.overlay
        frozen = None
        if live_overlay is not None and cost_model != "V3-TD":
            states = {}
            for edge in sorted(graph.edges(keys=True)):
                state = live_overlay.get(edge, depart_at)
                if state is not None:
                    states[edge] = state
            frozen = SnapshotOverlay(states, live_overlay.is_stale(depart_at))
        cf = float(
            CONFIG["congestion_by_hour"][datetime.fromtimestamp(depart_at, ICT).hour]
        )
        cost: ReferenceCost | FIFOEnvelopeCost
        if cost_model == "V3-TD":
            if live_overlay is not None and type(live_overlay) is not ForecastOverlay:
                raise ValueError("V3-TD requires an explicit immutable ForecastOverlay")
            cost = FIFOEnvelopeCost(
                depart_at,
                overlay=cast(ForecastOverlay | None, live_overlay),
                integrations=bindings,
            )
        else:
            cost = ReferenceCost(
                cost_model,
                overlay=frozen,
                snapshot_at=depart_at,
                congestion_factor=cf,
                integrations=bindings,
            )
        search = astar if algorithm == "astar" else dijkstra
        result = search(graph, source, target, cost, depart_at, vehicle)
        result = replace(result, cost_model=cost.label)
        result = verify_route(
            graph, result, cost, depart_at, vehicle, overlay=live_overlay
        )
        if result.status in (RouteStatus.OK, RouteStatus.DEGRADED_DATA):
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
                )
            )
            reasons = list(result.explanation)
            reasons.append(
                "FIFO conservative forecast; closures persist within this request; TD alternatives are deferred."
                if cost_model == "V3-TD"
                else "Optimal for the departure snapshot; in-transit conditions may change."
            )
            if frozen is not None:
                for edge, state in sorted(frozen.states.items()):
                    if state.depth_m > vehicle.h_safe or "CLOSED" in state.flags:
                        name = graph.get_edge_data(*edge).get("name", str(edge))
                        reason = (
                            "CLOSED"
                            if "CLOSED" in state.flags
                            else f"estimated depth {state.depth_m:.2f} m > {vehicle.value} clearance {vehicle.h_safe:.2f} m"
                        )
                        reasons.append(f"Excluded {name}: {reason}.")
                        if len(reasons) >= 6:
                            break
            result = replace(result, alternatives=others, explanation=reasons)
        return replace(result, latency_ms=(perf_counter() - started) * 1000)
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

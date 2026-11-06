"""Read-only presentation helpers for the Lab04 routing demonstration."""

from __future__ import annotations

import base64
import html
import math
from pathlib import Path

import folium
import networkx as nx

from smartroute.routing.stubs import DictOverlay
from smartroute.routing.types import HazardState, RouteResult, RouteStatus, Vehicle

# Exact OSM IDs from benchmarks/routing/defense_demo.py.
DEMO_EDGE = (366419346, 12437015526, 0)
ORIGIN = DEMO_EDGE[0]
DESTINATION = 14086099584
PRESETS = {
    "Bạch Đằng · demo origin": ORIGIN,
    "Bạch Đằng · downstream destination": DESTINATION,
    "Bạch Đằng · approach crossing": 10118771791,
}
ACCEPTED = {RouteStatus.OK, RouteStatus.DEGRADED_DATA}


def make_overlay(kind: str, depth: float, departure: float) -> DictOverlay | None:
    """Construct a labelled constant simulation feed without modifying a graph."""
    if kind == "none":
        return None
    if kind not in {"flood", "closure"}:
        raise ValueError("Unknown simulation overlay")
    if not math.isfinite(depth) or not 0 <= depth <= 0.60:
        raise ValueError("Simulation depth must be between 0 and 0.60 m")
    flags = frozenset({"CLOSED"}) if kind == "closure" else frozenset()
    state = HazardState(depth, flags, departure)
    return DictOverlay(
        {DEMO_EDGE: state},
        decay_per_min=0,
        ttl_s=86400,
        updated_at=departure,
        stale_after_s=86400,
    )


def status_color(status: RouteStatus) -> str:
    """Map API states to presentation colours."""
    return {
        RouteStatus.OK: "#087f5b",
        RouteStatus.DEGRADED_DATA: "#b7791f",
        RouteStatus.NO_SAFE_ROUTE: "#d73a49",
        RouteStatus.INVALID_INPUT: "#6b7280",
    }[status]


def format_metrics(result: RouteResult, vehicle: Vehicle) -> dict[str, str]:
    """Format returned values, preserving failure states and explicit units."""
    accepted = result.status in ACCEPTED
    eta = (
        f"{result.total_time_s:.2f} s"
        if accepted and math.isfinite(result.total_time_s)
        else "—"
    )
    return {
        "Status": result.status.value,
        "ETA": eta,
        "Distance": f"{result.distance_m:.1f} m" if accepted else "—",
        "Edges": str(len(result.edges)),
        "Max depth / H_safe": f"{result.max_depth_m:.2f} / {vehicle.h_safe:.2f} m",
        "Verifier": "Accepted" if accepted else "No accepted route",
        "Runtime": f"{result.latency_ms:.2f} ms",
        "Expanded nodes": str(result.nodes_expanded),
    }


def hazard_style(state: HazardState, vehicle: Vehicle) -> dict:
    """Mirror documented impassability boundaries for styling only."""
    forbidden = "CLOSED" in state.flags or state.depth_m > min(vehicle.h_safe, 0.50)
    return {
        "color": "#d73a49",
        "weight": 8,
        "opacity": 1,
        "dash_array": "7, 5" if forbidden else None,
    }


def edge_coordinates(graph: nx.MultiDiGraph, edge: tuple[int, int, int]) -> list:
    """Read real edge geometry, falling back to its endpoint coordinates."""
    data = graph.get_edge_data(*edge)
    geometry = data.get("geometry")
    if geometry is not None:
        return [(lat, lon) for lon, lat in geometry.coords]
    return [(graph.nodes[n]["y"], graph.nodes[n]["x"]) for n in edge[:2]]


def build_map(
    graph: nx.MultiDiGraph,
    result: RouteResult,
    vehicle: Vehicle,
    overlay: DictOverlay | None,
    departure: float,
) -> folium.Map:
    """Build an offline vector map from cached roads and accepted API geometry."""
    coords = list(result.coords) if result.status in ACCEPTED else []
    hazards = []
    if overlay is not None:
        for edge in overlay.entries:
            state = overlay.get(edge, departure)
            if state is not None and graph.has_edge(*edge):
                hazards.append((edge, state, edge_coordinates(graph, edge)))
    points = coords + [point for _, _, segment in hazards for point in segment]
    if not points:
        node = graph.nodes[next(iter(graph))]
        points = [(node["y"], node["x"])]
    south = min(point[0] for point in points) - 0.0007
    north = max(point[0] for point in points) + 0.0007
    west = min(point[1] for point in points) - 0.0007
    east = max(point[1] for point in points) + 0.0007
    route_map = folium.Map(
        location=[(south + north) / 2, (west + east) / 2],
        tiles=None,
        zoom_start=16,
        prefer_canvas=True,
        control_scale=True,
    )
    # Folium defaults use external CDNs. Supply pinned local assets as data URLs.
    assets = Path(__file__).with_name("assets")
    route_map.default_js = [
        (
            "leaflet",
            "data:application/javascript;base64,"
            + base64.b64encode((assets / "leaflet.js").read_bytes()).decode(),
        )
    ]
    route_map.default_css = [
        (
            "leaflet_css",
            "data:text/css;base64,"
            + base64.b64encode((assets / "leaflet.css").read_bytes()).decode(),
        )
    ]
    roads = folium.FeatureGroup(name="Cached OSM roads")
    for u, v, key, data in graph.edges(keys=True, data=True):
        node = graph.nodes[u]
        if south <= node["y"] <= north and west <= node["x"] <= east:
            folium.PolyLine(
                edge_coordinates(graph, (u, v, key)),
                color="#ced7dc",
                weight=3,
                opacity=0.75,
                tooltip=html.escape(str(data.get("name", "OSM road"))),
            ).add_to(roads)
    roads.add_to(route_map)
    for index, alternative in enumerate(result.alternatives, 1):
        if alternative.status in ACCEPTED:
            folium.PolyLine(
                alternative.coords,
                color="#8293a1",
                weight=4,
                opacity=0.8,
                tooltip=f"Alternative {index} · {alternative.total_time_s:.2f} s",
            ).add_to(route_map)
    if coords:
        folium.PolyLine(
            coords,
            color=status_color(result.status),
            weight=6,
            tooltip="Verified route",
        ).add_to(route_map)
        for label, point in [("Origin", coords[0]), ("Destination", coords[-1])]:
            folium.CircleMarker(
                point,
                radius=7,
                color="#16324f",
                fill=True,
                fill_color="white",
                fill_opacity=1,
                tooltip=folium.Tooltip(
                    label,
                    permanent=True,
                    direction="left" if label == "Origin" else "bottom",
                ),
            ).add_to(route_map)
    for edge, state, segment in hazards:
        street = html.escape(str(graph.get_edge_data(*edge).get("name", "OSM edge")))
        label = f"Hazard · {street} · {state.depth_m:.2f} m"
        if "CLOSED" in state.flags:
            label = f"Hazard · {street} · CLOSED"
        folium.PolyLine(segment, tooltip=label, **hazard_style(state, vehicle)).add_to(
            route_map
        )
        folium.CircleMarker(
            segment[len(segment) // 2],
            radius=8,
            color="#d73a49",
            fill=False,
            tooltip=folium.Tooltip(
                label, permanent=True, direction="right", offset=(15, -15)
            ),
        ).add_to(route_map)
    route_map.fit_bounds([[south, west], [north, east]])
    route_map.get_root().html.add_child(
        folium.Element(
            '<div style="position:fixed;bottom:6px;left:8px;z-index:9999;'
            'background:white;padding:3px 6px;font-size:11px">'
            "© OpenStreetMap contributors · ODbL · cached geometry</div>"
        )
    )
    return route_map

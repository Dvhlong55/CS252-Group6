"""Build the standalone browser snapshot from the same checked graph and costs as the API."""

# ruff: noqa: E402
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from flood_predictor.demo_hydrology import HYDROLOGY_BASINS
from smartroute.routing.access import road_access
from smartroute.routing.adapters import load_integrations
from smartroute.routing.config import CONFIG
from smartroute.routing.costs import signal_delay_s
from smartroute.routing.fallback import (
    FLOOD_ZONE_LAT,
    FLOOD_ZONE_LON,
    FLOOD_ZONE_RADIUS_M,
    demo_flood_edges,
    edges_in_zone,
)
from smartroute.routing.graph_builder import load_graph
from smartroute.routing.route_details import terrain_elevations
from smartroute.routing.types import Vehicle
from smartroute.underpass import extract_from_graph, warnings_for_route


def export_graph(graph):
    index = {node: i for i, node in enumerate(graph)}
    nodes = [[d["y"], d["x"]] for _, d in graph.nodes(data=True)]
    preset = set(demo_flood_edges(graph))
    integrations = load_integrations()
    edges = []
    indices = {}
    for u, v, key, data in graph.edges(keys=True, data=True):
        edge = (u, v, key)
        indices[edge] = len(edges)
        geometry = data.get("geometry")
        points = [[lat, lon] for lon, lat in geometry.coords] if geometry is not None else []
        if points and points[0] != nodes[index[u]]:
            points.reverse()
        if points and (points[0] != nodes[index[u]] or points[-1] != nodes[index[v]]):
            raise ValueError(f"Invalid endpoints on {edge}")
        # One row per directed multigraph edge. Its index also identifies a
        # particular parallel geometry when reconstructing the winning path.
        access = road_access(data, Vehicle.SCOOTER_AUTO) | (road_access(data, Vehicle.SEDAN) << 2)
        row = [index[u], index[v], data["travel_time_s"], data["length"], access,
               signal_delay_s(data, integrations), points[1:-1] or None, int(edge in preset)]
        overrides = {v.value: data["length"] / data[f"speed_{v.value}_mps"] for v in Vehicle
                     if data[f"speed_{v.value}_mps"] != data["speed_SCOOTER_AUTO_mps"]}
        if overrides:
            row.append(overrides)
        edges.append(row)
    return {
        "nodes": nodes, "edges": edges, "v_max_mps": graph.graph["v_max_mps"],
        "snap_limit_m": CONFIG["snap_limit_m"], "earth_radius_m": CONFIG["earth_radius_m"],
        "traffic": CONFIG["traffic"], "flood": CONFIG["flood"], "overlay": CONFIG["overlay"],
        "alternatives": CONFIG["alternatives"],
        "preset": {"lat": FLOOD_ZONE_LAT, "lon": FLOOD_ZONE_LON, "radiusM": FLOOD_ZONE_RADIUS_M},
        "basin_edges": {b["id"]: [indices[e] for e in edges_in_zone(graph, b["lat"], b["lon"], b["radius_m"])]
                        for b in HYDROLOGY_BASINS[1:]},
        "underpasses": {indices[r["edge"]]: warnings_for_route([r["edge"]], [r])[0]["label"]
                        for r in extract_from_graph(graph)},
        "terrain_m": [terrain_elevations().get(edge) for edge in indices],
    }


if __name__ == "__main__":
    encoded = json.dumps(export_graph(load_graph()), separators=(",", ":"), allow_nan=False)
    (ROOT / "data" / "graph_compact.json").write_text(encoded + "\n", encoding="utf-8")

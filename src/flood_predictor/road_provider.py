"""Adapt fixture roads and the offline M2 graph to the M5 road contract."""

from pathlib import Path
from typing import Protocol

from pyproj import CRS
from shapely.geometry import mapping

from .area_config import read_json
from .road_input import validate_road_input


class RoadProvider(Protocol):
    def load_edges(self, area_id: str) -> dict: ...


class FixtureRoadProvider:
    def __init__(self, path):
        self.path = Path(path)

    def load_edges(self, area_id):
        payload = validate_road_input(read_json(self.path))
        if payload.get("area_id", area_id) != area_id:
            raise ValueError("Fixture area_id does not match selected area")
        return payload


class M2RoadProvider:
    def load_edges(self, area_id):
        if area_id != "binh_thanh":
            raise ValueError("The M2 graph covers area_id=binh_thanh")

        try:
            from ..smartroute.routing.graph_builder import DEFAULT_CACHE, load_graph
        except ModuleNotFoundError as exc:
            raise ValueError("M2 dependencies missing; install requirements.txt") from exc

        metadata = read_json(DEFAULT_CACHE.with_name("binh_thanh.meta.json"))
        graph = load_graph(DEFAULT_CACHE)
        if CRS.from_user_input(graph.graph["crs"]).to_epsg() != 4326:
            raise ValueError("Expected the M2 graph in EPSG:4326")

        edges = []
        for u, v, key, data in graph.edges(keys=True, data=True):
            bridge = data.get("bridge") == "yes"
            tunnel = data.get("tunnel") == "yes"
            structure = "unknown"
            if bridge != tunnel:
                structure = "bridge" if bridge else "tunnel"

            elevation = data.get("road_elevation_m")
            edges.append({
                "edge_id": data["edge_id"],
                "u": u,
                "v": v,
                "key": key,
                "geometry": mapping(data["geometry"]),
                "name": data.get("name"),
                "length_m": data["length"],
                "road_structure_class": structure,
                "road_elevation_m": elevation,
                "elevation_source": "missing" if elevation is None else data["elevation_source"],
                "vertical_datum": data.get("vertical_datum", "unknown"),
            })
        return validate_road_input({
            "schema_version": "1.0",
            "graph_version": f"m2-sha256:{metadata['sha256']}",
            "crs": "EPSG:4326",
            "area_id": area_id,
            "edges": edges,
        })

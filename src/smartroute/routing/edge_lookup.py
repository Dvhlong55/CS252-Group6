"""Resolve WGS84 (latitude, longitude) to a versioned M2 edge, entirely offline.

Matching uses the complete road geometry in a local metric projection. A point
does not identify travel direction: coincident edges are exposed as candidates
and the smallest canonical (u, v, key) is selected deterministically.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import shapely
from pyproj import CRS, Transformer
from shapely import STRtree, get_coordinates
from shapely.geometry import LineString, Point, shape
from shapely.geometry.base import BaseGeometry

from .config import CONFIG
from .types import edge_from_string, edge_to_string

# M5 RoadInput edges are versioned against this FABDEM-annotated pilot graph,
# so the default stays Bình Thạnh; use area_graph(area) for other areas.
DEFAULT_M5_GRAPH = (
    Path(__file__).resolve().parents[3]
    / "data/graphs/elevation/binh_thanh.graphml.gz"
)


def area_graph(area: str | None = None) -> Path:
    """Elevation-annotated graph of an area if built, else its motorbike graph."""
    from .areas import get_area

    spec = get_area(area)
    if spec.elevation_graph is not None and spec.elevation_graph.exists():
        return spec.elevation_graph
    return spec.motorbike_graph
_TIE_TOLERANCE_M = 1e-6


@dataclass(frozen=True)
class EdgeMatch:
    """A selected edge plus distance, snapped point and coincident candidates."""

    edge_id: str
    graph_version: str
    distance_m: float
    snapped_latitude: float
    snapped_longitude: float
    candidate_edge_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-serializable lookup metadata."""
        result = asdict(self)
        result["candidate_edge_ids"] = list(self.candidate_edge_ids)
        return result


def _edge_order(edge_id: str) -> tuple[Any, ...]:
    try:
        edge = edge_from_string(edge_id)
        if edge_to_string(edge) == edge_id:
            return (0, *edge)
    except (TypeError, ValueError):
        pass
    return (1, edge_id)


def _coordinate(latitude: float, longitude: float) -> tuple[float, float]:
    try:
        lat, lon = float(latitude), float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValueError("Coordinates must be finite latitude, longitude degrees") from exc
    if (
        isinstance(latitude, bool)
        or isinstance(longitude, bool)
        or not math.isfinite(lat)
        or not math.isfinite(lon)
        or not -90 <= lat <= 90
        or not -180 <= lon <= 180
    ):
        raise ValueError("Coordinates must be finite latitude, longitude degrees")
    return lat, lon


class EdgeLookup:
    """Reusable geometry index for one frozen graph version.

    Construct from the same RoadInput payload supplied to M5 to keep edge IDs
    and graph versions identical. Rebuild the index when the graph changes.
    """

    def __init__(self, graph: nx.MultiDiGraph, *, graph_version: str) -> None:
        if not isinstance(graph, nx.MultiDiGraph):
            raise ValueError("Edge lookup requires a directed multigraph")
        records = []
        for u, v, key, data in graph.edges(keys=True, data=True):
            edge_id = edge_to_string((u, v, key))
            if data.get("edge_id", edge_id) != edge_id:
                raise ValueError("Graph edge_id must match u:v:key")
            geometry = data.get("geometry")
            if geometry is None:
                a, b = graph.nodes[u], graph.nodes[v]
                geometry = LineString([(a["x"], a["y"]), (b["x"], b["y"])])
            records.append((edge_id, geometry))
        self._build(records, graph_version, graph.graph.get("crs"))

    def _build(
        self,
        records: Iterable[tuple[str, BaseGeometry]],
        graph_version: str,
        crs: Any,
    ) -> None:
        if not isinstance(graph_version, str) or not graph_version.strip():
            raise ValueError("Missing graph_version")
        if crs is None or CRS.from_user_input(crs) != CRS.from_epsg(4326):
            raise ValueError("Edge lookup requires EPSG:4326 road geometry")
        ordered = sorted(records, key=lambda item: _edge_order(item[0]))
        if not ordered:
            raise ValueError("Empty road graph")
        ids: set[str] = set()
        for edge_id, geometry in ordered:
            if not isinstance(edge_id, str) or not edge_id.strip() or edge_id in ids:
                raise ValueError("Missing or duplicate edge_id")
            ids.add(edge_id)
            if not isinstance(geometry, BaseGeometry):
                raise ValueError(f"Invalid road geometry for {edge_id}")
        roads = np.asarray([geometry for _, geometry in ordered], dtype=object)
        line_types = (shapely.GeometryType.LINESTRING, shapely.GeometryType.MULTILINESTRING)
        usable = np.isin(shapely.get_type_id(roads), line_types)
        usable &= ~shapely.is_empty(roads) & shapely.is_valid(roads)
        if not usable.all():
            edge_id = ordered[int(np.flatnonzero(~usable)[0])][0]
            raise ValueError(f"Invalid road geometry for {edge_id}")
        xy = get_coordinates(roads)
        if not np.all(np.isfinite(xy) & (np.abs(xy) <= [180, 90])):
            raise ValueError("Coordinates must be finite latitude, longitude degrees")
        west, south, east, north = shapely.total_bounds(roads)
        metric = CRS.from_proj4(
            f"+proj=aeqd +lat_0={(south + north) / 2} "
            f"+lon_0={(west + east) / 2} +datum=WGS84 +units=m"
        )
        self._forward = Transformer.from_crs(4326, metric, always_xy=True)
        self._inverse = Transformer.from_crs(metric, 4326, always_xy=True)
        self._ids = tuple(edge_id for edge_id, _ in ordered)
        self._geometries = shapely.transform(
            roads, self._forward.transform, interleaved=False, include_z=None
        )
        self._tree = STRtree(self._geometries)
        self.graph_version = graph_version

    @classmethod
    def from_road_input(cls, payload: Mapping[str, Any]) -> EdgeLookup:
        """Index RoadInput v1.0 geometry, retaining its IDs and graph_version.

        Geometry and identity are validated here; M5 validates flood attributes.
        Opaque IDs in synthetic RoadInput fixtures retain lexical tie ordering.
        """
        if payload.get("schema_version") != "1.0":
            raise ValueError("RoadInput requires schema_version=1.0")
        edges = payload.get("edges")
        if not isinstance(edges, list):
            raise ValueError("RoadInput.edges must be a list")
        records = []
        for edge in edges:
            if not isinstance(edge, Mapping) or not isinstance(edge.get("edge_id"), str):
                raise ValueError("RoadInput edge requires edge_id")
            try:
                geometry = shape(edge["geometry"])
            except (KeyError, TypeError, ValueError, AttributeError) as exc:
                raise ValueError("Invalid RoadInput geometry") from exc
            records.append((edge["edge_id"], geometry))
        result = cls.__new__(cls)
        result._build(records, payload.get("graph_version", ""), payload.get("crs"))
        return result

    @classmethod
    def from_graphml(cls, path: Path | str = DEFAULT_M5_GRAPH) -> EdgeLookup:
        """Load a checksum-validated offline cache; default matches M5's graph."""
        from .graph_builder import load_graph

        path = Path(path)
        graph = load_graph(path)
        return cls(graph, graph_version="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest())

    def within_radius(self, latitude: float, longitude: float, radius_m: float) -> tuple[str, ...]:
        """All directed edges whose full road geometry intersects the report disk."""
        lat, lon = _coordinate(latitude, longitude)
        if not math.isfinite(radius_m) or radius_m < 0:
            raise ValueError("Radius must be finite and nonnegative")
        point = Point(*self._forward.transform(lon, lat))
        hits = self._tree.query(point, predicate="dwithin", distance=radius_m)
        return tuple(self._ids[i] for i in sorted(hits))

    def nearest(
        self,
        latitude: float,
        longitude: float,
        *,
        max_distance_m: float = float(CONFIG["snap_limit_m"]),
    ) -> EdgeMatch:
        """Match (latitude, longitude); reject points beyond max_distance_m.

        Distances are metres in a local azimuthal equidistant projection.
        Edges within one micrometre of the minimum are treated as ties.
        """
        lat, lon = _coordinate(latitude, longitude)
        try:
            limit = float(max_distance_m)
        except (TypeError, ValueError) as exc:
            raise ValueError("max_distance_m must be finite and nonnegative") from exc
        if isinstance(max_distance_m, bool) or not math.isfinite(limit) or limit < 0:
            raise ValueError("max_distance_m must be finite and nonnegative")
        x, y = self._forward.transform(lon, lat)
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("Coordinates are outside the road graph's projection")
        point = Point(x, y)
        nearest = int(self._tree.nearest(point))
        minimum = float(self._geometries[nearest].distance(point))
        if minimum > limit:
            raise ValueError(f"Nearest road edge is {minimum:.2f} m away; limit is {limit:g} m")
        candidates = sorted(
            int(index)
            for index in self._tree.query(point.buffer(minimum + _TIE_TOLERANCE_M).envelope)
            if self._geometries[int(index)].distance(point) <= min(
                minimum + _TIE_TOLERANCE_M, limit
            )
        )
        selected = candidates[0]
        geometry = self._geometries[selected]
        snapped = geometry.interpolate(geometry.project(point))
        snapped_lon, snapped_lat = self._inverse.transform(snapped.x, snapped.y)
        return EdgeMatch(
            edge_id=self._ids[selected],
            graph_version=self.graph_version,
            distance_m=float(geometry.distance(point)),
            snapped_latitude=float(snapped_lat),
            snapped_longitude=float(snapped_lon),
            candidate_edge_ids=tuple(self._ids[index] for index in candidates),
        )


def coordinate_to_edge(
    latitude: float,
    longitude: float,
    *,
    graph_path: Path | str = DEFAULT_M5_GRAPH,
    max_distance_m: float = float(CONFIG["snap_limit_m"]),
) -> EdgeMatch:
    """One-shot lookup; reuse EdgeLookup for multiple coordinates."""
    return EdgeLookup.from_graphml(graph_path).nearest(
        latitude, longitude, max_distance_m=max_distance_m
    )


def main() -> None:
    """Print a versioned coordinate-to-edge match as JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lat", type=float, required=True)
    parser.add_argument("--lon", type=float, required=True)
    parser.add_argument("--graph", type=Path, help="default: the M5 pilot graph, or --area's graph")
    parser.add_argument("--area", help="routing area id (binh_thanh, hcmc)")
    parser.add_argument("--max-distance-m", type=float, default=float(CONFIG["snap_limit_m"]))
    args = parser.parse_args()
    args.graph = args.graph or (area_graph(args.area) if args.area else DEFAULT_M5_GRAPH)
    try:
        match = coordinate_to_edge(
            args.lat, args.lon, graph_path=args.graph, max_distance_m=args.max_distance_m
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(match.to_dict(), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

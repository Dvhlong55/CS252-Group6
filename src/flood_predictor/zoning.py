"""Versioned road/cell overlay in metres, without modifying the M2 graph."""

import math
from pathlib import Path

import pyproj
from pyproj import Transformer
import shapely
from shapely import set_precision
from shapely.geometry import box, mapping, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

from .area_config import atomic_json, fingerprint, read_json, validate_area_config
from .road_input import validate_road_input

MAPPING_VERSION = "grid-overlay-v1"
PRECISION_M = 0.000001
LENGTH_TOLERANCE_M = 0.0001


def line_parts(geometry):
    if geometry.geom_type == "LineString" and geometry.length > 0:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for child in geometry.geoms:
            yield from line_parts(child)


def build_area_mapping(area_config, road_input, cache_dir=None):
    config = validate_area_config(area_config)
    validate_road_input(road_input)
    identity = {"algorithm": MAPPING_VERSION, "shapely": shapely.__version__,
                "pyproj": pyproj.__version__, "roads": road_input,
                "area": {k: config[k] for k in ("area_id", "polygon", "polygon_version",
                         "projected_crs", "grid_size_m", "grid_origin_m", "outside_area_policy")}}
    version = fingerprint(identity)
    path = Path(cache_dir) / f"{version}.json" if cache_dir else None
    if path and path.exists():
        cached = read_json(path)
        if cached.get("mapping_version") != version:
            raise ValueError("Mapping cache identity mismatch")
        return {**cached, "cache_hit": True}
    forward = Transformer.from_crs("EPSG:4326", config["projected_crs"], always_xy=True).transform
    inverse = Transformer.from_crs(config["projected_crs"], "EPSG:4326", always_xy=True).transform
    polygon = set_precision(transform(forward, shape(config["polygon"])), PRECISION_M)
    if polygon.is_empty or polygon.area == 0:
        raise ValueError("Area polygon collapses at mapping precision")
    xmin, ymin, xmax, ymax = polygon.bounds
    size, (ox, oy) = config["grid_size_m"], config["grid_origin_m"]
    x0, x1 = math.floor((xmin - ox) / size), math.floor((xmax - ox) / size)
    y0, y1 = math.floor((ymin - oy) / size), math.floor((ymax - oy) / size)
    if (x1 - x0 + 1) * (y1 - y0 + 1) > 10000:
        raise ValueError("Grid exceeds 10,000 cells; increase grid_size_m or reduce the area")
    zones, cells = [], []
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            cell = box(ox + x * size, oy + y * size, ox + (x + 1) * size, oy + (y + 1) * size)
            clipped = cell.intersection(polygon)
            if clipped.is_empty or clipped.area == 0:
                continue
            representative = transform(inverse, clipped.representative_point())
            zones.append({"zone_id": f"z_{x}_{y}", "geometry": mapping(transform(inverse, clipped)),
                          "representative_lon": representative.x, "representative_lat": representative.y})
            cells.append(clipped)
    tree = STRtree(cells)
    pieces, edge_lengths = [], {}
    for edge in road_input["edges"]:
        projected = set_precision(transform(forward, shape(edge["geometry"])), PRECISION_M)
        if projected.is_empty or projected.length == 0:
            raise ValueError(f"Road collapses at mapping precision: {edge['edge_id']}")
        inside = unary_union(list(line_parts(projected.intersection(polygon))))
        remaining, total = inside, 0.0
        # Stable lowest (x, y) cell wins a shared grid boundary; subtraction prevents duplication.
        for cell_index in sorted(tree.query(inside, predicate="intersects")):
            hit = remaining.intersection(cells[cell_index])
            parts = sorted(line_parts(hit), key=lambda part: part.normalize().wkb_hex)
            for part in parts:
                total += part.length
                pieces.append({"edge_piece_id": f"p_{len(pieces):07d}", "parent_edge_id": edge["edge_id"],
                               "zone_id": zones[cell_index]["zone_id"], "length_m": part.length,
                               "geometry": mapping(transform(inverse, part))})
            remaining = remaining.difference(cells[cell_index])
        if abs(total - inside.length) > LENGTH_TOLERANCE_M:
            raise ValueError(f"Overlay did not conserve length for {edge['edge_id']}")
        edge_lengths[edge["edge_id"]] = {"total_length_m": projected.length, "inside_length_m": total,
                                        "outside_length_m": max(0.0, projected.length - total)}
    active = {piece["zone_id"] for piece in pieces}
    result = {"mapping_version": version, "algorithm_version": MAPPING_VERSION,
              "graph_version": road_input["graph_version"], "road_input": road_input,
              "area_id": config["area_id"], "projected_crs": config["projected_crs"],
              "zones": [zone for zone in zones if zone["zone_id"] in active],
              "pieces": pieces, "edge_lengths": edge_lengths, "cache_hit": False}
    if path:
        atomic_json(path, result)
    return result

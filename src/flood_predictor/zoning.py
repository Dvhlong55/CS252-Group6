"""Versioned road/cell overlay in metres, without modifying the M2 graph."""

import gzip
import json
import math
import os
import threading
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
DEFAULT_MAX_GRID_CELLS = 10000
COMPACT_GZIP_EDGE_THRESHOLD = 50000


def line_parts(geometry):
    if geometry.geom_type == "LineString" and geometry.length > 0:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for child in geometry.geoms:
            yield from line_parts(child)


def _mapping_version(config, road_input):
    # Immutable checksum-addressed M2 graphs already carry a cryptographic SHA-256
    # graph_version; hashing that avoids serializing ~10 MB of GeoJSON on cache hits.
    graph_version = road_input.get("graph_version", "")
    road_key = (
        {"graph_version": graph_version, "edge_count": len(road_input["edges"]),
         "area_id": road_input.get("area_id")}
        if isinstance(graph_version, str) and graph_version.startswith("sha256:")
        else road_input
    )
    identity = {"algorithm": MAPPING_VERSION, "shapely": shapely.__version__,
                "pyproj": pyproj.__version__, "roads": road_key,
                "area": {k: config[k] for k in ("area_id", "polygon", "polygon_version",
                         "projected_crs", "grid_size_m", "grid_origin_m", "outside_area_policy")}}
    return fingerprint(identity)


def load_compact_area_mapping(area_config, road_input, cache_dir):
    """Load lightweight geometry-free mapping index for fast forecaster preloading."""
    if not cache_dir:
        return None
    version = _mapping_version(area_config, road_input)
    base_dir = Path(cache_dir)
    gz_path = base_dir / f"{version}.compact.json.gz"
    if gz_path.exists():
        cached = json.loads(gzip.decompress(gz_path.read_bytes()).decode("utf-8"))
        if cached.get("mapping_version") == version:
            return cached
    compact_path = base_dir / f"{version}.compact.json"
    if not compact_path.exists():
        return None
    cached = read_json(compact_path)
    if cached.get("mapping_version") != version:
        return None
    return cached


def _write_compact_mapping(cache_dir, version, result):
    base_dir = Path(cache_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    compact = {
        "mapping_version": version,
        "graph_version": result["graph_version"],
        "area_id": result["area_id"],
        "zone_ids": [z["zone_id"] for z in result["zones"]],
        "edge_lengths": result["edge_lengths"],
        "pieces": [
            [p["parent_edge_id"], p["edge_piece_id"], p["zone_id"], p["length_m"]]
            for p in result["pieces"]
        ],
    }
    if len(result.get("edge_lengths", {})) >= COMPACT_GZIP_EDGE_THRESHOLD:
        gz_path = base_dir / f"{version}.compact.json.gz"
        raw = json.dumps(compact, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        compressed = gzip.compress(raw, compresslevel=6)
        tmp_path = gz_path.with_name(f".{gz_path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            tmp_path.write_bytes(compressed)
            os.replace(tmp_path, gz_path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
    else:
        compact_path = base_dir / f"{version}.compact.json"
        atomic_json(compact_path, compact, compact=True)


def build_area_mapping(area_config, road_input, cache_dir=None, *, trusted_roads=False):
    config = area_config if trusted_roads else validate_area_config(area_config)
    validate_road_input(road_input, trusted=trusted_roads)
    version = _mapping_version(config, road_input)
    path = Path(cache_dir) / f"{version}.json" if cache_dir else None
    if path and path.exists():
        cached = read_json(path)
        if cached.get("mapping_version") != version:
            raise ValueError("Mapping cache identity mismatch")
        if "road_input" not in cached:
            cached["road_input"] = road_input
        compact_path = Path(cache_dir) / f"{version}.compact.json"
        compact_gz_path = Path(cache_dir) / f"{version}.compact.json.gz"
        if not compact_path.exists() and not compact_gz_path.exists():
            _write_compact_mapping(cache_dir, version, cached)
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
    max_cells = int(config.get("max_grid_cells") or DEFAULT_MAX_GRID_CELLS)
    if (x1 - x0 + 1) * (y1 - y0 + 1) > max_cells:
        raise ValueError(
            f"Grid exceeds {max_cells:,} cells; increase grid_size_m, set max_grid_cells, or reduce the area"
        )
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
        # Omit redundant road_input copy on disk (re-attached on read) & write compact JSON.
        to_cache = {k: v for k, v in result.items() if k != "road_input"}
        atomic_json(path, to_cache, compact=True)
        _write_compact_mapping(cache_dir, version, result)
    return result

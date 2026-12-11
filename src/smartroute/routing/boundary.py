"""Validated administrative polygon and acquisition extent per area, offline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import osmnx as ox
from shapely.geometry import shape

from .areas import AREAS, AreaSpec, get_area
from .search import great_circle_m

BOUNDARY = AREAS["binh_thanh"].boundary_path


def validate_boundary(
    polygon: Any, area: AreaSpec | str = "binh_thanh"
) -> dict[str, Any]:
    """Reject invalid administrative areas; hectares are not square kilometres.

    Bounds are per area (pilot 18–23 km², city 450–540 km²).
    """
    spec = get_area(area) if isinstance(area, str) else area
    projected, _ = ox.projection.project_geometry(polygon)
    area_km2 = projected.area / 1e6
    centroid = polygon.centroid
    distance = great_circle_m(centroid.y, centroid.x, *spec.centroid)
    low, high = spec.area_km2_range
    if not polygon.is_valid or not low <= area_km2 <= high:
        raise ValueError(f"{spec.area_id} area must be valid and {low:g}–{high:g} km²")
    if distance > spec.centroid_tolerance_m:
        raise ValueError(
            f"{spec.area_id} centroid exceeds {spec.centroid_tolerance_m:g} m tolerance"
        )
    return dict(
        area_km2=area_km2,
        centroid=[centroid.y, centroid.x],
        centroid_distance_m=distance,
    )


def load_boundary(
    path: Path | None = None, area: AreaSpec | str = "binh_thanh"
) -> tuple[Any, Any, dict[str, Any]]:
    """Read committed polygon, acquisition mask and provenance; never downloads."""
    spec = get_area(area) if isinstance(area, str) else area
    record = json.loads(Path(path or spec.boundary_path).read_text(encoding="utf-8"))
    features = {f["properties"]["role"]: f for f in record["features"]}
    polygon = shape(features["district"]["geometry"])
    buffered = shape(features["acquisition"]["geometry"])
    meta = {**features["district"]["properties"], **validate_boundary(polygon, spec)}
    if meta["area_method"] not in {"geocode", "overpass", "gadm", "bbox_clipped"}:
        raise ValueError("Unrecognized boundary provenance")
    low, high = spec.buffer_range_m
    if not buffered.is_valid or not low <= meta["buffer_m"] <= high:
        raise ValueError("Invalid acquisition buffer")
    meta["query_bounds"] = list(buffered.bounds)
    meta["area_id"] = spec.area_id
    return polygon, buffered, meta

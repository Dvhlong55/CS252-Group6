"""Validated former-district polygon and river-clipped acquisition extent, offline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import osmnx as ox
from shapely.geometry import shape

from .search import great_circle_m

BOUNDARY = (
    Path(__file__).resolve().parents[3] / "data/graphs/binh_thanh_boundary.geojson"
)


def validate_boundary(polygon: Any) -> dict[str, Any]:
    """Reject invalid administrative areas; hectares are not square kilometres."""
    projected, _ = ox.projection.project_geometry(polygon)
    area = projected.area / 1e6
    centroid = polygon.centroid
    distance = great_circle_m(centroid.y, centroid.x, 10.81, 106.71)
    if not polygon.is_valid or not 18 <= area <= 23:
        raise ValueError("Pilot area must be valid and 18–23 km²")
    if distance > 1500:
        raise ValueError("Pilot centroid exceeds 1500 m tolerance")
    return dict(
        area_km2=area, centroid=[centroid.y, centroid.x], centroid_distance_m=distance
    )


def load_boundary(path: Path = BOUNDARY) -> tuple[Any, Any, dict[str, Any]]:
    """Read committed polygon, acquisition mask and provenance; never downloads."""
    record = json.loads(path.read_text())
    features = {f["properties"]["role"]: f for f in record["features"]}
    polygon = shape(features["district"]["geometry"])
    buffered = shape(features["acquisition"]["geometry"])
    meta = {**features["district"]["properties"], **validate_boundary(polygon)}
    if meta["area_method"] not in {"geocode", "overpass", "gadm", "bbox_clipped"}:
        raise ValueError("Unrecognized boundary provenance")
    if not buffered.is_valid or not 300 <= meta["buffer_m"] <= 500:
        raise ValueError("Invalid acquisition buffer")
    meta["query_bounds"] = list(buffered.bounds)
    return polygon, buffered, meta

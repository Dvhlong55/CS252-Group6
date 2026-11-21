"""Read the bundled terrain estimates by directed OSM edge ID, preserving missing coverage."""

import csv
import gzip
import math
from functools import lru_cache
from pathlib import Path

from .types import EdgeId, edge_from_string


@lru_cache(maxsize=1)
def terrain_elevations() -> dict[EdgeId, float]:
    path = Path(__file__).resolve().parents[3] / "data/graphs/elevation/binh_thanh.elevation.csv.gz"
    if not path.exists():
        return {}
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return {edge_from_string(r["edge_id"]): value for r in csv.DictReader(handle)
                if r["vertical_datum"] == "EGM2008" and r["road_elevation_m"]
                and math.isfinite(value := float(r["road_elevation_m"]))}

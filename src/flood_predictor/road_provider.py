"""Adapt fixture roads and the enriched offline M2 export to the M5 contract."""

import gzip
import hashlib
import json
from pathlib import Path
from typing import Protocol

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
        directory = Path(__file__).resolve().parents[2] / "data/graphs/elevation"
        name = "binh_thanh.road_input.json.gz"
        manifest = read_json(directory / "summary.json")
        hashes = next((entry["files"] for entry in manifest if name in entry["files"]), None)
        if hashes is None:
            raise ValueError("Missing Bình Thạnh RoadInput in the M2 export manifest")
        compressed = (directory / name).read_bytes()
        if hashlib.sha256(compressed).hexdigest() != hashes[name]:
            raise ValueError("M2 RoadInput checksum mismatch")
        payload = json.loads(gzip.decompress(compressed))
        if payload["graph_version"] != "sha256:" + hashes["binh_thanh.graphml.gz"]:
            raise ValueError("M2 RoadInput graph version mismatch")
        if payload.get("area_id", area_id) != area_id:
            raise ValueError("M2 RoadInput area_id does not match selected area")
        return validate_road_input({**payload, "area_id": area_id})

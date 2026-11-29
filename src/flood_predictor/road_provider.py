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


DEFAULT_M2_ELEVATION_DIR = Path(__file__).resolve().parents[2] / "data/graphs/elevation"


class M2RoadProvider:
    """Load any area's checksum-validated RoadInput from an M2 export manifest."""

    _VALIDATED_CACHE: dict[tuple[str, str, str], dict] = {}

    def __init__(self, directory: str | Path | None = None):
        self.directory = (
            Path(directory) if directory is not None else DEFAULT_M2_ELEVATION_DIR
        )

    def available_areas(self) -> tuple[str, ...]:
        manifest = read_json(self.directory / "summary.json")
        areas: list[str] = []
        for entry in manifest:
            for filename in entry.get("files", {}):
                if filename.endswith(".road_input.json.gz"):
                    areas.append(filename.removesuffix(".road_input.json.gz"))
        return tuple(areas)

    def load_edges(self, area_id: str) -> dict:
        if not isinstance(area_id, str) or not area_id.strip():
            raise ValueError("area_id must be a non-empty string")
        manifest = read_json(self.directory / "summary.json")
        road_name = f"{area_id}.road_input.json.gz"
        graph_name = f"{area_id}.graphml.gz"
        hashes = next(
            (entry["files"] for entry in manifest if road_name in entry.get("files", {})),
            None,
        )
        if hashes is None:
            available = self.available_areas()
            supported = ", ".join(f"area_id={name}" for name in available) or "none"
            raise ValueError(
                f"Unsupported M2 area_id={area_id!r}; available M2 exports cover {supported}"
            )
        if graph_name not in hashes:
            raise ValueError(f"Missing {graph_name} checksum in the M2 export manifest")
        road_path = self.directory / road_name
        compressed = road_path.read_bytes()
        digest = hashlib.sha256(compressed).hexdigest()
        if digest != hashes[road_name]:
            raise ValueError("M2 RoadInput checksum mismatch")
        cache_key = (str(road_path.resolve()), digest, area_id)
        cached = self._VALIDATED_CACHE.get(cache_key)
        if cached is not None:
            return {**cached, "edges": [dict(e) for e in cached["edges"]]}
        payload = json.loads(gzip.decompress(compressed))
        if payload["graph_version"] != "sha256:" + hashes[graph_name]:
            raise ValueError("M2 RoadInput graph version mismatch")
        if payload.get("area_id", area_id) != area_id:
            raise ValueError("M2 RoadInput area_id does not match selected area")
        validated = validate_road_input({**payload, "area_id": area_id})
        self._VALIDATED_CACHE[cache_key] = validated
        return {**validated, "edges": [dict(e) for e in validated["edges"]]}

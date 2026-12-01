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

    def _iter_manifests(self) -> list[tuple[Path, list[dict]]]:
        manifests: list[tuple[Path, list[dict]]] = []
        root_summary = self.directory / "summary.json"
        if root_summary.exists():
            data = read_json(root_summary)
            if isinstance(data, list):
                manifests.append((self.directory, data))
        if self.directory.is_dir():
            for child in sorted(self.directory.iterdir()):
                if child.is_dir():
                    sub_summary = child / "summary.json"
                    if sub_summary.exists():
                        data = read_json(sub_summary)
                        if isinstance(data, list):
                            manifests.append((child, data))
        return manifests

    def available_areas(self) -> tuple[str, ...]:
        seen: dict[str, None] = {}
        for _, manifest in self._iter_manifests():
            for entry in manifest:
                for filename in entry.get("files", {}):
                    if filename.endswith(".road_input.json.gz"):
                        seen.setdefault(filename.removesuffix(".road_input.json.gz"), None)
        return tuple(seen)

    def load_edges(self, area_id: str, *, read_only: bool = False) -> dict:
        if not isinstance(area_id, str) or not area_id.strip():
            raise ValueError("area_id must be a non-empty string")
        road_name = f"{area_id}.road_input.json.gz"
        graph_name = f"{area_id}.graphml.gz"
        base_dir: Path | None = None
        hashes: dict | None = None
        for candidate_dir, manifest in self._iter_manifests():
            found = next(
                (entry["files"] for entry in manifest if road_name in entry.get("files", {})),
                None,
            )
            if found is not None:
                base_dir = candidate_dir
                hashes = found
                break
        if hashes is None or base_dir is None:
            available = self.available_areas()
            supported = ", ".join(f"area_id={name}" for name in available) or "none"
            raise ValueError(
                f"Unsupported M2 area_id={area_id!r}; available M2 exports cover {supported}"
            )
        if graph_name not in hashes:
            raise ValueError(f"Missing {graph_name} checksum in the M2 export manifest")
        road_path = base_dir / road_name
        compressed = road_path.read_bytes()
        digest = hashlib.sha256(compressed).hexdigest()
        if digest != hashes[road_name]:
            raise ValueError("M2 RoadInput checksum mismatch")
        cache_key = (str(road_path.resolve()), digest, area_id)
        cached = self._VALIDATED_CACHE.get(cache_key)
        if cached is not None:
            if read_only:
                return cached
            return {**cached, "edges": [dict(e) for e in cached["edges"]]}
        payload = json.loads(gzip.decompress(compressed))
        if payload["graph_version"] != "sha256:" + hashes[graph_name]:
            raise ValueError("M2 RoadInput graph version mismatch")
        if payload.get("area_id", area_id) != area_id:
            raise ValueError("M2 RoadInput area_id does not match selected area")
        validated = validate_road_input({**payload, "area_id": area_id})
        self._VALIDATED_CACHE[cache_key] = validated
        if read_only:
            return validated
        return {**validated, "edges": [dict(e) for e in validated["edges"]]}

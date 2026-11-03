"""Replace only this boundary when M2 becomes available."""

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
        raise ValueError("M2_NOT_CONFIGURED: implement the RoadProvider contract when M2 is available")

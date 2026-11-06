"""M5 query contract: (edge_id, t0) -> H_telemetry in metres.

Configure the road graph, rain/tide sources and time policy once. Coordinates
are resolved upstream by ``smartroute.routing.edge_lookup.EdgeLookup``.
"""

from copy import deepcopy
from datetime import datetime

from .area import run_area
from .area_config import validate_area_config
from .road_input import validate_road_input
from .water_depth import _utc


class _LoadedRoadProvider:
    """Keep all queries on the same validated graph revision."""

    def __init__(self, payload):
        self.payload = payload

    def load_edges(self, area_id):
        return self.payload


class EdgeTelemetryEstimator:
    """Configure M5 once, then query an edge at an exact target timestamp.

    ``t0`` is a timezone-aware datetime or ISO string, not the forecast issue
    time. Forecast mode requires a separately configured ``run_issued_at``
    (as_of); historical reconstruction may use observations published later.
    The existing area model handles rainfall windows, tide interpolation,
    missing data and the maximum depth over all parts of the requested edge.
    """

    def __init__(self, *, config, road_provider, output="data/flood/areas",
                 road_source="fixture", elevation_mode="provided",
                 rain_source="open-meteo", phu_an_csv=None,
                 mode="historical_reconstruction", run_issued_at=None,
                 data_revision="archive-v1", refresh=False, fetcher=None,
                 rain_forecasts=(), tide_source=None, tide_model=None,
                 gee_project=None, gee_fetcher=None):
        self._config = validate_area_config(deepcopy(config))
        roads = validate_road_input(deepcopy(road_provider.load_edges(self._config["area_id"])))
        if roads.get("area_id", self._config["area_id"]) != self._config["area_id"]:
            raise ValueError("RoadInput area_id does not match selected area")
        self._provider = _LoadedRoadProvider(roads)
        self._edge_ids = frozenset(edge["edge_id"] for edge in roads["edges"])
        self._graph_version = roads["graph_version"]
        self._options = {
            "output": output, "road_source": road_source, "elevation_mode": elevation_mode,
            "rain_source": rain_source, "phu_an_csv": phu_an_csv, "mode": mode,
            "run_issued_at": run_issued_at, "data_revision": data_revision,
            "refresh": refresh, "fetcher": fetcher, "rain_forecasts": tuple(rain_forecasts),
            "tide_source": tide_source, "tide_model": tide_model,
            "gee_project": gee_project, "gee_fetcher": gee_fetcher,
        }

    @property
    def graph_version(self) -> str:
        """Graph revision to compare with the upstream coordinate match."""
        return self._graph_version

    def estimate(self, edge_id: str, t0: str | datetime) -> dict:
        """Return depth and provenance for ``edge_id`` at exactly ``t0``.

        The result's ``valid_at`` is t0 normalized to UTC. ``h_telemetry_m``
        is None when unavailable; consult ``data_status`` and ``reason_codes``.
        No area snapshot or map is exported by this query.
        """
        at = _utc(t0)
        if not isinstance(edge_id, str) or not edge_id.strip():
            raise ValueError("edge_id must be a non-empty string from the configured graph")
        if edge_id not in self._edge_ids:
            raise KeyError(f"Unknown edge_id in graph: {edge_id}")
        return run_area(config=self._config, road_provider=self._provider, at=at,
                        edge_id=edge_id, **self._options)["telemetry"]

    def h_telemetry(self, edge_id: str, t0: str | datetime) -> float | None:
        """Return H_telemetry(edge_id, t0) in metres; None means unavailable.

        A calculated dry edge returns 0.0. Use ``estimate`` when the caller
        also needs the unavailable-data reasons or uncalibrated model status.
        """
        return self.estimate(edge_id, t0)["h_telemetry_m"]

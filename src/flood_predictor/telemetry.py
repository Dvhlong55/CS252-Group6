"""M5 query contract: (edge_id, t0) -> H_telemetry in metres.

Configure the road graph, rain/tide sources and time policy once. Coordinates
are resolved upstream by ``smartroute.routing.edge_lookup.EdgeLookup``.
"""

from collections.abc import Sequence
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from .area import run_area
from .area_config import validate_area_config
from .area_inputs import prepare_area_inputs
from .future_forecast import FutureFloodForecaster, _CompiledEdgeStore
from . import harmonic_tide
from .response_groups import predict_area
from .road_input import validate_road_input
from .road_provider import M2RoadProvider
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
        if mode not in ("historical_reconstruction", "forecast"):
            raise ValueError("mode must be 'historical_reconstruction' or 'forecast'")
        self._config = validate_area_config(deepcopy(config))
        loaded = road_provider.load_edges(self._config["area_id"])
        if isinstance(road_provider, M2RoadProvider):
            roads = validate_road_input(loaded, trusted=True)
        else:
            roads = validate_road_input(deepcopy(loaded))
        if roads.get("area_id", self._config["area_id"]) != self._config["area_id"]:
            raise ValueError("RoadInput area_id does not match selected area")
        self._provider = _LoadedRoadProvider(roads)
        self._edge_ids = frozenset(edge["edge_id"] for edge in roads["edges"])
        self._edge_index = {edge["edge_id"]: edge for edge in roads["edges"]}
        self._graph_version = roads["graph_version"]
        self._options = {
            "output": output, "road_source": road_source, "elevation_mode": elevation_mode,
            "rain_source": rain_source, "phu_an_csv": phu_an_csv, "mode": mode,
            "run_issued_at": run_issued_at, "data_revision": data_revision,
            "refresh": refresh, "fetcher": fetcher, "rain_forecasts": tuple(rain_forecasts),
            "tide_source": tide_source, "tide_model": tide_model,
            "gee_project": gee_project, "gee_fetcher": gee_fetcher,
        }
        self._future_forecaster: FutureFloodForecaster | None = None
        # Lazy cached edge geometry/zone store for fast historical_reconstruction queries.
        self._hist_mapping_cache: dict[str, dict] = {}
        self._hist_store: _CompiledEdgeStore | None = None
        self._hist_harmonic_model = None

    def _get_future_forecaster(self) -> FutureFloodForecaster:
        if self._future_forecaster is None:
            if self._options["road_source"] not in {"fixture", "m2"}:
                raise ValueError("Invalid elevation_mode or road_source")
            if self._options["refresh"]:
                raise ValueError("Capture new rainfall separately before replaying a forecast")
            if not self._options["run_issued_at"]:
                raise ValueError("Forecast requires --as-of")
            self._future_forecaster = FutureFloodForecaster(
                config=self._config,
                road_provider=self._provider,
                as_of=self._options["run_issued_at"],
                rain_source=self._options["rain_source"],
                rain_forecasts=self._options["rain_forecasts"],
                phu_an_csv=self._options["phu_an_csv"],
                tide_source=self._options["tide_source"],
                tide_model=self._options["tide_model"],
                elevation_mode=self._options["elevation_mode"],
                output=self._options["output"],
            )
        return self._future_forecaster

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
        if self._options["mode"] == "forecast":
            return self._get_future_forecaster().estimate_telemetry_dict(edge_id, at)
        return self._estimate_historical_cached(edge_id, at)

    def _estimate_historical_cached(self, edge_id: str, at: datetime) -> dict:
        """Reuse compiled grid geometry & edge mapping across historical queries."""
        from .zoning import build_area_mapping
        from .forecast import validate_rain_source

        opts = self._options
        validate_rain_source("historical_reconstruction", opts["rain_source"])
        if not opts["phu_an_csv"] and not opts["tide_model"]:
            raise ValueError("Provide --tide-model for harmonic tide or --phu-an-csv for bulletin data")

        mapping = self._hist_mapping_cache.get(edge_id)
        if mapping is None:
            single_roads = {**self._provider.payload, "edges": [self._edge_index[edge_id]]}
            mapping = build_area_mapping(self._config, single_roads, trusted_roads=True)
            self._hist_mapping_cache[edge_id] = mapping

        tide_model_arg = opts["tide_model"]
        resolved_tide_source = opts["tide_source"] or ("harmonic" if tide_model_arg else "phu-an-csv")
        if resolved_tide_source == "harmonic" and tide_model_arg is not None:
            if self._hist_harmonic_model is None:
                self._hist_harmonic_model = (
                    tide_model_arg
                    if isinstance(tide_model_arg, harmonic_tide.HarmonicTideModel)
                    else harmonic_tide.load_model(tide_model_arg)
                )
            tide_model_arg = self._hist_harmonic_model

        area_root = Path(opts["output"]) / self._config["area_id"]
        extra = {"fetcher": opts["fetcher"], "request_pause_s": 0} if opts["fetcher"] else {}
        inputs = prepare_area_inputs(
            mapping,
            self._config,
            at=at,
            run_issued_at=opts["run_issued_at"],
            mode="historical_reconstruction",
            rain_source=opts["rain_source"],
            phu_an_csv=opts["phu_an_csv"],
            cache_dir=area_root / "rain_cache",
            data_revision=opts["data_revision"],
            refresh=opts["refresh"],
            rain_forecasts=opts["rain_forecasts"],
            tide_source=opts["tide_source"],
            tide_model=tide_model_arg,
            gee_project=opts["gee_project"],
            gee_fetcher=opts["gee_fetcher"],
            **extra,
        )
        predictions = predict_area(mapping, inputs, self._config, elevation_mode=opts["elevation_mode"])
        return {
            **predictions["edge_depths"][0],
            "routing_ready": False,
            "forecast_policy": inputs.get("forecast_policy"),
            "tide_method": inputs["tide_metadata"].get("method"),
        }

    def estimate_series(self, edge_id: str, timestamps: Sequence[str | datetime]) -> list[dict]:
        """Return ``estimate(edge_id, t0)`` across multiple timestamps."""
        if not isinstance(edge_id, str) or not edge_id.strip():
            raise ValueError("edge_id must be a non-empty string from the configured graph")
        if edge_id not in self._edge_ids:
            raise KeyError(f"Unknown edge_id in graph: {edge_id}")
        normalized = [_utc(t0) for t0 in timestamps]
        if not normalized:
            return []
        if self._options["mode"] == "forecast":
            forecaster = self._get_future_forecaster()
            return [forecaster.estimate_telemetry_dict(edge_id, at) for at in normalized]
        return [self.estimate(edge_id, at) for at in normalized]

    def h_telemetry(self, edge_id: str, t0: str | datetime) -> float | None:
        """Return H_telemetry(edge_id, t0) in metres; None means unavailable.

        A calculated dry edge returns 0.0. Use ``estimate`` when the caller
        also needs the unavailable-data reasons or uncalibrated model status.
        """
        return self.estimate(edge_id, t0)["h_telemetry_m"]

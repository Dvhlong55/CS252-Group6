"""Multi-station UTide harmonic tide bank for city-wide HCMC flood forecasting."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from . import harmonic_tide
from .harmonic_tide import HarmonicTideModel

_REPO_ROOT = Path(__file__).resolve().parents[2]
VALID_TRANSFER_SCHEMAS = ("phu-an-extrema-transfer-v1", "station-extrema-transfer-v1")


@dataclass(frozen=True)
class TideStationSpec:
    """One calibrated tidal station participating in a multi-station bank."""

    station_id: str
    station_name: str
    model: HarmonicTideModel
    latitude: float | None
    longitude: float | None
    datums: frozenset[str]
    unavailable_reason: str | None


class MultiStationTideBank:
    """Manage 1..N harmonic tide models and map points/edges to stations."""

    def __init__(
        self,
        stations: Sequence[TideStationSpec],
        *,
        default_station_id: str | None = None,
    ) -> None:
        if not stations:
            raise ValueError("MultiStationTideBank requires at least one station")
        self._stations: tuple[TideStationSpec, ...] = tuple(stations)
        self._by_id: dict[str, int] = {spec.station_id: idx for idx, spec in enumerate(self._stations)}
        if default_station_id is not None and default_station_id in self._by_id:
            self._default_idx = self._by_id[default_station_id]
        else:
            self._default_idx = 0

    @classmethod
    def from_config(
        cls,
        config: Mapping[str, Any],
        *,
        as_of: datetime,
        base_dir: str | Path | None = None,
    ) -> MultiStationTideBank | None:
        raw_stations = config.get("tide_stations")
        if not isinstance(raw_stations, Mapping) or not raw_stations:
            return None
        root = Path(base_dir) if base_dir is not None else _REPO_ROOT
        allow_assumed = bool(config.get("allow_assumed_tide_datum", False))
        specs: list[TideStationSpec] = []
        for sid, entry in raw_stations.items():
            model_ref = Path(entry["model_path"])
            model_path = model_ref if model_ref.is_absolute() else (root / model_ref)
            model = harmonic_tide.load_model(model_path)
            if model.metadata.get("source_metadata", {}).get("absolute_datum_verified") is False:
                transfer = model.metadata.get("station_transfer", {})
                if not (
                    allow_assumed
                    and transfer.get("schema") in VALID_TRANSFER_SCHEMAS
                    and model.metadata["vertical_datum"] == "station_datum_unspecified_in_bulletin"
                ):
                    raise ValueError(
                        f"Relative-datum tide model for station {sid!r} requires allow_assumed_tide_datum=True"
                    )
            expected_name = str(entry["station"])
            if model.metadata["station"] != expected_name:
                raise ValueError(
                    f"Station {sid!r} expects station={expected_name!r}; got {model.metadata['station']!r}"
                )
            specs.append(
                TideStationSpec(
                    station_id=str(sid),
                    station_name=expected_name,
                    model=model,
                    latitude=float(entry["latitude"]) if entry.get("latitude") is not None else None,
                    longitude=float(entry["longitude"]) if entry.get("longitude") is not None else None,
                    datums=frozenset(model.metadata.get("vertical_datums", ())),
                    unavailable_reason=model._unavailable_reason(as_of),
                )
            )
        default_id = str(config.get("defaults", {}).get("local_tide_transfer_id") or "")
        if default_id == "identity" or default_id not in {s.station_id for s in specs}:
            default_id = specs[0].station_id
        return cls(specs, default_station_id=default_id)

    @property
    def station_ids(self) -> tuple[str, ...]:
        return tuple(s.station_id for s in self._stations)

    @property
    def default_station(self) -> TideStationSpec:
        return self._stations[self._default_idx]

    @property
    def all_datums(self) -> frozenset[str]:
        combined: set[str] = set()
        for spec in self._stations:
            combined.update(spec.datums)
        return frozenset(combined)

    def get_station(self, station_id: str | None) -> TideStationSpec:
        if station_id is None or station_id == "identity":
            return self.default_station
        idx = self._by_id.get(station_id)
        if idx is None:
            return self.default_station
        return self._stations[idx]

    def nearest_station_index(self, lat: float, lon: float) -> int:
        best_idx = self._default_idx
        best_dist = float("inf")
        cos_lat = math.cos(math.radians(lat))
        for idx, spec in enumerate(self._stations):
            if spec.latitude is None or spec.longitude is None:
                continue
            d = math.hypot(lat - spec.latitude, (lon - spec.longitude) * cos_lat)
            if d < best_dist:
                best_dist = d
                best_idx = idx
        return best_idx

    def resolve_station_index(
        self,
        *,
        explicit_id: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
    ) -> int:
        if explicit_id is not None and explicit_id != "identity" and explicit_id in self._by_id:
            return self._by_id[explicit_id]
        if lat is not None and lon is not None and math.isfinite(lat) and math.isfinite(lon):
            return self.nearest_station_index(lat, lon)
        return self._default_idx

    def station_indices_for_edges(
        self,
        explicit_ids: Sequence[str | None],
        mid_lats: np.ndarray | None = None,
        mid_lons: np.ndarray | None = None,
    ) -> np.ndarray:
        n = len(explicit_ids)
        out = np.full(n, self._default_idx, dtype=np.int16)
        if n == 0:
            return out

        # Vectorized nearest-station fallback for edges without explicit station override
        coord_stations = [
            (idx, spec.latitude, spec.longitude)
            for idx, spec in enumerate(self._stations)
            if spec.latitude is not None and spec.longitude is not None
        ]
        if mid_lats is not None and mid_lons is not None and coord_stations:
            lats = np.asarray(mid_lats, dtype=np.float64)
            lons = np.asarray(mid_lons, dtype=np.float64)
            finite = np.isfinite(lats) & np.isfinite(lons)
            if np.any(finite):
                s_idx = np.asarray([c[0] for c in coord_stations], dtype=np.int16)
                s_lat = np.asarray([c[1] for c in coord_stations], dtype=np.float64)
                s_lon = np.asarray([c[2] for c in coord_stations], dtype=np.float64)
                cos_lat = np.cos(np.radians(lats[finite]))[:, None]
                dlat = lats[finite, None] - s_lat[None, :]
                dlon = (lons[finite, None] - s_lon[None, :]) * cos_lat
                dist2 = dlat * dlat + dlon * dlon
                nearest = s_idx[np.argmin(dist2, axis=1)]
                out[finite] = nearest

        # Explicit station overrides take precedence
        for i, eid in enumerate(explicit_ids):
            if eid is not None and eid != "identity" and eid in self._by_id:
                out[i] = self._by_id[eid]
        return out

    def predict_matrix(
        self,
        timestamps: Sequence[datetime],
        *,
        as_of: datetime,
    ) -> list[tuple[float | None, ...]]:
        """Predict all stations across ``timestamps`` in one batched UTide call per station.

        Returns a list aligned with ``timestamps`` where each entry is a tuple of
        length ``len(self.station_ids)``.
        """
        n_ts = len(timestamps)
        if n_ts == 0:
            return []
        per_station: list[list[float | None]] = []
        for spec in self._stations:
            if spec.model._unavailable_reason(as_of) is not None:
                per_station.append([None] * n_ts)
            else:
                vals = spec.model.predict(timestamps, as_of=as_of)
                per_station.append([float(v) for v in vals])
        return [tuple(per_station[s][t] for s in range(len(self._stations))) for t in range(n_ts)]

    def predict_at_point(
        self,
        timestamps: Sequence[datetime],
        *,
        as_of: datetime,
        lat: float,
        lon: float,
        explicit_id: str | None = None,
    ) -> tuple[TideStationSpec, list[float | None]]:
        idx = self.resolve_station_index(explicit_id=explicit_id, lat=lat, lon=lon)
        spec = self._stations[idx]
        if spec.model._unavailable_reason(as_of) is not None:
            return spec, [None] * len(timestamps)
        return spec, [float(v) for v in spec.model.predict(timestamps, as_of=as_of)]

    def holdout_rmse_m(self, station_id: str | None = None) -> float:
        spec = self.get_station(station_id)
        holdout = spec.model.metadata.get("station_transfer", {}).get("holdout", {})
        rmse = holdout.get("rmse_m")
        if isinstance(rmse, (int, float)) and math.isfinite(rmse) and rmse > 0:
            return float(rmse)
        return 0.168

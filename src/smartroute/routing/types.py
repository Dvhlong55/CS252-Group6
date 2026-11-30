"""Dependency-light contracts. Distances/depths: metres; durations: seconds."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from .config import CONFIG

EdgeId = tuple[int, int, int]


def edge_to_string(edge: EdgeId) -> str:
    """Stable, lossless JSON representation of (u, v, key)."""
    return ":".join(map(str, edge))


def edge_from_string(value: str) -> EdgeId:
    """Decode an integer OSM multigraph edge identifier."""
    u, v, key = map(int, value.split(":"))
    return u, v, key


class Vehicle(str, Enum):
    """Design clearance profiles, not manufacturer safety certifications."""

    SCOOTER_AUTO = "SCOOTER_AUTO"
    SEDAN = "SEDAN"
    MOTORBIKE_MANUAL = "MOTORBIKE_MANUAL"
    SUV = "SUV"

    @property
    def h_safe(self) -> float:
        """Permitted modelled water depth in metres, inclusive."""
        return float(CONFIG["vehicles"][self.value]["h_safe_m"])

    @property
    def car_like(self) -> bool:
        """Whether narrow motorbike-only links must be excluded."""
        return bool(CONFIG["vehicles"][self.value]["car_like"])


class RouteStatus(str, Enum):
    OK = "OK"
    NO_SAFE_ROUTE = "NO_SAFE_ROUTE"
    DEGRADED_DATA = "DEGRADED_DATA"
    INVALID_INPUT = "INVALID_INPUT"


@dataclass(frozen=True)
class CostBreakdown:
    """Additive durations in seconds; forbidden edges have hazard_s=inf."""

    drive_s: float = 0.0
    signal_s: float = 0.0
    hazard_s: float = 0.0

    @property
    def total(self) -> float:
        """Total duration in seconds."""
        return self.drive_s + self.signal_s + self.hazard_s


@dataclass(frozen=True)
class HazardState:
    """Water depth and optional pothole diameter in metres; report time in epoch seconds."""

    depth_m: float = 0.0
    flags: frozenset[str] = frozenset()
    t_report: float = 0.0
    pothole_diameter_m: float | None = None
    severity: str | None = None


class CostFunction(Protocol):
    """Nonnegative seconds (inf permitted), evaluated at edge arrival epoch."""

    def __call__(
        self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
    ) -> tuple[float, CostBreakdown]: ...


class HazardOverlay(Protocol):
    """Read-only hazard view; epoch timestamps in seconds."""

    def get(self, edge: EdgeId, t: float) -> HazardState | None: ...

    def is_stale(self, now: float) -> bool: ...


@dataclass(frozen=True)
class RouteResult:
    """Route/UI contract: metres, seconds, epoch seconds, Folium (lat, lon)."""

    status: RouteStatus
    nodes: list[int] = field(default_factory=list)
    edges: list[EdgeId] = field(default_factory=list)
    coords: list[tuple[float, float]] = field(default_factory=list)
    distance_m: float = 0.0
    total_time_s: float = 0.0
    breakdown: CostBreakdown = CostBreakdown()
    arrival_times: list[float] = field(default_factory=list)
    max_depth_m: float = 0.0
    min_clearance_margin_m: float | None = None
    alternatives: list[RouteResult] = field(default_factory=list)
    algorithm: str = ""
    cost_model: str = ""
    nodes_expanded: int = 0
    latency_ms: float = 0.0
    explanation: list[str] = field(default_factory=list)
    objective_cost: float = 0.0
    objective_unit: str = "s"
    delta_distance_m: float = 0.0
    delta_eta_s: float = 0.0
    # QĐ11: machine-readable reasons for DEGRADED_DATA / NO_SAFE_ROUTE.
    reason_codes: list[str] = field(default_factory=list)

    def to_dict(self, *, include_telemetry: bool = False) -> dict[str, Any]:
        """Strict JSON; inf becomes null. Observed latency is opt-in, nondeterministic."""

        def number(value: float) -> float | None:
            return value if math.isfinite(value) else None

        return {
            "status": self.status.value,
            "nodes": self.nodes,
            "edges": [edge_to_string(e) for e in self.edges],
            "coords": [list(c) for c in self.coords],
            "distance_m": self.distance_m,
            "total_time_s": number(self.total_time_s),
            "breakdown": {
                k: number(getattr(self.breakdown, k))
                for k in ("drive_s", "signal_s", "hazard_s")
            },
            "arrival_times": self.arrival_times,
            "max_depth_m": self.max_depth_m,
            "min_clearance_margin_m": self.min_clearance_margin_m,
            "alternatives": [
                a.to_dict(include_telemetry=include_telemetry)
                for a in self.alternatives
            ],
            "algorithm": self.algorithm,
            "cost_model": self.cost_model,
            "nodes_expanded": self.nodes_expanded,
            "explanation": self.explanation,
            "objective_cost": number(self.objective_cost),
            "objective_unit": self.objective_unit,
            "delta_distance_m": self.delta_distance_m,
            "delta_eta_s": self.delta_eta_s,
            "reason_codes": list(self.reason_codes),
            **({"latency_ms": self.latency_ms} if include_telemetry else {}),
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> RouteResult:
        """Decode the strict JSON representation, restoring infinity."""
        values = dict(payload)
        values["status"] = RouteStatus(values["status"])
        values["edges"] = [edge_from_string(e) for e in values["edges"]]
        values["coords"] = [tuple(c) for c in values["coords"]]
        values["breakdown"] = CostBreakdown(
            **{k: math.inf if v is None else v for k, v in values["breakdown"].items()}
        )
        values["alternatives"] = [cls.from_dict(a) for a in values["alternatives"]]
        values["reason_codes"] = list(values.get("reason_codes", []))
        for key in ("total_time_s", "objective_cost"):
            if values[key] is None:
                values[key] = math.inf
        return cls(**values)

    def to_geojson(self) -> dict[str, Any]:
        """GeoJSON Feature; coordinates are longitude, latitude (degrees)."""
        coordinates = [[lon, lat] for lat, lon in self.coords]
        geometry: dict[str, Any] | None = None
        if len(coordinates) >= 2:
            geometry = {"type": "LineString", "coordinates": coordinates}
        elif coordinates:
            geometry = {"type": "Point", "coordinates": coordinates[0]}
        return {"type": "Feature", "geometry": geometry, "properties": self.to_dict()}

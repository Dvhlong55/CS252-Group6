"""I4: compile an explicitly frozen cost snapshot for repeated OD queries."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

import networkx as nx

from .costs import ReferenceCost
from .types import CostBreakdown, EdgeId, Vehicle


@dataclass(frozen=True)
class CompiledSnapshot:
    """Immutable edge-cost table, seconds; valid only for its vehicle and snapshot."""

    values: Mapping[EdgeId, tuple[float, CostBreakdown]]
    vehicle: Vehicle
    objective_unit: str
    label: str
    clearance_m: float | None = None

    def __call__(
        self, edge: EdgeId, data: Mapping[str, Any], t_arrival: float, vehicle: Vehicle
    ) -> tuple[float, CostBreakdown]:
        """Return frozen seconds at arrival epoch; no cache shared across feed versions."""
        if vehicle != self.vehicle:
            raise ValueError("Compiled snapshot belongs to another vehicle")
        return self.values[edge]


def compile_snapshot(
    graph: nx.MultiDiGraph, cost: ReferenceCost, depart_at: float, vehicle: Vehicle
) -> CompiledSnapshot:
    """Pay O(E) setup once per frozen context; reuse for many OD queries, never live TD."""
    if cost.snapshot_at is None:
        raise ValueError("Only an explicit snapshot can be compiled")
    values = {
        edge: cost(edge, graph.get_edge_data(*edge), depart_at, vehicle)
        for edge in sorted(graph.edges(keys=True))
    }
    return CompiledSnapshot(
        MappingProxyType(values), vehicle, cost.objective_unit, cost.label + ",compiled", cost.clearance_m
    )

import json
import math
import random
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from smartroute.routing import plan_route
from smartroute.routing.costs import ReferenceCost
from smartroute.routing.graph_builder import load_graph
from smartroute.routing.search import astar, check_fifo
from smartroute.routing.temporal import FIFOEnvelopeCost, ForecastOverlay
from smartroute.routing.types import HazardState, RouteStatus, Vehicle
from smartroute.routing.verify import verify_route


def test_midtrip_flood_and_recession(toy_graph):
    overlay = ForecastOverlay({(1, 3, 0): [(1, HazardState(0.32)), (8, None)]})
    snapshot = ReferenceCost("V3", overlay=overlay, snapshot_at=0, congestion_factor=1)
    unsafe = astar(toy_graph, 0, 3, snapshot, 0, Vehicle.SCOOTER_AUTO)
    assert unsafe.edges == [(0, 1, 0), (1, 3, 0)]
    assert (
        verify_route(
            toy_graph, unsafe, snapshot, 0, Vehicle.SCOOTER_AUTO, overlay=overlay
        ).status
        == RouteStatus.NO_SAFE_ROUTE
    )
    cost = FIFOEnvelopeCost(0, overlay=overlay, congestion_factor=1)
    safe = astar(toy_graph, 0, 3, cost, 0, Vehicle.SCOOTER_AUTO)
    assert safe.edges == [(0, 2, 0), (2, 3, 0)]
    assert (
        verify_route(
            toy_graph, safe, cost, 0, Vehicle.SCOOTER_AUTO, overlay=overlay
        ).status
        == RouteStatus.OK
    )
    assert not check_fifo(
        cost, toy_graph, Vehicle.SCOOTER_AUTO, [0, 0.99, 1, 2, 8, 9, 3600, 7200]
    )
    assert math.isinf(cost((1, 3, 0), toy_graph[1][3][0], 9, Vehicle.SCOOTER_AUTO)[0])
    # New requests can use a receded edge; old requests remain conservative.
    assert math.isfinite(
        FIFOEnvelopeCost(9, overlay=overlay)(
            (1, 3, 0), toy_graph[1][3][0], 9, Vehicle.SCOOTER_AUTO
        )[0]
    )
    public = plan_route(
        0,
        3,
        0,
        Vehicle.SCOOTER_AUTO,
        graph=toy_graph,
        overlay=overlay,
        cost_model="V3-TD",
    )
    assert public.status == RouteStatus.OK and public.edges == safe.edges
    assert public.alternatives == []
    assert (
        public.to_dict()
        == plan_route(
            0,
            3,
            0,
            Vehicle.SCOOTER_AUTO,
            graph=toy_graph,
            overlay=overlay,
            cost_model="V3-TD",
        ).to_dict()
    )


def test_hourly_traffic_changes_independently_of_water_forecast():
    edge = (0, 1, 0)
    data = {"length": 100, "speed_base_mps": 10}
    overlay = ForecastOverlay({edge: [(1800, HazardState(0.19))]})
    cost = FIFOEnvelopeCost(0, overlay=overlay)
    dry, _ = cost(edge, data, 0, Vehicle.SCOOTER_AUTO)
    wet, parts = cost(edge, data, 1800, Vehicle.SCOOTER_AUTO)
    assert parts.drive_s == pytest.approx(dry)
    assert wet == pytest.approx((1 + 2 * 0.14 / 0.15) * dry)
    # 08:00 ICT starts a new traffic interval at the morning peak.
    assert cost(edge, data, 3600, Vehicle.SCOOTER_AUTO)[0] == pytest.approx(25 * (1 + 2 * 0.14 / 0.15))


@settings(max_examples=300, deadline=None)
@given(
    st.floats(min_value=1, max_value=1000, allow_nan=False),
    st.floats(min_value=0, max_value=0.6, allow_nan=False),
    st.floats(min_value=0, max_value=1000, allow_nan=False),
)
def test_td_lower_bound(length, depth, arrival):
    edge = (0, 1, 0)
    data = dict(length=length, speed_base_mps=10, car_ok=True)
    cost = FIFOEnvelopeCost(
        0,
        overlay=ForecastOverlay({edge: [(0, HazardState(depth)), (300, None)]}),
        congestion_factor=0.6,
    )
    assert cost(edge, data, arrival, Vehicle.SCOOTER_AUTO)[0] >= length / 10


def test_full_graph_fifo():
    graph = load_graph()
    edges = sorted(graph.edges(keys=True))
    overlay = ForecastOverlay(
        {e: [(600, HazardState(0.32)), (1800, None)] for e in edges[::100]}
    )
    cost = FIFOEnvelopeCost(0, overlay=overlay)
    for vehicle in Vehicle:
        assert not check_fifo(
            cost, graph, vehicle, [0, 599, 600, 601, 1800, 3599, 3600, 3601, 7200]
        )


def test_td_safety_500_cases():
    graph = load_graph(Path("tests/routing/fixtures/binh_thanh_small.graphml"))
    rng = random.Random(42)
    edges, nodes = sorted(graph.edges(keys=True)), sorted(graph)
    successes = violations = 0
    for _ in range(500):
        a, b = rng.sample(nodes, 2)
        vehicle = rng.choice(list(Vehicle))
        events = {
            e: [
                (
                    rng.uniform(0, 50),
                    HazardState(
                        rng.uniform(0.01, 0.6),
                        frozenset({"CLOSED"}) if rng.random() < 0.15 else frozenset(),
                    ),
                ),
                (240, None),
            ]
            for e in rng.sample(edges, rng.randint(5, 30))
        }
        overlay = ForecastOverlay(events)
        result = plan_route(
            a,
            b,
            0,
            vehicle,
            graph=graph,
            overlay=overlay,
            cost_model="V3-TD",
            k_alternatives=0,
        )
        assert result.status in (RouteStatus.OK, RouteStatus.NO_SAFE_ROUTE)
        if result.status == RouteStatus.OK:
            successes += 1
            for e, t in zip(result.edges, result.arrival_times):
                state = overlay.get(e, t)
                violations += state is not None and (
                    "CLOSED" in state.flags or state.depth_m >= min(vehicle.h_safe, 0.5)
                )
    assert successes > 0 and violations == 0
    Path("docs/routing/evidence/safety_sweep_td.json").write_text(
        json.dumps(
            dict(seed=42, cases=500, returned_routes=successes, violations=violations),
            indent=2,
        )
        + "\n"
    )


def test_forecast_validation_and_envelope_padding(toy_graph):
    with pytest.raises(ValueError):
        ForecastOverlay({(0, 1, 0): [(math.nan, None)]})
    with pytest.raises(ValueError):
        ForecastOverlay({(0, 1, 0): [(1, None), (1, None)]})
    with pytest.raises(ValueError):
        FIFOEnvelopeCost(0, horizon_s=-1)
    with pytest.raises(ValueError):
        FIFOEnvelopeCost(0)((0, 1, 0), toy_graph[0][1][0], -1, Vehicle.SUV)
    source = {(0, 1, 0): [(0, HazardState(0.15)), (1, None)]}
    overlay = ForecastOverlay(source, stale=True)
    source.clear()
    assert overlay.get((0, 1, 0), 0).depth_m == 0.15 and overlay.is_stale(0)
    cost = FIFOEnvelopeCost(0, overlay=overlay, congestion_factor=1)
    value, part = cost((0, 1, 0), toy_graph[0][1][0], 1, Vehicle.SCOOTER_AUTO)
    assert part.total == value and value > 2
    from smartroute.routing.stubs import DictOverlay

    assert (
        plan_route(
            0,
            3,
            0,
            Vehicle.SUV,
            graph=toy_graph,
            overlay=DictOverlay(),
            cost_model="V3-TD",
        ).status
        == RouteStatus.INVALID_INPUT
    )


def test_temporal_benchmark_end_to_end():
    from td_benchmark import benchmark

    graph = load_graph(Path("tests/routing/fixtures/binh_thanh_small.graphml"))
    outputs = {}
    summary = benchmark(graph, lambda name, rows: outputs.update({name: rows}))
    assert len(outputs["td_trips.csv"]) == 200
    assert {r["model"] for r in summary} == {"V3", "V3-TD"}
    assert all(r["critical_returned"] == 0 for r in summary)
    assert (
        next(r for r in summary if r["model"] == "V3-TD")["completed"]
        >= next(r for r in summary if r["model"] == "V3")["completed"]
    )

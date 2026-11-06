import socket
from time import perf_counter

import pytest
from render import DEMO_EDGE, DESTINATION, ORIGIN, build_map, make_overlay

from smartroute.routing.api import plan_route
from smartroute.routing.types import RouteStatus, Vehicle

DEPARTURE = 1793961000.0  # 2026-11-06 17:30 ICT


def request(graph, vehicle, kind, algorithm="astar", model="V3"):
    return plan_route(
        ORIGIN,
        DESTINATION,
        DEPARTURE,
        vehicle,
        graph=graph,
        overlay=make_overlay(kind, 0.30, DEPARTURE),
        k_alternatives=2,
        algorithm=algorithm,
        cost_model=model,
    )


def test_flood_vehicle_pair_from_api(graph):
    scooter = request(graph, Vehicle.SCOOTER_AUTO, "flood")
    suv = request(graph, Vehicle.SUV, "flood")
    assert scooter.status == suv.status == RouteStatus.OK
    assert DEMO_EDGE not in scooter.edges
    assert DEMO_EDGE in suv.edges
    assert scooter.max_depth_m <= Vehicle.SCOOTER_AUTO.h_safe
    assert suv.objective_cost <= scooter.objective_cost


@pytest.mark.parametrize("vehicle", list(Vehicle))
def test_closed_edge_never_returned(graph, vehicle):
    normal = request(graph, vehicle, "none")
    closed = request(graph, vehicle, "closure")
    assert DEMO_EDGE in normal.edges
    assert DEMO_EDGE not in closed.edges
    assert closed.edges != normal.edges or closed.status == RouteStatus.NO_SAFE_ROUTE


@pytest.mark.parametrize("kind", ["none", "flood", "closure"])
def test_algorithms_equal(graph, kind):
    a = request(graph, Vehicle.SCOOTER_AUTO, kind, "astar")
    d = request(graph, Vehicle.SCOOTER_AUTO, kind, "dijkstra")
    assert a.status == d.status == RouteStatus.OK
    assert a.objective_cost == pytest.approx(d.objective_cost, abs=1e-8)


@pytest.mark.parametrize("kind", ["none", "flood", "closure"])
@pytest.mark.parametrize("vehicle", list(Vehicle))
def test_warm_render_under_five_seconds(graph, kind, vehicle):
    start = perf_counter()
    result = request(graph, vehicle, kind)
    build_map(graph, result, vehicle, make_overlay(kind, 0.30, DEPARTURE), DEPARTURE)
    assert perf_counter() - start < 5


def test_offline_api_and_render(graph, monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("External network access during viewer routing")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    result = request(graph, Vehicle.SCOOTER_AUTO, "flood")
    assert result.status == RouteStatus.OK
    build_map(
        graph,
        result,
        Vehicle.SCOOTER_AUTO,
        make_overlay("flood", 0.3, DEPARTURE),
        DEPARTURE,
    )


@pytest.mark.parametrize("model", ["V1", "V2"])
def test_baseline_models_preserve_verifier_rejection(graph, model):
    result = request(graph, Vehicle.SCOOTER_AUTO, "flood", model=model)
    assert result.status == RouteStatus.NO_SAFE_ROUTE
    assert not result.coords


def test_invalid_manual_location(graph):
    result = plan_route((91, 106), DESTINATION, DEPARTURE, Vehicle.SUV, graph=graph)
    assert result.status == RouteStatus.INVALID_INPUT

import json
from pathlib import Path

import pytest

from smartroute.routing import plan_route
from smartroute.routing.graph_builder import load_graph
from smartroute.routing.stubs import DictOverlay
from smartroute.routing.temporal import ForecastOverlay
from smartroute.routing.types import HazardState, RouteStatus, Vehicle

V = Vehicle.SCOOTER_AUTO


@pytest.fixture(scope="module")
def graph():
    return load_graph(Path(__file__).parent / "fixtures/binh_thanh_small.graphml")


@pytest.mark.parametrize("model", ["V1", "V2", "V3"])
def test_fixture_end_to_end(graph, model):
    source, target = sorted(graph)[0], sorted(graph)[-1]
    origin = (graph.nodes[source]["y"], graph.nodes[source]["x"])
    destination = (graph.nodes[target]["y"], graph.nodes[target]["x"])
    r = plan_route(
        origin, destination, 0, V, graph=graph, cost_model=model, k_alternatives=0
    )
    assert r.status == RouteStatus.OK
    assert (r.nodes[0], r.nodes[-1]) == (source, target)
    assert r.total_time_s == pytest.approx(r.breakdown.total)
    assert r.coords[0] == origin
    geo = r.to_geojson()
    assert geo["geometry"]["type"] == "LineString"
    assert geo["geometry"]["coordinates"][0] == list(reversed(origin))
    json.dumps(geo, allow_nan=False)


@pytest.mark.parametrize("model", ["V3", "V3-TD"])
def test_reported_pothole_changes_route_by_size(toy_graph, model):
    departure = 17 * 3600  # Midnight in ICT.
    edge = (0, 1, 0)
    for diameter, expected_nodes in [(0.2, [0, 1, 3]), (0.8, [0, 2, 3])]:
        state = HazardState(
            flags=frozenset({"POTHOLE"}),
            t_report=departure,
            pothole_diameter_m=diameter,
        )
        overlay = (
            ForecastOverlay({edge: [(departure, state)]})
            if model == "V3-TD"
            else DictOverlay({edge: state}, updated_at=departure)
        )
        route = plan_route(
            0,
            3,
            departure,
            V,
            graph=toy_graph,
            overlay=overlay,
            cost_model=model,
            k_alternatives=0,
        )
        assert route.status == RouteStatus.OK
        assert route.nodes == expected_nodes
        assert route.total_time_s == pytest.approx(route.breakdown.total)
        assert route.breakdown.hazard_s == pytest.approx(0.6 if diameter == 0.2 else 0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"origin": (0, 0)},
        {"origin": -1},
        {"origin": (float("nan"), 106.7)},
        {"origin": "bad"},
        {"origin": (1,)},
        {"depart_at": float("inf")},
        {"depart_at": "later"},
        {"vehicle": "INVALID"},
        {"algorithm": "ml"},
        {"cost_model": "V0"},
        {"k_alternatives": -1},
        {"k_alternatives": 1.5},
    ],
)
def test_invalid(graph, kwargs):
    args = dict(
        origin=min(graph), destination=max(graph), depart_at=0, vehicle=V, graph=graph
    )
    args.update(kwargs)
    assert plan_route(**args).status == RouteStatus.INVALID_INPUT


def test_snap_too_far(toy_graph):
    assert (
        plan_route((10.807, 106.71), 3, 0, V, graph=toy_graph).status
        == RouteStatus.INVALID_INPUT
    )


def test_same_flood_two_vehicles(toy_graph):
    # Short path 4s; a long bypass 12s. SUV's 0.32m tier-2 edge remains worthwhile.
    toy_graph[0][2][0]["length"] = toy_graph[2][3][0]["length"] = 60
    overlay = DictOverlay({(1, 3, 0): HazardState(0.32)}, decay_per_min=0)
    scooter = plan_route(0, 3, 0, V, graph=toy_graph, overlay=overlay)
    suv = plan_route(0, 3, 0, Vehicle.SUV, graph=toy_graph, overlay=overlay)
    assert scooter.status == suv.status == RouteStatus.OK
    assert scooter.nodes == [0, 2, 3] and suv.nodes == [0, 1, 3]
    assert suv.max_depth_m == 0.32 and suv.breakdown.hazard_s > 0
    assert "0.32" in " ".join(scooter.explanation)
    assert (
        plan_route(0, 3, 2000, V, graph=toy_graph, overlay=overlay).status
        == RouteStatus.DEGRADED_DATA
    )


def test_lazy_load_and_cli(monkeypatch, graph, capsys):
    import smartroute.routing.api as api
    import smartroute.routing.cli as cli

    calls = []
    monkeypatch.setattr(api, "load_graph", lambda *a: calls.append(1) or graph)
    api.default_graph.cache_clear()
    for _ in range(2):
        assert (
            plan_route(min(graph), max(graph), 0, V, k_alternatives=0).status
            == RouteStatus.OK
        )
    assert len(calls) == 1
    monkeypatch.setattr(
        cli,
        "plan_route",
        lambda *a, **k: plan_route(
            min(graph), max(graph), 0, V, graph=graph, k_alternatives=0
        ),
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "route",
            "--from",
            "10.8,106.7",
            "--to",
            "10.81,106.71",
            "--depart",
            "2026-11-12T17:30:00+07:00",
        ],
    )
    cli.main()
    assert "latency_ms" in capsys.readouterr().out
    api.default_graph.cache_clear()


def test_real_fixture_same_flood(graph):
    edge = (366419346, 12437015526, 0)
    overlay = DictOverlay({edge: HazardState(0.32)}, decay_per_min=0)
    results = [
        plan_route(
            366419346, 14086099584, 0, v, graph=graph, overlay=overlay, k_alternatives=0
        )
        for v in (V, Vehicle.SUV)
    ]
    assert all(r.status == RouteStatus.OK for r in results)
    assert edge not in results[0].edges and edge in results[1].edges


def test_cli_demo_hazard(monkeypatch, graph, capsys):
    import smartroute.routing.cli as cli

    def local(*args, **kwargs):
        assert kwargs["overlay"].get((366419346, 12437015526, 0), 0).depth_m == 0.32
        return plan_route(*args, graph=graph, **kwargs)

    monkeypatch.setattr(cli, "plan_route", local)
    monkeypatch.setattr(
        "sys.argv",
        [
            "route",
            "--from",
            "366419346",
            "--to",
            "14086099584",
            "--depart",
            "1970-01-01T00:00:00+00:00",
            "--flood-edge",
            "366419346:12437015526:0",
            "--depth",
            "0.32",
            "--json",
        ],
    )
    cli.main()
    assert json.loads(capsys.readouterr().out)["status"] == "OK"

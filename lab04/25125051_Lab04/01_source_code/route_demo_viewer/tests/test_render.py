import math

import folium
import pytest
from render import build_map, format_metrics, hazard_style, status_color

from smartroute.routing.api import plan_route
from smartroute.routing.types import HazardState, RouteResult, RouteStatus, Vehicle


def test_metric_formatting():
    route = RouteResult(
        RouteStatus.OK,
        total_time_s=123.456,
        distance_m=456.789,
        edges=[(1, 2, 0)],
        max_depth_m=0.3,
        latency_ms=12.345,
    )
    metrics = format_metrics(route, Vehicle.SUV)
    assert metrics["ETA"] == "123.46 s"
    assert metrics["Distance"] == "456.8 m"
    assert metrics["Edges"] == "1"
    assert metrics["Max depth / H_safe"] == "0.30 / 0.50 m"
    assert metrics["Verifier"] == "Accepted"


@pytest.mark.parametrize(
    "status", [RouteStatus.NO_SAFE_ROUTE, RouteStatus.INVALID_INPUT]
)
def test_failure_metrics_do_not_imply_zero_eta(status):
    metrics = format_metrics(
        RouteResult(status, total_time_s=math.inf), Vehicle.SCOOTER_AUTO
    )
    assert metrics["ETA"] == "—"
    assert metrics["Verifier"] == "No accepted route"


@pytest.mark.parametrize(
    "vehicle,dashed", [(Vehicle.SCOOTER_AUTO, True), (Vehicle.SUV, False)]
)
def test_hazard_colour_and_clearance(vehicle, dashed):
    style = hazard_style(HazardState(0.30), vehicle)
    assert style["color"] == "#d73a49"
    assert bool(style["dash_array"]) == dashed


def test_closure_always_dashed():
    assert hazard_style(HazardState(0, frozenset({"CLOSED"})), Vehicle.SUV)[
        "dash_array"
    ]


def test_status_colours():
    assert status_color(RouteStatus.OK) != status_color(RouteStatus.NO_SAFE_ROUTE)
    assert status_color(RouteStatus.DEGRADED_DATA) != status_color(RouteStatus.OK)


def test_fixture_map_and_hazard_highlight(fixture_graph):
    from smartroute.routing.stubs import DictOverlay

    edge = next(iter(fixture_graph.edges(keys=True)))
    route = plan_route(edge[0], edge[1], 0, Vehicle.SCOOTER_AUTO, graph=fixture_graph)
    overlay = DictOverlay({edge: HazardState(0.30)}, decay_per_min=0)
    before = dict(fixture_graph.get_edge_data(*edge))
    result = build_map(fixture_graph, route, Vehicle.SCOOTER_AUTO, overlay, 0)
    assert isinstance(result, folium.Map)
    html = result.get_root().render()
    assert "Hazard" in html and "#d73a49" in html and "7, 5" in html
    assert "tile.openstreetmap.org" not in html
    assert fixture_graph.get_edge_data(*edge) == before


def test_unavailable_route_has_no_route_line(fixture_graph):
    rendered = build_map(
        fixture_graph, RouteResult(RouteStatus.NO_SAFE_ROUTE), Vehicle.SUV, None, 0
    )
    assert "Verified route" not in rendered.get_root().render()

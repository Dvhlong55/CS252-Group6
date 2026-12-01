"""Acquisition-buffer nodes permit road continuity; coordinate endpoints use the GADM union."""

import networkx as nx
import pytest

from smartroute.routing.api import plan_route
from smartroute.routing.graph_builder import load_graph, preprocess, save_graph
from smartroute.routing.types import RouteStatus, Vehicle


@pytest.mark.parametrize("swap", [False, True])
def test_reloaded_city_graph_rejects_a_binh_chanh_road_in_the_buffer(tmp_path, swap):
    # Actual GADM-boundary vertex and actual OSM road point in the excluded district.
    border = (10.7108, 106.6038)
    outside = (10.8140342, 106.5810646)
    raw = nx.MultiDiGraph()
    for n, (lat, lon) in enumerate((border, outside)):
        raw.add_node(n, x=lon, y=lat)
    raw.add_edge(0, 1, highway="primary")
    raw.add_edge(1, 0, highway="primary")
    path = tmp_path / "hcmc.graphml.gz"
    save_graph(preprocess(raw), path, {"area_id": "hcmc"})
    graph = load_graph(path)
    o, d = (border, outside) if swap else (outside, border)
    route = plan_route(o, d, 1795230000.0, Vehicle.SEDAN, graph=graph, k_alternatives=0)
    assert route.status == RouteStatus.INVALID_INPUT
    assert "outside routing area" in " ".join(route.explanation)
    boundary = plan_route(
        border, border, 1795230000.0, Vehicle.SEDAN, graph=graph, k_alternatives=0
    )
    assert boundary.status == RouteStatus.OK

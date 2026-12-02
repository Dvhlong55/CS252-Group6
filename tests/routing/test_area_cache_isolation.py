"""The graph, its geometric flood zone and area metadata must refer to the same area."""

import networkx as nx
import pytest

from smartroute.routing import api
from smartroute.routing.areas import get_area
from smartroute.web import services


@pytest.mark.parametrize("use_web", [False, True])
def test_sequential_area_switch_uses_the_requested_graph_and_flood_edges(
    monkeypatch, use_web
):
    calls = []

    def load(path):
        calls.append(path)
        return nx.MultiDiGraph(name=path.stem)

    monkeypatch.setattr(api, "load_graph", load)
    monkeypatch.setattr(services, "demo_flood_edges", lambda g: [(len(g.name), 1, 0)])
    monkeypatch.setattr(services, "_SHARED_GRAPH_TRIED", False)
    monkeypatch.setattr(services, "_SHARED_GRAPH", None)
    monkeypatch.setattr(services, "_SHARED_FLOOD_EDGES", ())
    api.default_graph.cache_clear()
    try:
        for area in ("binh_thanh", "hcmc", "binh_thanh"):
            monkeypatch.setenv("SMARTROUTE_ROUTING_AREA", area)
            graph = services.get_shared_graph()[0] if use_web else api.default_graph()
            assert graph.name == get_area(area).motorbike_graph.stem
            if use_web:
                assert services.get_shared_graph()[1] == ((len(graph.name), 1, 0),)
            assert graph is (
                services.get_shared_graph()[0] if use_web else api.default_graph()
            )
    finally:
        api.default_graph.cache_clear()

"""The pilot flood corridor must stay inexpensive to initialize on the city graph."""

import networkx as nx

from smartroute.routing import fallback


def test_demo_checks_geometry_only_for_its_named_streets(monkeypatch):
    graph = nx.MultiDiGraph()
    for n, x in enumerate((106.713, 106.719, 106.722)):
        graph.add_node(n, x=x, y=fallback.FLOOD_ZONE_LAT)
    graph.add_edge(0, 1, name=["Đường D5", "alias"])
    graph.add_edge(1, 0, name="other")
    graph.add_edge(1, 2, name="Nguyễn Gia Trí")
    scans = []
    scan = fallback.edges_in_zone

    def observe(selected):
        scans.append(selected.number_of_edges())
        return scan(selected)

    monkeypatch.setattr(fallback, "edges_in_zone", observe)
    assert fallback.demo_flood_edges(graph) == [(0, 1, 0)]
    assert scans == [2]

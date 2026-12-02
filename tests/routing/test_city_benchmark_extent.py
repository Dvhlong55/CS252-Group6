"""The measured coordinate routes must all start and end in the published city."""

import networkx as nx

from benchmarks.routing import area_scaling
from smartroute.routing import graph_builder


def test_benchmark_excludes_connected_roads_outside_the_service_polygon(monkeypatch):
    graph = nx.MultiDiGraph(area_id="hcmc")
    for n, (lat, lon) in enumerate(
        ((10.7769, 106.7009), (10.7770, 106.7011), (10.7924, 106.5425))
    ):
        graph.add_node(n, y=lat, x=lon)
    for u, v in ((0, 1), (1, 0), (1, 2), (2, 1)):
        graph.add_edge(u, v, highway="residential", length=20000.0)
    graph = graph_builder.preprocess(graph)
    monkeypatch.setattr(graph_builder, "load_graph", lambda _path: graph)
    result = area_scaling.measure("hcmc", 10, 1, 42)
    assert all(row["routes_ok"] == 10 for row in result["search"])
    assert result["od_crow_km_max"] < 0.1

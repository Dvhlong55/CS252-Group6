"""City report replay needs a single batched projection when constructing its road index."""

import networkx as nx
from pyproj import Transformer
from shapely.geometry import LineString

from smartroute.routing.edge_lookup import EdgeLookup


def test_report_index_projects_roads_in_batches(monkeypatch):
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    for n in range(40):
        x = 106.70 + n / 10000
        graph.add_edge(n, n + 1, geometry=LineString([(x, 10.80), (x, 10.801)]))
    calls = []
    project = Transformer.transform

    def counted(self, *args, **kwargs):
        calls.append(len(args[0]))
        return project(self, *args, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(Transformer, "transform", counted)
        index = EdgeLookup(graph, graph_version="batch")
    assert len(calls) < graph.number_of_edges()
    assert index.within_radius(10.8005, 106.70, 1) == ("0:1:0",)

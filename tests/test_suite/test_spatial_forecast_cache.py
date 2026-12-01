"""Flood map caches isolate both the routing graph and the M5 edge inventory."""
from types import SimpleNamespace

import networkx as nx

from smartroute.web.services import _get_spatial_index


class TestStore:
    __test__ = False
    _vec_ready = True
    _compiled_by_id = {}

    def __init__(self, edge):
        self.edge_ids = [":".join(map(str, edge))]
        self._vec_edge_tuples = [edge]

    def ensure_full_area_compiled(self):
        pass


def test_reusing_graph_with_another_area_forecaster_keeps_its_own_edge_order():
    g = nx.MultiDiGraph()
    for n in (1, 2, 3):
        g.add_node(n, x=106.7 + n * 0.001, y=10.8)
    for a, b in ((1, 2), (2, 3)):
        g.add_edge(a, b, length=110, name=str(b))
    first = SimpleNamespace(_store=TestStore((1, 2, 0)))
    second = SimpleNamespace(_store=TestStore((2, 3, 0)))
    assert _get_spatial_index(first, g)["edge_ids"] == ["1:2:0"]
    assert _get_spatial_index(second, g)["edge_ids"] == ["2:3:0"]
    assert _get_spatial_index(first, g)["edge_ids"] == ["1:2:0"]


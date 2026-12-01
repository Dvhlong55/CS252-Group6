"""Sparse, contiguous OSM geometry must survive the renderer's vertex-gap guard."""

import networkx as nx
from shapely.geometry import LineString

from smartroute.routing.api import plan_route
from smartroute.routing.fallback import MAX_GAP_M, astar_usable, max_gap_m
from smartroute.routing.graph_builder import preprocess
from smartroute.routing.types import RouteStatus, Vehicle


def test_verified_sparse_osm_segment_keeps_its_shape_and_the_ui_gap_limit():
    graph = nx.MultiDiGraph(area_id="hcmc")
    a, bend, b = (106.60, 10.74), (106.609, 10.741), (106.611, 10.74)
    for i, (x, y) in enumerate((a, b)):
        graph.add_node(i, x=x, y=y)
    for u, v in ((0, 1), (1, 0)):
        graph.add_edge(
            u, v, highway="primary", geometry=LineString([b, bend, a]), length=1510.0
        )
    graph = preprocess(graph)
    route = plan_route(0, 1, 1795230000.0, Vehicle.SEDAN, graph=graph, k_alternatives=0)
    assert route.status == RouteStatus.OK
    assert route.edges == [(0, 1, 0)] and route.distance_m == 1510.0
    assert (
        route.coords[0] == a[::-1]
        and route.coords[-1] == b[::-1]
        and bend[::-1] in route.coords
    )
    assert max_gap_m(route.coords) <= MAX_GAP_M and astar_usable(route)


def test_shipped_pilot_preserves_long_alternative_geometry():
    from smartroute.routing.areas import get_area
    from smartroute.routing.graph_builder import load_graph

    graph = load_graph(get_area("binh_thanh").motorbike_graph)
    edge = (3726316317, 6793771553, 0)
    geometry = graph.edges[edge]["geometry"]
    expected = [(lat, lon) for lon, lat in geometry.coords]
    selected = graph.edge_subgraph([edge]).copy()
    route = plan_route(
        edge[0],
        edge[1],
        1795300200,
        Vehicle.SCOOTER_AUTO,
        graph=selected,
        k_alternatives=0,
    )
    assert route.status == RouteStatus.OK
    assert route.edges == [edge]
    assert route.coords == expected

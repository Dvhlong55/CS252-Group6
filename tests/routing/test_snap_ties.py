import networkx as nx

from smartroute.routing import api


def test_coincident_snap_matches_pilot_nearest_node():
    from osmnx.distance import nearest_nodes

    graph = nx.MultiDiGraph(crs="EPSG:4326")
    for node, lon in ((95, 106.71), (5, 106.71), (17, 106.711)):
        graph.add_node(node, x=lon, y=10.80)
    graph.add_edges_from([(95, 17), (5, 17)])
    expected = int(nearest_nodes(graph, X=106.71, Y=10.80))
    assert api._snap((10.80, 106.71), graph) == expected

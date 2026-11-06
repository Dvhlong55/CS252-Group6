"""Offline coordinate-to-edge matching, including identity and direction ties."""

import hashlib
import json

import networkx as nx
import pytest
from shapely.geometry import LineString, mapping

from smartroute.routing.edge_lookup import DEFAULT_M5_GRAPH, EdgeLookup, coordinate_to_edge


def roads():
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    for node, point in {
        1: (106.70, 10.80),
        2: (106.72, 10.80),
        3: (106.7099, 10.8002),
        4: (106.7101, 10.8002),
    }.items():
        graph.add_node(node, x=point[0], y=point[1])
    # The first road's endpoints are far away, but its interior is closest.
    graph.add_edge(1, 2, key=0)
    graph.add_edge(3, 4, key=0)
    return graph


def test_matches_edge_interior_instead_of_nearest_node():
    match = EdgeLookup(roads(), graph_version="test-v1").nearest(10.80001, 106.71)
    assert match.edge_id == "1:2:0"
    assert match.graph_version == "test-v1"
    assert 0.9 < match.distance_m < 1.2
    assert match.snapped_latitude == pytest.approx(10.8, abs=1e-6)
    assert match.snapped_longitude == pytest.approx(106.71, abs=1e-6)
    assert json.loads(json.dumps(match.to_dict()))["candidate_edge_ids"] == ["1:2:0"]


def test_uses_curved_geometry_and_preserves_parallel_edge_key():
    graph = roads()
    graph.add_edge(
        1, 2, key=7,
        geometry=LineString([(106.70, 10.8), (106.71, 10.81), (106.72, 10.8)]),
    )
    match = EdgeLookup(graph, graph_version="test-v1").nearest(10.81, 106.71, max_distance_m=0)
    assert match.edge_id == "1:2:7"
    assert match.distance_m == 0


def test_reverse_edge_ties_are_deterministic_and_exposed():
    line = LineString([(106.70, 10.8), (106.71, 10.81), (106.72, 10.8)])
    results = []
    for reverse_insertion in (False, True):
        graph = nx.MultiDiGraph(crs="EPSG:4326")
        edges = [(2, 10, 2, line), (10, 2, 0, LineString(list(line.coords)[::-1]))]
        for u, v, key, geometry in reversed(edges) if reverse_insertion else edges:
            graph.add_edge(u, v, key=key, geometry=geometry)
        results.append(EdgeLookup(graph, graph_version="v1").nearest(10.81, 106.71))
    assert results[0] == results[1]
    assert results[0].edge_id == "2:10:2"
    assert results[0].candidate_edge_ids == ("2:10:2", "10:2:0")


def test_distance_limit_uses_metres_and_is_inclusive():
    lookup = EdgeLookup(roads(), graph_version="v1")
    match = lookup.nearest(10.8001, 106.71, max_distance_m=30)
    assert 10 < match.distance_m < 12
    assert lookup.nearest(10.8001, 106.71, max_distance_m=match.distance_m) == match
    with pytest.raises(ValueError, match="Nearest road edge"):
        lookup.nearest(10.8001, 106.71, max_distance_m=5)
    with pytest.raises(ValueError, match="Nearest road edge"):
        lookup.nearest(11, 107)


@pytest.mark.parametrize("lat,lon", [(float("nan"), 106), (10, float("inf")), (106, 10), (10, 181), (True, 106)])
def test_invalid_coordinates(lat, lon):
    with pytest.raises(ValueError, match="Coordinates"):
        EdgeLookup(roads(), graph_version="v1").nearest(lat, lon)


@pytest.mark.parametrize("limit", [-1, float("nan"), float("inf"), True, None])
def test_invalid_distance_limit(limit):
    with pytest.raises(ValueError, match="max_distance_m"):
        EdgeLookup(roads(), graph_version="v1").nearest(10.8, 106.71, max_distance_m=limit)


def test_rejects_empty_unversioned_or_inconsistent_graph():
    with pytest.raises(ValueError, match="Empty"):
        EdgeLookup(nx.MultiDiGraph(crs="EPSG:4326"), graph_version="v1")
    with pytest.raises(ValueError, match="graph_version"):
        EdgeLookup(roads(), graph_version="")
    graph = roads()
    graph.graph["crs"] = "EPSG:3857"
    with pytest.raises(ValueError, match="EPSG:4326"):
        EdgeLookup(graph, graph_version="v1")
    graph = roads()
    graph[1][2][0]["edge_id"] = "wrong"
    with pytest.raises(ValueError, match="edge_id"):
        EdgeLookup(graph, graph_version="v1")


def test_road_input_preserves_ids_version_and_multiline_geometry():
    payload = {
        "schema_version": "1.0", "crs": "EPSG:4326", "graph_version": "fixture-v2",
        "edges": [{
            "edge_id": "fixture-road",
            "geometry": {"type": "MultiLineString", "coordinates": [
                [[106.70, 10.8], [106.71, 10.8]],
                [[106.71, 10.8], [106.72, 10.81]],
            ]},
        }],
    }
    match = EdgeLookup.from_road_input(payload).nearest(10.81, 106.72)
    assert match.edge_id == "fixture-road"
    assert match.graph_version == "fixture-v2"
    assert match.distance_m == 0


def test_duplicate_road_input_ids_rejected():
    road = {"edge_id": "1:2:0", "geometry": mapping(LineString([(106.7, 10.8), (106.71, 10.8)]))}
    with pytest.raises(ValueError, match="duplicate"):
        EdgeLookup.from_road_input({
            "schema_version": "1.0", "crs": "EPSG:4326", "graph_version": "v1",
            "edges": [road, road],
        })


def test_default_cache_matches_m5_export_version():
    # The default must be the enriched graph used by M5, not the base cache.
    import gzip

    path = DEFAULT_M5_GRAPH.with_name("binh_thanh.road_input.json.gz")
    payload = json.loads(gzip.decompress(path.read_bytes()))
    expected_version = "sha256:" + hashlib.sha256(DEFAULT_M5_GRAPH.read_bytes()).hexdigest()
    assert payload["graph_version"] == expected_version
    lon, lat = payload["edges"][0]["geometry"]["coordinates"][0]
    match = coordinate_to_edge(lat, lon)
    assert match.graph_version == expected_version
    assert match.edge_id in {edge["edge_id"] for edge in payload["edges"]}
    assert match.distance_m == 0
    from_payload = EdgeLookup.from_road_input(payload).nearest(lat, lon)
    assert from_payload.edge_id == match.edge_id
    assert from_payload.candidate_edge_ids == match.candidate_edge_ids

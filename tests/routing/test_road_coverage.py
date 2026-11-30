"""Offline acceptance against retained real OSM responses, plus metric controls."""

import json

import networkx as nx
import pytest
from fresh_graphs import EVIDENCE, FILTERS, PATHS, eligible, read_evidence, sha
from road_coverage import measure
from shapely.geometry import LineString, Point, box

from smartroute.routing.boundary import load_boundary
from smartroute.routing.graph_builder import ROOT, load_graph


@pytest.fixture(scope="module")
def fresh_osm():
    return read_evidence()


@pytest.mark.parametrize("track", ["G-B", "G-A"])
def test_fresh_district_road_coverage(fresh_osm, track):
    nodes, ways, manifest = fresh_osm
    graph = load_graph(ROOT / "data/graphs" / PATHS[track])
    polygon, buffered, _ = load_boundary()
    assert nx.is_strongly_connected(graph)
    assert all(
        buffered.covers(Point(d["x"], d["y"])) for _, d in graph.nodes(data=True)
    )
    result, _, _, _ = measure(graph, nodes, ways, track, polygon)
    # Neither the denominator nor these acceptance criteria depend on graph membership.
    assert result["thanh_da_nodes"] >= 1
    assert result["far_east_nodes"] >= 1
    assert result["coverage_pct"] >= 95
    assert result["covered_length_m"] <= result["eligible_length_m"] + 1e-6
    assert len(manifest["tiles"]) > 0
    assert all(t["server_date"] and t["downloaded_at_utc"] for t in manifest["tiles"])
    meta = json.loads(
        (
            ROOT / "data/graphs" / PATHS[track].replace(".graphml.gz", ".meta.json")
        ).read_text()
    )
    raw_manifest = (EVIDENCE / "manifest.json").read_bytes()
    assert meta["provenance_sha256"] in {
        sha(raw_manifest),
        sha(raw_manifest.replace(b"\r\n", b"\n")),
    }
    assert set(meta["road_coverage"]) == set(result)
    for k, expected in result.items():
        actual = meta["road_coverage"][k]
        assert actual == (pytest.approx(expected, rel=1e-9) if isinstance(expected, float) else expected), k
    assert "coverage_limitation" not in meta


def test_physical_length_counts_missing_roads_and_not_reverse_edges():
    nodes = {i: dict(lon=106.721 + i * 0.001, lat=10.82) for i in range(4)}
    ways = {i: dict(nodes=[i, i + 1], tags={"highway": "residential"}) for i in (0, 2)}
    graph = nx.MultiDiGraph()
    for i in (0, 1):
        graph.add_node(i, x=nodes[i]["lon"], y=nodes[i]["lat"])
    geometry = LineString([(nodes[i]["lon"], nodes[i]["lat"]) for i in (0, 1)])
    graph.add_edge(0, 1, osmid=0, geometry=geometry)
    polygon = box(106.720, 10.819, 106.726, 10.821)
    first, *_ = measure(graph, nodes, ways, "G-B", polygon)
    assert 49 < first["coverage_pct"] < 51
    graph.add_edge(1, 0, osmid=0, geometry=LineString(list(geometry.coords)[::-1]))
    second, *_ = measure(graph, nodes, ways, "G-B", polygon)
    assert first["eligible_length_m"] == second["eligible_length_m"]
    assert first["covered_length_m"] == second["covered_length_m"]
    graph.remove_edges_from(list(graph.edges(keys=True)))
    absent, *_ = measure(graph, nodes, ways, "G-B", polygon)
    assert absent["coverage_pct"] == 0
    assert absent["eligible_length_m"] == first["eligible_length_m"]


def test_eligibility_keeps_existing_track_differences():
    assert eligible({"highway": "service"}, FILTERS["G-B"])
    assert not eligible({"highway": "service"}, FILTERS["G-A"])
    assert eligible({"highway": "motorway"}, FILTERS["G-A"])
    assert not eligible({"highway": "motorway"}, FILTERS["G-B"])
    for track in FILTERS:
        assert not eligible(
            {"highway": "residential", "access": "private"}, FILTERS[track]
        )
        assert not eligible(
            {"highway": "residential", "motor_vehicle": "no"}, FILTERS[track]
        )
    # G-B retains motorcar=no topology; preprocess still marks it car_ok=False.
    assert eligible({"highway": "residential", "motorcar": "no"}, FILTERS["G-B"])
    assert not eligible({"highway": "residential", "motorcar": "no"}, FILTERS["G-A"])
    with pytest.raises(ValueError, match="Unsupported filter"):
        eligible({}, '["highway"]unrecognized')

import hashlib
import json
import math
from pathlib import Path

import networkx as nx
import pytest
from shapely.geometry import LineString, box

from smartroute.routing.graph_builder import (
    DEFAULT_CACHE,
    acquire_area,
    build_graph,
    load_graph,
    preprocess,
    save_graph,
)
from smartroute.routing.search import great_circle_m
from smartroute.routing.types import Vehicle

FIXTURE = Path(__file__).parent / "fixtures" / "binh_thanh_small.graphml"


def assert_graph(graph):
    assert nx.is_strongly_connected(graph)
    ids = []
    for u, v, k, data in graph.edges(keys=True, data=True):
        ids.append(data["edge_id"])
        for key in ("length", "travel_time_s", "speed_base_mps"):
            assert math.isfinite(data[key]) and data[key] > 0
        assert isinstance(data["geometry"], LineString)
        for vehicle in Vehicle:
            assert graph.graph["v_max_mps"] >= data[f"speed_{vehicle.value}_mps"]
        assert data["length"] + 1e-7 >= great_circle_m(
            graph.nodes[u]["y"],
            graph.nodes[u]["x"],
            graph.nodes[v]["y"],
            graph.nodes[v]["x"],
        )
    assert len(ids) == len(set(ids))
    assert any(d["signal"] for _, d in graph.nodes(data=True))


def test_real_fixture():
    graph = load_graph(FIXTURE)
    assert 150 <= len(graph) <= 400
    assert_graph(graph)
    meta = json.loads(FIXTURE.with_suffix(".meta.json").read_text())
    assert meta["sha256"] == hashlib.sha256(FIXTURE.read_bytes()).hexdigest()


def test_preprocess_roundtrip_and_corruption(tmp_path):
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    graph.add_node(1, x=106.71, y=10.8, highway="traffic_signals")
    graph.add_node(2, x=106.711, y=10.8)
    graph.add_node(99, x=106.715, y=10.8)
    graph.add_edge(1, 2, length=5, highway="primary", oneway=True, osmid=123)
    graph.add_edge(
        2,
        1,
        length=500,
        highway="service",
        oneway=True,
        osmid=456,
        motorcar="no",
        width="2",
    )
    clean = preprocess(graph)
    assert 99 not in clean
    assert not clean[2][1][0]["car_ok"]
    assert clean[1][2][0]["oneway"]
    # Both original directed ways survive; preprocessing creates no reverse way.
    assert clean.number_of_edges() == 2
    assert_graph(clean)
    for suffix in (".graphml", ".graphml.gz"):
        path = tmp_path / ("cache" + suffix)
        save_graph(clean, path, {"area_method": "unit-test"})
        assert_graph(load_graph(path))
        with path.open("ab") as stream:
            stream.write(b"corruption")
        with pytest.raises(ValueError, match="checksum"):
            load_graph(path)
    with pytest.raises(ValueError):
        preprocess(nx.MultiDiGraph())


def test_area_fallback_and_validation(monkeypatch):
    import smartroute.routing.graph_builder as builder

    # Acquisition now fails closed to a validated offline polygon. No runtime DNS.
    monkeypatch.setattr(builder.ox, "geocode_to_gdf", lambda q: pytest.fail("network"))
    polygon, meta = acquire_area()
    assert meta["area_method"] in {"geocode", "overpass", "gadm", "bbox_clipped"}
    assert 18 <= meta["area_km2"] <= 23
    assert meta["centroid_distance_m"] <= 1500
    assert polygon.is_valid


@pytest.mark.network
def test_live_build(tmp_path):
    graph = build_graph(tmp_path / "live.graphml")
    assert 1000 <= len(graph) <= 50000
    assert_graph(graph)
    from shapely.geometry import Point

    polygon, _ = acquire_area()
    assert all(polygon.covers(Point(d["x"], d["y"])) for _, d in graph.nodes(data=True))


def test_full_cache_exists():
    assert DEFAULT_CACHE.exists()


def test_area_valid_invalid_service_error(monkeypatch):
    from smartroute.routing.boundary import validate_boundary

    assert validate_boundary(box(106.69, 10.79, 106.73, 10.83))["area_km2"] >= 18
    with pytest.raises(ValueError, match="area"):
        validate_boundary(box(106, 10, 107, 11))
    with pytest.raises(ValueError, match="centroid"):
        validate_boundary(box(106.79, 10.79, 106.83, 10.83))


def test_build_pipeline_mocked(monkeypatch, tmp_path, toy_graph):
    import smartroute.routing.graph_builder as builder

    toy_graph.add_edge(3, 0, length=100, highway="primary")
    toy_graph.nodes[1]["highway"] = "traffic_signals"
    monkeypatch.setattr(
        builder,
        "acquire_area",
        lambda: (box(106.68, 10.78, 106.74, 10.84), {"area_method": "mock"}),
    )
    monkeypatch.setattr(
        builder.ox._overpass, "_download_overpass_network", lambda *a: iter([{}])
    )
    monkeypatch.setattr(builder.ox.graph, "_create_graph", lambda *a, **k: toy_graph)
    monkeypatch.setattr(
        builder.ox.simplification, "simplify_graph", lambda g, **kwargs: g
    )
    for track in ("G-A", "G-B"):
        graph = build_graph(tmp_path / f"{track}.graphml", track=track)
        assert_graph(graph)
    with pytest.raises(ValueError):
        build_graph(tmp_path / "bad.graphml", track="bad")


def test_metadata_and_attributes_rejected(tmp_path, toy_graph):
    toy_graph.add_edge(3, 0, length=100)
    graph = preprocess(toy_graph)
    path = tmp_path / "meta.graphml"
    save_graph(graph, path, {})
    meta_path = path.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text())
    meta["nodes"] += 1
    meta_path.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="metadata"):
        load_graph(path)
    graph[0][1][0]["length"] = -1
    save_graph(graph, path, {})
    with pytest.raises(ValueError, match="attributes"):
        load_graph(path)


def test_cached_response_preserves_motorcar_tags(tmp_path, monkeypatch):
    import smartroute.routing.graph_builder as builder

    raw = {
        "elements": [
            {
                "type": "node",
                "id": 1,
                "lat": 10.8,
                "lon": 106.71,
                "tags": {"highway": "traffic_signals"},
            },
            {"type": "node", "id": 2, "lat": 10.801, "lon": 106.711},
            {
                "type": "way",
                "id": 10,
                "nodes": [1, 2],
                "tags": {"highway": "service", "motorcar": "no", "width": "4"},
            },
        ]
    }
    path = tmp_path / "response.json"
    path.write_text(json.dumps(raw))
    monkeypatch.setattr(
        builder,
        "acquire_area",
        lambda: (box(106.70, 10.79, 106.72, 10.82), {"area_method": "mock"}),
    )
    graph = builder.build_graph(tmp_path / "roads.graphml", response_path=path)
    assert graph.number_of_edges() == 2
    assert all(
        d["motorcar"] == "no" and not d["car_ok"]
        for *_, d in graph.edges(keys=True, data=True)
    )


def test_full_graph_retains_known_motorcar_prohibition():
    graph = load_graph()
    data = graph.get_edge_data(366372116, 366443816, 0)
    assert data["motorcar"] == "no"
    assert data["car_ok"] is False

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

    calls = []

    def unavailable(query):
        calls.append(query)
        raise ValueError("No polygon")

    monkeypatch.setattr(builder.ox, "geocode_to_gdf", unavailable)
    polygon, meta = acquire_area()
    assert len(calls) == 2 and meta["area_method"] == "fallback_bbox"
    assert polygon.area > box(106.685, 10.785, 106.735, 10.835).area
    assert 10 < meta["area_km2"] < 40


@pytest.mark.network
def test_live_build(tmp_path):
    graph = build_graph(tmp_path / "live.graphml")
    assert 1000 <= len(graph) <= 50000
    assert_graph(graph)
    west, south, east, north = graph.graph["bbox"]
    assert west >= 106.68 and east <= 106.74
    assert south >= 10.78 and north <= 10.84


def test_full_cache_exists():
    assert DEFAULT_CACHE.exists()


def test_area_valid_invalid_service_error(monkeypatch):
    from types import SimpleNamespace

    import smartroute.routing.graph_builder as builder

    def frame(polygon):
        return SimpleNamespace(geometry=SimpleNamespace(iloc=[polygon]))

    monkeypatch.setattr(
        builder.ox,
        "geocode_to_gdf",
        lambda query: frame(box(106.69, 10.79, 106.73, 10.83)),
    )
    assert builder.acquire_area()[1]["area_method"] != "fallback_bbox"
    monkeypatch.setattr(
        builder.ox, "geocode_to_gdf", lambda query: frame(box(106, 10, 107, 11))
    )
    assert builder.acquire_area()[1]["area_method"] == "fallback_bbox"

    def failure(query):
        raise OSError("service down")

    monkeypatch.setattr(builder.ox, "geocode_to_gdf", failure)
    assert builder.acquire_area()[1]["area_method"] == "fallback_bbox"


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

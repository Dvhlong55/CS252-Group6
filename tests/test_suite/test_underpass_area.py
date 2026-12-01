"""City and pilot CLI caches must retain their geographic scope and graph evidence."""

import json
from types import SimpleNamespace

import networkx as nx
import pytest

from smartroute.routing import api, graph_builder
from smartroute.routing.types import RouteStatus
from smartroute.underpass import client, graph_source
from smartroute.underpass.__main__ import main


@pytest.fixture
def local_route(monkeypatch):
    graph = nx.MultiDiGraph()
    graph.add_node(1, x=106.71, y=10.80)
    graph.add_node(2, x=106.72, y=10.81)
    graph.add_edge(1, 2, osmid=100, tunnel="yes", name="Known tunnel", length=20)
    monkeypatch.setattr(graph_builder, "load_graph", lambda path: graph)
    monkeypatch.setattr(
        api,
        "plan_route",
        lambda *a, **k: SimpleNamespace(
            status=RouteStatus.OK,
            distance_m=20,
            total_time_s=2,
            edges=[(1, 2, 0)],
            coords=[],
        ),
    )
    return [
        "route",
        "--area",
        "hcmc",
        "--from",
        "10.80",
        "106.71",
        "--to",
        "10.81",
        "106.72",
    ]


def test_auto_cache_supplements_known_graph_evidence(tmp_path, local_route, capsys):
    path = tmp_path / "cache.json"
    client.write_cache(
        [{"osm_id": 987, "tags": {"tunnel": "yes"}, "geometry": []}],
        path,
        meta={"bbox_wsen": list(client.HCMC_BBOX)},
    )
    assert main([*local_route, "--cache", str(path)]) == 0
    assert "Known tunnel" in capsys.readouterr().out


def test_wrong_area_cache_is_rejected_or_falls_back(tmp_path, local_route, capsys):
    path = tmp_path / "pilot.json"
    client.write_cache(
        [{"osm_id": 987, "tags": {"tunnel": "yes"}, "geometry": []}],
        path,
        meta={"bbox_wsen": list(client.BINH_THANH_BBOX)},
    )
    assert main([*local_route, "--cache", str(path), "--source", "cache"]) == 2
    assert "bbox" in capsys.readouterr().err.lower()
    assert main([*local_route, "--cache", str(path)]) == 0
    assert "Known tunnel" in capsys.readouterr().out


@pytest.mark.parametrize(
    "value", [None, [None], [{"osm_id": "bad", "tags": {}, "geometry": []}]]
)
def test_malformed_cache_has_recoverable_error(tmp_path, value):
    path = tmp_path / "cache.json"
    path.write_text(json.dumps({"ways": value}))
    with pytest.raises(client.OverpassError):
        client.read_cache(path)


def test_city_cache_recovery_names_the_area(tmp_path, local_route, capsys):
    assert (
        main([*local_route, "--cache", str(tmp_path / "none"), "--source", "cache"])
        == 2
    )
    assert "refresh --area hcmc" in capsys.readouterr().err


def test_list_does_not_load_entire_network(monkeypatch):
    def full_load(*args, **kwargs):
        pytest.fail("list loaded the full graph to inspect tunnel tags")

    monkeypatch.setattr(nx, "read_graphml", full_load)
    records = graph_source.load_underpass_edges("drive", "binh_thanh")
    assert len(records) == 7
    assert all(row["geometry"] and row["edge_id"] for row in records)


def test_explicit_graph_source_reports_only_the_evidence_consulted(
    tmp_path, local_route, capsys
):
    cache = tmp_path / "unused.json"
    client.write_cache(
        [{"osm_id": 100, "tags": {"tunnel": "yes"}, "geometry": []}], cache
    )
    assert main([*local_route, "--source", "graph", "--cache", str(cache)]) == 0
    out = capsys.readouterr().out
    assert "OSM tags stored in graph file" in out
    assert "no live cache found" not in out

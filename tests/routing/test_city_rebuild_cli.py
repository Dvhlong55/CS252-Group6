"""Replay a small city PBF through the documented CLI entry points, entirely offline."""

import gzip
import hashlib
import json
import sys

import pytest
from test_areas import _write_pbf

from smartroute.routing import edge_lookup, graph_builder, pbf_extract


@pytest.mark.parametrize("track", ["G-A", "G-B"])
def test_documented_extract_build_inspect_and_lookup(
    tmp_path, monkeypatch, capsys, track
):
    pbf = tmp_path / "quarter.osm.pbf"
    _write_pbf(
        pbf,
        [
            (72, 10.7750, 106.7000, {}),
            (73, 10.7754, 106.7000, {}),
            (74, 10.7756, 106.7010, {}),
        ],
        [(81, [72, 73, 74], {"highway": "residential"})],
    )
    response = tmp_path / "capture" / "roads.json.gz"
    graph = tmp_path / "offline.graphml.gz"
    monkeypatch.setattr(
        sys,
        "argv",
        ["pbf_extract", "--pbf", str(pbf), "--track", track, "--output", str(response)],
    )
    pbf_extract.main()
    emitted = json.loads(capsys.readouterr().out)
    raw = json.loads(gzip.decompress(response.read_bytes()))
    assert emitted == raw["extract"]
    assert emitted["pbf_sha256"] == hashlib.sha256(pbf.read_bytes()).hexdigest()
    assert emitted["area_id"] == "hcmc" and emitted["track"] == track
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "graph_builder",
            "--build",
            "--area",
            "hcmc",
            "--track",
            track,
            "--from-osm-response",
            str(response),
            "--output",
            str(graph),
        ],
    )
    graph_builder.main()
    result = capsys.readouterr().out
    assert "nodes=2 edges=2" in result
    meta = json.loads(graph.with_name("offline.meta.json").read_text())
    assert meta["area_id"] == "hcmc" and meta["track"] == track
    assert meta["pbf_extract"] == emitted
    monkeypatch.setattr(sys, "argv", ["graph_builder", "--output", str(graph)])
    graph_builder.main()
    assert capsys.readouterr().out == result
    monkeypatch.setattr(
        sys,
        "argv",
        ["edge_lookup", "--graph", str(graph), "--lat", "10.775", "--lon", "106.700"],
    )
    edge_lookup.main()
    match = json.loads(capsys.readouterr().out)
    assert match["graph_version"] == "sha256:" + meta["sha256"]
    assert match["candidate_edge_ids"] == ["72:74:0", "74:72:0"]
    assert match["distance_m"] == 0


def test_replay_generates_a_valid_pilot_fixture_in_isolation(tmp_path):
    graph = graph_builder.load_graph(graph_builder.DEFAULT_CACHE)
    out = tmp_path / "fixture.graphml.gz"
    subset = graph_builder.extract_fixture(
        graph, out, source_path=graph_builder.DEFAULT_CACHE
    )
    reopened = graph_builder.load_graph(out)
    assert 150 <= len(reopened) <= 400
    assert set(subset.edges(keys=True)) == set(reopened.edges(keys=True))
    assert any(data["signal"] for _, data in reopened.nodes(data=True))

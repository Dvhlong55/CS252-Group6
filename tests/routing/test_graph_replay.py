"""Replay identity, output scope, Overpass provenance and source attributes."""

import json
import sys

import pytest
from shapely.geometry import box

from smartroute.routing import graph_builder as builder


def response(area="hcmc", track="G-B"):
    return {
        "elements": [
            {"type": "node", "id": 1, "lat": 10.79, "lon": 106.71},
            {"type": "node", "id": 2, "lat": 10.791, "lon": 106.711},
            {
                "type": "way",
                "id": 89,
                "nodes": [1, 2],
                "tags": {"highway": "residential", "layer": "-1"},
            },
        ],
        "extract": {"area_id": area, "track": track},
    }


@pytest.fixture
def area_mock(monkeypatch):
    polygon = box(106.70, 10.78, 106.74, 10.82)
    monkeypatch.setattr(
        builder, "acquire_area", lambda area="binh_thanh": (polygon, {"area_id": area})
    )


@pytest.mark.parametrize(
    "source_area, source_track", [("binh_thanh", "G-A"), ("hcmc", "G-B")]
)
def test_mislabeled_pbf_replay_rejected_before_write(
    tmp_path, area_mock, source_area, source_track
):
    raw = tmp_path / "input.json"
    raw.write_text(json.dumps(response(source_area, source_track)))
    out = tmp_path / "roads.graphml.gz"
    with pytest.raises(ValueError, match="(?i)area|track"):
        builder.build_graph(out, area="hcmc", track="G-A", response_path=raw)
    assert not out.exists()


def test_library_build_honors_area_track_output(tmp_path, monkeypatch, area_mock):
    raw = tmp_path / "input.json"
    raw.write_text(json.dumps(response("hcmc", "G-A")))
    writes = []
    monkeypatch.setattr(
        builder, "save_graph", lambda g, path, meta: writes.append(path)
    )
    builder.build_graph(area="hcmc", track="G-A", response_path=raw)
    assert writes == [builder.default_output("hcmc", "G-A")]


def test_saved_response_preserves_live_provenance_and_identity(
    tmp_path, monkeypatch, area_mock
):
    page = response()
    del page["extract"]
    page["osm3s"] = {"timestamp_osm_base": "2026-11-30T22:00:00Z"}
    monkeypatch.setattr(
        builder.ox._overpass,
        "_download_overpass_network",
        lambda *args: iter([page, page]),
    )
    raw = tmp_path / "capture.json.gz"
    builder.build_graph(
        tmp_path / "live.graphml", area="hcmc", track="G-B", save_response=raw
    )
    builder.build_graph(
        tmp_path / "replay.graphml", area="hcmc", track="G-B", response_path=raw
    )
    live, replay = (
        json.loads((tmp_path / (s + ".meta.json")).read_text())
        for s in ("live", "replay")
    )
    for key in (
        "area_id",
        "track",
        "eligibility_filter",
        "network_source_sha256",
        "osm_timestamp_base",
        "overpass_subqueries",
        "download_started_at_utc",
        "download_finished_at_utc",
    ):
        assert replay[key] == live[key]
    assert replay["osm_timestamp_base"] == ["2026-11-30T22:00:00Z"]
    assert replay["overpass_subqueries"] == 2
    with pytest.raises(ValueError, match="(?i)track"):
        builder.build_graph(
            tmp_path / "wrong.graphml", area="hcmc", track="G-A", response_path=raw
        )


def test_failed_replay_restores_osmnx_settings(tmp_path, monkeypatch, area_mock):
    monkeypatch.setattr(builder.ox.settings, "requests_timeout", 88)
    fields = (
        "use_cache",
        "cache_folder",
        "max_query_area_size",
        "overpass_rate_limit",
        "requests_timeout",
        "overpass_url",
        "useful_tags_way",
    )
    before = {k: getattr(builder.ox.settings, k) for k in fields}
    with pytest.raises(FileNotFoundError):
        builder.build_graph(
            tmp_path / "out.graphml", area="hcmc", response_path=tmp_path / "missing"
        )
    assert {k: getattr(builder.ox.settings, k) for k in fields} == before


def test_negative_layer_survives_build_and_pilot_pbf_provenance(tmp_path, area_mock):
    raw = tmp_path / "roads.json"
    raw.write_text(json.dumps(response("binh_thanh")))
    out = tmp_path / "roads.graphml"
    graph = builder.build_graph(out, area="binh_thanh", response_path=raw)
    assert {d.get("layer") for _, _, d in graph.edges(data=True)} == {"-1"}
    meta = json.loads(out.with_suffix(".meta.json").read_text())
    assert "coverage_limitation" not in meta
    assert meta["eligibility_filter"] == builder.MOTORBIKE_FILTER


@pytest.mark.parametrize("flag", ["--fixture", "--refresh-origins"])
def test_city_rejects_pilot_artifact_switches(tmp_path, monkeypatch, flag):
    import runpy

    touched = []
    monkeypatch.setattr(runpy, "run_path", lambda *a, **k: touched.append("refresh"))
    monkeypatch.setattr(
        builder, "build_graph", lambda *a, **k: __import__("networkx").MultiDiGraph()
    )
    monkeypatch.setattr(
        builder, "extract_fixture", lambda *a, **k: touched.append("fixture")
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "graph_builder",
            "--build",
            "--area",
            "hcmc",
            "--output",
            str(tmp_path / "g.graphml"),
            flag,
        ],
    )
    with pytest.raises(SystemExit) as err:
        builder.main()
    assert err.value.code == 2 and not touched


def test_replay_rejects_partial_overpass_page(tmp_path, area_mock):
    payload = response()
    payload["remark"] = "runtime error: Query timed out"
    raw = tmp_path / "partial.json"
    raw.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="(?i)overpass|incomplete"):
        builder.build_graph(tmp_path / "roads.graphml", area="hcmc", response_path=raw)


def test_capture_rejects_partial_overpass_page(tmp_path, area_mock, monkeypatch):
    page = response()
    page["remark"] = "runtime error: Query timed out"
    monkeypatch.setattr(
        builder.ox._overpass, "_download_overpass_network", lambda *a: iter([page])
    )
    capture = tmp_path / "capture.json.gz"
    with pytest.raises(ValueError, match="(?i)overpass|incomplete"):
        builder.build_graph(
            tmp_path / "roads.graphml", area="hcmc", save_response=capture
        )
    assert not capture.exists()

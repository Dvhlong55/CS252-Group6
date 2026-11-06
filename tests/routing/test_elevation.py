import gzip
import hashlib
import json

import networkx as nx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import LineString

from smartroute.routing.elevation import (
    DEFAULT_DEM,
    DEFAULT_OUTPUT,
    build_elevation_exports,
    enrich_elevation,
    road_input,
    road_structure,
)
from smartroute.routing.graph_builder import ROOT, load_graph, preprocess, save_graph


def raster(tmp_path, values=None):
    path = tmp_path / "dem.tif"
    if values is None:
        values = np.full((5, 7), 12, dtype="float32")
        values[2, 3] = 1.25
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=7,
        height=5,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        transform=from_origin(0, 5, 1, 1),
        nodata=-9999,
    ) as dest:
        dest.write(values, 1)
    path.with_suffix(".meta.json").write_text(
        json.dumps(
            {
                "dataset": "FABDEM V1-2",
                "vertical_datum": "EGM2008",
                "vertical_units": "m",
                "resolution_arcsec": 1,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    )
    return path


def graph():
    g = nx.MultiDiGraph(crs="EPSG:4326")
    g.add_node(1, x=0.5, y=2.5)
    g.add_node(2, x=6.5, y=2.5)
    g.add_edge(1, 2, geometry=LineString([(0.5, 2.5), (6.5, 2.5)]))
    g.add_edge(2, 1, geometry=LineString([(6.5, 2.5), (0.5, 2.5)]))
    return preprocess(g)


def test_interior_minimum_reversal_and_immutable_input(tmp_path):
    original = graph()
    result = enrich_elevation(original, raster(tmp_path))
    for *_, edge in result.edges(data=True):
        assert edge["road_elevation_m"] == edge["z_e_m"] == 1.25
        assert edge["dem_sample_count"] == edge["dem_valid_sample_count"] == 7
        assert edge["elevation_source"] == "estimated"
        assert edge["vertical_datum"] == "EGM2008"
    assert all("z_e_m" not in d for *_, d in original.edges(data=True))
    assert original[1][2][0]["elevation_status"] == "unavailable"


def test_follows_bent_geometry_not_endpoint_chord(tmp_path):
    g = graph()
    g[1][2][0]["geometry"] = LineString(
        [(0.5, 2.5), (0.5, 4.5), (6.5, 4.5), (6.5, 2.5)]
    )
    result = enrich_elevation(g, raster(tmp_path))
    assert result[1][2][0]["z_e_m"] == 12
    assert result[2][1][0]["z_e_m"] == 1.25


@pytest.mark.parametrize(
    "field,value,structure",
    [
        ("bridge", "yes", "bridge"),
        ("bridge", ["no", "viaduct"], "bridge"),
        ("tunnel", "yes", "tunnel"),
        ("layer", "1", "unknown"),
        ("layer", "-1", "unknown"),
    ],
)
def test_structures_never_masquerade_as_ground(tmp_path, field, value, structure):
    g = graph()
    g[1][2][0][field] = value
    g[1][2][0]["road_elevation_m"] = 99  # stale prior enrichment
    g[1][2][0]["z_e_m"] = 99
    result = enrich_elevation(g, raster(tmp_path))
    edge = result[1][2][0]
    assert edge["road_structure_class"] == structure
    assert edge["dem_min_m"] == 1.25
    assert edge["elevation_status"] == "unavailable"
    assert edge["elevation_reason"] == "structure_requires_survey"
    assert "road_elevation_m" not in edge and "z_e_m" not in edge
    payload = road_input(result, "test")
    assert payload["edges"][0]["road_elevation_m"] is None
    assert payload["edges"][0]["elevation_source"] == "missing"
    assert payload["edges"][0]["elevation_uncertainty_m"] is None
    assert "NaN" not in json.dumps(payload, allow_nan=False)


def test_no_tags_and_explicit_no_are_ground():
    assert road_structure({}) == "ground"
    assert road_structure({"bridge": "no", "tunnel": ["no"], "layer": "0"}) == "ground"


@pytest.mark.parametrize("invalid", [-9999, float("nan"), float("inf")])
def test_partial_nodata_does_not_become_valid_minimum(tmp_path, invalid):
    values = np.full((5, 7), 12, dtype="float32")
    values[2, 3] = invalid
    result = enrich_elevation(graph(), raster(tmp_path, values))
    edge = result[1][2][0]
    assert edge["dem_valid_sample_count"] == 6
    assert edge["elevation_reason"] == "dem_nodata"
    assert "z_e_m" not in edge


def test_all_nodata_negative_and_outside(tmp_path):
    values = np.full((5, 7), -9999, dtype="float32")
    result = enrich_elevation(graph(), raster(tmp_path, values))
    assert "dem_min_m" not in result[1][2][0]
    values[:] = -2.5
    assert enrich_elevation(graph(), raster(tmp_path, values))[1][2][0]["z_e_m"] == -2.5
    g = graph()
    g[1][2][0]["geometry"] = LineString([(-1, 2.5), (6.5, 2.5)])
    result = enrich_elevation(g, raster(tmp_path))
    assert result[1][2][0]["elevation_reason"] == "outside_dem"
    assert "road_elevation_m" not in result[1][2][0]


def test_checksum_datum_and_crs_validation(tmp_path):
    path = raster(tmp_path)
    path.write_bytes(path.read_bytes() + b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        enrich_elevation(graph(), path)
    path = raster(tmp_path)
    meta_path = path.with_suffix(".meta.json")
    metadata = json.loads(meta_path.read_text())
    metadata["vertical_datum"] = "Hon Dau"
    meta_path.write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="datum"):
        enrich_elevation(graph(), path)
    path = raster(tmp_path)
    g = graph()
    g.graph["crs"] = "EPSG:3857"
    with pytest.raises(ValueError, match="EPSG:4326"):
        enrich_elevation(g, path)


def test_graphml_and_roadinput_exports_roundtrip(tmp_path):
    base = tmp_path / "base.graphml.gz"
    original = graph()
    original[1][2][0]["bridge"] = "yes"
    save_graph(original, base, {"track": "test"})
    fingerprint = hashlib.sha256(base.read_bytes()).hexdigest()
    output = tmp_path / "output"
    summary = build_elevation_exports(base, output, raster(tmp_path))
    assert summary["status_counts"] == {"unavailable": 1, "estimated": 1}
    enriched = load_graph(output / "base.graphml.gz")
    assert set(original.edges) == set(enriched.edges)
    for u, v, key, attrs in original.edges(keys=True, data=True):
        assert enriched[u][v][key]["travel_time_s"] == attrs["travel_time_s"]
    assert hashlib.sha256(base.read_bytes()).hexdigest() == fingerprint
    assert "road_elevation_m" not in enriched[1][2][0]
    payload = json.loads(
        gzip.decompress((output / "base.road_input.json.gz").read_bytes())
    )
    assert payload["edges"][0]["road_elevation_m"] is None
    assert payload["edges"][1]["road_elevation_m"] == 1.25
    assert payload["graph_version"] == "sha256:" + summary["files"]["base.graphml.gz"]
    with pytest.raises(ValueError, match="separately"):
        build_elevation_exports(base, tmp_path, raster(tmp_path))


def test_committed_fabdem_provenance():
    meta = json.loads(DEFAULT_DEM.with_suffix(".meta.json").read_text())
    assert hashlib.sha256(DEFAULT_DEM.read_bytes()).hexdigest() == meta["sha256"]
    assert meta["member"] == "N10E106_FABDEM_V1-2.tif"
    assert meta["vertical_datum"] == "EGM2008"
    assert meta["resampled"] is False
    with rasterio.open(DEFAULT_DEM) as dem:
        assert dem.res == pytest.approx((1 / 3600, 1 / 3600))
        assert dem.bounds.left < 106.6802773 < dem.bounds.right
        assert dem.bounds.bottom < 10.8377197 < dem.bounds.top


@pytest.mark.parametrize("stem", ["binh_thanh", "binh_thanh_drive"])
def test_committed_derivatives_preserve_roads_and_missing_structure_heights(stem):
    original = load_graph(ROOT / "data/graphs" / (stem + ".graphml.gz"))
    enriched = load_graph(DEFAULT_OUTPUT / (stem + ".graphml.gz"))
    assert set(original.nodes) == set(enriched.nodes)
    assert set(original.edges) == set(enriched.edges)
    for u, v, key, before in original.edges(keys=True, data=True):
        after = enriched[u][v][key]
        for field, value in before.items():
            if field != "elevation_status":
                assert after[field] == value, (u, v, key, field)
        if before.get("bridge") == "yes" or before.get("tunnel") == "yes":
            assert "road_elevation_m" not in after
            assert after["elevation_reason"] == "structure_requires_survey"
        else:
            assert after["road_elevation_m"] == after["z_e_m"]
            assert after["elevation_source"] == "estimated"
        assert after["vertical_datum"] == "EGM2008"
        assert after["dem_sample_count"] == after["dem_valid_sample_count"] > 0
    summaries = json.loads((DEFAULT_OUTPUT / "summary.json").read_text())
    summary = next(
        s for s in summaries if s["graph"].endswith("/" + stem + ".graphml.gz")
    )
    for name, expected in summary["files"].items():
        assert (
            hashlib.sha256((DEFAULT_OUTPUT / name).read_bytes()).hexdigest() == expected
        )
    payload = json.loads(
        gzip.decompress((DEFAULT_OUTPUT / (stem + ".road_input.json.gz")).read_bytes())
    )
    assert len(payload["edges"]) == enriched.number_of_edges()
    assert len({e["edge_id"] for e in payload["edges"]}) == len(payload["edges"])
    for edge in payload["edges"]:
        data = enriched[edge["u"]][edge["v"]][edge["key"]]
        assert edge["road_elevation_m"] == data.get("road_elevation_m")
        assert (edge["road_elevation_m"] is None) == (
            edge["elevation_source"] == "missing"
        )

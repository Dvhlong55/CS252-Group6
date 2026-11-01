import json
from pathlib import Path

import networkx as nx
import pytest
from shapely.geometry import Point, shape

from smartroute.routing.boundary import load_boundary, validate_boundary
from smartroute.routing.graph_builder import DEFAULT_CACHE, load_graph


def test_authoritative_boundary_and_river_side():
    polygon, buffered, meta = load_boundary()
    assert meta["area_method"] in {"geocode", "overpass", "gadm", "bbox_clipped"}
    assert 18 <= meta["area_km2"] <= 23
    assert meta["centroid_distance_m"] <= 1500
    assert validate_boundary(polygon)["area_km2"] == pytest.approx(meta["area_km2"])
    for path in [DEFAULT_CACHE, Path("data/graphs/binh_thanh_drive.graphml.gz")]:
        graph = load_graph(path)
        assert nx.is_strongly_connected(graph)
        for _, data in graph.nodes(data=True):
            point = Point(data["x"], data["y"])
            assert buffered.covers(point)
    # Known east-bank points in Thao Dien and Thu Thiem must be outside acquisition.
    assert not buffered.covers(Point(106.733, 10.805))
    assert not buffered.covers(Point(106.725, 10.791))
    east = shape(
        json.loads(Path("data/graphs/binh_thanh_boundary.geojson").read_text())[
            "features"
        ][2]["geometry"]
    )
    assert buffered.intersection(east).area < 1e-14


def test_boundary_rejects_original_bbox():
    from shapely.geometry import box

    with pytest.raises(ValueError, match="area"):
        validate_boundary(box(106.685, 10.785, 106.735, 10.835))


def test_invalid_boundary_provenance_and_buffer(tmp_path):
    source = json.loads(Path("data/graphs/binh_thanh_boundary.geojson").read_text())
    path = tmp_path / "boundary.json"
    source["features"][0]["properties"]["area_method"] = "invented"
    path.write_text(json.dumps(source))
    with pytest.raises(ValueError, match="provenance"):
        load_boundary(path)
    source["features"][0]["properties"]["area_method"] = "gadm"
    source["features"][0]["properties"]["buffer_m"] = 1000
    path.write_text(json.dumps(source))
    with pytest.raises(ValueError, match="buffer"):
        load_boundary(path)

"""Clipping and coordinate regressions for valid dense-node PBF inputs."""

from shapely.geometry import box
from test_areas import _blob, _field, _packed, _write_pbf

from smartroute.routing import pbf_extract as extract


def test_acquisition_keeps_reentering_way_without_connecting_the_gap(
    tmp_path, monkeypatch
):
    polygon = box(106.70, 10.78, 106.74, 10.82)
    monkeypatch.setattr(extract, "load_boundary", lambda area: (polygon, polygon, {}))
    pbf = tmp_path / "return.pbf"
    nodes = [
        (1, 10.80, 106.71, {}),
        (2, 10.80, 106.72, {}),
        (3, 12.00, 108.00, {}),
        (4, 10.79, 106.72, {}),
        (5, 10.79, 106.71, {}),
    ]
    _write_pbf(pbf, nodes, [(84, [1, 2, 3, 4, 5], {"highway": "residential"})])
    elements = extract.extract(pbf, "hcmc", "G-B")["elements"]
    ways = [e for e in elements if e["type"] == "way"]
    inside = {1, 2, 4, 5}
    segments = {
        (u, v)
        for w in ways
        for u, v in zip(w["nodes"], w["nodes"][1:])
        if u in inside and v in inside
    }
    assert segments == {(1, 2), (4, 5)}
    assert {w["id"] for w in ways} == {84}
    assert {n for w in ways for n in w["nodes"]} <= {
        e["id"] for e in elements if e["type"] == "node"
    }


def test_boundary_road_and_empty_geographic_extract(tmp_path, monkeypatch):
    polygon = box(0, 0, 1, 1)
    monkeypatch.setattr(extract, "load_boundary", lambda area: (polygon, polygon, {}))
    pbf = tmp_path / "border.pbf"
    _write_pbf(
        pbf,
        [(1, 0.2, 0, {}), (2, 0.8, 0, {})],
        [(9, [1, 2], {"highway": "residential"})],
    )
    assert [
        e["id"]
        for e in extract.extract(pbf, "hcmc", "G-B")["elements"]
        if e["type"] == "way"
    ] == [9]


def test_empty_geographic_extract_is_valid(tmp_path, monkeypatch):
    polygon = box(0, 0, 1, 1)
    monkeypatch.setattr(extract, "load_boundary", lambda area: (polygon, polygon, {}))
    pbf = tmp_path / "outside.pbf"
    _write_pbf(
        pbf, [(1, 8, 8, {}), (2, 9, 9, {})], [(9, [1, 2], {"highway": "residential"})]
    )
    result = extract.extract(pbf, "hcmc", "G-A")
    assert result["elements"] == []
    assert result["extract"]["ways_seen"] == 1


def test_signed_offsets_and_nanodegree_precision(tmp_path, monkeypatch):
    polygon = box(-1, -1, 1, 1)
    monkeypatch.setattr(extract, "load_boundary", lambda area: (polygon, polygon, {}))
    dense = (
        _field(1, _packed([1, 2], True, True))
        + _field(8, _packed([14, 12], True, True))
        + _field(9, _packed([7, 9], True, True))
    )
    way = (
        _field(1, 27)
        + _field(2, _packed([1]))
        + _field(3, _packed([2]))
        + _field(8, _packed([2, 1], True, True))
    )
    strings = b"".join(_field(1, s) for s in (b"", b"highway", b"residential"))
    block = (
        _field(1, strings)
        + _field(2, _field(2, dense))
        + _field(2, _field(3, way))
        + _field(17, 1)
        + _field(19, 2**64 - 20)
        + _field(20, 2**64 - 100)
    )
    pbf = tmp_path / "offsets.pbf"
    pbf.write_bytes(_blob("OSMHeader", b"") + _blob("OSMData", block))
    result = extract.extract(pbf, "hcmc", "G-B")
    assert [
        (e["lat"], e["lon"]) for e in result["elements"] if e["type"] == "node"
    ] == [(-6e-9, -93e-9), (-8e-9, -91e-9)]

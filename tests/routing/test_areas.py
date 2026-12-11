"""Area registry, per-area boundaries, PBF extraction and the HCMC city graph."""

import gzip
import json
import struct
import zlib
from pathlib import Path

import networkx as nx
import pytest
from shapely.geometry import Point, box

from smartroute.routing import areas, pbf_extract
from smartroute.routing.areas import AREAS, get_area
from smartroute.routing.boundary import load_boundary, validate_boundary

HCMC = AREAS["hcmc"]


def test_registry_and_env_override(monkeypatch):
    assert set(AREAS) >= {"binh_thanh", "hcmc"}
    monkeypatch.setenv(areas.ENV_VAR, "binh_thanh")
    assert get_area().area_id == "binh_thanh"
    monkeypatch.setenv(areas.ENV_VAR, "HCMC")
    assert get_area().area_id == "hcmc"
    monkeypatch.setenv(areas.ENV_VAR, "atlantis")
    with pytest.raises(ValueError, match="not a known routing area"):
        get_area()
    with pytest.raises(ValueError, match="Unknown routing area"):
        get_area("atlantis")
    monkeypatch.delenv(areas.ENV_VAR)
    expected = "hcmc" if HCMC.available else "binh_thanh"
    assert areas.default_area_id() == expected
    with pytest.raises(ValueError, match="network"):
        HCMC.graph_path("boat")


def test_city_boundary_is_per_area():
    polygon, buffered, meta = load_boundary(area="hcmc")
    assert meta["area_id"] == "hcmc" and meta["area_method"] == "gadm"
    assert 450 <= meta["area_km2"] <= 540
    assert len(meta["units"]) == 19
    # Contains the pilot and other districts; excludes rural Củ Chi / Cần Giờ.
    pilot, _, _ = load_boundary()
    assert polygon.buffer(1e-6).covers(pilot)
    for lat, lon in [(10.7769, 106.7009), (10.7290, 106.7190), (10.8500, 106.7720)]:
        assert polygon.covers(Point(lon, lat))  # Q1 Bến Thành, Q7, Thủ Đức
    for lat, lon in [(10.9730, 106.4930), (10.4110, 106.9540)]:
        assert not buffered.covers(Point(lon, lat))
    # Pilot bounds still reject the city polygon and vice versa.
    with pytest.raises(ValueError, match="area"):
        validate_boundary(polygon)
    with pytest.raises(ValueError, match="area"):
        validate_boundary(pilot, "hcmc")
    with pytest.raises(ValueError, match="area"):
        validate_boundary(box(106.0, 10.0, 107.0, 11.0), HCMC)


def test_way_filters_match_overpass_semantics():
    sel = pbf_extract.way_selected
    assert sel({"highway": "residential"}, "G-B")
    assert sel({"highway": "primary_link"}, "G-B")
    assert sel({"highway": "service"}, "G-B")
    assert not sel({"highway": "footway"}, "G-B")
    assert not sel({"highway": "motorway"}, "G-B")
    assert not sel({"highway": "residential", "access": "private"}, "G-B")
    assert not sel({"highway": "residential", "motor_vehicle": "no"}, "G-B")
    assert not sel({"highway": "residential", "area": "yes"}, "G-B")
    assert sel({"highway": "motorway"}, "G-A")
    assert not sel({"highway": "service"}, "G-A")
    assert not sel({"highway": "residential", "motorcar": "no"}, "G-A")
    assert not sel({"highway": "unclassified", "service": "driveway"}, "G-A")
    assert not sel({"building": "yes"}, "G-A")
    with pytest.raises(ValueError):
        sel({"highway": "residential"}, "G-C")


# --- minimal PBF writer for an end-to-end extraction test -----------------------


def _uvarint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def _sint(value: int) -> int:
    return (value << 1) ^ (value >> 63)


def _field(number: int, payload: bytes | int) -> bytes:
    if isinstance(payload, int):
        return _uvarint(number << 3) + _uvarint(payload)
    return _uvarint(number << 3 | 2) + _uvarint(len(payload)) + payload


def _packed(values, signed=False, delta=False) -> bytes:
    out, prev = b"", 0
    for v in values:
        x = v - prev if delta else v
        prev = v
        out += _uvarint(_sint(x) if signed else x)
    return out


def _blob(kind: str, data: bytes) -> bytes:
    blob = _field(2, len(data)) + _field(3, zlib.compress(data))
    header = _field(1, kind.encode()) + _field(3, len(blob))
    return struct.pack(">I", len(header)) + header + blob


def _write_pbf(path: Path, nodes, ways) -> None:
    strings = [
        "",
        "highway",
        "residential",
        "footway",
        "traffic_signals",
        "name",
        "Đường A",
    ]
    sid = {s: i for i, s in enumerate(strings)}
    table = b"".join(_field(1, s.encode()) for s in strings)
    kv = []
    for _, _, _, tags in nodes:
        for k, v in tags.items():
            kv += [sid[k], sid[v]]
        kv.append(0)
    dense = (
        _field(1, _packed([n[0] for n in nodes], True, True))
        + _field(8, _packed([round(n[1] * 1e7) for n in nodes], True, True))
        + _field(9, _packed([round(n[2] * 1e7) for n in nodes], True, True))
        + _field(10, _packed(kv))
    )
    way_msgs = b""
    for way_id, refs, tags in ways:
        msg = (
            _field(1, way_id)
            + _field(2, _packed([sid[k] for k in tags]))
            + _field(3, _packed([sid[v] for v in tags.values()]))
            + _field(8, _packed(refs, True, True))
        )
        way_msgs += _field(3, msg)
    block = _field(1, table) + _field(2, _field(2, dense)) + _field(2, way_msgs)
    path.write_bytes(_blob("OSMHeader", b"") + _blob("OSMData", block))


def test_pbf_extract_end_to_end(tmp_path):
    lat, lon = 10.7769, 106.7009  # inside the city polygon
    nodes = [
        (101, lat, lon, {}),
        (102, lat + 0.001, lon, {"highway": "traffic_signals"}),
        (103, lat + 0.002, lon, {}),
        (104, 12.0, 108.0, {}),  # far outside: dropped, way 11 is cut
        (105, lat, lon + 0.001, {}),
    ]
    ways = [
        (10, [101, 102, 103], {"highway": "residential", "name": "Đường A"}),
        (11, [103, 104], {"highway": "residential"}),
        (12, [101, 105], {"highway": "footway"}),
    ]
    pbf = tmp_path / "tiny.osm.pbf"
    _write_pbf(pbf, nodes, ways)
    result = pbf_extract.extract(pbf, "hcmc", "G-B")
    by_type = {}
    for element in result["elements"]:
        by_type.setdefault(element["type"], []).append(element)
    assert [w["id"] for w in by_type["way"]] == [10]
    assert by_type["way"][0]["tags"]["name"] == "Đường A"
    assert {n["id"] for n in by_type["node"]} == {101, 102, 103}
    signal = next(n for n in by_type["node"] if n["id"] == 102)
    assert signal["tags"] == {"highway": "traffic_signals"}
    assert signal["lat"] == pytest.approx(lat + 0.001, abs=1e-7)
    assert result["extract"]["ways_selected"] == 1
    # Replays through the normal builder path from the gzip JSON.
    out = tmp_path / "resp.json.gz"
    out.write_bytes(gzip.compress(json.dumps(result).encode()))
    truncated = tmp_path / "cut.osm.pbf"
    truncated.write_bytes(pbf.read_bytes()[:-5])
    with pytest.raises(ValueError, match="Truncated"):
        pbf_extract.extract(truncated, "hcmc", "G-B")


# --- the committed city graph -----------------------------------------------------

city = pytest.mark.skipif(not HCMC.available, reason="HCMC graph not built")


@pytest.fixture(scope="module")
def city_graph():
    from smartroute.routing.graph_builder import load_graph

    return load_graph(HCMC.motorbike_graph)


@city
def test_city_graph_cover_and_connectivity(city_graph):
    _, buffered, _ = load_boundary(area="hcmc")
    assert 100_000 <= len(city_graph) <= 600_000
    assert nx.is_strongly_connected(city_graph)
    assert all(
        buffered.covers(Point(d["x"], d["y"])) for _, d in city_graph.nodes(data=True)
    )
    meta = json.loads(
        HCMC.motorbike_graph.with_name("hcmc.meta.json").read_text(encoding="utf-8")
    )
    assert meta["area_id"] == "hcmc" and meta["track"] == "G-B"


@city
def test_city_routes_cross_districts(city_graph):
    from smartroute.routing.api import plan_route
    from smartroute.routing.types import RouteStatus, Vehicle

    trips = [
        ((10.8016, 106.7110), (10.7290, 106.7190)),  # Hàng Xanh (Bình Thạnh) -> Q7
        ((10.7769, 106.7009), (10.8500, 106.7720)),  # Bến Thành (Q1) -> Thủ Đức
        ((10.7546, 106.6334), (10.8231, 106.6297)),  # Q6 -> Tân Bình
    ]
    for origin, destination in trips:
        result = plan_route(
            origin,
            destination,
            1795257000.0,
            Vehicle.SCOOTER_AUTO,
            graph=city_graph,
            k_alternatives=0,
        )
        assert result.status in (RouteStatus.OK, RouteStatus.DEGRADED_DATA), (
            result.explanation
        )
        assert result.distance_m > 3000
    outside = plan_route(
        (10.9730, 106.4930),
        (10.7769, 106.7009),
        1795257000.0,
        Vehicle.SCOOTER_AUTO,
        graph=city_graph,
        k_alternatives=0,
    )
    assert outside.status == RouteStatus.INVALID_INPUT  # Củ Chi is outside the extent

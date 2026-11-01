"""Unit tests for Bình Thạnh Street & Location Resolver.

Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

import pytest
from smartroute.hazard_parser.street_resolver import (
    BinhThanhStreetResolver,
    remove_accents,
    resolve_street_to_coords,
    find_osm_edges_for_street,
)


def test_remove_accents():
    assert remove_accents("Nguyễn Hữu Cảnh") == "nguyen huu canh"
    assert remove_accents("Đường D2 Ung Văn Khiêm") == "duong d2 ung van khiem"
    assert remove_accents("Xô Viết Nghệ Tĩnh") == "xo viet nghe tinh"


def test_resolver_canonical_names():
    resolver = BinhThanhStreetResolver()

    # Exact name
    res1 = resolver.resolve("Đoạn đường Nguyễn Hữu Cảnh ngập nước")
    assert res1 is not None
    assert res1.canonical_name == "Nguyễn Hữu Cảnh"

    # Alias: NHC
    res2 = resolver.resolve("Đoạn NHC ngập nặng")
    assert res2 is not None
    assert res2.canonical_name == "Nguyễn Hữu Cảnh"

    # Alias: D2 -> Nguyễn Gia Trí
    res3 = resolver.resolve("Đường D2 đoạn Hutech ngập 40cm")
    assert res3 is not None
    assert res3.canonical_name == "Nguyễn Gia Trí"

    # Landmark: Bến xe Miền Đông -> Đinh Bộ Lĩnh
    res4 = resolver.resolve("Gần cổng Bến xe Miền Đông ngập nước")
    assert res4 is not None
    assert res4.canonical_name == "Đinh Bộ Lĩnh"

    # Landmark: Ngã tư Hàng Xanh -> Xô Viết Nghệ Tĩnh
    res5 = resolver.resolve("Khu vực ngã 4 Hàng Xanh kẹt xe cứng ngắc")
    assert res5 is not None
    assert res5.canonical_name == "Xô Viết Nghệ Tĩnh"


def test_resolver_coordinates_and_edges():
    coords = resolve_street_to_coords("Nguyễn Hữu Cảnh")
    assert coords is not None
    lat, lon = coords
    assert pytest.approx(lat, 0.001) == 10.7952
    assert pytest.approx(lon, 0.001) == 106.7218

    edges = find_osm_edges_for_street("Nguyễn Hữu Cảnh")
    assert len(edges) >= 3
    assert (1001, 1002, 0) in edges

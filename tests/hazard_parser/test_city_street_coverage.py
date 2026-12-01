"""Recognizing an off-pilot street does not supply an OSM edge ID or terrain survey."""
import pytest

from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver


@pytest.mark.parametrize("name", ["Võ Văn Ngân", "Huỳnh Tấn Phát", "Thảo Điền", "Phạm Thế Hiển",
                                  "Nguyễn Văn Quá", "Phan Huy Ích", "Lê Văn Lương", "Âu Cơ"])
def test_city_landmarks_without_a_road_mapping_remain_coordinate_lookups(name):
    resolver = BinhThanhStreetResolver()
    entry = resolver.resolve(name)
    assert entry is not None and entry.district != "Bình Thạnh"
    assert entry.latitude and entry.longitude
    assert entry.elevation_z_m is None and entry.candidate_edge_ids == []
    assert resolver.get_candidate_edges(name) == []


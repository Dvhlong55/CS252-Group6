"""Unit tests for SpatialHazardMatcher (snapping coordinates and citizen reports to road edges)."""

from __future__ import annotations

import networkx as nx
import pytest

from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
from smartroute.hazard_parser.models import (
    HazardType,
    ParsedHazardReport,
    SeverityLevel,
)
from smartroute.hazard_parser.spatial_matcher import (
    SpatialHazardMatcher,
    haversine_distance,
    point_to_segment_distance,
)


@pytest.fixture
def sample_road_graph() -> nx.MultiDiGraph:
    """Create a toy directed multigraph modeling a section of Binh Thanh.

    Nodes:
      1: Landmark 81 area (10.7950, 106.7210)
      2: Nguyen Huu Canh junction (10.7955, 106.7225)
      3: Alley 48 junction (10.7958, 106.7212)
      4: Dien Bien Phu intersection (10.8010, 106.7150)
    Edges:
      (1, 2, 0): 'Đường Nguyễn Hữu Cảnh' (Arterial corridor)
      (1, 3, 0): 'Hẻm 48 Nguyễn Hữu Cảnh' (Narrow residential alley)
      (2, 4, 0): 'Đường Điện Biên Phủ'
    """
    g = nx.MultiDiGraph()
    g.add_node(1, y=10.7950, x=106.7210)
    g.add_node(2, y=10.7955, x=106.7225)
    g.add_node(3, y=10.7958, x=106.7212)
    g.add_node(4, y=10.8010, x=106.7150)

    g.add_edge(1, 2, 0, name="Đường Nguyễn Hữu Cảnh", highway="primary", oneway=False)
    g.add_edge(1, 3, 0, name="Hẻm 48 Nguyễn Hữu Cảnh", highway="residential", oneway=False)
    g.add_edge(2, 4, 0, name="Đường Điện Biên Phủ", highway="primary", oneway=True)
    return g


def test_haversine_distance():
    # Distance between Landmark 81 (10.7952, 106.7218) and Hang Xanh (10.8015, 106.7115)
    # Approximately 1.3 - 1.4 km
    d = haversine_distance(10.7952, 106.7218, 10.8015, 106.7115)
    assert 1200.0 < d < 1500.0


def test_point_to_segment_distance():
    # Segment running East-West at lat 10.0 from lon 106.0 to 106.01
    a_lat, a_lon = 10.0, 106.0
    b_lat, b_lon = 10.0, 106.01

    # Point directly above midpoint at lat 10.0005, lon 106.005
    # 0.0005 deg lat is approx 0.0005 * 111139 m = ~55.5m
    dist, t = point_to_segment_distance(10.0005, 106.005, a_lat, a_lon, b_lat, b_lon)
    assert pytest.approx(t, abs=0.05) == 0.5
    assert pytest.approx(dist, abs=2.0) == 55.5


def test_find_nearest_edge_basic(sample_road_graph):
    matcher = SpatialHazardMatcher()
    # Query point directly on edge (1, 2, 0)
    match = matcher.find_nearest_edge(sample_road_graph, lat=10.79525, lon=106.72175)
    assert match is not None
    assert match.edge == (1, 2, 0)
    assert match.distance_m < 10.0
    assert "Nguyễn Hữu Cảnh" in match.street_name


def test_name_guided_disambiguation_prefers_named_street_over_closer_alley(sample_road_graph):
    matcher = SpatialHazardMatcher()
    # Point located 8m from alley (1, 3, 0) but 18m from main road (1, 2, 0)
    # Without street name, it would pick the alley.
    lat_query = 10.7955
    lon_query = 106.7211

    # Without name
    match_no_name = matcher.find_nearest_edge(sample_road_graph, lat=lat_query, lon=lon_query)
    assert match_no_name is not None
    assert match_no_name.edge == (1, 3, 0)  # snaps to closer alley

    # With explicit street name 'Đường Nguyễn Hữu Cảnh'
    match_with_name = matcher.find_nearest_edge(
        sample_road_graph,
        lat=lat_query,
        lon=lon_query,
        street_name="Đường Nguyễn Hữu Cảnh",
    )
    assert match_with_name is not None
    assert match_with_name.edge == (1, 2, 0)  # Correctly disambiguates to main road!
    assert match_with_name.matched_by_name is True


def test_snap_report_and_inject_into_overlay(sample_road_graph):
    matcher = SpatialHazardMatcher()
    overlay = InMemoryDeltaOverlay()

    # Citizen report specifying depth strictly in meters
    report = ParsedHazardReport(
        raw_text="Ngập lút bánh xe đoạn Nguyễn Hữu Cảnh gần Landmark",
        street_name="Nguyễn Hữu Cảnh",
        hazard_type=HazardType.FLOOD,
        depth_m=0.35,  # Strictly meters!
        severity=SeverityLevel.HIGH,
        latitude=10.7953,
        longitude=106.7219,
    )

    snapped_edge = matcher.inject_report_into_overlay(
        report=report,
        graph=sample_road_graph,
        overlay=overlay,
        t_report=100.0,
    )

    assert snapped_edge == (1, 2, 0)
    state = overlay.get(snapped_edge, 100.0)
    assert state is not None
    assert state.depth_m == 0.35
    assert state.hazard_type == "FLOOD"
    assert "FLOOD" in state.flags

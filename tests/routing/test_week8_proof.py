"""Evidence must not invent class lengths or hide restrictive OSM tags."""

import importlib.util
from pathlib import Path

import networkx as nx

SPEC = importlib.util.spec_from_file_location(
    "week8_proof",
    Path(__file__).resolve().parents[2] / "scripts/week8_routing_proof.py",
)
proof = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(proof)


def test_road_proxy_keeps_mixed_classes_without_double_counting():
    graph = nx.MultiDiGraph()
    graph.add_edge(1, 2, key=0, length=30, highway=["service", "residential"])
    graph.add_edge(2, 3, key=0, length=70, highway="primary")
    evidence = proof.road_proxy(graph, [(1, 2, 0), (2, 3, 0)])
    assert evidence["length_m"] == 100
    assert evidence["length_share_by_highway"] == {
        "mixed:residential+service": 0.3,
        "primary": 0.7,
    }
    assert evidence["motor_road_classes_only"] and not evidence["flagged_edges"]
    empty = proof.road_proxy(graph, [])
    assert not empty["length_share_by_highway"] and not empty["motor_road_classes_only"]


def test_road_proxy_flags_list_and_semicolon_access_tags():
    graph = nx.MultiDiGraph()
    graph.add_edge(
        1,
        2,
        key=0,
        length=20,
        highway=["residential", "path"],
        access=["yes", "destination;private"],
        service="driveway",
    )
    evidence = proof.road_proxy(graph, [(1, 2, 0)])
    assert not evidence["motor_road_classes_only"]
    assert evidence["non_motor_or_unknown_edges"] == [[1, 2, 0]]
    assert set(evidence["flagged_edges"][0]["reasons"]) == {
        "non_motor_or_unknown_highway",
        "suspicious_highway",
        "access_requires_review",
        "service_requires_review",
    }


def test_snap_cohort_reports_out_of_pilot_landmarks_as_exclusions():
    """F-0013: a city-wide landmark beyond 300 m must not abort the proof."""
    graph = nx.MultiDiGraph()
    graph.add_node(1, y=10.80, x=106.71)

    def snap(point, _graph):
        if point[0] > 10.9:
            raise ValueError("Nearest road node is more than 300 m away")
        return 1

    def dist(a, b):
        return abs(a[0] - b[0]) * 111_000

    landmarks = {key: (10.80, 106.71) for key in proof.PROOF_COHORT}
    landmarks["seg_39"] = (11.0, 106.71)
    snap_m, excluded = proof.snap_cohort(landmarks, graph, snap, dist)
    assert set(snap_m) == set(proof.PROOF_COHORT)
    assert excluded["seg_39"]["nearest_node_m"] == 22200.0
    landmarks[proof.ORIGINS[0]] = (11.0, 106.71)
    try:
        proof.snap_cohort(landmarks, graph, snap, dist)
    except ValueError as error:
        assert proof.ORIGINS[0] in str(error)
    else:
        raise AssertionError("a cohort landmark outside the pilot must fail the proof")

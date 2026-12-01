"""Final report (30/11/2026) conformance: QĐ2, QĐ6, QĐ8, QĐ11 in the routing core."""

import math

import networkx as nx
import pytest

from smartroute.routing import RouteStatus, Vehicle, plan_route
from smartroute.routing.api import SnapshotOverlay
from smartroute.routing.config import CONFIG
from smartroute.routing.costs import (
    ReferenceCost,
    queue_factor,
    signal_delay_table,
    traffic_speed_factor,
)
from smartroute.routing.types import HazardState, RouteResult

EDGE = (0, 1, 0)
SIGNAL_EDGE = {"length": 100.0, "speed_base_mps": 10.0, "signal": True}


def _line_graph(signal_at_1: bool = True) -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph(v_max_mps=12.0)
    for node, x in ((0, 106.70), (1, 106.701), (2, 106.702)):
        graph.add_node(node, x=x, y=10.80, signal=(node == 1 and signal_at_1))
    for u, v in ((0, 1), (1, 2), (1, 0), (2, 1)):
        graph.add_edge(
            u, v, 0, length=110.0, speed_base_mps=10.0, highway="secondary",
            signal=graph.nodes[v]["signal"], name=f"{u}-{v}",
        )
    return graph


def test_queue_factor_profile_is_bounded_and_peaks_at_0_4():
    # Epoch 0 = 07:00 ICT; peaks at 08:00 and 17:45 ICT (same reference hours as C_edge).
    assert queue_factor(3600) == pytest.approx(0.4)
    assert queue_factor(10.75 * 3600) == pytest.approx(0.4)
    samples = [queue_factor(t) for t in range(0, 86400, 300)]
    assert min(samples) >= 0.4 - 1e-12 and max(samples) <= 1.0
    assert CONFIG["queue"]["min_factor"] == 0.4


def test_signal_delay_divides_by_c_queue_at_junction_arrival():
    # QĐ6/QĐ8: T_signal(v, t + T_transit) = R^2 / (2(R+G)) / C_queue(t + T_transit).
    cost = ReferenceCost("V3", congestion_factor=1.0)
    depart = 3600 - 10.0  # 10 s of rolling reaches the junction exactly at the 08:00 peak.
    _, parts = cost(EDGE, SIGNAL_EDGE, depart, Vehicle.SUV)
    assert parts.drive_s == pytest.approx(10.0)
    assert parts.signal_s == pytest.approx(33.75 / queue_factor(depart + 10.0))
    assert parts.signal_s == pytest.approx(33.75 / 0.4)  # the report's 2.5x peak amplification


def test_peak_amplification_is_2_5x_and_offpeak_is_baseline():
    peak = ReferenceCost("V3", queue_factor=0.4)(EDGE, SIGNAL_EDGE, 0, Vehicle.SUV)[1].signal_s
    calm = ReferenceCost("V3", queue_factor=1.0)(EDGE, SIGNAL_EDGE, 0, Vehicle.SUV)[1].signal_s
    assert calm == pytest.approx(33.75)
    assert peak / calm == pytest.approx(2.5)


def test_c_edge_and_c_queue_are_independent_parameters():
    a = ReferenceCost("V3", congestion_factor=0.5, queue_factor=1.0)(EDGE, SIGNAL_EDGE, 0, Vehicle.SUV)[1]
    b = ReferenceCost("V3", congestion_factor=1.0, queue_factor=0.5)(EDGE, SIGNAL_EDGE, 0, Vehicle.SUV)[1]
    assert a.drive_s == pytest.approx(20.0) and a.signal_s == pytest.approx(33.75)
    assert b.drive_s == pytest.approx(10.0) and b.signal_s == pytest.approx(67.5)


def test_snapshot_cost_freezes_both_factors_at_departure():
    cost = ReferenceCost("V3", snapshot_at=3600.0)
    assert cost.congestion_factor == pytest.approx(traffic_speed_factor(3600.0))
    assert cost.queue_factor == pytest.approx(queue_factor(3600.0))


def test_signal_table_is_memoized_per_graph_and_keyed_by_node():
    graph = _line_graph()
    table = signal_delay_table(graph)
    assert table is signal_delay_table(graph)
    # Secondary-road cycle R=60, G=40 -> 60^2 / (2*100) = 18 s, only at the signal node.
    assert table == {1: pytest.approx(18.0)}


def test_memoized_and_on_the_fly_signal_agree():
    graph = _line_graph()
    data = graph.get_edge_data(0, 1, 0)
    fly = ReferenceCost("V2")((0, 1, 0), data, 0, Vehicle.SUV)[1].signal_s
    memo = ReferenceCost("V2", signal_table=signal_delay_table(graph))((0, 1, 0), data, 0, Vehicle.SUV)[1].signal_s
    assert fly == pytest.approx(memo) == pytest.approx(18.0)


def test_plan_route_uses_the_memoized_table_and_peak_queue():
    graph = _line_graph()
    peak = plan_route(0, 2, 3600.0, Vehicle.SUV, graph=graph, k_alternatives=0)
    calm = plan_route(0, 2, 3600.0 + 9 * 3600, Vehicle.SUV, graph=graph, k_alternatives=0)
    assert peak.status == calm.status == RouteStatus.OK
    assert peak.breakdown.signal_s == pytest.approx(18.0 / 0.4)
    assert calm.breakdown.signal_s == pytest.approx(18.0 / queue_factor(10 * 3600.0))


def test_missing_inputs_degrade_instead_of_assuming_dry():
    graph = _line_graph()
    result = plan_route(
        0, 2, 0.0, Vehicle.SCOOTER_AUTO, graph=graph, k_alternatives=0,
        overlay=SnapshotOverlay({}, False), data_reason_codes=("TIDE_MISSING", "RAIN_FEED_STALE"),
    )
    assert result.status == RouteStatus.DEGRADED_DATA
    assert result.reason_codes == ["TIDE_MISSING", "RAIN_FEED_STALE"]
    assert any("not assumed dry" in line for line in result.explanation)


def test_stale_overlay_reports_reason_code():
    graph = _line_graph()
    result = plan_route(0, 2, 0.0, Vehicle.SUV, graph=graph, k_alternatives=0,
                        overlay=SnapshotOverlay({}, True))
    assert result.status == RouteStatus.DEGRADED_DATA
    assert "HAZARD_FEED_STALE" in result.reason_codes


def test_no_safe_route_has_reason_code_and_clean_ok_has_none():
    graph = _line_graph()
    blocked = SnapshotOverlay({(0, 1, 0): HazardState(0.20)}, False)
    result = plan_route(0, 2, 0.0, Vehicle.SCOOTER_AUTO, graph=graph, k_alternatives=0, overlay=blocked)
    assert result.status == RouteStatus.NO_SAFE_ROUTE and result.reason_codes
    ok = plan_route(0, 2, 0.0, Vehicle.SUV, graph=graph, k_alternatives=0)
    assert ok.status == RouteStatus.OK and ok.reason_codes == []


def test_reason_codes_round_trip_through_json():
    result = RouteResult(RouteStatus.DEGRADED_DATA, total_time_s=math.inf, reason_codes=["TIDE_MISSING"])
    assert RouteResult.from_dict(result.to_dict()).reason_codes == ["TIDE_MISSING"]
    legacy = result.to_dict()
    del legacy["reason_codes"]
    assert RouteResult.from_dict(legacy).reason_codes == []


def test_alpha_accepts_report_mode_names():
    graph = _line_graph()
    named = plan_route(0, 2, 0.0, Vehicle.SUV, graph=graph, k_alternatives=0, alpha="safe")
    numeric = plan_route(0, 2, 0.0, Vehicle.SUV, graph=graph, k_alternatives=0, alpha=0.30)
    assert named.status == RouteStatus.OK and named.edges == numeric.edges
    bad = plan_route(0, 2, 0.0, Vehicle.SUV, graph=graph, k_alternatives=0, alpha=0.1)
    assert bad.status == RouteStatus.INVALID_INPUT

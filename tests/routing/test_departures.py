from smartroute.routing.departures import plan_departures
from smartroute.routing.temporal import ForecastOverlay
from smartroute.routing.types import HazardState, Vehicle


def test_only_valid_slots_are_ranked_and_clearance_is_respected(toy_graph):
    graph = toy_graph.subgraph([0, 1, 3]).copy()
    start = 1_800_000_000
    changes = [(start, HazardState(.24)), (start + 900, HazardState(.09)), (start + 1800, None)]
    forecast = ForecastOverlay({edge: changes for edge in graph.edges(keys=True)})
    result = plan_departures(0, 3, start, Vehicle.SUV, graph=graph, forecast=forecast, clearance_m=.18)
    first, second, third = result["slots"][:3]
    assert first["status"] == "NO_SAFE_ROUTE" and first["total_time_s"] is None
    assert second["status"] == "OK" and second["flood_segments"] == 1
    assert third["status"] == "OK" and third["flood_segments"] == 0
    assert result["earliest_arrival_depart_at"] == start + 900
    assert result["fastest_depart_at"] >= start + 1800
    raised = plan_departures(0, 3, start, Vehicle.SCOOTER_AUTO, graph=graph, forecast=forecast, clearance_m=.30)
    assert raised["slots"][0]["status"] == "OK"


def test_zero_length_and_stale_forecast(toy_graph):
    result = plan_departures(0, 0, 0, Vehicle.SCOOTER_AUTO, graph=toy_graph, forecast=ForecastOverlay({}))
    assert result["fastest_depart_at"] == result["earliest_arrival_depart_at"] == 0
    assert all(s["total_time_s"] == s["flood_segments"] == 0 for s in result["slots"])
    result = plan_departures(0, 3, 0, Vehicle.SCOOTER_AUTO, graph=toy_graph, forecast=ForecastOverlay({}, stale=True))
    assert result["status"] == "DEGRADED_DATA"
    assert result["fastest_depart_at"] is None and result["earliest_arrival_depart_at"] is None

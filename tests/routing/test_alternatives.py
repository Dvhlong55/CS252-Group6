import json

from smartroute.routing.alternatives import alternatives, overlap_fraction
from smartroute.routing.search import dijkstra
from smartroute.routing.types import RouteStatus, Vehicle
from smartroute.routing.verify import verify_route

V = Vehicle.SCOOTER_AUTO


def test_alternatives(toy_graph, static_cost):
    best = verify_route(
        toy_graph, dijkstra(toy_graph, 0, 3, static_cost, 0, V), static_cost, 0, V
    )
    # The 6-second alternate meets the inclusive 1.5x ETA limit.
    values = [alternatives(toy_graph, best, static_cost, 0, V, k=2) for _ in range(20)]
    assert (
        len(
            {
                json.dumps([a.to_dict() for a in value], sort_keys=True)
                for value in values
            }
        )
        == 1
    )
    assert len(values[0]) == 1
    other = values[0][0]
    assert other.nodes == [0, 2, 3] and other.total_time_s == 6
    assert other.status == RouteStatus.OK and other.breakdown.total == 6
    assert other.delta_eta_s == 2 and other.delta_distance_m == 20
    assert overlap_fraction(toy_graph, best, other) < 0.7
    assert overlap_fraction(toy_graph, best, best) == 1
    assert alternatives(toy_graph, best, static_cost, 0, V, k=0) == []
    assert alternatives(toy_graph, best, static_cost, 0, V, k=20) == values[0]


def test_alternative_limits_and_no_route(toy_graph, static_cost):
    best = dijkstra(toy_graph, 0, 3, static_cost, 0, V)
    toy_graph[0][2][0]["weight"] = 100
    assert alternatives(toy_graph, best, static_cost, 0, V) == []
    same = dijkstra(toy_graph, 0, 0, static_cost, 0, V)
    assert alternatives(toy_graph, same, static_cost, 0, V) == []
    assert overlap_fraction(toy_graph, same, same) == 1

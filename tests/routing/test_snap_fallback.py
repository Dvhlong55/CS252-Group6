"""F-0011 regression: a disconnected nearest node must not strand a routable trip."""

from datetime import datetime

import pytest

from smartroute.routing import plan_route
from smartroute.routing.api import default_graph
from smartroute.routing.types import RouteStatus, Vehicle


def test_stub_node_falls_back_to_connected_node(toy_graph):
    # Two-way diamond is the public core; a two-node stub sits at the origin.
    for u, v, k, d in list(toy_graph.edges(keys=True, data=True)):
        toy_graph.add_edge(v, u, **d)
    # A two-node stub right at the origin, unreachable from the diamond.
    toy_graph.add_node(4, x=106.71, y=10.80003, signal=False)
    toy_graph.add_node(5, x=106.71, y=10.80006, signal=False)
    for u, v in [(4, 5), (5, 4)]:
        toy_graph.add_edge(u, v, length=30.0, speed_base_mps=10.0, car_ok=True)
    origin = (10.80003, 106.71)  # exactly node 4; core nodes are a few metres away
    destination = (toy_graph.nodes[3]["y"], toy_graph.nodes[3]["x"])
    route = plan_route(origin, destination, 0, Vehicle.SEDAN, graph=toy_graph, k_alternatives=0)
    assert route.status == RouteStatus.OK
    assert route.nodes[0] in {0, 1, 2} and route.nodes[-1] == 3  # never the stub
    assert any("snapped origin" in line for line in route.explanation)


def test_node_ids_are_never_resnapped(toy_graph):
    toy_graph.add_node(4, x=106.71, y=10.80003, signal=False)
    route = plan_route(4, 3, 0, Vehicle.SEDAN, graph=toy_graph, k_alternatives=0)
    assert route.status == RouteStatus.NO_SAFE_ROUTE


TRIPS = {  # audit_2026-11-30/evidence/gmaps/trips.csv
    "A1R": ((10.7991392, 106.7239167), (10.78985, 106.69707)),
    "R1_2": ((10.8005701, 106.6923313), (10.8117067, 106.6889667)),
    "R2_1": ((10.8133383, 106.7063309), (10.7955104, 106.6995406)),
    "S1_OD1": ((10.8336, 106.7441), (10.8016, 106.7112)),
}


@pytest.mark.parametrize("trip", sorted(TRIPS))
def test_audited_trips_route_ok(trip):
    origin, destination = TRIPS[trip]
    depart = datetime.fromisoformat("2026-12-01T12:15:00+07:00").timestamp()
    route = plan_route(origin, destination, depart, Vehicle.SEDAN,
                       graph=default_graph(), k_alternatives=0)
    assert route.status == RouteStatus.OK, route.explanation
    assert route.distance_m > 500

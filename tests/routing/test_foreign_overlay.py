from smartroute.routing import api
from smartroute.routing.types import HazardState, RouteStatus, Vehicle


def test_foreign_snapshot_edges_do_not_crash_or_label_a_route(toy_graph):
    """A cached M5 snapshot may contain edge IDs from a different area/version."""
    state = api.SnapshotOverlay({(901, 902, 0): HazardState(0.6)}, False)
    result = api.plan_route(
        0, 3, 0, Vehicle.SCOOTER_AUTO, overlay=state, graph=toy_graph, k_alternatives=0
    )
    assert result.status == RouteStatus.OK
    assert all("901" not in msg for msg in result.explanation)

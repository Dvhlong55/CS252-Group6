"""Pilot presentations must distinguish unmeasured city attributes from zero."""

import networkx as nx

from smartroute.routing.api import SnapshotOverlay
from smartroute.routing.graph_builder import preprocess
from smartroute.routing.types import HazardState, Vehicle
from smartroute.web.services import multimodal_payload


def test_city_cut_off_trip_does_not_issue_a_pilot_hub_recommendation():
    origin, destination = (10.775, 106.700), (10.775, 106.701)
    raw = nx.MultiDiGraph(area_id="hcmc")
    for n, (lat, lon) in enumerate((origin, destination)):
        raw.add_node(n, x=lon, y=lat)
    raw.add_edge(0, 1, highway="primary")
    raw.add_edge(1, 0, highway="primary")
    graph = preprocess(raw)
    payload = multimodal_payload(
        origin,
        destination,
        1795230000.0,
        Vehicle.SEDAN,
        graph,
        SnapshotOverlay({(0, 1, 0): HazardState(0.36)}, False),
        0.25,
    )
    assert payload["status"] == "NO_DATA" and payload["hub"] is None
    assert (
        payload["message_vi"] == "Chưa có dữ liệu điểm trung chuyển ngoài Bình Thạnh."
    )

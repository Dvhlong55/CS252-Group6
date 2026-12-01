"""A route or departure is only fully covered if M5 maps every traversed edge."""
import io
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import networkx as nx
import pytest

from smartroute.routing.graph_builder import preprocess
from smartroute.routing.types import Vehicle, edge_to_string
from smartroute.web import services
from smartroute.web.config import WebSettings

DATE = datetime.fromisoformat("2026-11-21T10:00:00+07:00")
START = (10.775, 106.700)
END = (10.775, 106.701)
CODE = "M5_COVERAGE_INCOMPLETE"
WARNING = "Chưa đủ dữ liệu ngập trên toàn tuyến để xác nhận an toàn."


@pytest.fixture
def routing(tmp_path, monkeypatch):
    raw = nx.MultiDiGraph()
    for n, (y, x) in enumerate([START, (10.775, 106.7005), END, (10.7752, 106.7005)], 1):
        raw.add_node(n, y=y, x=x)
    for a, b in ((1, 2), (2, 3), (1, 4), (4, 3)):
        raw.add_edge(a, b, highway="residential")
        raw.add_edge(b, a, highway="residential")
    graph = preprocess(raw)
    monkeypatch.setattr(services, "get_shared_graph", lambda: (graph, ()))
    rt = services.RuntimeResources(WebSettings(db_path=tmp_path / "coverage.sqlite", allow_live_network=False))
    tidy = {"mode": "scenario", "freshness": "CACHED", "rainfall_1h_mm": 0.0, "tide_level_m": 1.0}
    known = {"1:2:0", "2:3:0"}

    class Forecast:
        model_status = "TEST"

        def has_edge(self, edge):
            return (edge_to_string(edge) if isinstance(edge, tuple) else edge) in known

        def predict_edges_at(self, times, edge_ids):
            # The second slot's direct road closes; the actual detour is unmapped.
            return {dt.astimezone(timezone.utc): {
                edge_to_string(e): (0.40 if i and e == (1, 2, 0) else 0.0)
                for e in edge_ids if self.has_edge(e)
            } for i, dt in enumerate(times)}

    fc = Forecast()
    monkeypatch.setattr(rt, "resolve_production_hydrology", lambda dt: (fc, dt, tidy))
    monkeypatch.setattr(rt, "resolve_m5_auto", lambda dt, **kwargs: (fc, dt, tidy))
    monkeypatch.setattr(services, "_merge_m5_depths", lambda *args: 0)
    return rt, known


def route(rt, mode):
    if mode == "prod":
        return rt.plan_route_for_mode(
            mode="prod", orig_coord=START, dest_coord=END, depart_dt_vn=DATE, veh_query="SCOOTER_AUTO",
            fallback_tier="SCOOTER_AUTO", custom_h_safe_m=None, want_alternatives=True,
        )
    return rt.plan_integrated_route(orig_lat=START[0], orig_lon=START[1], dest_lat=END[0], dest_lon=END[1],
                                    scen="dry", date_str="2026-11-21", time_str="10:00", want_alt=True)


@pytest.mark.parametrize("endpoint", ["prod", "integrated"])
@pytest.mark.parametrize("covered", [0, 1, 2])
def test_primary_alternatives_and_comparison_have_independent_m5_coverage(routing, endpoint, covered):
    rt, known = routing
    if covered < 2:
        known.remove("2:3:0")
    if covered == 0:
        known.clear()
    payload = route(rt, endpoint)
    assert payload["edges"] == ["1:2:0", "2:3:0"]
    assert payload["alternatives"]
    for path in [payload, *payload["alternatives"], payload["comparison"]]:
        mapped = sum(edge in known for edge in path["edges"])
        total = len(path["edges"])
        if mapped < total:
            assert path["status"] == "DEGRADED_DATA"
            assert CODE in path["reason_codes"]
            assert path["flood_coverage"]["message_vi"] == WARNING
        else:
            assert path["status"] == "OK"
            assert CODE not in path.get("reason_codes", [])
        assert path["flood_coverage"]["status"] == ("FULL" if mapped == total else "PARTIAL" if mapped else "NONE")
        assert (path["flood_coverage"]["mapped_edges"], path["flood_coverage"]["total_edges"]) == (mapped, total)


@pytest.mark.parametrize("endpoint", ["prod", "integrated"])
def test_advisor_checks_each_actual_rerouted_path(routing, endpoint):
    rt, _ = routing
    if endpoint == "prod":
        payload = rt.compute_departure_advisor(
            mode="prod", orig_coord=START, dest_coord=END, base_dt_vn=DATE, veh_query="SCOOTER_AUTO",
            fallback_tier="SCOOTER_AUTO", custom_h_safe_m=None, horizon_min=15,
        )
    else:
        payload = rt.compute_integrated_departure_advisor(
            orig_lat=START[0], orig_lon=START[1], dest_lat=END[0], dest_lon=END[1],
            date_str="2026-11-21", time_str="10:00", horizon_min=15,
        )
    first, later = payload["slots"]
    assert first["status"] == "SAFE"
    assert first["flood_coverage"]["status"] == "FULL"
    assert later["is_rerouted"] and later["eta_minutes"] is not None
    assert later["route_status"] == later["status"] == "DEGRADED_DATA"
    assert later["flood_coverage"]["status"] == "NONE" and CODE in later["reason_codes"]


def test_external_route_geometry_without_edge_ids_cannot_establish_m5_coverage(monkeypatch):
    # A recorded provider-shaped response exercises fallback without making a network request.
    wire = {"routes": [{"geometry": {"coordinates": [[106.70, 10.77], [106.71, 10.78]]},
                        "distance": 1800, "duration": 300}] * 2}
    monkeypatch.setattr(services, "urlopen", lambda *a, **kw: io.BytesIO(json.dumps(wire).encode()))
    route = services._route_osrm_citywide(START, END, Vehicle.SEDAN, 0.25, lambda _: 0, True,
                                          {}, 0.0, SimpleNamespace(h_safe_m=0.25), 0.0)
    assert route["status"] == "DEGRADED_DATA" and CODE in route["reason_codes"]
    assert route["flood_coverage"]["status"] == route["comparison"]["flood_coverage"]["status"] == "NONE"
    assert route["flood_coverage"]["total_edges"] is None


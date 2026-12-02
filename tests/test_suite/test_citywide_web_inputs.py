"""Explicit invalid legacy UI inputs must not silently become a different trip."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from smartroute.web.app import create_app
from smartroute.web.config import WebSettings


@pytest.fixture
def client(tmp_path):
    settings = WebSettings(db_path=tmp_path / "web-test.db", allow_live_network=False)
    resources = SimpleNamespace(compute_integrated_departure_advisor=lambda **kwargs: {"status": "OK"})
    return TestClient(create_app(settings, resources), raise_server_exceptions=False)


@pytest.mark.parametrize("params", [{"time": "25:99"}, {"date": "2026-02-30"}])
def test_hydrology_rejects_invalid_local_datetime(client, params):
    response = client.get("/api/hydrology", params=params)
    assert response.status_code == 400
    assert response.json()["status"] == "INVALID_INPUT"


@pytest.mark.parametrize("method", ["GET", "POST"])
@pytest.mark.parametrize("params", [
    {"orig_lat": "unknown"}, {"dest_lat": 10.8}, {"date": "wrong"},
    {"orig": "unknown"}, {"step_min": "invalid"},
])
def test_departure_advisor_rejects_invalid_trip(client, method, params):
    kwargs = {"params": params} if method == "GET" else {"json": params}
    response = client.request(method, "/api/departure_advisor", **kwargs)
    assert response.status_code == 400
    assert response.json()["status"] == "INVALID_INPUT"


def test_dev_safety_buffer_reports_unmapped_upcoming_edges(tmp_path):
    from datetime import datetime, timezone

    settings = WebSettings(env="development", enable_dev_mode=True, allow_live_network=False,
                           db_path=tmp_path / "dev-test.db")
    fields = dict(alert_level="NONE", point_of_no_return=False, reroute_suggested=False,
                  threat_status="SAFE", first_threat_edge_id=None, decision_node_id=None,
                  distance_to_threat_m=None, distance_to_decision_node_m=None, decision_window_s=None,
                  escape_edge_ids=[], min_safety_buffer_s=None, message_vi="Lộ trình phía trước an toàn.")
    forecaster = SimpleNamespace(
        has_edge=lambda edge: edge == "1:2:0",
        evaluate_route_safety=lambda *args, **kwargs: SimpleNamespace(to_dict=lambda: fields.copy()),
    )
    resources = SimpleNamespace(
        router_available=True, graph=None,
        users=SimpleNamespace(get_user_by_session=lambda token: None),
        vehicles=SimpleNamespace(resolve_clearance=lambda *a, **kw: SimpleNamespace(h_safe_m=0.2)),
        resolve_dev_hydrology=lambda *a, **kw: (forecaster, datetime.now(timezone.utc), {}, None),
    )
    with TestClient(create_app(settings, resources)) as client:
        data = client.post("/api/dev/safety-buffer", json={"edges": ["1:2:0", "2:3:0"]}).json()
    assert data["status"] == "DEGRADED_DATA"
    assert data["flood_coverage"]["mapped_edges"] == 1
    assert data["message_vi"] == "Chưa đủ dữ liệu ngập trên toàn tuyến để xác nhận an toàn."

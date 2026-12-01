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


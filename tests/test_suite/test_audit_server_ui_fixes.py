import importlib
import json
import math
import os
import sys
import threading
import urllib.request
from http.client import HTTPConnection
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "src"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import server
from smartroute.crowd_consensus.clearance import record_unlisted_vehicle
from smartroute.crowd_consensus.filter import HazardReport
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay as DeltaOverlay, HazardState


@pytest.fixture(autouse=True)
def reset_server_state():
    if hasattr(server, "_CONSENSUS_RATE_LIMIT"):
        server._CONSENSUS_RATE_LIMIT.clear()
    if hasattr(server, "GLOBAL_PENDING_REPORTS"):
        server.GLOBAL_PENDING_REPORTS.clear()
    if hasattr(server, "GLOBAL_VERIFIED_REPORTS"):
        server.GLOBAL_VERIFIED_REPORTS.clear()
    server.FIREBASE_DB_URL = ""
    yield
    if hasattr(server, "_CONSENSUS_RATE_LIMIT"):
        server._CONSENSUS_RATE_LIMIT.clear()
    if hasattr(server, "PENDING_REPORTS"):
        server.PENDING_REPORTS.clear()
    if hasattr(server, "VERIFIED_REPORTS"):
        server.VERIFIED_REPORTS.clear()


@pytest.fixture
def ephemeral_server(monkeypatch):
    server_instance = server.ThreadingHTTPServer(("127.0.0.1", 0), server.SmartRouteHandler)
    port = server_instance.server_address[1]

    thread = threading.Thread(target=server_instance.serve_forever, daemon=True)
    thread.start()

    yield f"http://127.0.0.1:{port}"

    server_instance.shutdown()
    server_instance.server_close()
    thread.join(timeout=2.0)


def test_n01_get_consensus_rejected_405(ephemeral_server):
    url = f"{ephemeral_server}/api/consensus?depth=30"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req) as resp:
            status = resp.status
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        status = e.code
        body = e.read().decode("utf-8")

    assert status == 405
    data = json.loads(body)
    assert "error" in data


def test_n01_official_without_dev_key_not_verified(ephemeral_server, monkeypatch):
    monkeypatch.delenv("SMARTROUTE_DEV_KEY", raising=False)
    url = f"{ephemeral_server}/api/consensus"
    payload = {
        "street": "Nguyen Huu Canh",
        "depth_cm": 35,
        "lat": 10.805,
        "lon": 106.715,
        "official": True,
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST"
    )

    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        resp_data = json.loads(resp.read().decode("utf-8"))

    assert resp_data.get("is_official") is False
    assert resp_data.get("verified") is False


def test_n01_official_with_valid_dev_key_verified(ephemeral_server, monkeypatch):
    monkeypatch.setenv("SMARTROUTE_DEV_KEY", "secret-test-key")
    url = f"{ephemeral_server}/api/consensus"
    payload = {
        "street": "Nguyen Huu Canh",
        "depth_cm": 35,
        "lat": 10.805,
        "lon": 106.715,
        "official": True,
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data_bytes,
        headers={"Content-Type": "application/json", "X-Dev-Key": "secret-test-key"},
        method="POST",
    )

    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        resp_data = json.loads(resp.read().decode("utf-8"))

    assert resp_data.get("is_official") is True
    assert resp_data.get("verified") is True


def test_n01_consensus_rate_limit_429(ephemeral_server, monkeypatch):
    monkeypatch.setattr(server, "_CONSENSUS_MAX_PER_MIN", 3)
    server._CONSENSUS_RATE_LIMIT.clear()

    url = f"{ephemeral_server}/api/consensus"
    payload = {"street": "Nguyen Huu Canh", "depth_cm": 20, "lat": 10.805, "lon": 106.715}
    data_bytes = json.dumps(payload).encode("utf-8")

    statuses = []
    for _ in range(4):
        req = urllib.request.Request(
            url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req) as resp:
                statuses.append(resp.status)
        except urllib.error.HTTPError as e:
            statuses.append(e.code)

    assert statuses[:3] == [200, 200, 200]
    assert statuses[3] == 429


def test_f0009_monotonic_depth_units_server_and_filter(ephemeral_server):
    url = f"{ephemeral_server}/api/consensus"

    # POST 1: depth 4.9 -> depth_m == 0.049
    payload1 = {"street": "Test", "depth": 4.9, "lat": 10.801, "lon": 106.711}
    req1 = urllib.request.Request(
        url, data=json.dumps(payload1).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req1) as resp:
        res1 = json.loads(resp.read().decode("utf-8"))
    assert res1.get("depth_m") == pytest.approx(0.049, abs=1e-4)

    # POST 2: depth 5.1 -> depth_m == 0.051
    payload2 = {"street": "Test", "depth": 5.1, "lat": 10.802, "lon": 106.712}
    req2 = urllib.request.Request(
        url, data=json.dumps(payload2).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req2) as resp:
        res2 = json.loads(resp.read().decode("utf-8"))
    assert res2.get("depth_m") == pytest.approx(0.051, abs=1e-4)

    # depth_cm=30 -> 0.3
    payload3 = {"street": "Test", "depth_cm": 30, "lat": 10.802, "lon": 106.712}
    req3 = urllib.request.Request(
        url, data=json.dumps(payload3).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req3) as resp:
        res3 = json.loads(resp.read().decode("utf-8"))
    assert res3.get("depth_m") == pytest.approx(0.3, abs=1e-4)

    # depth_m=0.3 -> 0.3
    payload4 = {"street": "Test", "depth_m": 0.3, "lat": 10.802, "lon": 106.712}
    req4 = urllib.request.Request(
        url, data=json.dumps(payload4).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req4) as resp:
        res4 = json.loads(resp.read().decode("utf-8"))
    assert res4.get("depth_m") == pytest.approx(0.3, abs=1e-4)

    # both depth_cm & depth_m -> HTTP 400
    payload5 = {"street": "Test", "depth_cm": 30, "depth_m": 0.3, "lat": 10.802, "lon": 106.712}
    req5 = urllib.request.Request(
        url, data=json.dumps(payload5).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req5) as resp:
            status5 = resp.status
    except urllib.error.HTTPError as e:
        status5 = e.code
    assert status5 == 400

    # HazardReport checks
    hr1 = HazardReport.from_source({"depth_m": 4.9, "lat": 10.8, "lon": 106.7})
    assert hr1.depth_m == 4.9

    hr2 = HazardReport.from_source({"depth_m": 5.1, "lat": 10.8, "lon": 106.7})
    assert hr2.depth_m == 5.1

    hr3 = HazardReport.from_source({"depth_cm": 5.1, "lat": 10.8, "lon": 106.7})
    assert hr3.depth_m == pytest.approx(0.051)


def test_f0010_rejects_nan_non_numeric_and_out_of_bounds(ephemeral_server):
    url = f"{ephemeral_server}/api/consensus"

    bad_payloads = [
        {"street": "Test", "depth": float("nan"), "lat": 10.8, "lon": 106.7},
        {"street": "Test", "depth": float("inf"), "lat": 10.8, "lon": 106.7},
        {"street": "Test", "depth": -5, "lat": 10.8, "lon": 106.7},
        {"street": "Test", "depth": "abc", "lat": 10.8, "lon": 106.7},
        {"street": "Test", "depth_cm": 30, "lat": 21.0285, "lon": 105.8542},  # outside HCMC (Hanoi)
    ]

    for payload in bad_payloads:
        # Note: JSON natively doesn't support NaN/Inf, but python json.dumps might fail or server might receive strings.
        # We test via request handling. If json.dumps handles nan/inf as constants (or fails), we handle gracefully.
        try:
            data_bytes = json.dumps(payload, allow_nan=True).encode("utf-8")
        except ValueError:
            continue  # json serialization rejection is also a valid rejection

        req = urllib.request.Request(
            url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req) as resp:
                status = resp.status
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            status = e.code
            body = e.read().decode("utf-8")

        assert status == 400
        parsed = json.loads(body)
        assert isinstance(parsed, dict)

    with pytest.raises(ValueError):
        HazardReport.from_source({"depth_m": float("nan"), "lat": 10.8, "lon": 106.7})


def test_citywide_hcmc_consensus_and_parse_hazard(ephemeral_server, monkeypatch):
    # District 5 coordinates should be accepted city-wide by /api/consensus
    req = urllib.request.Request(
        f"{ephemeral_server}/api/consensus",
        data=json.dumps({"street": "Nguyễn Văn Cừ", "depth_cm": 20, "lat": 10.7626, "lon": 106.6822}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        assert json.loads(resp.read().decode("utf-8"))["depth_m"] == pytest.approx(0.20)

    # /api/parse_hazard resolves non-Binh-Thanh HCMC place via citywide geocoder
    monkeypatch.setattr(
        server,
        "_search_hcmc_places",
        lambda q, limit=1: {"results": [{"name": "227 Nguyễn Văn Cừ, Quận 5", "lat": 10.7626, "lon": 106.6822}]},
    )
    req2 = urllib.request.Request(
        f"{ephemeral_server}/api/parse_hazard",
        data=json.dumps({"text": "khoa học tự nhiên nguyễn văn cừ ngập 20cm"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req2) as resp:
        res2 = json.loads(resp.read().decode("utf-8"))
    assert not res2.get("ignored")
    assert res2["parsed"]["hazard_type"] == "FLOOD"
    assert res2["parsed"]["depth_cm"] == pytest.approx(20.0)
    assert res2["lat"] == pytest.approx(10.7626)

    # /api/parse_hazard falls back to GPS when hazard keyword is present without a known street
    monkeypatch.setattr(server, "_search_hcmc_places", lambda q, limit=1: {"results": []})
    req3 = urllib.request.Request(
        f"{ephemeral_server}/api/parse_hazard",
        data=json.dumps({"text": "ngập 35cm", "lat": 10.7532, "lon": 106.6839}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req3) as resp:
        res3 = json.loads(resp.read().decode("utf-8"))
    assert not res3.get("ignored")
    assert res3["parsed"]["depth_cm"] == pytest.approx(35.0)
    assert res3["lat"] == pytest.approx(10.7532)


def test_f0002_and_f0003_built_html_provenance_and_no_canned_advisor():
    html_path = REPO_ROOT / "smartroute_demo.html"
    assert html_path.exists(), f"Missing {html_path}"
    content = html_path.read_text(encoding="utf-8")

    assert 'id="routeProvenanceBadge"' in content
    assert 'id="degradedNotice"' in content
    assert "OSRM citywide" in content

    assert "time_saved_min: 14.0" not in content
    assert "optimal_time: '18:15'" not in content


def test_f0020_citywide_no_safe_route_clears_geometry_and_eta(monkeypatch):
    class MockResponse:
        def __init__(self, data):
            self._data = data

        def read(self):
            return json.dumps(self._data).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            pass

    mock_osrm_data = {
        "code": "Ok",
        "routes": [
            {
                "distance": 5000,
                "duration": 600,
                "geometry": {
                    "coordinates": [[106.7, 10.8], [106.71, 10.81]]
                },
            }
        ],
    }

    monkeypatch.setattr(server, "urlopen", lambda *args, **kwargs: MockResponse(mock_osrm_data))

    class VehicleProfile:
        h_safe_m = 0.20

    profile = VehicleProfile()

    result = server._route_osrm_citywide(
        (10.8, 106.7),
        (10.81, 106.71),
        server.Vehicle.SCOOTER_AUTO,
        0.20,
        lambda coords: 0.45,
        True,
        {},
        0.0,
        profile,
        0.0,
    )

    assert result.get("status") == "NO_SAFE_ROUTE"
    assert result.get("coords") == []
    assert result.get("eta_minutes") is None
    assert result.get("total_time_s") is None
    assert result.get("distance_m") == 0.0
    assert "blocked_preview" in result


def test_f0012_concurrent_unlisted_vehicle_queue_atomic(tmp_path):
    q_path = tmp_path / "q.json"
    threads = []

    def worker(i):
        record_unlisted_vehicle(f"CustomBike-{i}", "SCOOTER_AUTO", 0.2, queue_path=q_path)

    for i in range(10):
        t = threading.Thread(target=worker, args=(i,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    assert q_path.exists()
    content = json.loads(q_path.read_text(encoding="utf-8"))
    assert isinstance(content, list)
    assert len(content) == 10
    names = {item.get("query") for item in content}
    assert len(names) == 10


def test_f0021_delta_overlay_purge_preserves_persistent_closure():
    overlay = DeltaOverlay()
    edge = (123, 456, 0)
    street = "Test Street"

    state = HazardState(
        depth_m=0.0,
        flags=frozenset({"CLOSED"}),
        t_report=1000.0,
        peak_depth_m=0.0,
    )
    overlay._edge_table[edge] = state
    overlay._expiry_table[edge] = 1100.0
    overlay._street_table[street] = state
    overlay._street_expiry_table[street] = 1100.0

    before = overlay.get(edge, t=1200.0)
    before_st = overlay.get_by_street(street, t=1200.0)

    overlay.purge_stale(current_time=1200.0)

    after = overlay.get(edge, t=1200.0)
    after_st = overlay.get_by_street(street, t=1200.0)

    assert before is not None
    assert before_st is not None
    assert after == before
    assert after_st == before_st


def test_f0015_f0016_no_duplicate_bridge_or_empty_dirs():
    assert not (REPO_ROOT / "smartroute_integrations").exists()
    assert not (SRC_DIR / "capability_layer").exists()
    assert not (SRC_DIR / "core_logic").exists()
    assert not (SRC_DIR / "validation_safety").exists()

    try:
        mod = importlib.import_module("smartroute_integrations.clearance")
        assert mod is not None
    except ImportError:
        pytest.fail("Failed to import smartroute_integrations.clearance from src/smartroute_integrations")
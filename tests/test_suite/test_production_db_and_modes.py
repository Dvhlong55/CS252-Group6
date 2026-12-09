"""Comprehensive tests for Phase 1 (SQLite WAL DB) & Phase 2 (FastAPI User/Dev isolation & security)."""

from __future__ import annotations

import concurrent.futures
import importlib.util
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from smartroute.crowd_consensus.dataset import VEHICLE_CATALOG  # noqa: E402
from smartroute.db import Database  # noqa: E402
from smartroute.web import RuntimeResources, WebSettings, create_app  # noqa: E402


@pytest.fixture
def prod_app_and_dev_app(tmp_path: Path):
    """Create a FastAPI app with isolated temp SQLite DB and Dev Mode enabled + gated by key & role."""
    db_file = tmp_path / "test_smartroute.db"
    settings = WebSettings(
        env="production",
        enable_dev_mode=True,
        dev_key="super-secret-dev-key",
        db_path=db_file,
        allow_live_network=False,
        rate_limit_hazards_per_10m=100,
        rate_limit_routes_per_min=200,
    )
    db = Database(db_file)
    resources = RuntimeResources(settings, db=db)
    app = create_app(settings=settings, resources=resources)
    return app, resources, db_file


def test_database_wal_seeding_and_concurrent_unlisted_writes(tmp_path: Path):
    db_file = tmp_path / "concurrent.db"
    db = Database(db_file)
    with db.read_conn() as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert str(mode).lower() == "wal"

    from smartroute.db import VehicleRepository

    repo = VehicleRepository(db)
    all_veh = repo.list_vehicles(limit=500)
    assert len(all_veh) == len(VEHICLE_CATALOG)

    # Idempotent re-seeding inserts 0 duplicates
    assert db.seed_vehicle_catalog() == 0

    # Concurrent multi-threaded unlisted requests must not raise SQLite lock errors or lose counts
    def worker(i: int) -> None:
        repo.record_unlisted_request(
            query_text="VinFast Evo 200",
            chosen_tier="SCOOTER_AUTO",
            h_safe_m=0.22,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(worker, range(20)))

    pending = repo.list_unlisted_requests("pending")
    match = [p for p in pending if p["query_text"] == "VinFast Evo 200"]
    assert len(match) == 1
    assert match[0]["request_count"] == 20


def test_auth_preferences_saved_places_and_custom_vehicles_persist(prod_app_and_dev_app):
    app, resources, db_file = prod_app_and_dev_app
    client = TestClient(app)

    reg = client.post(
        "/api/v1/auth/register",
        json={"username": "nguyenvana", "password": "password123", "preferred_lang": "en"},
    )
    assert reg.status_code == 201
    token = reg.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Add custom vehicle & save as default
    veh_resp = client.post(
        "/api/v1/vehicles",
        json={"brand": "VinFast", "model": "Klara S", "tier": "SCOOTER_AUTO", "h_safe_cm": 25.0},
        headers=headers,
    )
    assert veh_resp.status_code == 201
    veh_id = veh_resp.json()["vehicle"]["id"]

    pref_resp = client.put(
        "/api/v1/me/preferences",
        json={"preferred_lang": "vi", "default_vehicle_id": veh_id},
        headers=headers,
    )
    assert pref_resp.status_code == 200
    assert pref_resp.json()["user"]["default_vehicle_id"] == veh_id

    place_resp = client.post(
        "/api/v1/me/places",
        json={"label": "Nhà riêng", "address": "144 Điện Biên Phủ", "latitude": 10.8016, "longitude": 106.7115},
        headers=headers,
    )
    assert place_resp.status_code == 201

    # Re-open DB fresh (simulating server restart) and verify persistence
    fresh_db = Database(db_file)
    from smartroute.db import UserRepository

    fresh_users = UserRepository(fresh_db)
    reloaded = fresh_users.get_by_username("nguyenvana")
    assert reloaded is not None
    assert reloaded["default_vehicle_id"] == veh_id
    assert reloaded["preferred_lang"] == "vi"
    assert len(fresh_users.list_saved_places(reloaded["id"])) == 1


def test_distinct_reporter_quorum_prevents_single_user_spam(prod_app_and_dev_app):
    app, resources, _ = prod_app_and_dev_app
    client = TestClient(app)

    # Same device submitting twice MUST NOT reach verified quorum in prod
    r1 = client.post(
        "/api/v1/hazards",
        json={"text": "Ở đây ngập 40 cm", "lat": 10.8035, "lon": 106.7152, "is_official": True},
        headers={"X-Device-Id": "device-alpha"},
    )
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["is_official"] is False  # Regular user cannot forge official flag
    assert body1["verified"] is False

    r2_same = client.post(
        "/api/v1/hazards",
        json={"text": "Chỗ tôi ngập 40 cm", "lat": 10.8035, "lon": 106.7152},
        headers={"X-Device-Id": "device-alpha"},
    )
    assert r2_same.status_code == 200
    assert r2_same.json()["verified"] is False

    # A second DISTINCT device at the same spot achieves quorum (2 distinct reporters)
    r3_other = client.post(
        "/api/v1/hazards",
        json={"text": "Chỗ này bị lụt 40 cm", "lat": 10.80355, "lon": 106.71525},
        headers={"X-Device-Id": "device-beta"},
    )
    assert r3_other.status_code == 200
    body3 = r3_other.json()
    assert body3["verified"] is True
    assert body3["verified_count"] == 1


def test_strict_isolation_between_dev_simulation_and_user_mode(prod_app_and_dev_app):
    app, resources, _ = prod_app_and_dev_app
    assert resources.router_available, "Requires committed Binh Thanh graph"
    client = TestClient(app)
    dev_headers = {"X-Dev-Key": "super-secret-dev-key"}

    # 1. Baseline User Mode route (no floods in prod) & matching Dev baseline at same clock
    user_before = client.get("/api/v1/route", params={"orig": "hang_xanh", "dest": "ftu2", "veh": "SCOOTER_AUTO"})
    assert user_before.status_code == 200
    ub = user_before.json()
    assert ub["mode"] == "prod"
    assert ub["data_source_policy"] == "REAL_ONLY"
    assert ub["weather_forecast"]["freshness"] in ("STALE", "UNAVAILABLE")
    assert ub["verified_flood_count"] == 0

    dev_before = client.get(
        "/api/dev/route",
        params={
            "orig": "hang_xanh",
            "dest": "ftu2",
            "veh": "SCOOTER_AUTO",
            "date": "2026-11-21",
            "time": "10:00",
            "use_demo_scenario": "false",
            "sim_session_id": "demo_session_A",
        },
        headers=dev_headers,
    )
    assert dev_before.status_code == 200
    db_route = dev_before.json()
    midpoint = db_route["coords"][len(db_route["coords"]) // 2]

    # 2. Inject an official 45 cm simulated flood directly on the dev route midpoint in DEV sandbox
    sim_resp = client.post(
        "/api/dev/hazards",
        json={
            "street": "Simulated Flood Midpoint",
            "hazard_type": "FLOOD",
            "depth_cm": 45.0,
            "lat": midpoint[0],
            "lon": midpoint[1],
            "is_official": True,
            "sim_session_id": "demo_session_A",
        },
        headers=dev_headers,
    )
    assert sim_resp.status_code == 200
    assert sim_resp.json()["verified"] is True
    assert sim_resp.json()["environment"] == "dev"

    # 3. Dev route for demo_session_A sees the simulated flood & reroutes
    dev_route = client.get(
        "/api/dev/route",
        params={
            "orig": "hang_xanh",
            "dest": "ftu2",
            "veh": "SCOOTER_AUTO",
            "date": "2026-11-21",
            "time": "10:00",
            "use_demo_scenario": "false",
            "sim_session_id": "demo_session_A",
            "inspect_algo": "true",
        },
        headers=dev_headers,
    )
    assert dev_route.status_code == 200
    dr = dev_route.json()
    assert dr["mode"] == "dev"
    assert dr["verified_flood_count"] == 1
    assert dr["is_rerouted"] is True
    assert dr["coords"] != db_route["coords"]
    assert "algorithm_inspector" in dr
    assert dr["details"]["base_drive_s"] >= 0

    # 4. User Mode MUST STILL BE 100% UNAFFECTED by Dev sandbox!
    user_after = client.get("/api/v1/route", params={"orig": "hang_xanh", "dest": "ftu2", "veh": "SCOOTER_AUTO"})
    assert user_after.status_code == 200
    ua = user_after.json()
    assert ua["verified_flood_count"] == 0
    assert ua["coords"] == ub["coords"]

    # 5. Resetting dev session removes dev hazards cleanly
    reset_resp = client.delete("/api/dev/session/demo_session_A", headers=dev_headers)
    assert reset_resp.status_code == 200
    assert reset_resp.json()["cleared_hazards"] == 1


def test_user_mode_enforces_real_data_policy_and_rejects_simulation_params(prod_app_and_dev_app):
    app, _, _ = prod_app_and_dev_app
    client = TestClient(app)

    # Rejects rain surge in User Mode
    surge_resp = client.get(
        "/api/v1/route",
        params={"orig": "hang_xanh", "dest": "ftu2", "rain_surge_mm_h": 120},
    )
    assert surge_resp.status_code == 400

    # Rejects arbitrary simulation date outside live window in User Mode
    old_date_resp = client.get(
        "/api/v1/route",
        params={"orig": "hang_xanh", "dest": "ftu2", "date": "2020-05-01", "time": "17:30"},
    )
    assert old_date_resp.status_code == 400

    # User news endpoint never returns hardcoded mock articles
    news_resp = client.get("/api/v1/news")
    assert news_resp.status_code == 200
    assert news_resp.json()["data_source_policy"] == "REAL_ONLY"
    assert news_resp.json()["articles"] == []


def test_dual_dev_access_gate_by_key_and_by_dev_role(prod_app_and_dev_app, tmp_path: Path):
    app, resources, _ = prod_app_and_dev_app
    client = TestClient(app)

    # 1. Anonymous without key -> 403
    assert client.get("/api/dev/status").status_code == 403
    assert client.get("/dev").status_code == 403

    # 2. Regular user without key -> 403
    u = client.post("/api/v1/auth/register", json={"username": "normal_user", "password": "password123"})
    u_tok = u.json()["token"]
    assert client.get("/api/dev/status", headers={"Authorization": f"Bearer {u_tok}"}).status_code == 403

    # 3. Valid X-Dev-Key -> 200
    ok_key = client.get("/api/dev/status", headers={"X-Dev-Key": "super-secret-dev-key"})
    assert ok_key.status_code == 200
    assert ok_key.json()["authorized_via"] == "dev_key"

    # 4. Authenticated user with role='dev' -> 200 even without X-Dev-Key
    resources.users.create_user("dev_admin", "devpass123", role="dev")
    login = client.post("/api/v1/auth/login", json={"username": "dev_admin", "password": "devpass123"})
    dev_tok = login.json()["token"]
    ok_role = client.get("/api/dev/status", headers={"Authorization": f"Bearer {dev_tok}"})
    assert ok_role.status_code == 200
    assert ok_role.json()["authorized_via"] == "role"

    # 5. When enable_dev_mode=False, even dev key & dev role are blocked (403)
    disabled_settings = WebSettings(
        env="production",
        enable_dev_mode=False,
        dev_key="super-secret-dev-key",
        db_path=tmp_path / "disabled_dev.db",
        allow_live_network=False,
    )
    disabled_app = create_app(settings=disabled_settings)
    disabled_client = TestClient(disabled_app)
    assert disabled_client.get("/api/dev/status", headers={"X-Dev-Key": "super-secret-dev-key"}).status_code == 403


def test_security_no_repo_file_exposure_and_parse_query_bugfix(prod_app_and_dev_app):
    app, _, _ = prod_app_and_dev_app
    client = TestClient(app)

    # Repo files must NOT be accessible via FastAPI
    for forbidden in ("/server.py", "/configs/earth_engine.local.json", "/.git/config", "/requirements.txt"):
        assert client.get(forbidden).status_code == 404

    # Fixed parse-query returns canonical landmark81 key and routes cleanly
    pq = client.post("/api/v1/parse-query", json={"text": "Từ Hàng Xanh đi Landmark 81 bằng Honda Wave lúc 17h30"})
    assert pq.status_code == 200
    pq_data = pq.json()
    assert pq_data["origin_key"] == "hang_xanh"
    assert pq_data["dest_key"] == "landmark81"
    assert pq_data["vehicle_tier"] == "MOTORBIKE_MANUAL"

    rt = client.get(
        "/api/v1/route",
        params={"orig": pq_data["origin_key"], "dest": pq_data["dest_key"], "veh": pq_data["vehicle_name"]},
    )
    assert rt.status_code == 200
    assert rt.json()["status"] in ("OK", "DEGRADED_DATA", "NO_SAFE_ROUTE")

    # Post-trip ground-truth feedback persists
    fb = client.post(
        "/api/v1/feedback",
        json={
            "origin_lat": 10.8016,
            "origin_lon": 106.7115,
            "dest_lat": 10.7950,
            "dest_lon": 106.7218,
            "vehicle_tier": "MOTORBIKE_MANUAL",
            "h_safe_m": 0.30,
            "predicted_max_depth_m": 0.12,
            "actual_condition": "dry",
            "actual_depth_cm": 0.0,
            "comment": "Đường khô ráo, đi ổn",
        },
    )
    assert fb.status_code == 201
    assert len(client.get("/api/v1/feedback").json()["items"]) == 1


def test_legacy_server_blocks_repo_root_static_exposure():
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("hardened_legacy_server", root / "server.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    with ThreadingHTTPServer(("127.0.0.1", 0), module.SmartRouteHandler) as httpd:
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{httpd.server_port}"
        try:
            for secret_path in ("/server.py", "/configs/earth_engine.local.json", "/.git/config"):
                with pytest.raises(HTTPError) as exc_info:
                    urlopen(base + secret_path, timeout=5)
                assert exc_info.value.code == 404
        finally:
            httpd.shutdown()
            t.join()


def test_dev_hazard_custom_ttl_expiry_and_ingestion_purge(prod_app_and_dev_app):
    import time as _time

    app, _, _ = prod_app_and_dev_app
    client = TestClient(app)
    dev_headers = {"X-Dev-Key": "super-secret-dev-key"}

    resp = client.post(
        "/api/dev/hazards",
        json={
            "street": "TTL Demo Street",
            "hazard_type": "FLOOD",
            "depth_cm": 35.0,
            "lat": 10.8035,
            "lon": 106.7152,
            "is_official": True,
            "ttl_s": 0.1,
            "sim_session_id": "ttl_demo",
        },
        headers=dev_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["verified"] is True

    _time.sleep(0.15)
    purged = client.post("/api/dev/ingestion/run", headers=dev_headers)
    assert purged.status_code == 200
    assert purged.json()["purged_expired"] >= 1

    remaining = client.get(
        "/api/dev/hazards",
        params={"sim_session_id": "ttl_demo"},
        headers=dev_headers,
    )
    assert remaining.status_code == 200
    assert remaining.json()["total"] == 0

"""Tests for Phase 3 (Real RSS crawler, scheduler, departure advisor) & Phase 4 (Modular User/Dev UI)."""

from __future__ import annotations

import io
import sys
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from smartroute.db import Database  # noqa: E402
from smartroute.ingestion import (  # noqa: E402
    BackgroundIngestionScheduler,
    crawl_and_ingest,
    parse_rss_xml,
)
from smartroute.web import RuntimeResources, WebSettings, create_app  # noqa: E402


class _FakeUrlResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


@pytest.fixture
def phase34_env(tmp_path: Path):
    db_file = tmp_path / "phase34.db"
    settings = WebSettings(
        env="production",
        enable_dev_mode=True,
        dev_key="phase34-dev-key",
        db_path=db_file,
        allow_live_network=False,
        enable_scheduler=False,
    )
    db = Database(db_file)
    resources = RuntimeResources(settings, db=db)
    app = create_app(settings=settings, resources=resources)
    return app, resources


def test_rss_crawler_parses_xml_deduplicates_and_publishes_to_prod_db(phase34_env):
    app, resources = phase34_env
    now_dt = datetime.now(timezone.utc)
    fresh_pub = format_datetime(now_dt - timedelta(minutes=20))
    old_pub = format_datetime(now_dt - timedelta(hours=10))

    sample_rss = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>VnExpress Thời sự</title>
        <item>
          <title>Đường Ung Văn Khiêm Bình Thạnh ngập sâu 35cm giờ tan tầm</title>
          <link>https://vnexpress.net/ung-van-khiem-ngap-1</link>
          <guid>vne-flood-001</guid>
          <pubDate>{fresh_pub}</pubDate>
          <description>Triều cường kết hợp mưa lớn làm đường Ung Văn Khiêm ngập 35cm, nhiều xe chết máy.</description>
        </item>
        <item>
          <title>Giá vàng trong nước tăng nhẹ đầu tuần</title>
          <link>https://vnexpress.net/gia-vang-1</link>
          <guid>vne-gold-002</guid>
          <pubDate>{fresh_pub}</pubDate>
          <description>Thị trường vàng biến động theo thế giới.</description>
        </item>
        <item>
          <title>Đường Nguyễn Gia Trí D2 Bình Thạnh ngập 30cm đêm qua</title>
          <link>https://vnexpress.net/d2-ngap-old</link>
          <guid>vne-flood-old-003</guid>
          <pubDate>{old_pub}</pubDate>
          <description>Nước ngập nửa bánh xe đoạn D2.</description>
        </item>
      </channel>
    </rss>""".encode()

    parsed_items = parse_rss_xml(sample_rss, "VnExpress")
    assert len(parsed_items) == 3

    def fake_opener(_req, timeout=12.0):
        return _FakeUrlResponse(sample_rss)

    summary = crawl_and_ingest(
        resources,
        feeds=(("VnExpress", "https://vnexpress.net/rss/thoi-su.rss"),),
        opener=fake_opener,
        now_epoch=now_dt.timestamp(),
    )
    assert summary["fetched_total"] == 3
    assert summary["matched_total"] == 2  # Fresh + Old Binh Thanh flood; gold article skipped
    assert summary["published_total"] == 1  # Only fresh article auto-published to active overlay

    # Re-crawling same feed must deduplicate cleanly in rss_articles
    crawl_and_ingest(
        resources,
        feeds=(("VnExpress", "https://vnexpress.net/rss/thoi-su.rss"),),
        opener=fake_opener,
        now_epoch=now_dt.timestamp(),
    )
    client = TestClient(app)
    news_resp = client.get("/api/v1/news")
    assert news_resp.status_code == 200
    articles = news_resp.json()["articles"]
    assert len(articles) == 2
    assert any("Ung Văn Khiêm" in a["title"] and a["status"] == "published" for a in articles)

    # Fresh RSS flood is active in prod hazards
    haz_resp = client.get("/api/v1/hazards?status=verified")
    assert haz_resp.status_code == 200
    assert haz_resp.json()["total"] >= 1


def test_scheduler_run_once_purges_expired_and_updates_status(phase34_env):
    _, resources = phase34_env
    scheduler = BackgroundIngestionScheduler(resources)
    res = scheduler.run_once(include_rss=False, include_weather=False)
    assert res["purged_expired"] == 0
    assert scheduler.status_dict()["last_cleanup_run"] is not None
    assert scheduler.is_running is False


def test_departure_advisor_user_real_only_vs_dev_scenario(phase34_env):
    app, resources = phase34_env
    assert resources.router_available
    client = TestClient(app)

    u_resp = client.get(
        "/api/v1/departure-advisor",
        params={"orig": "hang_xanh", "dest": "ftu2", "horizon_min": 60, "step_min": 30},
    )
    assert u_resp.status_code == 200
    ud = u_resp.json()
    assert ud["mode"] == "prod"
    assert ud["data_source_policy"] == "REAL_ONLY"
    assert len(ud["slots"]) == 3
    assert any(s["is_golden"] for s in ud["slots"])

    d_resp = client.get(
        "/api/dev/departure-advisor",
        params={
            "orig": "hang_xanh",
            "dest": "ftu2",
            "date": "2026-11-21",
            "time": "17:30",
            "horizon_min": 60,
            "step_min": 30,
        },
        headers={"X-Dev-Key": "phase34-dev-key"},
    )
    assert d_resp.status_code == 200
    dd = d_resp.json()
    assert dd["mode"] == "dev"
    assert dd["data_source_policy"] == "DEV_SIMULATION"
    assert len(dd["slots"]) == 3


def test_dev_login_unlock_flow_and_separated_user_dev_html(phase34_env):
    app, _ = phase34_env
    client = TestClient(app)

    # 1. '/' serves the integrated SmartRoute UI (smartroute_demo.html) + legacy user UI remains at /user-legacy
    home = client.get("/")
    assert home.status_code == 200
    assert home.headers.get("X-SmartRoute-Mode") == "user"
    assert "/api/route" in home.text
    assert "/api/m5_flood_map" in home.text
    assert "/api/hf_analyze" in home.text

    legacy_home = client.get("/user-legacy")
    assert legacy_home.status_code == 200
    assert "/static/js/user_app.js" in legacy_home.text
    assert "dev_workbench.js" not in legacy_home.text

    # 2. Static modular assets & PWA files serve cleanly
    for asset_path in (
        "/manifest.json",
        "/smartroute_icon.svg",
        "/static/css/base.css",
        "/static/js/map_core.js",
        "/static/js/auth_vehicle.js",
        "/static/js/geocoder_search.js",
        "/static/manifest.json",
        "/static/sw.js",
        "/api/v1/offline-graph",
    ):
        assert client.get(asset_path).status_code == 200

    # 3. '/dev' is blocked before unlock; '/dev-login' serves unlock UI
    assert client.get("/dev").status_code == 403
    login_page = client.get("/dev-login")
    assert login_page.status_code == 200
    assert "/api/dev/auth/unlock" in login_page.text

    # 4. Wrong dev key fails; valid dev key sets cookie and unlocks '/dev'
    assert client.post("/api/dev/auth/unlock", json={"dev_key": "wrong"}).status_code == 403
    ok = client.post("/api/dev/auth/unlock", json={"dev_key": "phase34-dev-key"})
    assert ok.status_code == 200
    assert ok.json()["unlocked"] is True

    dev_page = client.get("/dev")
    assert dev_page.status_code == 200
    assert dev_page.headers.get("X-SmartRoute-Mode") == "dev"
    assert "/static/js/dev_workbench.js" in dev_page.text
    assert "sliderHSafe" in dev_page.text
    assert "btnDropSimFlood" in dev_page.text
    assert "btnResetSandbox" in dev_page.text
    assert "btnInjectRain" not in dev_page.text
    assert "btnTriggerIngestion" not in dev_page.text
    assert "algoInspectorBox" not in dev_page.text
    assert "devProvenance" not in dev_page.text
    assert "btnDropSimFlood" in client.get("/dev/workbench").text

    # 5. Triggering dev ingestion pass works cleanly via cookie auth
    ing = client.post("/api/dev/ingestion/run")
    assert ing.status_code == 200
    assert "purged_expired" in ing.json()
    assert time.time() >= ing.json()["ran_at_epoch"] - 5.0


def test_shared_rain_and_verified_reports_across_sessions(phase34_env, monkeypatch):
    app, resources = phase34_env
    dev, user, observer = (TestClient(app) for _ in range(3))
    for client, username in [(dev, "reporter1"), (user, "reporter2")]:
        assert client.post("/api/v1/auth/register", json={"username":username, "password":"test-shared"}).is_success
        assert client.post("/api/v1/auth/login", json={"username":username, "password":"test-shared"}).is_success
    assert dev.post("/api/dev/auth/unlock", json={"dev_key":"phase34-dev-key"}).is_success
    report = {"text":"Đường Ung Văn Khiêm ngập 30 cm"}
    assert not dev.post("/api/parse_hazard", data=report).json()["verified"]
    assert not dev.post("/api/parse_hazard", data=report).json()["verified"]
    assert user.post("/api/parse_hazard", data=report).json()["verified"]
    assert observer.get("/api/shared-conditions").json()["verified_floods"]

    assert observer.put("/api/dev/shared-rain", json={"intensity":120}).status_code == 403
    assert dev.put("/api/dev/shared-rain", json={"intensity":120}).is_success
    assert observer.get("/api/shared-conditions").json()["rain_surge_mm_h"] == 120
    monkeypatch.setattr(resources, "plan_integrated_route", lambda **kwargs: kwargs)
    monkeypatch.setattr(resources, "build_integrated_flood_map", lambda **kwargs: kwargs)
    for endpoint in ["/api/route", "/api/m5_flood_map"]:
        assert observer.get(endpoint).json()["rain_surge_mm_h"] == 120
    assert dev.put("/api/dev/shared-rain", json={"intensity":0}).is_success
    assert observer.get("/api/route").json()["rain_surge_mm_h"] == 0
    assert observer.get("/api/shared-conditions").json()["verified_floods"]

    # Dev Sandbox dropping a flood with share_with_user=True is visible to User sessions
    drop = dev.post(
        "/api/dev/hazards",
        json={
            "street": "Dev Dropped Flood",
            "hazard_type": "FLOOD",
            "depth_cm": 45.0,
            "lat": 10.8055,
            "lon": 106.7165,
            "is_official": True,
            "sim_session_id": "shared_demo_session",
            "share_with_user": True,
        },
    )
    assert drop.status_code == 200
    assert drop.json()["verified"] is True
    assert drop.json()["shared_with_user"] is True
    shared_after_drop = observer.get("/api/shared-conditions").json()["verified_floods"]
    assert any(abs(f["lat"] - 10.8055) < 1e-4 and abs(f["lon"] - 106.7165) < 1e-4 for f in shared_after_drop)

    # Resetting Dev Sandbox with include_shared=true clears dev-injected floods & resets rain, keeping crowd reports
    assert dev.put("/api/dev/shared-rain", json={"intensity":90}).is_success
    reset = dev.delete("/api/dev/session/shared_demo_session", params={"include_shared": "true"})
    assert reset.status_code == 200
    assert reset.json()["cleared_shared_hazards"] == 1
    assert reset.json()["rain_surge_mm_h"] == 0.0
    after_reset = observer.get("/api/shared-conditions").json()
    assert after_reset["rain_surge_mm_h"] == 0.0
    assert not any(abs(f["lat"] - 10.8055) < 1e-4 and abs(f["lon"] - 106.7165) < 1e-4 for f in after_reset["verified_floods"])
    assert len(after_reset["verified_floods"]) >= 1  # real crowd report remains intact


def test_merged_integrated_server_endpoints_on_fastapi(phase34_env):
    """Verify all features merged from server.py work seamlessly on FastAPI."""
    app, _ = phase34_env
    client = TestClient(app)

    # Health exposes merged capabilities
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["ui_mode"] == "integrated_demo"

    # Vehicles (/api/vehicles) backed by SQLite catalog
    veh_all = client.get("/api/vehicles")
    assert veh_all.status_code == 200
    assert veh_all.json()["total_vehicles"] > 0
    veh_q = client.get("/api/vehicles", params={"q": "Honda Vision"})
    assert veh_q.status_code == 200
    assert veh_q.json()["matched"] is not None

    # Hydrology (/api/hydrology)
    hydro = client.get("/api/hydrology", params={"date": "2026-11-21", "time": "17:30"})
    assert hydro.status_code == 200
    assert "zones" in hydro.json()

    # Integrated Route (/api/route)
    rt = client.get(
        "/api/route",
        params={"orig": "hang_xanh", "dest": "ftu2", "veh": "SCOOTER_AUTO", "date": "2026-11-21", "time": "17:30"},
    )
    assert rt.status_code == 200
    rt_data = rt.json()
    assert rt_data["status"] in ("OK", "SAFE", "REROUTED", "DEGRADED_DATA", "NO_SAFE_ROUTE")
    assert "hydrology" in rt_data
    assert len(rt_data["coords"]) > 1

    # Geocoder & Reverse Geocoder (/api/geocode, /api/reverse_geocode, /api/v1/reverse-geocode)
    geo = client.get("/api/geocode", params={"q": "Hàng Xanh", "limit": 5})
    assert geo.status_code == 200
    assert "results" in geo.json()
    rgeo = client.get("/api/reverse_geocode", params={"lat": 10.8016, "lon": 106.7115})
    assert rgeo.status_code == 200
    assert rgeo.json()["ok"] is True
    assert client.get("/api/v1/reverse-geocode", params={"lat": 10.8016, "lon": 106.7115}).status_code == 200

    # Translate (/api/translate GET & POST, /api/v1/translate)
    tr_post = client.post("/api/translate", json={"text": "Đường ngập sâu", "source": "vi", "target": "en"})
    assert tr_post.status_code == 200
    assert tr_post.json()["translated_text"] == "Đường ngập sâu"  # offline mode preserves text
    tr_v1 = client.post("/api/v1/translate", json={"text": "Xin chào", "source": "vi", "target": "en"})
    assert tr_v1.status_code == 200

    # HF Analyzer (/api/hf_analyze & /api/v1/hf-analyze)
    hf = client.post("/api/hf_analyze", json={"text": "Đường Ung Văn Khiêm ngập sâu xe chết máy"})
    assert hf.status_code == 200
    assert hf.json()["status"] == "OK"
    assert hf.json()["urgency_level"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
    assert client.post("/api/v1/hf-analyze", json={"text": "Ngập sâu 40cm"}).json()["status"] == "OK"

    # Parse query (/api/parse_query GET & POST)
    pq = client.get("/api/parse_query", params={"text": "Từ Hàng Xanh đi Landmark 81 bằng Honda Wave lúc 17h30"})
    assert pq.status_code == 200
    assert pq.json()["origin_key"] == "hang_xanh"
    assert pq.json()["dest_key"] == "landmark81"

    # Parse hazard (/api/parse_hazard POST form-urlencoded like smartroute_demo.html) & consensus (/api/consensus)
    ph = client.post(
        "/api/parse_hazard",
        data={"text": "Chỗ này ngập 35 cm", "lat": "10.8035", "lon": "106.7152"},
    )
    assert ph.status_code == 200
    assert ph.json().get("ignored") is not True
    assert "hf_analysis" in ph.json()

    # N-01: GET is rejected; POST without a dev key is never official.
    assert client.get("/api/consensus", params={"depth": 35}).status_code == 405
    cons = client.post(
        "/api/consensus",
        data={"street": "Ung Văn Khiêm", "depth": 35, "lat": 10.8062, "lon": 106.7165, "official": "true"},
    )
    assert cons.status_code == 200
    assert "consensus_probability" in cons.json()
    assert cons.json()["is_official"] is False and cons.json()["depth_cm"] == 35
    assert client.post("/api/consensus", data={"depth": "nan"}).status_code == 400

    # M5 Flood Map (/api/m5_flood_map) with street-level aggregation
    fmap = client.get(
        "/api/m5_flood_map",
        params={"date": "2026-11-21", "time": "17:30", "radius_m": 2000, "live": "0"},
    )
    assert fmap.status_code == 200
    fm_data = fmap.json()
    assert fm_data["status"] == "OK"
    assert "streets" in fm_data and "segments" in fm_data
    assert "total_named_streets" in fm_data["summary"]

    # M5 Forecast (/api/m5_forecast & /api/v1/m5-forecast)
    m5f = client.get(
        "/api/m5_forecast",
        params={"lat": 10.8016, "lon": 106.7115, "date": "2026-11-21", "time": "17:30", "live": "0"},
    )
    assert m5f.status_code == 200
    assert m5f.json()["status"] == "OK"
    assert "forecast" in m5f.json() and "window" in m5f.json()
    assert client.get(
        "/api/v1/m5-forecast",
        params={"lat": 10.8016, "lon": 106.7115, "date": "2026-11-21", "time": "17:30", "live": "0"},
    ).json()["status"] == "OK"

    # Safety Buffer (/api/safety_buffer POST JSON like smartroute_demo.html)
    sb = client.post(
        "/api/safety_buffer",
        json={
            "orig": "hang_xanh",
            "dest": "ftu2",
            "date": "2026-11-21",
            "time": "17:30",
            "rain_surge_mm_h": 120.0,
            "surge_pre_min": 25.0,
        },
    )
    assert sb.status_code == 200
    assert sb.json()["status"] == "OK"
    assert "alert_level" in sb.json() and "escape_branches" in sb.json()

    # Departure Advisor (/api/departure_advisor)
    da = client.get(
        "/api/departure_advisor",
        params={"orig": "hang_xanh", "dest": "ftu2", "date": "2026-11-21", "time": "17:30", "horizon_min": 60, "step_min": 30},
    )
    assert da.status_code == 200
    assert len(da.json()["slots"]) == 3
    assert "m5_engine" in da.json()

    # RSS Flood News (/api/rss_flood_news)
    rss = client.get("/api/rss_flood_news", params={"fallback": "1"})
    assert rss.status_code == 200
    assert "articles" in rss.json()

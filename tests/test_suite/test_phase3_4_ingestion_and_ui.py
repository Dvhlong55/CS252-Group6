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

    # 1. User App at '/' is lightweight (< 25 KB), has GPS nav & real UI, NO Dev simulation controls
    home = client.get("/")
    assert home.status_code == 200
    assert home.headers.get("X-SmartRoute-Mode") == "user"
    assert len(home.content) < 25_000
    assert "/static/js/user_app.js" in home.text
    assert "/static/js/gps_nav.js" in home.text
    assert "dev_workbench.js" not in home.text
    assert "btnInjectRain" not in home.text

    # 2. Static modular assets & PWA files serve cleanly
    for asset_path in (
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
    assert "btnInjectRain" in dev_page.text
    assert "algoInspectorBox" in dev_page.text

    # 5. Triggering dev ingestion pass works cleanly via cookie auth
    ing = client.post("/api/dev/ingestion/run")
    assert ing.status_code == 200
    assert "purged_expired" in ing.json()
    assert time.time() >= ing.json()["ran_at_epoch"] - 5.0

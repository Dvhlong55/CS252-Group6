"""Regression tests for GPS-default origin, 1km flood cache, optional destination, and trip-safe flood map."""

from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

from fastapi.responses import FileResponse

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from smartroute.db import Database  # noqa: E402
from smartroute.web import RuntimeResources, WebSettings, create_app  # noqa: E402
from smartroute.web.services import VN_TZ  # noqa: E402


def test_smartroute_demo_html_gps_1km_cache_and_optional_dest():
    html_path = REPO_ROOT / "smartroute_demo.html"
    assert html_path.exists()
    content = html_path.read_text(encoding="utf-8")

    assert "const GPS_FLOOD_REFRESH_METERS = 1000;" in content
    assert "const FLOOD_CACHE_KEY = 'smartroute_demo_flood_cache_v1';" in content
    assert "let originIsManual = false;" in content
    assert "function clearRouteDisplayForFloodOnly(" in content
    assert "function initGpsAndFloodCache()" in content
    assert "executeRouting({ skipFloodMap: true })" in content
    assert "if (isSimulating) return;" in content

    # Auth login button moved inside Settings modal; outer header button & M5 weather bar removed
    assert 'id="authHeaderBtn"' not in content
    assert 'id="settingsSignInBtn"' in content
    assert 'id="settingsAccountLoggedIn"' in content
    assert 'id="authModal"' in content
    assert "function openAuthModal(" in content
    assert 'id="swapOriginDestBtn"' in content
    assert "function swapOriginDest()" in content
    assert 'id="m5WeatherStatusBar"' not in content

    # updateSummaryText must not force Hang Xanh / FTU2 defaults when fields are empty
    m = re.search(r"function updateSummaryText\(\)\s*\{[\s\S]*?\n\s*\}", content)
    assert m is not None
    summary_fn = m.group(0)
    assert "|| 'hang_xanh'" not in summary_fn
    assert "|| 'ftu2'" not in summary_fn


def test_user_legacy_ui_gps_1km_cache_and_optional_dest():
    user_html = (REPO_ROOT / "web" / "static" / "user.html").read_text(encoding="utf-8")
    map_core_js = (REPO_ROOT / "web" / "static" / "js" / "map_core.js").read_text(encoding="utf-8")
    user_app_js = (REPO_ROOT / "web" / "static" / "js" / "user_app.js").read_text(encoding="utf-8")

    assert 'value="Ngã tư Hàng Xanh"' not in user_html
    assert 'value="ĐH Ngoại Thương CS2"' not in user_html
    assert 'id="btnClearOrigin"' in user_html
    assert 'id="btnClearDest"' in user_html

    assert "function renderOriginOnly(" in map_core_js
    assert "renderOriginOnly," in map_core_js

    assert "const GPS_FLOOD_REFRESH_METERS = 1000;" in user_app_js
    assert "const FLOOD_CACHE_KEY = 'smartroute_user_flood_cache_v1';" in user_app_js
    assert "let originIsManual = false;" in user_app_js
    assert "function startIdleGpsTracking()" in user_app_js
    assert "function enterFloodOnlyMode(" in user_app_js
    assert "runRouting({ skipFloodMap: true })" in user_app_js
    assert "if (navigatorCtrl && navigatorCtrl.isRunning()) return;" in user_app_js
    assert "force_refresh" not in user_app_js


def test_flood_map_endpoints_work_without_destination(tmp_path: Path):
    db_file = tmp_path / "gps_ux.db"
    settings = WebSettings(
        env="production",
        enable_dev_mode=False,
        db_path=db_file,
        allow_live_network=False,
        enable_scheduler=False,
    )
    res = RuntimeResources(settings, db=Database(db_file))
    app = create_app(settings=settings, resources=res)

    d_v1 = res.build_flood_map(
        mode="prod",
        center_lat=10.8045,
        center_lon=106.7145,
        depart_dt_vn=datetime.now(VN_TZ),
        veh_query="SCOOTER_AUTO",
        fallback_tier="SCOOTER_AUTO",
        custom_h_safe_m=None,
        radius_m=5000.0,
    )
    assert d_v1["status"] in ("OK", "DEGRADED", "M5_UNAVAILABLE")
    if d_v1["status"] == "OK":
        assert d_v1["radius_m"] == 5000
        assert isinstance(d_v1["segments"], list)

    d_m5 = res.build_integrated_flood_map(
        lat=10.8045,
        lon=106.7145,
        radius_m=5000.0,
        live_param="0",
    )
    assert d_m5["status"] == "OK"
    assert d_m5["radius_m"] == 5000
    assert isinstance(d_m5["segments"], list)

    routes_by_path = {getattr(r, "path", None): r for r in app.routes}
    home_resp = routes_by_path["/"].endpoint()
    assert isinstance(home_resp, FileResponse)
    home_text = Path(home_resp.path).read_text(encoding="utf-8")
    assert 'id="authHeaderBtn"' not in home_text
    assert 'id="settingsSignInBtn"' in home_text
    assert 'id="swapOriginDestBtn"' in home_text

    legacy_resp = routes_by_path["/user-legacy"].endpoint()
    assert isinstance(legacy_resp, FileResponse)
    legacy_text = Path(legacy_resp.path).read_text(encoding="utf-8")
    assert 'id="btnAccount"' in legacy_text
    assert 'id="btnSwapEndpoints"' in legacy_text

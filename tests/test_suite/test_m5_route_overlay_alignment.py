"""Regression tests ensuring /api/route avoids M5 red-flooded segments by default."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

from smartroute.db import Database  # noqa: E402
from smartroute.web import RuntimeResources, WebSettings, create_app  # noqa: E402


def test_integrated_ui_requests_m5_overlay():
    html = (REPO_ROOT / "smartroute_demo.html").read_text(encoding="utf-8")
    assert "m5_overlay: '1'" in html
    assert "function floodSeverityColor(depthCm, hSafeCm = 20)" in html


def test_integrated_route_avoids_m5_impassable_segments_by_default(tmp_path: Path):
    db_file = tmp_path / "m5_align.db"
    settings = WebSettings(
        env="production",
        enable_dev_mode=False,
        db_path=db_file,
        allow_live_network=False,
        enable_scheduler=False,
        rate_limit_routes_per_min=500,
    )
    res = RuntimeResources(settings, db=Database(db_file))
    app = create_app(settings=settings, resources=res)
    client = TestClient(app)

    # High-tide timestamp with many M5 segments >= 20 cm in Binh Thanh.
    fmap = client.get(
        "/api/m5_flood_map",
        params={"date": "2026-12-12", "time": "19:00", "veh": "SCOOTER_AUTO", "live": "0"},
    ).json()
    assert fmap["status"] == "OK"
    blocked_edges = {seg["edge_id"] for seg in fmap["segments"] if not seg["passable"]}
    assert blocked_edges, "Expected impassable M5 segments during high tide"

    # Boundary consistency: any segment with depth_cm >= h_safe_cm must be impassable.
    h_safe_cm = fmap["h_safe_cm"]
    for seg in fmap["segments"]:
        assert seg["passable"] is (seg["depth_cm"] < h_safe_cm)

    # Default /api/route (without passing m5_overlay explicitly) must fuse M5 and never cross blocked edges.
    for orig, dest in (("hang_xanh", "thanh_da"), ("ba_chieu", "landmark81"), ("hang_xanh", "binh_trieu")):
        route = client.get(
            "/api/route",
            params={"orig": orig, "dest": dest, "veh": "SCOOTER_AUTO", "date": "2026-12-12", "time": "19:00"},
        ).json()
        assert route["status"] in ("OK", "DEGRADED_DATA", "NO_SAFE_ROUTE")
        crossed = [e for e in route.get("edges", []) if e in blocked_edges]
        assert crossed == [], f"{orig}->{dest} crossed M5 blocked edges: {crossed[:5]}"

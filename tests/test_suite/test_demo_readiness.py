"""Demo-readiness regressions found while exercising server.py for the W10 demo."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _run_without_utf8_mode(code: str) -> subprocess.CompletedProcess[str]:
    """Run ``code`` the way a default Windows console does (no UTF-8 mode).

    ``-X warn_default_encoding -W error::EncodingWarning`` turns any ``open()``
    that relies on the locale code page into an error on every OS, so the test
    also catches the Windows cp1252 crash on Linux/macOS CI.
    """
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), env.get("PYTHONPATH", "")])
    return subprocess.run(
        [sys.executable, "-X", "utf8=0", "-X", "warn_default_encoding",
         "-W", "error::EncodingWarning", "-c", code],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120,
    )


def test_routing_config_loads_without_utf8_mode():
    """routing_config.yaml contains Vietnamese (QĐ…) text; loading it must not
    depend on the OS locale, otherwise `python server.py` dies on Windows."""
    proc = _run_without_utf8_mode(
        "from smartroute.routing.config import CONFIG; assert CONFIG['traffic']"
    )
    assert proc.returncode == 0, proc.stderr[-2000:]


# --- server.py handlers (same harness as test_m5_server_integration.py) ------

@pytest.fixture(scope="module")
def srv():
    spec = importlib.util.spec_from_file_location("demo_readiness_server", ROOT / "server.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.ROUTER_AVAILABLE, "Requires committed Binh Thanh graph"
    return module


def _call(module, method_name: str, payload: str) -> dict:
    captured: list[dict] = []
    handler = SimpleNamespace(send_json_response=captured.append)
    getattr(module.SmartRouteHandler, method_name)(handler, payload)
    assert len(captured) == 1
    return json.loads(json.dumps(captured[0], allow_nan=False))


def test_advisor_never_labels_a_verified_route_as_danger(srv):
    """Demo OD Ung Van Khiem -> Hang Xanh on the 2025-11-03 flood evening: the
    planner finds a route with H < H_safe on every edge (I1), so the slot is
    SAFE or REROUTED, never DANGER_FLOOD (report I1; INVENTORY section F)."""
    res = _call(srv, "handle_departure_advisor_api", urlencode(dict(
        orig="ung_van_khiem", dest="hang_xanh", date="2025-11-03", time="18:00",
        vehicle="Honda Vision", tier="SCOOTER_AUTO", h_safe="20",
    )))
    routed = [s for s in res["slots"] if s["distance_m"] is not None]
    assert routed, "expected at least one slot with a planned route"
    for s in routed:
        assert s["route_max_depth_cm"] < res["h_safe_cm"]
        assert s["status"] in ("SAFE", "REROUTED"), s


def test_advisor_slots_carry_arrival_time_and_flood_points(srv):
    """Report output 4 / INVENTORY B7: each DepartureSlot has t0, t_arrival,
    ETA and n_flood; the UI prints "Đến nơi HH:MM · N điểm ngập" from them."""
    res = _call(srv, "handle_departure_advisor_api", urlencode(dict(
        orig="hang_xanh", dest="ftu2", date="2025-11-03", time="17:30",
        vehicle="Honda Vision", tier="SCOOTER_AUTO", h_safe="20",
    )))
    routed = [s for s in res["slots"] if s["distance_m"] is not None]
    assert routed
    for s in routed:
        assert isinstance(s["n_flood"], int) and s["n_flood"] >= 0
        assert s["arrive_at"] is not None
        h, m = map(int, s["time"].split(":"))
        expected = (h * 60 + m + s["eta_minutes"]) % (24 * 60)
        ah, am = map(int, s["arrival_time"].split(":"))
        assert abs((ah * 60 + am) - expected) <= 1, s


def test_advisor_recommends_earliest_arrival_not_shortest_ride(srv):
    """QĐ17 / T4b: the recommended (golden) slot is the earliest arrival t0 + ETA
    among routed slots, as in services._rank_departure_slots. Ranking by in-vehicle
    ETA alone told users to leave 2 h later to 'save 2.5 min' (DEMO_CHECK)."""
    res = _call(srv, "handle_departure_advisor_api", urlencode(dict(
        orig="landmark81", dest="ftu2", date="2025-11-06", time="17:00",
        vehicle="Honda Vision", tier="SCOOTER_AUTO", h_safe="20",
    )))
    routed = [s for s in res["slots"] if s["arrive_at"] is not None and s["status"] != "NO_SAFE_ROUTE"]
    assert routed
    golden = [s for s in res["slots"] if s["is_golden"]]
    assert len(golden) == 1
    assert golden[0]["arrive_at"] == min(s["arrive_at"] for s in routed), golden[0]
    assert res["optimal_time"] == golden[0]["time"]


def test_advisor_text_never_claims_zero_minutes_earlier(srv):
    """A later slot that ties leaving now on arrival must not read "sớm hơn 0.0 phút";
    a later arrival (leaving now has no safe route) gets no "earlier" claim at all."""
    phrase = srv._advisor_arrival_phrase
    assert phrase(2.5) == " đến nơi sớm hơn 2.5 phút so với đi ngay"
    assert phrase(0.0) == " đến nơi cùng lúc với đi ngay"
    assert phrase(round(0.04, 1)) == " đến nơi cùng lúc với đi ngay"
    assert phrase(round(-0.04, 1)) == " đến nơi cùng lúc với đi ngay"  # -0.0
    assert phrase(-3.0) == ""
    for v in (0.0, -0.0, -3.0):
        assert "sớm hơn" not in phrase(v)

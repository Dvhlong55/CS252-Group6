"""Final report (30/11/2026) conformance: M1, M4, M6, M11, M12 and the web API.

Each test names the report decision (QĐ) it pins down.
"""

from __future__ import annotations

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from smartroute.alerts.proximity import (  # noqa: E402
    LOOKAHEAD_TIME_S,
    AlertLevel,
    check_route_proximity_alerts,
    evaluate_edge_hazard,
)
from smartroute.crowd_consensus.filter import TAU_CONF, CrowdConsensusFilter, HazardReport  # noqa: E402
from smartroute.db import Database  # noqa: E402
from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay  # noqa: E402
from smartroute.hazard_parser.models import ParsedHazardReport  # noqa: E402
from smartroute.hazard_parser.query_parser import (  # noqa: E402
    ALPHA_MODES,
    VEHICLE_CONFIGS,
    UserQueryGuardrails,
    UserQueryParser,
    parse_user_query,
)
from smartroute.routing.config import CONFIG  # noqa: E402
from smartroute.routing.types import HazardState as RouteHazard  # noqa: E402
from smartroute.routing.types import Vehicle  # noqa: E402
from smartroute.underpass.graph_source import extract_from_graph  # noqa: E402
from smartroute.underpass.matcher import HEAVY_RAIN_MM_H, warnings_for_route  # noqa: E402
from smartroute.web import RuntimeResources, WebSettings, create_app  # noqa: E402
from smartroute.web.services import data_reason_codes, resolve_alpha  # noqa: E402

REF = datetime(2026, 11, 30, 16, 0)


# ---------------------------------------------------------------- QĐ16 / QĐ3B
def test_parser_vehicle_table_matches_routing_h_safe():
    for tier, (_, h_safe) in VEHICLE_CONFIGS.items():
        assert h_safe == CONFIG["vehicles"][tier]["h_safe_m"] == Vehicle(tier).h_safe


@pytest.mark.parametrize(
    "text,tier,h_safe",
    [
        ("đi xe số Wave tới hutech", "MOTORBIKE_MANUAL", 0.30),
        ("lái ô tô vios tới hutech", "SEDAN", 0.25),
        ("đi fortuner tới hutech", "SUV", 0.50),
        ("chạy xe Vision tới hutech", "SCOOTER_AUTO", 0.20),
    ],
)
def test_parser_maps_vehicle_class_to_h_safe(text, tier, h_safe):
    out = parse_user_query(text, reference_time=REF)
    assert out["vehicle"] == out["vehicle_class"] == tier
    assert out["H_safe"] == h_safe


@pytest.mark.parametrize(
    "text,alpha,mode",
    [
        ("đi xe Vision tới hutech, ưu tiên an toàn", 0.30, "SAFE"),
        ("đi xe Vision tới hutech né ngập", 0.30, "SAFE"),
        ("đi gấp tới hutech", 0.85, "URGENT"),
        ("đường nhanh nhất tới hutech", 0.85, "URGENT"),
        ("đi với bạn tới hutech", 0.60, "BALANCED"),  # "với" is not "vội"
        ("tới hutech", 0.60, "BALANCED"),
    ],
)
def test_parser_alpha_follows_qd5_semantics(text, alpha, mode):
    out = parse_user_query(text, reference_time=REF)
    assert out["alpha"] == pytest.approx(alpha) and out["alpha_mode"] == mode


def test_guardrails_clamp_alpha_to_report_domain():
    low, ok, warnings = UserQueryGuardrails.validate_and_clamp_query(
        {"alpha": 0.05, "departure_time": "07:00", "vehicle": "SEDAN"}
    )
    assert low["alpha"] == 0.20 and not ok and warnings
    high, _, _ = UserQueryGuardrails.validate_and_clamp_query(
        {"alpha": 3, "departure_time": "07:00", "vehicle": "SEDAN"}
    )
    assert high["alpha"] == 1.0
    legacy, _, _ = UserQueryGuardrails.validate_and_clamp_query(
        {"alpha": 0.6, "departure_time": "07:00", "vehicle_class": "suv_pickup"}
    )
    assert legacy["vehicle"] == "SUV" and legacy["H_safe"] == 0.50


def test_report_sample_query_is_understood():
    out = parse_user_query(
        "Tầm 17h00 chạy xe Vision từ Ngã tư Hàng Xanh qua Cầu Sài Gòn, ưu tiên an toàn cho xe.",
        reference_time=REF,
    )
    assert (out["origin"], out["destination"]) == ("Ngã tư Hàng Xanh", "Cầu Sài Gòn")
    assert out["departure_time"] == "17:00"
    assert (out["vehicle"], out["H_safe"], out["alpha_mode"]) == ("SCOOTER_AUTO", 0.20, "SAFE")


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def test_llm_semantic_parser_uses_json_mode_and_never_takes_h_safe(monkeypatch):
    import requests

    sent = {}

    def fake_post(url, **kwargs):
        sent.update(url=url, **kwargs)
        text = '{"origin":"hutech","destination":"landmark 81","departure_time":"07:30","vehicle_class":"SUV","alpha":0.3,"H_safe":0.05}'
        return _Response({"candidates": [{"content": {"parts": [{"text": text}]}}]})

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(requests, "post", fake_post)
    out = UserQueryParser().parse("đi fortuner", use_llm=True, reference_time=REF)
    assert sent["json"]["generationConfig"]["responseMimeType"] == "application/json"
    assert out["parser_mode"] == "llm_guarded"
    assert (out["origin"], out["destination"]) == ("HUTECH", "Landmark 81")
    assert out["vehicle"] == "SUV" and out["H_safe"] == 0.50  # deterministic table, not the LLM's 0.05
    assert out["alpha"] == 0.30


def test_llm_timeout_falls_back_to_regex(monkeypatch):
    import requests

    def boom(*_a, **_k):
        raise requests.Timeout("offline")

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(requests, "post", boom)
    started = time.perf_counter()
    out = UserQueryParser().parse("đi gấp bằng xe số tới hutech", use_llm=True, reference_time=REF)
    assert out["parser_mode"] == "regex_fallback"
    assert out["vehicle"] == "MOTORBIKE_MANUAL" and out["alpha_mode"] == "URGENT"
    assert time.perf_counter() - started < 0.2  # report: regex fallback within 0.2 s


def test_hazard_schema_has_report_fields():
    rep = ParsedHazardReport(street_name="Ung Văn Khiêm", depth_m=0.25, is_official_bulletin=True)
    out = rep.to_dict()
    assert out["estimated_depth_cm"] == 25.0 and out["source_type"] == "official"
    assert {"street_name", "severity"} <= set(out)


# ---------------------------------------------------------------- QĐ14
def _report(reporter: str, conf: float = 0.8, dt: float = 0.0, dlat: float = 0.0) -> HazardReport:
    return HazardReport(
        street="Ung Văn Khiêm", depth_m=0.3, timestamp=1000.0 + dt,
        latitude=10.8062 + dlat, longitude=106.7165, confidence=conf, reporter_id=reporter,
    )


def test_consensus_needs_two_distinct_accounts_by_default():
    f = CrowdConsensusFilter()
    verified, _, _ = f.evaluate(_report("same"), [_report("same", dt=-10)])
    assert not verified
    verified, p, _ = f.evaluate(_report("a"), [_report("b", dt=-10)])
    assert verified and p == pytest.approx(1 - 0.2 * 0.2)


def test_consensus_requires_tau_conf_not_only_quorum():
    assert TAU_CONF == 0.80
    f = CrowdConsensusFilter()
    # Two weak reports: P = 1 - 0.7^2 = 0.51 < 0.80 -> not committed despite K = 2.
    verified, p, _ = f.evaluate(_report("a", 0.3), [_report("b", 0.3, dt=-5)])
    assert not verified and p == pytest.approx(0.51)
    # Report example: p1 = p2 = 0.6 -> 0.84 >= 0.80 -> committed.
    verified, p, _ = f.evaluate(_report("a", 0.6), [_report("b", 0.6, dt=-5)])
    assert verified and p == pytest.approx(0.84)


def test_consensus_spatial_and_temporal_windows():
    f = CrowdConsensusFilter()
    assert not f.evaluate(_report("a"), [_report("b", dt=-301)])[0]
    assert not f.evaluate(_report("a"), [_report("b", dlat=0.0006)])[0]  # ~67 m
    official = HazardReport(street="X", depth_m=0.4, timestamp=1.0, is_official_bulletin=True)
    assert f.evaluate(official, []) == (True, 0.99, 0.4)


def test_fastapi_consensus_uses_distinct_reporters(tmp_path):
    settings = WebSettings(env="production", db_path=tmp_path / "c.db", allow_live_network=False,
                           rate_limit_hazards_per_10m=100, rate_limit_routes_per_min=100)
    app = create_app(settings=settings, resources=RuntimeResources(settings, db=Database(tmp_path / "c.db")))
    client = TestClient(app)
    body = {"lat": 10.8062, "lon": 106.7165, "depth_cm": 30}
    same = {"X-Device-Id": "phone-1"}
    first = client.post("/api/consensus", json=body, headers=same).json()
    second = client.post("/api/consensus", json=body, headers=same).json()  # same account twice
    assert not first["verified"] and not second["verified"]
    third = client.post("/api/consensus", json=body, headers={"X-Device-Id": "phone-2"}).json()
    assert third["verified"] and third["consensus_probability"] >= 0.80


# ---------------------------------------------------------------- QĐ13
def test_overlay_updates_are_copy_on_write_snapshots():
    ov = InMemoryDeltaOverlay(ttl_s=600, decay_per_min=0.0)
    before = ov._tables
    ov.add_hazard((1, 2, 0), depth_m=0.3, t_report=0.0)
    assert ov._tables is not before and before[0] == {}  # old snapshot untouched
    v = ov.version
    ov.add_hazard((2, 3, 0), depth_m=0.1, t_report=0.0)
    assert ov.version == v + 1 and (1, 2, 0) in ov._edge_table


def test_overlay_ttl_cleanup_only_when_data_ok():
    ov = InMemoryDeltaOverlay(ttl_s=600, decay_per_min=0.0)
    ov.add_hazard((1, 2, 0), depth_m=0.3, t_report=0.0)
    ov.set_data_status(degraded=True)
    assert ov.get((1, 2, 0), 1000.0) is not None  # TTL passed but feeds degraded: keep
    assert ov.purge_stale(1000.0) == 0
    ov.set_data_status(degraded=False)
    assert ov.get((1, 2, 0), 1000.0) is None
    assert ov.purge_stale(1000.0) == 1


def test_overlay_closes_at_exactly_half_metre():
    ov = InMemoryDeltaOverlay(ttl_s=600, decay_per_min=0.0)
    ov.add_hazard((1, 2, 0), depth_m=0.50, t_report=0.0)
    assert "CLOSED" in ov.get((1, 2, 0), 1.0).flags


def test_flood_reports_held_when_inputs_degraded(tmp_path):
    from smartroute.db.repositories import HazardRepository

    repo = HazardRepository(Database(tmp_path / "h.db"))
    rep = HazardReport(street="X", depth_m=0.3, timestamp=1000.0, latitude=10.80, longitude=106.71,
                       confidence=0.99, is_official_bulletin=True)
    repo.ingest_report(rep, environment="prod", reporter_id="gov", source_type="official")
    later = 1000.0 + repo.verified_ttl_s + 60
    assert repo.list_active_floods(later) == {}
    held = repo.list_active_floods(later, hold_last_known=True)
    assert held == {(10.80, 106.71): pytest.approx(0.3)}


# ---------------------------------------------------------------- QĐ12
def test_underpass_excludes_passages_and_culverts_and_waits_for_heavy_rain():
    import networkx as nx

    g = nx.MultiDiGraph()
    for n in range(4):
        g.add_node(n, x=106.7 + n * 1e-3, y=10.8)
    g.add_edge(0, 1, 0, tunnel="yes", name="Hầm A", length=50.0)
    g.add_edge(1, 2, 0, tunnel="building_passage", name="Lối B", length=20.0)
    g.add_edge(2, 3, 0, tunnel="culvert", name="Cống C", length=10.0)
    records = extract_from_graph(g)
    assert [r["kind"] for r in records] == ["tunnel"]
    route = [(0, 1, 0), (1, 2, 0), (2, 3, 0)]
    assert len(warnings_for_route(route, records)) == 1  # rain unknown -> warn (fail-closed)
    assert warnings_for_route(route, records, rain_mm_h=HEAVY_RAIN_MM_H - 1) == []
    assert len(warnings_for_route(route, records, rain_mm_h=HEAVY_RAIN_MM_H)) == 1


# ---------------------------------------------------------------- QĐ15
def test_alert_levels_follow_qd3c_boundaries():
    v = Vehicle.SCOOTER_AUTO
    assert evaluate_edge_hazard((1, 2, 0), RouteHazard(0.20), v, 50).level == AlertLevel.CRITICAL
    assert evaluate_edge_hazard((1, 2, 0), RouteHazard(0.199), v, 50).level == AlertLevel.WARNING
    assert evaluate_edge_hazard((1, 2, 0), RouteHazard(0.05), v, 50).level == AlertLevel.WARNING
    info = evaluate_edge_hazard((1, 2, 0), RouteHazard(0.0, frozenset({"POTHOLE"})), v, 50)
    assert info.level == AlertLevel.INFO and info.channels == ("POPUP",)
    custom = evaluate_edge_hazard((1, 2, 0), RouteHazard(0.25), Vehicle.SUV, 50, clearance_m=0.25)
    assert custom.level == AlertLevel.CRITICAL
    payload = custom.to_dict()
    assert payload["channels"] == ["POPUP", "SOUND", "VIBRATION"]
    assert {"level", "channels", "distance_m", "time_to_hazard_s", "message"} <= set(payload)


def test_alert_zone_uses_time_to_hazard_as_well_as_100_m():
    edges = [(i, i + 1, 0) for i in range(10)]
    lengths = dict.fromkeys(edges, 30.0)
    overlay = {edges[6]: RouteHazard(0.30)}  # hazard ~195 m ahead
    fast = check_route_proximity_alerts((10.8, 106.7), edges, overlay, Vehicle.SCOOTER_AUTO, 0.0,
                                        edge_lengths_map=lengths, current_speed_mps=11.1)  # 40 km/h
    assert fast.triggered and fast.level == AlertLevel.CRITICAL
    assert fast.time_to_hazard_s <= LOOKAHEAD_TIME_S
    slow = check_route_proximity_alerts((10.8, 106.7), edges, overlay, Vehicle.SCOOTER_AUTO, 0.0,
                                        edge_lengths_map=lengths, current_speed_mps=2.0)
    assert not slow.triggered  # 195 m at 2 m/s is ~98 s away and beyond 100 m


# ---------------------------------------------------------------- QĐ5 / QĐ11 helpers
def test_resolve_alpha_modes_and_domain():
    assert resolve_alpha(None) == (1.0, "TIME_ONLY")
    assert resolve_alpha("safe") == (ALPHA_MODES["SAFE"], "SAFE")
    assert resolve_alpha("0.85") == (0.85, "URGENT")
    with pytest.raises(ValueError):
        resolve_alpha(0.1)


def test_data_reason_codes_flag_missing_and_stale_feeds():
    fresh = {"mode": "live_open_meteo", "freshness": "LIVE", "stale": False,
             "tide_level_m": 1.2, "rainfall_1h_mm": 3.0, "model_status": "UNCALIBRATED"}
    assert data_reason_codes(fresh) == []
    gone = {"mode": "unavailable", "freshness": "UNAVAILABLE", "stale": True,
            "tide_level_m": None, "rainfall_1h_mm": None, "model_status": "UNAVAILABLE"}
    assert data_reason_codes(gone) == ["M5_UNAVAILABLE", "RAIN_FEED_UNAVAILABLE", "TIDE_MISSING", "RAIN_MISSING"]
    assert "RAIN_FEED_STALE" in data_reason_codes({**fresh, "freshness": "STALE"})


# ---------------------------------------------------------------- web API (QĐ5, 11, 17, 18)
@pytest.fixture(scope="module")
def api(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("conf")
    settings = WebSettings(env="production", enable_dev_mode=True, dev_key="k", db_path=tmp / "a.db",
                           allow_live_network=False, rate_limit_hazards_per_10m=500,
                           rate_limit_routes_per_min=500)
    resources = RuntimeResources(settings, db=Database(tmp / "a.db"))
    return TestClient(create_app(settings=settings, resources=resources)), resources


def test_route_endpoint_accepts_alpha_modes(api):
    client, resources = api
    if not resources.router_available:
        pytest.skip("offline graph unavailable")
    out = client.get("/api/route", params={"orig": "hang_xanh", "dest": "ftu2", "date": "2026-11-21",
                                            "time": "10:00", "alpha": "SAFE", "alternatives": "1"}).json()
    assert out["alpha"] == 0.30 and out["alpha_mode"] == "SAFE" and out["risk_band"] == "GREEN"
    assert len(out.get("alternatives", [])) <= 2
    bad = client.get("/api/route", params={"orig": "hang_xanh", "dest": "ftu2", "alpha": "0.1"}).json()
    assert bad["status"] == "INVALID_INPUT"


def test_prod_route_degrades_when_hydrology_missing(api, monkeypatch):
    client, resources = api
    if not resources.router_available:
        pytest.skip("offline graph unavailable")
    meta = {"data_source_policy": "REAL_ONLY", "mode": "unavailable", "freshness": "UNAVAILABLE",
            "model_status": "UNAVAILABLE", "stale": True, "tide_level_m": None, "rainfall_1h_mm": None,
            "fallback_used": True}
    monkeypatch.setattr(resources, "resolve_production_hydrology", lambda *_a, **_k: (None, None, meta))
    out = resources.plan_route_for_mode(
        mode="prod", orig_coord=(10.8016, 106.7115), dest_coord=(10.8062, 106.7208),
        depart_dt_vn=datetime.now().astimezone(), veh_query="SCOOTER_AUTO", fallback_tier="SCOOTER_AUTO",
        custom_h_safe_m=None, want_alternatives=False,
    )
    assert out["status"] == "DEGRADED_DATA"
    assert {"M5_UNAVAILABLE", "TIDE_MISSING"} <= set(out["reason_codes"])


def test_departure_advisor_has_nine_slots_with_arrival_and_flood_points(api):
    client, resources = api
    if not resources.router_available:
        pytest.skip("offline graph unavailable")
    out = client.get("/api/departure_advisor", params={"orig": "hang_xanh", "dest": "ftu2",
                                                        "date": "2026-11-21", "time": "16:30",
                                                        "horizon_min": "180", "step_min": "5"}).json()
    slots = out["slots"]
    assert [s["offset_min"] for s in slots] == list(range(0, 121, 15))  # QĐ17: k = 0..8
    assert out["window_min"] == 120 and out["step_min"] == 15
    usable = [s for s in slots if s["arrive_at"] is not None]
    assert usable, out
    for s in usable:
        assert s["arrive_at"] == pytest.approx(s["depart_at"] + s["eta_minutes"] * 60, abs=6)
        assert s["n_flood"] is not None
    golden = [s for s in slots if s["is_golden"]]
    assert len(golden) == 1
    assert golden[0]["arrive_at"] == min(s["arrive_at"] for s in usable if s["route_status"] == "OK")


def test_no_safe_route_offers_v_hub_transfer(api, monkeypatch):
    _, resources = api
    if not resources.router_available:
        pytest.skip("offline graph unavailable")
    from smartroute.routing.api import snap_endpoints

    graph = resources.graph
    src, _ = snap_endpoints((10.8016, 106.7115), (10.8062, 106.7208), graph, Vehicle.SCOOTER_AUTO)
    # Cut every road leaving the origin for scooters (0.30 m >= 0.20 m), passable for SUVs.
    blocked = {e: 0.30 for e in graph.out_edges(src, keys=True)} | {e: 0.30 for e in graph.in_edges(src, keys=True)}
    monkeypatch.setattr(resources.hazards, "list_active_floods", lambda *_a, **_k: {})
    import smartroute.web.services as services

    real_merge = services._merge_m5_depths

    def inject(_fc, _dt, depths, _graph):
        depths.update(blocked)
        return len(blocked)

    monkeypatch.setattr(services, "_merge_m5_depths", inject)
    meta = {"data_source_policy": "REAL_ONLY", "mode": "live_open_meteo", "freshness": "LIVE", "stale": False,
            "tide_level_m": 1.0, "rainfall_1h_mm": 0.0, "model_status": "UNCALIBRATED"}
    monkeypatch.setattr(resources, "resolve_production_hydrology", lambda *_a, **_k: (object(), None, meta))
    out = resources.plan_route_for_mode(
        mode="prod", orig_coord=(10.8016, 106.7115), dest_coord=(10.8062, 106.7208),
        depart_dt_vn=datetime.now().astimezone() + timedelta(minutes=1), veh_query="SCOOTER_AUTO",
        fallback_tier="SCOOTER_AUTO", custom_h_safe_m=None, want_alternatives=False,
    )
    monkeypatch.setattr(services, "_merge_m5_depths", real_merge)
    assert out["status"] == "NO_SAFE_ROUTE"
    plan = out["multimodal"]
    assert plan is not None and plan["status"] in ("OK", "NO_SAFE_ROUTE")

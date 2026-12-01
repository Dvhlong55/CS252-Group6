"""Provider/precomputed shapes without directed edge IDs carry honest flood coverage."""
from smartroute.web import services
from smartroute.web.config import WebSettings


def test_precomputed_fallback_keeps_route_but_cannot_confirm_safety(tmp_path, monkeypatch):
    resources = services.RuntimeResources(WebSettings(db_path=tmp_path / "local.sqlite", allow_live_network=False))
    monkeypatch.setattr(services, "get_shared_graph", lambda: (None, ()))
    result = resources.plan_integrated_route(orig_key="hang_xanh", dest_key="ftu2", scen="dry",
                                              date_str="2026-11-21", time_str="10:00")
    assert result["engine"] == "osrm_precomputed" and result["coords"]
    assert result["status"] == "DEGRADED_DATA"
    assert result["flood_coverage"]["total_edges"] is None
    assert "M5_COVERAGE_INCOMPLETE" in result["reason_codes"]


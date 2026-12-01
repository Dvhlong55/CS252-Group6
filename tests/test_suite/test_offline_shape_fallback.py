"""An offline server cannot try the online fallback if its pilot matrix is empty."""
from smartroute.routing import fallback
from smartroute.web import services
from smartroute.web.config import WebSettings


def test_offline_integrated_fallback_respects_network_setting(tmp_path, monkeypatch):
    resources = services.RuntimeResources(WebSettings(db_path=tmp_path / "local.sqlite", allow_live_network=False))
    monkeypatch.setattr(services, "get_shared_graph", lambda: (None, ()))
    monkeypatch.setattr(services, "load_precomputed_routes", dict)
    attempted = []

    def observe(*args, **kwargs):
        return fallback.fallback_route(*args, **kwargs, live=lambda *a, **kw: attempted.append(True))

    monkeypatch.setattr(services, "fallback_route", observe)
    route = resources.plan_integrated_route(orig_key="hang_xanh", dest_key="ftu2", scen="dry",
                                             date_str="2026-11-21", time_str="10:00")
    assert route["status"] == "ROUTING_UNAVAILABLE" and not attempted


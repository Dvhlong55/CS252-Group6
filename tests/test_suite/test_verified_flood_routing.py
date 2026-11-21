"""Replay two crowd reports through HTTP, consensus, the live graph and the route API."""

import importlib.util
import json
import math
import threading
import time
from datetime import datetime
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest
from shapely.geometry import LineString, Point


def closest_m(coords, point):
    """Independent segment-distance check in a local metric frame."""
    lat, lon = point
    metres = math.pi * 6371000 / 180
    east = metres * math.cos(math.radians(lat))
    geometry = LineString([((x - lon) * east, (y - lat) * metres) for y, x in coords])
    return geometry.distance(Point(0, 0))


@pytest.fixture(scope="module")
def web():
    path = Path(__file__).resolve().parents[2] / "server.py"
    spec = importlib.util.spec_from_file_location("report_replay_server", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.ROUTER_AVAILABLE, "This replay requires the committed Bình Thạnh graph and routing dependencies"
    with ThreadingHTTPServer(("127.0.0.1", 0), module.SmartRouteHandler) as http:
        worker = threading.Thread(target=http.serve_forever, daemon=True)
        worker.start()
        try:
            yield module, f"http://127.0.0.1:{http.server_port}/api/"
        finally:
            http.shutdown()
            worker.join()


@pytest.fixture
def demo(web, monkeypatch):
    module, base = web
    monkeypatch.setattr(module, "GLOBAL_PENDING_REPORTS", [])
    monkeypatch.setattr(module, "GLOBAL_VERIFIED_REPORTS", [])
    monkeypatch.setattr(module.PARSER, "api_key", None)
    epoch = [datetime.fromisoformat("2026-11-21T10:00:00+07:00").timestamp()]
    monkeypatch.setattr(module, "time", SimpleNamespace(time=lambda: epoch[0], perf_counter=time.perf_counter))

    def call(endpoint, post=False, **params):
        form = urlencode(params)
        req = Request(base + endpoint, data=form.encode()) if post else base + endpoint + "?" + form
        with urlopen(req, timeout=20) as response:
            return json.load(response)

    def route(vehicle="SCOOTER_AUTO", **params):
        return call("route", orig="hang_xanh", dest="ftu2", veh=vehicle, tier=vehicle, time="10:00", **params)

    return SimpleNamespace(module=module, call=call, route=route, epoch=epoch)


def test_reroute_after_quorum(demo):
    before = demo.route()
    point = before["coords"][len(before["coords"]) // 2]
    gps = dict(lat=point[0], lon=point[1])
    assert demo.call("parse_hazard", post=True, text="Ở đây ngập 40 cm", **gps)["verified"] is False
    assert demo.call("parse_hazard", post=True, text="Ở đây có ổ gà", **gps)["verified"] is False
    assert demo.route()["coords"] == before["coords"]

    verified = demo.call("parse_hazard", post=True, text="Chỗ tôi bị lụt 40 cm", **gps)
    assert verified["verified"] and verified["parsed"]["depth_cm"] == 40
    after = demo.route()
    assert after["verified_flood_count"] == 1
    assert after["status"] == "OK" and after["engine"] == "astar_offline"
    assert after["is_rerouted"] and after["coords"] != before["coords"]
    assert closest_m(before["coords"], point) == 0
    assert closest_m(after["coords"], point) > demo.module.REPORT_RADIUS_M

    demo.epoch[0] += demo.module.CONFIG["overlay"]["ttl_s"] + 1
    assert demo.route()["verified_flood_count"] == 0


def test_flood_at_departure_blocks_only_vehicles_over_limit(demo):
    before = demo.route()
    lat, lon = before["coords"][0]
    params = dict(street="Lối ra", lat=lat, lon=lon, depth=40)
    assert not demo.call("consensus", **params)["verified"]
    assert demo.call("consensus", **params)["verified"]
    for result in (demo.route(), demo.route("SUV", custom_h=0.2)):
        assert result["engine"] == "astar_offline"
        assert result["status"] == "NO_SAFE_ROUTE" and result["coords"] == []
    suv = demo.route("SUV")
    assert suv["status"] == "OK" and suv["coords"]
    assert closest_m(suv["coords"], (lat, lon)) < demo.module.REPORT_RADIUS_M


def test_fallback_rejects_crossing_between_vertices(demo, monkeypatch):
    lat, lon = 10.80, 106.71
    cross = [[lat, lon - .001], [lat, lon + .001]]
    detour = [cross[0], [lat + .0012, lon - .001], [lat + .0012, lon + .001], cross[1]]
    def entry(points):
        return dict(coords=points, distance_m=490, total_time_s=75)
    key = "hang_xanh_ftu2_SCOOTER_AUTO_"
    matrix = {key + "dry": entry(cross), key + "flood": entry(detour)}
    module = demo.module
    monkeypatch.setattr(module, "ROUTER_AVAILABLE", False)
    monkeypatch.setattr(module, "PRECOMPUTED", matrix)
    # Even a provider that returns an unchecked route must not bypass the final guard.
    monkeypatch.setattr(module, "fallback_route", partial(module.fallback_route, live=lambda *a, **kw: entry(cross)))
    assert demo.call("consensus", street="Test", lat=lat, lon=lon, depth=40, official="true")["verified"]
    chosen = demo.route()
    assert chosen["engine"] == "osrm_precomputed" and chosen["coords"] == detour
    assert closest_m(chosen["coords"], (lat, lon)) > module.REPORT_RADIUS_M
    del matrix[key + "flood"]
    failed = demo.route()
    assert failed["status"] == "ROUTING_UNAVAILABLE" and failed["coords"] == []

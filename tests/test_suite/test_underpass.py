"""Tests for smartroute.underpass (advisory underpass flood-risk warning).

Real data: the project's committed graph files (OSM tags). The Overpass client is
tested ONLY with mocked HTTP: no live Overpass call is made or claimed here.
Fixtures marked SYNTHETIC are invented test data, not OSM data.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

import pytest
import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.routing.api import plan_route  # noqa: E402
from smartroute.routing.costs import ICT  # noqa: E402
from smartroute.routing.graph_builder import load_graph  # noqa: E402
from smartroute.routing.stubs import DictOverlay  # noqa: E402
from smartroute.routing.types import Vehicle  # noqa: E402
from smartroute.underpass import client  # noqa: E402
from smartroute.underpass.__main__ import main as cli_main  # noqa: E402
from smartroute.underpass.graph_source import (  # noqa: E402
    GRAPH_FILES,
    clean_name,
    load_underpass_edges,
    osm_ids,
)
from smartroute.underpass.map_writer import write_map  # noqa: E402
from smartroute.underpass.matcher import (  # noqa: E402
    BASIS,
    _label,
    match_overpass_to_graph,
    warnings_for_route,
)

DEPART = datetime.fromisoformat("2026-11-12T17:30:00+07:00").replace(tzinfo=ICT).timestamp()
# (lat, lon) pairs found by searching the real Binh Thanh graph (see L06 report).
OD_NHC = ((10.78935, 106.71114), (10.79191, 106.71958))  # crosses Ham chui Nguyen Huu Canh
OD_TRUONG_SA = ((10.81179, 106.68326), (10.79338, 106.70644))  # crosses Truong Sa tunnel
OD_CLEAR = ((10.79461, 106.71503), (10.80408, 106.71734))  # no underpass


@pytest.fixture(scope="module")
def graph():
    return load_graph(GRAPH_FILES["motorbike"])


@pytest.fixture(scope="module")
def underpasses():
    return load_underpass_edges("motorbike")


def route(graph, od):
    return plan_route(
        od[0], od[1], DEPART, Vehicle.SCOOTER_AUTO,
        overlay=DictOverlay({}, updated_at=DEPART), graph=graph, k_alternatives=0,
    )


# (a) offline extraction ----------------------------------------------------------

def test_graph_source_finds_nguyen_huu_canh_in_both_graphs(underpasses):
    names = {r["name"] for r in underpasses}
    assert "Hầm chui Nguyễn Hữu Cảnh" in names
    assert len(underpasses) == 13
    drive = load_underpass_edges("drive")
    assert "Hầm chui Nguyễn Hữu Cảnh" in {r["name"] for r in drive}
    assert len(drive) == 7


def test_normalisation_helpers():
    assert osm_ids('json:[1, 2]') == [1, 2] and osm_ids(5) == [5]
    assert clean_name('json:["Đường Trường Sa", "Trường Sa"]') == "Đường Trường Sa"
    assert clean_name("Unnamed OSM road") is None


# (b) route matching ----------------------------------------------------------------

def test_route_through_underpass_warns(graph, underpasses):
    result = route(graph, OD_NHC)
    assert result.status.value in ("OK", "DEGRADED_DATA")
    warnings = warnings_for_route(result.edges, underpasses)
    assert [w["name"] for w in warnings] == ["Hầm chui Nguyễn Hữu Cảnh"]
    w = warnings[0]
    assert w["basis"] == BASIS and w["length_m"] > 500
    assert w["advice"].startswith("Hầm chui Nguyễn Hữu Cảnh: địa hình thấp")
    assert w["edge_ids"] == ["728690568:12441617625:0"]


def test_route_through_second_underpass_warns(graph, underpasses):
    warnings = warnings_for_route(route(graph, OD_TRUONG_SA).edges, underpasses)
    assert warnings and "Trường Sa" in warnings[0]["label"]


def test_route_without_underpass_has_no_warning(graph, underpasses):
    result = route(graph, OD_CLEAR)
    assert result.status.value in ("OK", "DEGRADED_DATA")
    assert warnings_for_route(result.edges, underpasses) == []


def test_advisory_does_not_change_route(graph):
    a, b = route(graph, OD_NHC), route(graph, OD_NHC)
    assert a.edges == b.edges  # warnings are computed afterwards, never fed back


# overpass -> graph matching (SYNTHETIC way list, real graph) ----------------------------

def test_match_overpass_ways_to_graph_by_osmid(graph):
    # SYNTHETIC Overpass element: only reuses a real OSM way id from the graph (33574360, Phu My)
    ways = [{"osm_id": 33574360, "name": "Phú Mỹ", "tags": {"tunnel": "yes"}, "geometry": []}]
    records = match_overpass_to_graph(ways, graph)
    assert records and all(33574360 in r["osm_ids"] for r in records)
    assert {r["source"] for r in records} == {"overpass"}


# (c) Overpass client, mocked HTTP -------------------------------------------------------

# SYNTHETIC payload shaped like an Overpass `out tags geom;` answer (invented way, not OSM data)
SYNTHETIC_PAYLOAD = {
    "elements": [
        {"type": "way", "id": 111, "tags": {"highway": "primary", "tunnel": "yes", "name": "SYNTHETIC tunnel"},
         "geometry": [{"lat": 10.80, "lon": 106.70}, {"lat": 10.81, "lon": 106.71}]},
        {"type": "node", "id": 5},
    ]
}


class FakeResponse:
    def __init__(self, status, payload=None):
        self.status_code, self._payload = status, payload

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


class FakeHTTP:
    def __init__(self, outcomes):
        self.outcomes, self.calls = list(outcomes), []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_client_success_and_cache_roundtrip(tmp_path):
    cache = tmp_path / "c.json"
    http, info = FakeHTTP([FakeResponse(200, SYNTHETIC_PAYLOAD)]), {}
    ways = client.fetch_underpasses(cache_path=cache, session=http, backoff_s=0, info=info)
    assert ways == [{"osm_id": 111, "name": "SYNTHETIC tunnel",
                     "tags": SYNTHETIC_PAYLOAD["elements"][0]["tags"],
                     "geometry": [(10.80, 106.70), (10.81, 106.71)]}]
    assert info["http_status"] == 200 and info["elements"] == 1
    assert "out tags geom;" in http.calls[0][1]["data"]["data"]
    assert http.calls[0][1]["timeout"] > 0
    assert client.read_cache(cache) == ways
    assert json.loads(cache.read_text())["ways"][0]["osm_id"] == 111
    assert client.read_cache(tmp_path / "missing.json") is None


def test_client_429_then_success_rotates_mirror(tmp_path):
    http = FakeHTTP([FakeResponse(429), FakeResponse(200, SYNTHETIC_PAYLOAD)])
    ways = client.fetch_underpasses(cache_path=None, session=http, backoff_s=0)
    assert len(ways) == 1
    assert http.calls[0][0] != http.calls[1][0]  # second try used the other mirror


def test_client_http_429_exhausts_retries_with_clear_error():
    http = FakeHTTP([FakeResponse(429)] * 3)
    with pytest.raises(client.OverpassError) as error:
        client.fetch_underpasses(cache_path=None, session=http, backoff_s=0)
    assert len(http.calls) == 3 and "HTTP 429" in str(error.value)


def test_client_timeout_exhausts_retries_with_clear_error(tmp_path):
    cache = tmp_path / "c.json"
    http = FakeHTTP([requests.Timeout("slow")] * 3)
    with pytest.raises(client.OverpassError, match="Timeout"):
        client.fetch_underpasses(cache_path=cache, session=http, backoff_s=0)
    assert len(http.calls) == 3 and not cache.exists()  # nothing cached on failure


def test_client_400_is_not_retried():
    http = FakeHTTP([FakeResponse(400)])
    with pytest.raises(client.OverpassError):
        client.fetch_underpasses(cache_path=None, session=http, backoff_s=0)
    assert len(http.calls) == 1


def test_query_text():
    query = client.build_query((106.0, 10.0, 107.0, 11.0))
    assert "(10.0,106.0,11.0,107.0)" in query and "out tags geom;" in query
    assert "yes|building_passage|culvert" in query and 'layer"~"^-' in query


# (d) CLI -------------------------------------------------------------------------------

def test_cli_list_runs(capsys):
    assert cli_main(["list", "--graph", "drive"]) == 0
    out = capsys.readouterr().out
    assert "Hầm chui Nguyễn Hữu Cảnh" in out and BASIS in out


# (e) map -------------------------------------------------------------------------------

def test_map_html_created_with_underpass_name(graph, underpasses, tmp_path):
    result = route(graph, OD_NHC)
    warnings = warnings_for_route(result.edges, underpasses)
    out = write_map(
        tmp_path / "m.html", underpasses, warnings, result.coords, basis=BASIS,
        advice_for=lambda rec: (_label(rec), _label(rec)),
    )
    text = out.read_text(encoding="utf-8")
    assert "Hầm chui Nguyễn Hữu Cảnh" in text
    assert "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" in text
    assert "tile.openstreetmap.org" in text and BASIS in text

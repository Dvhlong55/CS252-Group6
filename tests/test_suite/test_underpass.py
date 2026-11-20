"""Tests for smartroute.underpass (advisory underpass flood-risk warning).

Real data: the project's committed graph files (OSM tags). The Overpass client is
tested ONLY with mocked HTTP: no live Overpass call is made or claimed here.
Fixtures marked SYNTHETIC are invented test data, not OSM data.
"""

import ast
import json
import os
import subprocess
import sys
import unicodedata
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
    advice_for_record,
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


def test_advisory_does_not_change_route(graph, underpasses):
    """Plan with and without the warning step: route nodes, edges and cost are identical."""
    baseline = route(graph, OD_NHC)
    with_warning = route(graph, OD_NHC)
    assert warnings_for_route(with_warning.edges, underpasses)  # the warning step really ran
    assert with_warning.edges == baseline.edges
    assert with_warning.coords == baseline.coords
    assert with_warning.distance_m == baseline.distance_m
    assert with_warning.total_time_s == baseline.total_time_s
    # the warning step must not mutate the graph weights either
    again = route(graph, OD_NHC)
    assert again.edges == baseline.edges and again.total_time_s == baseline.total_time_s


def test_package_does_not_import_or_touch_routing_modules():
    """Importing the package pulls in no smartroute.routing module (CLI imports it lazily),
    and no package source file references routing cost internals."""
    code = (
        "import sys; sys.path.insert(0, %r); import smartroute.underpass as u; "
        "print(sorted(m for m in sys.modules if m.startswith('smartroute.routing')))"
        % str(ROOT / "src")
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
    package = ROOT / "src" / "smartroute" / "underpass"
    allowed = {"smartroute.routing.api", "smartroute.routing.costs", "smartroute.routing.graph_builder",
               "smartroute.routing.stubs", "smartroute.routing.types"}
    for source in package.glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("smartroute.routing"):
                assert source.name == "__main__.py" and node.module in allowed, (source.name, node.module)
            # nothing in the package assigns to an attribute of an imported routing object
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    assert not (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                                and target.value.id in {"graph", "result", "overlay"}), source.name


def test_label_not_hamchui_for_non_ham_names():
    tunnel = {"kind": "tunnel", "name": "Trường Sa", "osm_ids": [1]}
    assert _label(tunnel) == "Đoạn hầm trên Trường Sa"
    assert not _label(tunnel).startswith("Hầm chui")
    passage = {"kind": "building_passage", "name": "Phú Mỹ", "osm_ids": [2]}
    assert "hầm chui" not in _label(passage).lower()
    assert _label({"kind": "tunnel", "name": "Hầm chui Nguyễn Hữu Cảnh"}) == "Hầm chui Nguyễn Hữu Cảnh"
    # NFD-encoded name still recognised as starting with 'Hầm'
    nfd = unicodedata.normalize("NFD", "Hầm chui Test")
    assert _label({"kind": "tunnel", "name": nfd}) == "Hầm chui Test"


def test_advice_text_by_kind():
    for kind in ("building_passage", "culvert", "layer<0"):
        advice = advice_for_record({"kind": kind, "name": "X", "osm_ids": [1]})
        assert "địa hình thấp" not in advice
        assert "đoạn đi dưới mặt đất/qua hầm theo dữ liệu OSM" in advice
    assert "địa hình thấp" in advice_for_record({"kind": "tunnel", "name": "Hầm A", "osm_ids": [1]})


def test_run_grouping_merges_contiguous_edges():
    # SYNTHETIC records: two contiguous edges of one tunnel, then a gap, then the same tunnel again
    def rec(i):
        return {"edge": (i, i + 1, 0), "edge_id": f"{i}:{i+1}:0", "osm_ids": [9], "name": "Hầm S",
                "kind": "tunnel", "length_m": 10.0, "geometry": [(0, 0)]}
    records = [rec(1), rec(2), rec(4)]
    route_edges = [(1, 2, 0), (2, 3, 0), (3, 4, 0), (4, 5, 0)]
    warnings = warnings_for_route(route_edges, records)
    assert [w["length_m"] for w in warnings] == [20.0, 10.0]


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
    assert json.loads(cache.read_text(encoding="utf-8"))["ways"][0]["osm_id"] == 111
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


REMARK_BODIES = [
    {"elements": [], "remark": "runtime error: Query timed out in \"query\" at line 3 after 61 seconds."},
    {"elements": SYNTHETIC_PAYLOAD["elements"], "remark": "runtime error: out of memory"},
    {"version": 0.6, "remark": "something error"},  # no 'elements' key at all
]


@pytest.mark.parametrize("body", REMARK_BODIES)
def test_client_200_with_remark_error_is_failure_and_never_cached(tmp_path, body):
    cache = tmp_path / "c.json"
    http = FakeHTTP([FakeResponse(200, body)] * 3)
    with pytest.raises(client.OverpassError) as error:
        client.fetch_underpasses(cache_path=cache, session=http, backoff_s=0)
    assert len(http.calls) == 3  # retried on the other mirror, then gave up
    assert http.calls[0][0] != http.calls[1][0]
    assert "HTTP 200 but bad body" in str(error.value)
    assert not cache.exists()


def test_client_remark_then_good_mirror_succeeds(tmp_path):
    http = FakeHTTP([FakeResponse(200, REMARK_BODIES[0]), FakeResponse(200, SYNTHETIC_PAYLOAD)])
    cache = tmp_path / "c.json"
    ways = client.fetch_underpasses(cache_path=cache, session=http, backoff_s=0)
    assert len(ways) == 1 and cache.exists()


def test_client_empty_result_not_cached_and_good_cache_not_overwritten(tmp_path):
    cache = tmp_path / "c.json"
    client.write_cache(client.parse_elements(SYNTHETIC_PAYLOAD), cache)
    before = cache.read_bytes()
    http = FakeHTTP([FakeResponse(200, {"elements": []})] * 3)
    with pytest.raises(client.OverpassError, match="0 ways"):
        client.fetch_underpasses(cache_path=cache, session=http, backoff_s=0)
    assert cache.read_bytes() == before
    with pytest.raises(client.OverpassError):
        client.write_cache([], tmp_path / "empty.json")
    assert not (tmp_path / "empty.json").exists()


def test_client_user_agent_and_post_form():
    http = FakeHTTP([FakeResponse(200, SYNTHETIC_PAYLOAD)])
    client.fetch_underpasses(cache_path=None, session=http, backoff_s=0)
    kwargs = http.calls[0][1]
    assert kwargs["headers"]["User-Agent"].startswith("SmartRoute-CS252-Group06/1.0")
    assert list(kwargs["data"]) == ["data"]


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


# (f) Windows / PowerShell behaviour --------------------------------------------------------

def run_cli(*args, env_extra=None):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), **(env_extra or {}))
    return subprocess.run(
        [sys.executable, str(ROOT / "run_underpass.py"), *args],
        capture_output=True, env=env, cwd=ROOT,
    )


def test_cli_output_is_utf8_even_when_console_encoding_is_cp1252():
    proc = run_cli("list", env_extra={"PYTHONIOENCODING": "cp1252"})
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    assert "Hầm chui Nguyễn Hữu Cảnh" in proc.stdout.decode("utf-8")


@pytest.mark.parametrize(
    "frm, to",
    [
        (["10.78935,106.71114"], ["10.79191,106.71958"]),   # quoted 'lat,lon'
        (["10.78935", "106.71114"], ["10.79191", "106.71958"]),  # PowerShell array / two numbers
    ],
)
def test_cli_route_accepts_both_latlon_forms(frm, to, tmp_path):
    map_file = tmp_path / "m.html"
    proc = run_cli("route", "--from", *frm, "--to", *to, "--source", "graph",
                   "--map", str(map_file), env_extra={"PYTHONIOENCODING": "cp1252"})
    out = proc.stdout.decode("utf-8")
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    assert "distance_m=1085" in out and "Hầm chui Nguyễn Hữu Cảnh" in out
    assert "OSM tags stored in graph file" in out  # the source used is printed
    assert "Hầm chui Nguyễn Hữu Cảnh" in map_file.read_text(encoding="utf-8")  # utf-8 map


def test_cli_bad_latlon_is_a_clear_error():
    proc = run_cli("route", "--from", "10.78", "--to", "10.79,106.71")
    assert proc.returncode == 2 and b"expected LAT LON" in proc.stderr


def test_cli_help_shows_both_forms():
    text = run_cli("route", "--help").stdout.decode("utf-8")
    assert "--from 10.78935 106.71114" in text.replace("\n", " ").replace("  ", " ") or "106.71114" in text


def test_route_auto_ignores_empty_cache_and_prints_source(tmp_path):
    cache = tmp_path / "empty.json"
    cache.write_text(json.dumps({"ways": []}), encoding="utf-8")
    proc = run_cli("route", "--from", "10.78935", "106.71114", "--to", "10.79191", "106.71958",
                   "--cache", str(cache))
    out = proc.stdout.decode("utf-8")
    assert proc.returncode == 0 and "has 0 ways, ignored" in out
    assert "OSM tags stored in graph file" in out and "Hầm chui Nguyễn Hữu Cảnh" in out
    proc = run_cli("route", "--from", "10.78935", "106.71114", "--to", "10.79191", "106.71958",
                   "--cache", str(cache), "--source", "cache")
    assert proc.returncode == 2


def test_route_auto_prefers_non_empty_cache(tmp_path):
    cache = tmp_path / "c.json"
    # SYNTHETIC cache that reuses a real OSM way id from the graph (166002621, Nguyen Huu Canh tunnel)
    client.write_cache(
        [{"osm_id": 166002621, "name": "Hầm chui Nguyễn Hữu Cảnh", "tags": {"tunnel": "yes"}, "geometry": []}],
        cache,
    )
    proc = run_cli("route", "--from", "10.78935", "106.71114", "--to", "10.79191", "106.71958",
                   "--cache", str(cache))
    out = proc.stdout.decode("utf-8")
    assert proc.returncode == 0 and "live Overpass cache" in out and "1 ways" in out

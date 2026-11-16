"""Week 8: routing fallback chain must never leave the demo without a road route."""

from __future__ import annotations

import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from smartroute.routing.fallback import (
    FLOOD_ZONE_LAT,
    FLOOD_ZONE_LON,
    astar_usable,
    fallback_route,
    fetch_osrm_live,
    is_continuous,
    lookup_precomputed,
    max_gap_m,
    passes_zone,
)

ROOT = Path(__file__).resolve().parents[2]
MATRIX = json.loads((ROOT / "data" / "precomputed_routes.json").read_text(encoding="utf-8"))
UI_ORIGINS = ["hang_xanh", "ba_chieu", "bx_mien_dong", "binh_trieu"]
UI_DESTS = ["ftu2", "hutech", "landmark81", "ung_van_khiem", "thanh_da"]
TIERS = ["SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV"]

ROAD = [[10.8016, 106.7115], [10.8018, 106.7120], [10.8021, 106.7145]]
IN_ZONE = [
    [10.8016, 106.7115], [10.8030, 106.7130], [10.8045, 106.7145],
    [FLOOD_ZONE_LAT, FLOOD_ZONE_LON], [10.80535, 106.7168], [10.8048, 106.7176],
]


def test_gap_metrics():
    assert max_gap_m(ROAD) < 300
    assert is_continuous(ROAD)
    assert not is_continuous([[10.80, 106.70], [10.83, 106.74]])  # straight jump ~5 km
    assert not is_continuous([[10.80, 106.70]])


@pytest.mark.parametrize("orig", UI_ORIGINS)
@pytest.mark.parametrize("dest", UI_DESTS)
@pytest.mark.parametrize("tier", TIERS)
@pytest.mark.parametrize("scen", ["dry", "flood"])
def test_matrix_covers_every_ui_choice(orig, dest, tier, scen):
    entry = MATRIX.get(f"{orig}_{dest}_{tier}_{scen}")
    assert entry is not None, "UI pair missing from OSRM fallback matrix"
    assert is_continuous(entry["coords"])


@pytest.mark.parametrize("orig", UI_ORIGINS)
@pytest.mark.parametrize("dest", UI_DESTS)
def test_matrix_flood_routes_keep_scooter_out_of_zone(orig, dest):
    entry = MATRIX[f"{orig}_{dest}_SCOOTER_AUTO_flood"]
    if entry["status"] == "REROUTED":
        assert not passes_zone(entry["coords"])


def test_lookup_falls_back_to_conservative_tier():
    matrix = {"a_b_SCOOTER_AUTO_flood": {"coords": ROAD}}
    assert lookup_precomputed(matrix, "a", "b", "SUV", "flood")["coords"] == ROAD
    assert lookup_precomputed(matrix, "a", "c", "SUV", "flood") is None


def test_astar_usable_rules():
    ok = SimpleNamespace(status=SimpleNamespace(value="OK"), coords=ROAD, explanation=[])
    broken = SimpleNamespace(status=SimpleNamespace(value="OK"), coords=[], explanation=[])
    invalid = SimpleNamespace(status=SimpleNamespace(value="INVALID_INPUT"), coords=[], explanation=["Unknown OSM node"])
    flooded = SimpleNamespace(status=SimpleNamespace(value="NO_SAFE_ROUTE"), coords=[], explanation=["all flooded"])
    no_graph = SimpleNamespace(
        status=SimpleNamespace(value="NO_SAFE_ROUTE"), coords=[], explanation=["Offline graph unavailable: x"]
    )
    assert astar_usable(ok)
    assert not astar_usable(broken)
    assert not astar_usable(invalid)
    assert astar_usable(flooded), "honest NO_SAFE_ROUTE must not be replaced by flood-blind OSRM"
    assert not astar_usable(no_graph)


def _fake_opener(routes):
    body = json.dumps(
        {
            "code": "Ok",
            "routes": [
                {"distance": 100.0 + i, "duration": 10.0 + i,
                 "geometry": {"coordinates": [[lon, lat] for lat, lon in r]}}
                for i, r in enumerate(routes)
            ],
        }
    ).encode()

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    return lambda request, timeout: _Resp(body)


def test_live_osrm_prefers_alternative_outside_flood_zone():
    dry_alt = [
        [10.8016, 106.7115], [10.8023, 106.71325], [10.8030, 106.7150],
        [10.8039, 106.7163], [10.8048, 106.7176],
    ]
    assert is_continuous(IN_ZONE) and passes_zone(IN_ZONE)
    assert max_gap_m(dry_alt) < 300 and not passes_zone(dry_alt)
    out = fetch_osrm_live((10.8016, 106.7115), (10.8048, 106.7176), avoid_flood=True,
                          opener=_fake_opener([IN_ZONE, dry_alt]))
    assert out["flood_zone_avoided"] and out["coords"] == dry_alt


def test_live_osrm_failure_returns_none():
    def boom(request, timeout):
        raise OSError("offline")

    assert fetch_osrm_live((10.80, 106.71), (10.81, 106.72), avoid_flood=False, opener=boom) is None


def test_chain_order():
    pre = fallback_route(MATRIX, "hang_xanh", "hutech", (0, 0), (0, 0), "SEDAN", "dry",
                         live=lambda *a, **k: pytest.fail("live OSRM must not be called"))
    assert pre.engine == "osrm_precomputed"
    live = fallback_route({}, "x", "y", (0, 0), (1, 1), "SUV", "dry",
                          live=lambda *a, **k: {"coords": ROAD})
    assert live.engine == "osrm_live"
    none = fallback_route({}, "x", "y", (0, 0), (1, 1), "SUV", "dry", live=lambda *a, **k: None)
    assert none.engine == "unavailable" and none.route is None

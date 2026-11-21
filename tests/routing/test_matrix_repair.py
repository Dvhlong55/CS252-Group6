"""Flood repair accepts genuine safe polylines and preserves unrelated bytes."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "complete_matrix", ROOT / "scripts/complete_osrm_matrix.py"
)
repair = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(repair)

SAFE = [[10.8016, 106.7115], [10.8018, 106.7120], [10.8021, 106.7145]]
FLOODED = [[10.8058, 106.7160], [10.8059, 106.7160]]
BROKEN = [[10.80, 106.70], [10.83, 106.74]]


def fixture_matrix():
    entries = {key: {"status": "OK", "coords": FLOODED} for key in repair.REPAIR_KEYS}
    entries["unrelated_SUV_flood"] = {"coords": FLOODED, "number": 1.0}
    return (
        json.dumps(entries, indent=3).replace('"number": 1.0', '"number": 1.00') + "\n"
    )


def fake_builder(fetch):
    return SimpleNamespace(
        LANDMARKS={key: SAFE[0] for key in (*repair.REPAIR_ORIGINS, "ftu2")},
        fetch_osrm=fetch,
    )


def test_repair_rejects_flood_and_gaps_then_preserves_other_bytes():
    attempts = iter([FLOODED, BROKEN, SAFE] * len(repair.REPAIR_ORIGINS))
    gen = fake_builder(lambda *args, **kwargs: (next(attempts), 123.0, 45.0))

    def vias(*args):
        return ((str(i), (0, 0)) for i in range(3))

    original = fixture_matrix()
    updated, report = repair.repair_flood(original, gen, vias=vias)
    matrix = json.loads(updated)
    assert set(report["changed_keys"]) == repair.REPAIR_KEYS
    assert not report["crossings_after"]
    assert [a["accepted"] for a in report["attempts"]] == [False, False, True] * 2
    assert all(matrix[k]["status"] == "REROUTED" for k in repair.REPAIR_KEYS)
    assert all(matrix[k]["coords"] == SAFE for k in repair.REPAIR_KEYS)
    key = "unrelated_SUV_flood"
    old_span, new_span = (
        repair.value_spans(original)[key],
        repair.value_spans(updated)[key],
    )
    assert original[slice(*old_span)].encode() == updated[slice(*new_span)].encode()
    assert updated.endswith("\n")

    def no_fetch(*args, **kwargs):
        raise AssertionError("Safe entries must not be refetched")

    repeated, report = repair.repair_flood(updated, fake_builder(no_fetch), vias=vias)
    assert repeated == updated and not report["changed_keys"]


def test_failed_repair_leaves_entire_matrix_byte_identical():
    original = fixture_matrix()
    gen = fake_builder(lambda *args, **kwargs: (None, 0, 0))
    updated, report = repair.repair_flood(
        original, gen, vias=lambda *args: [("unreachable", (0, 0))]
    )
    assert updated.encode() == original.encode()
    assert report["crossings_before"] == report["crossings_after"]
    assert not report["changed_keys"]


def test_no_waypoint_spurs_in_shipped_routes():
    matrix = json.loads(repair.MATRIX.read_text())
    for key, route in matrix.items():
        assert not repair.retraces_segment(route["coords"]), key
    for origin in ("bx_mien_dong", "binh_trieu"):
        for tier in repair.LOW_TIERS:
            key = f"{origin}_hutech_{tier}"
            wet = matrix[key + "_flood"]
            dry = matrix[key + "_dry"]
            assert wet["status"] == "REROUTED"
            assert wet["coords"][0] == dry["coords"][0] and wet["coords"][-1] == dry["coords"][-1]
            assert repair.is_continuous(wet["coords"])
            assert not repair.intersects_report(
                wet["coords"], repair.FLOOD_ZONE_LAT, repair.FLOOD_ZONE_LON, repair.FLOOD_ZONE_RADIUS_M
            )


def test_via_detour_rejects_out_and_back_but_allows_duplicate_leg_end(monkeypatch):
    gen = repair._builder()
    a, b, c = SAFE
    assert gen.usable_detour([a, b, b, c])
    assert not gen.usable_detour([a, b, c, c, b, a])
    attempts = []

    def fetch(start, end, via=None):
        attempts.append(via)
        if via is None:
            return FLOODED, 100, 30
        if via != gen.WEST_THROUGH_VIA:
            return [a, b, c, c, b, a], 900, 280
        return SAFE, 600, 160

    monkeypatch.setattr(gen, "fetch_osrm", fetch)
    entries = repair._entries(gen, "bx_mien_dong", "hutech")
    wet = entries["bx_mien_dong_hutech_SCOOTER_AUTO_flood"]
    assert attempts[-1] == gen.WEST_THROUGH_VIA
    assert wet["coords"] == SAFE and wet["distance_m"] == 600 and wet["total_time_s"] == 160

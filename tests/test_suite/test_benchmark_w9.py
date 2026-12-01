"""Tests for the W9 benchmark helpers (pure logic; no graph files needed)."""

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/benchmark"))
sys.path.insert(0, str(ROOT / "src"))

import hub_benchmark  # noqa: E402
import mape_gmaps as mg  # noqa: E402
import departure_time_benchmark as dt  # noqa: E402


def test_parse_departure_ict():
    t = mg.parse_departure("2026-11-26", "Sáng (07:45)")
    from datetime import datetime
    local = datetime.fromtimestamp(t, mg.ICT)
    assert (local.year, local.month, local.day, local.hour, local.minute) == (2026, 11, 26, 7, 45)
    assert mg.parse_departure("2026-11-26", "Sáng") is None
    assert mg.parse_departure("26/11/2026", "Sáng (07:45)") is None


def test_ape_and_slots():
    assert mg.ape(9, 6) == pytest.approx(50.0)
    assert mg.ape(3, 6) == pytest.approx(50.0)
    assert mg.slot_name("Chiều (17:45)") == "Chiều"
    assert mg.slot_name("Đêm (22:00)") == "Khác"
    assert mg.group_name("Khô ráo") == "dry"
    assert mg.group_name("Triều cường") == "wet"


def _trip(**kw):
    base = dict(id="1", date="2026-11-26", time_slot="Sáng (07:45)", weather="Khô ráo",
                origin="A", destination="B", gmaps_eta_min="10")
    base.update(kw)
    return base


def test_score_rows_skips_never_drops():
    coords = {"a": (10.8, 106.7), "b": (10.81, 106.71)}
    plan = lambda o, d, t, v, g: ("OK", 12.0)
    rows = mg.score_rows(
        [_trip(), _trip(id="2", origin="Z"), _trip(id="3", gmaps_eta_min=""), _trip(id="4", time_slot="x")],
        coords, "SCOOTER_AUTO", plan=plan)
    assert [r["status"] for r in rows] == ["scored", "skipped", "skipped", "skipped"]
    assert rows[0]["ape_pct"] == pytest.approx(20.0)
    assert "no coordinates" in rows[1]["reason"]


def test_non_ok_router_status_is_skipped():
    rows = mg.score_rows([_trip()], {"a": (1, 1), "b": (2, 2)}, "SCOOTER_AUTO",
                         plan=lambda *a: ("NO_SAFE_ROUTE", 0.0))
    assert rows[0]["status"] == "skipped"


def test_mode_column_selects_vehicle():
    rows = mg.score_rows([_trip(mode="Ô tô")], {"a": (1, 1), "b": (2, 2)}, "SCOOTER_AUTO",
                         plan=lambda *a: ("OK", 10.0))
    assert rows[0]["vehicle"] == "SEDAN"


def test_summarise_separates_dry_and_wet():
    rows = [dict(status="scored", group="dry", slot="Sáng", ape_pct=10.0, smartroute_eta_min=11, gmaps_eta_min=10),
            dict(status="scored", group="dry", slot="Sáng", ape_pct=30.0, smartroute_eta_min=7, gmaps_eta_min=10),
            dict(status="scored", group="wet", slot="Chiều", ape_pct=50.0, smartroute_eta_min=15, gmaps_eta_min=10),
            dict(status="skipped", group="dry", slot="Sáng")]
    s = {(x["group"], x["slot"]): x for x in mg.summarise(rows)}
    assert s[("dry", "Sáng")]["mape_pct"] == 20.0 and s[("dry", "Sáng")]["n"] == 2
    assert s[("dry", "Sáng")]["bias_pct"] == -10.0
    assert s[("wet", "all")]["mape_pct"] == 50.0


def _row(off, status="OK", unsafe=0, arrival=100.0, flooded=0):
    return dict(scenario="S", depth_m=0.3, vehicle="V", od="O", offset_min=off, status=status,
                unsafe_edges=unsafe, flooded_segments=flooded, arrival_s=arrival,
                travel_s=arrival if arrival == "" else arrival - off * 60)


def test_best_departure_needs_safe_ok_route():
    rows = [_row(0, "NO_SAFE_ROUTE", "", ""), _row(30, unsafe=2, arrival=1900), _row(60, arrival=3700)]
    assert dt.best_departure(rows)["offset_min"] == 60


def test_summary_verdicts():
    wait = dt.summarise_group([_row(0, "NO_SAFE_ROUTE", "", ""), _row(30, arrival=1900)])
    assert wait["verdict"] == "waiting makes a safe trip possible"
    now = dt.summarise_group([_row(0, arrival=500), _row(30, arrival=2300)])
    assert now["verdict"] == "leaving now is already best"
    none = dt.summarise_group([_row(0, "NO_SAFE_ROUTE", "", ""), _row(30, "NO_SAFE_ROUTE", "", "")])
    assert none["verdict"] == "no safe departure within the window"
    earlier = dt.summarise_group([_row(0, arrival=900, flooded=3), _row(30, arrival=1700, flooded=0)])
    assert earlier["verdict"] == "leaving now is already best"  # waiting 30 min costs more than the detour saves


def test_min_travel_reports_in_vehicle_time_separately():
    s = dt.summarise_group([_row(0, arrival=500), _row(60, arrival=3700)])  # travel 500 vs 100
    assert s["min_travel_s"] == 100 and s["min_travel_offset_min"] == 60
    assert s["verdict"] == "leaving now is already best"


def test_hub_benchmark_uses_routing_planner():
    from smartroute.routing.multimodal import plan_multimodal

    assert hub_benchmark.plan_multimodal is plan_multimodal


def test_hub_csv_records_every_itinerary():
    results = ROOT / "tests/evaluation_results"
    with (results / "W9_hub.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    with (results / "W9_departure_summary.csv").open(encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))

    def case(row):
        return row["scenario"], row["depth_m"], row["vehicle"], row["od"]

    assert rows and sorted(map(case, rows)) == sorted(map(case, cases))
    for row in rows:
        assert row["hub_status"] in {"OK", "DEGRADED_DATA", "NO_SAFE_ROUTE"}
        if row["mode"] == "none":
            assert row["hub_status"] == "NO_SAFE_ROUTE" and row["leg_count"] == "0"
            assert not any(row[k] for k in ("hub_name", "leg1_time_s", "leg2_time_s", "transfer_s", "total_time_s"))
        elif row["mode"] == "direct":
            assert row["hub_status"] == row["baseline_status"] and row["leg_count"] == "1"
            assert not any(row[k] for k in ("hub_name", "transfer_s", "leg2_time_s"))
            assert float(row["total_time_s"]) == float(row["leg1_time_s"]) >= 0
        else:
            assert row["mode"] == "multimodal" and row["hub_status"] == "OK"
            assert row["hub_name"] and row["leg_count"] == "2"
            durations = [float(row[k]) for k in ("leg1_time_s", "transfer_s", "leg2_time_s")]
            assert min(durations) >= 0 and float(row["total_time_s"]) == pytest.approx(sum(durations))

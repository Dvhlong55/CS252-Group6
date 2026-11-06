import csv
from pathlib import Path

import pytest

from src.flood_predictor.area import run_area
from src.flood_predictor.area_config import atomic_json, fingerprint, load_area_config
from src.flood_predictor.area_inputs import prepare_area_inputs
from src.flood_predictor.phu_an import export_csv
from src.flood_predictor.response_groups import predict_area
from src.flood_predictor.road_provider import FixtureRoadProvider
from src.flood_predictor.snapshot import lookup_edge_depth


ROOT = Path(__file__).resolve().parents[2]
VALID_AT = "2026-02-21T00:00:00+00:00"
EARLY = "2026-02-20T20:00:00+00:00"
LATER = "2026-02-20T22:00:00+00:00"


@pytest.fixture
def captures(tmp_path):
    rain_paths, tide_rows = [], []
    for as_of, rain, high, high_time in (
        (EARLY, 12, 1.6, VALID_AT),
        (LATER, 40, 1.9, "2026-02-21T00:30:00+00:00"),
    ):
        response = {
            "utc_offset_seconds": 0, "hourly_units": {"precipitation": "mm"},
            "hourly": {"time": ["2026-02-21T00:00"], "precipitation": [rain]},
        }
        path = tmp_path / f"rain-{rain}.json"
        atomic_json(path, {
            "provider": "open-meteo", "product": "forecast", "model": "best_match",
            "requested_latitude": 10.8297, "requested_longitude": 106.7226,
            "available_at": as_of, "response_sha256": fingerprint(response), "response": response,
        })
        rain_paths.append(path)
        for kind, time, level in (
            ("low", "2026-02-20T23:30:00+00:00", 0.1),
            ("high", high_time, high),
        ):
            tide_rows.append({
                "kind": "forecast", "station": "Phu An", "reported_date_local": "2026-02-21",
                "time_utc": time, "water_level_m": level, "value_status": "available",
                "event_type": kind, "issued_at": as_of, "source_sha256": as_of,
                "source_url": "fixture:tide", "vertical_datum": "assumed_common_datum",
            })
    tide = tmp_path / "tide.csv"
    export_csv(tide, tide_rows)
    return tide, rain_paths


def test_forecast_as_of_uses_a_single_edition_and_excludes_future_inputs(captures):
    tide, rain_paths = captures
    mapping = {"zones": [{"zone_id": "demo"}]}
    config = {"rain_window_hours": 1, "max_tide_gap_hours": 12, "phu_an_alert_level_m": 1.4}

    def prepared(cutoff):
        return prepare_area_inputs(
            mapping, config, mode="forecast", at=VALID_AT, run_issued_at=cutoff,
            phu_an_csv=tide, rain_forecasts=rain_paths,
        )

    before = prepared("2026-02-20T19:00:00+00:00")
    early = prepared(EARLY)
    late = prepared(LATER)
    assert before["hourly_forecast"][0]["precipitation_window_mm"] is None
    assert before["tide_metadata"]["reason"] == "NO_TIDE_BULLETIN_AS_OF"
    assert early["hourly_forecast"][0]["precipitation_window_mm"] == 12
    assert early["tide_level_m"] == 1.6
    assert early["tide_metadata"]["method"] == "forecast_extremum"
    assert early["hourly_forecast"][0]["rain_and_high_tide"] is True
    assert late["hourly_forecast"][0]["precipitation_window_mm"] == 40
    # The newer edition moved the high tide by 30 minutes. Do not reuse the old exact point.
    assert late["tide_level_m"] == pytest.approx(1.0)
    assert late["hourly_forecast"][0]["rain_and_high_tide"] is False


def test_forecast_snapshot_keeps_missing_elevation_and_separates_pointer(captures, tmp_path):
    tide, rain_paths = captures
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    provider = FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json")
    result = run_area(config=config, road_provider=provider, at=VALID_AT, output=tmp_path,
                      mode="forecast", run_issued_at=EARLY, phu_an_csv=tide, rain_forecasts=rain_paths)
    path = Path(result["snapshot_path"])
    edge = lookup_edge_depth(path, "demo-missing")
    assert edge["h_water_m"] is None
    assert "MISSING_ROAD_ELEVATION_M" in edge["reason_codes"]
    assert edge["as_of"] == EARLY and edge["valid_at"] == VALID_AT
    assert lookup_edge_depth(path, "demo-a")["h_water_m"] == pytest.approx(.412)
    assert result["manifest"]["routing_ready"] is False
    assert (tmp_path / config["area_id"] / "latest_forecast.json").exists()
    assert not (tmp_path / config["area_id"] / "latest.json").exists()
    with (path / "hourly_forecast.csv").open() as stream:
        assert len(list(csv.DictReader(stream))) == 24


def test_estimated_elevation_requires_tide_alignment_or_explicit_scenario(captures):
    from src.flood_predictor.zoning import build_area_mapping

    tide, rain_paths = captures
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    roads = FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json").load_edges(config["area_id"])
    edge = next(edge for edge in roads["edges"] if edge["edge_id"] == "demo-a")
    edge.update(elevation_source="estimated", vertical_datum="EGM2008", elevation_dataset="FABDEM V1-2")
    mapping = build_area_mapping(config, {**roads, "edges": [edge]})
    inputs = prepare_area_inputs(mapping, config, mode="forecast", at=VALID_AT, run_issued_at=EARLY,
                                 phu_an_csv=tide, rain_forecasts=rain_paths)

    blocked = predict_area(mapping, inputs, config)["edge_depths"][0]
    assert blocked["h_water_m"] is None
    assert blocked["road_elevation_m"] == 1.2
    assert blocked["reason_codes"] == ["UNVERIFIED_TIDE_DATUM"]

    scenario_config = {**config, "allow_assumed_tide_datum": True,
                       "defaults": {**config["defaults"], "tide_to_road_offset_m": .89}}
    scenario = predict_area(mapping, inputs, scenario_config)["edge_depths"][0]
    assert scenario["h_water_m"] == pytest.approx(1.302)
    assert scenario["tide_datum_assumed"] is True

    inputs["tide_metadata"]["vertical_datums"] = ["EGM2008"]
    aligned = predict_area(mapping, inputs, scenario_config)["edge_depths"][0]
    assert aligned["h_water_m"] == pytest.approx(.412)
    assert aligned["tide_datum_assumed"] is False


def test_direct_edge_telemetry_applies_lead_and_source_age_limits(captures, tmp_path):
    tide, rain_paths = captures
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    provider = FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json")

    def query(policy, as_of=EARLY):
        return run_area(config={**config, **policy}, road_provider=provider, at=VALID_AT,
                        output=tmp_path, mode="forecast", run_issued_at=as_of,
                        phu_an_csv=tide, rain_forecasts=rain_paths, edge_id="demo-a")["telemetry"]

    at_limit = query({"forecast_max_lead_hours": 4})
    assert at_limit["forecast_policy"]["lead_hours"] == 4
    assert at_limit["h_telemetry_m"] == pytest.approx(.412)
    assert at_limit["h_telemetry_m"] == at_limit["h_water_m"]
    assert at_limit["h_telemetry_m"] == pytest.approx(at_limit["tidal_depth_m"] + at_limit["rain_ponding_m"])
    assert at_limit["governing_zone_id"]
    assert not (tmp_path / config["area_id"] / "snapshots").exists()

    outside = query({"forecast_max_lead_hours": 3.99})
    assert outside["h_telemetry_m"] is None
    assert outside["reason_codes"] == ["FORECAST_HORIZON_EXCEEDED"]

    stale = query({"max_rain_capture_age_hours": .5, "max_tide_bulletin_age_hours": .5},
                  as_of="2026-02-20T21:00:00+00:00")
    assert stale["h_telemetry_m"] is None
    assert {"STALE_RAIN_FORECAST", "STALE_TIDE_BULLETIN"}.issubset(stale["reason_codes"])

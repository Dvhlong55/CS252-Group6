"""End-to-end forcing integration without Earth Engine credentials."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.flood_predictor import area_inputs, gee_rain
from src.flood_predictor.area import run_area
from src.flood_predictor.area_config import load_area_config, read_json
from src.flood_predictor.forecast import prepare_forecast_inputs
from src.flood_predictor.road_provider import FixtureRoadProvider
from src.flood_predictor.zoning import build_area_mapping

ROOT = Path(__file__).resolve().parents[2]
AT = datetime(2026, 2, 21, tzinfo=timezone.utc)


class HarmonicModel:
    source_key = "test-model-hash"
    metadata = {"station": "Phu An", "kind": "harmonic_prediction",
                "method": "utide_harmonic", "vertical_datums": ["assumed_common_datum"],
                "vertical_datum": "assumed_common_datum",
                "available_at": "2026-01-01T00:00:00+00:00"}

    def tide_at(self, at, as_of=None):
        if as_of is not None and as_of < datetime(2026, 1, 1, tzinfo=timezone.utc):
            return None, {**self.metadata, "reason": "TIDE_MODEL_NOT_AVAILABLE_AS_OF"}
        return 1.6, dict(self.metadata)


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(area_inputs.harmonic_tide, "load_model", lambda _: HarmonicModel())
    config = load_area_config(ROOT / "configs/areas/binh_thanh.json")
    roads = read_json(ROOT / "tests/fixtures/area_roads.json")
    return config, build_area_mapping(config, roads)


def satellite_fetcher(calls, missing=False):
    def fetch(latitude, longitude, start, end, *, provider, project, on_attempt):
        calls.append((latitude, longitude, start, end, provider, project))
        on_attempt()
        spec = gee_rain.dataset_spec(provider)
        rows = [["id", "longitude", "latitude", "time", spec["band"]]]
        cursor = start
        while cursor < end:
            rows.append([str(cursor), longitude, latitude, cursor.timestamp() * 1000,
                         None if missing else 10.0])
            cursor += timedelta(minutes=spec["step_minutes"])
        return {"provider": provider, **spec, "unit": "mm/h", "interval": "starting_at_timestamp",
                "image_statuses": ["provisional"], "region": rows}
    return fetch


@pytest.mark.parametrize("provider", gee_rain.PROVIDERS)
def test_satellite_and_harmonic_feed_area_and_cache(setup, tmp_path, provider):
    config, mapping = setup
    calls = []
    args = dict(at=AT, rain_source=provider, tide_source="harmonic", tide_model="model.json",
                gee_project="test-project", gee_fetcher=satellite_fetcher(calls), cache_dir=tmp_path,
                request_pause_s=0, fetcher=lambda *a, **k: pytest.fail("Open-Meteo must not be called"))
    cold = area_inputs.prepare_area_inputs(mapping, config, **args)
    assert len(calls) == len(mapping["zones"])
    assert all(call[2:4] == (AT - timedelta(hours=1), AT) for call in calls)
    assert cold["tide_level_m"] == 1.6
    assert cold["tide_metadata"]["kind"] == "harmonic_prediction"
    assert cold["rain_model"] == gee_rain.DATASETS[provider]["collection"]
    assert all(source["rainfall_mm"] == 10 for source in cold["rain_sources"].values())
    warm = area_inputs.prepare_area_inputs(mapping, config, **args)
    assert warm["metrics"]["api_request_count"] == 0
    assert warm["metrics"]["rain_cache_hits"] == len(calls)
    args["data_revision"] = "new-revision"
    area_inputs.prepare_area_inputs(mapping, config, **args)
    assert len(calls) == 2 * len(mapping["zones"])


def test_provider_separates_cache_and_missing_is_not_dry(setup, tmp_path):
    config, mapping = setup
    calls = []
    for provider in gee_rain.PROVIDERS:
        inputs = area_inputs.prepare_area_inputs(
            mapping, config, at=AT, rain_source=provider, tide_model="model.json",
            gee_fetcher=satellite_fetcher(calls, missing=True), cache_dir=tmp_path, request_pause_s=0)
        assert all(source["rainfall_mm"] is None for source in inputs["rain_sources"].values())
        assert inputs["metrics"]["rain_cache_hits"] == 0
    assert len(calls) == len(gee_rain.PROVIDERS) * len(mapping["zones"])


def test_satellite_cannot_be_selected_for_future_forecast(setup):
    config, mapping = setup
    with pytest.raises(ValueError, match="not future rainfall forecasts"):
        area_inputs.prepare_area_inputs(mapping, config, at=AT, run_issued_at=AT,
                                        mode="forecast", rain_source="gee-imerg", tide_model="model.json")


def test_area_requires_local_station_model(setup, monkeypatch):
    config, mapping = setup
    model = HarmonicModel()
    model.metadata = {**model.metadata, "station": "Vung Tau"}
    monkeypatch.setattr(area_inputs.harmonic_tide, "load_model", lambda _: model)
    with pytest.raises(ValueError, match="Phu An harmonic model"):
        area_inputs.prepare_area_inputs(mapping, config, at=AT, tide_model="model.json")


def test_relative_datum_cannot_use_assumed_area_offset(setup, monkeypatch):
    config, mapping = setup
    config["allow_assumed_tide_datum"] = True
    model = HarmonicModel()
    model.metadata = {**model.metadata, "source_metadata": {"absolute_datum_verified": False}}
    monkeypatch.setattr(area_inputs.harmonic_tide, "load_model", lambda _: model)
    with pytest.raises(ValueError, match="Relative-datum"):
        area_inputs.prepare_area_inputs(mapping, config, at=AT, tide_model="model.json")


def test_empirical_transfer_requires_explicit_scenario(setup, monkeypatch):
    config, mapping = setup
    model = HarmonicModel()
    model.metadata = {**model.metadata,
                      "vertical_datum": "station_datum_unspecified_in_bulletin",
                      "source_metadata": {"absolute_datum_verified": False},
                      "station_transfer": {"schema": "phu-an-extrema-transfer-v1"}}
    monkeypatch.setattr(area_inputs.harmonic_tide, "load_model", lambda _: model)
    args = dict(at=AT, tide_model="model.json", rain_source="gee-gsmap",
                gee_fetcher=satellite_fetcher([]), request_pause_s=0)
    with pytest.raises(ValueError, match="assumed-datum scenario"):
        area_inputs.prepare_area_inputs(mapping, config, **args)
    config["allow_assumed_tide_datum"] = True
    inputs = area_inputs.prepare_area_inputs(mapping, config, **args)
    assert inputs["tide_level_m"] == 1.6
    assert inputs["tide_metadata"]["source_metadata"]["absolute_datum_verified"] is False


def test_harmonic_forecast_respects_cutoff_without_bulletin_expiry(setup):
    config, mapping = setup
    config["max_tide_bulletin_age_hours"] = 1
    inputs = prepare_forecast_inputs(mapping, config, at=AT, as_of=AT,
                                     phu_an_csv=None, rain_paths=[], harmonic_model=HarmonicModel())
    assert inputs["tide_level_m"] == 1.6
    assert inputs["tide_source"] == "harmonic"
    assert len(inputs["hourly_forecast"]) == 24
    assert all(row["tide_method"] == "utide_harmonic" for row in inputs["hourly_forecast"])
    earlier = AT.replace(year=2025)
    inputs = prepare_forecast_inputs(mapping, config, at=earlier, as_of=earlier,
                                     phu_an_csv=None, rain_paths=[], harmonic_model=HarmonicModel())
    assert inputs["tide_level_m"] is None
    assert inputs["tide_metadata"]["reason"] == "TIDE_MODEL_NOT_AVAILABLE_AS_OF"


def test_harmonic_alert_needs_same_datum(setup):
    config, mapping = setup
    config["phu_an_alert_level_m"] = 1.4
    args = dict(at=AT, as_of=AT, phu_an_csv=None, rain_paths=[], harmonic_model=HarmonicModel())
    inputs = prepare_forecast_inputs(mapping, config, **args)
    assert inputs["phu_an_alert_level_m"] is None
    assert inputs["phu_an_alert_reason"] == "UNVERIFIED_ALERT_DATUM"
    config["phu_an_alert_vertical_datum"] = "assumed_common_datum"
    inputs = prepare_forecast_inputs(mapping, config, **args)
    assert inputs["phu_an_alert_level_m"] == 1.4
    assert inputs["phu_an_alert_reason"] is None


def test_snapshot_exports_new_provider_labels_and_provenance(setup, tmp_path):
    config, _ = setup
    result = run_area(config=config, road_provider=FixtureRoadProvider(ROOT / "tests/fixtures/area_roads.json"),
                      at=AT, output=tmp_path, rain_source="gee-imerg", tide_model="model.json",
                      gee_fetcher=satellite_fetcher([]))
    manifest = result["manifest"]
    assert manifest["rain_source"] == "gee-imerg"
    assert manifest["tide_source"] == "harmonic"
    assert manifest["metrics"]["edge_count_with_depth"] > 0
    assert "IMERG" in Path(result["rain_map_path"]).read_text(encoding="utf-8")
    inputs = read_json(Path(result["snapshot_path"]) / "inputs.json")
    assert inputs["tide_metadata"]["kind"] == "harmonic_prediction"

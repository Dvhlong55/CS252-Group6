"""Satellite rates, missing intervals and Earth Engine transport contracts."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace

import pytest

from src.flood_predictor import gee_rain
from src.flood_predictor.open_meteo import DataError


AT = datetime(2024, 10, 8, 16, tzinfo=timezone.utc)


def response(provider="gee-imerg", rates=(12, 8), start=AT):
    spec = gee_rain.dataset_spec(provider)
    return {
        "provider": provider, **spec, "unit": "mm/h",
        "interval": "starting_at_timestamp",
        "region": [["id", "longitude", "latitude", "time", spec["band"]]] + [
            [f"image-{i}", 106.75, 10.85,
             int((start + timedelta(minutes=i * spec["step_minutes"])).timestamp() * 1000), rate]
            for i, rate in enumerate(rates)
        ],
    }


def test_imerg_rates_integrate_half_hours_and_timestamp_marks_start():
    rows = gee_rain.normalize(response())
    assert rows[AT]["precipitation_mm"] == 6
    assert rows[AT + timedelta(minutes=30)]["precipitation_mm"] == 4
    assert gee_rain.rainfall_at(rows, AT + timedelta(hours=1)) == (10, "satellite_interval_total")
    assert gee_rain.rainfall_at(rows, AT)[0] is None
    assert gee_rain.rainfall_at(rows, AT + timedelta(minutes=45), .5) == (5, "uniform_within_source_interval")


def test_gsmap_hourly_rate_utc_offset_and_partial_intervals():
    start = datetime(2024, 10, 8, 23, tzinfo=timezone.utc)
    rows = gee_rain.normalize(response("gee-gsmap", (4, 12), start))
    # 07:30 local is 00:30 UTC, crossing both the day and source interval.
    assert gee_rain.rainfall_at(rows, "2024-10-09T07:30:00+07:00") == (8, "uniform_within_source_interval")
    assert gee_rain.rainfall_at(rows, "2024-10-09T08:00:00+07:00", 2) == (16, "satellite_interval_total")


def test_missing_intervals_never_become_zero_and_dry_interval_is_valid():
    rows = gee_rain.normalize(response(rates=(0, None, 4, 8)))
    assert gee_rain.rainfall_at(rows, AT + timedelta(minutes=30), .5)[0] == 0
    assert gee_rain.rainfall_at(rows, AT + timedelta(hours=1))[0] is None
    del rows[AT + timedelta(minutes=30)]
    assert gee_rain.rainfall_at(rows, AT + timedelta(hours=2), 2)[0] is None
    assert gee_rain.rainfall_at(rows, AT + timedelta(hours=3), 1)[0] is None
    assert gee_rain.rainfall_at({}, AT)[0] is None


@pytest.mark.parametrize("rate", [-1, True, "12", float("nan"), float("inf")])
def test_invalid_rate_is_rejected(rate):
    with pytest.raises(DataError):
        gee_rain.normalize(response(rates=(rate,)))


def test_malformed_duplicate_and_overlapping_intervals_are_rejected():
    raw = response()
    raw["region"].append(deepcopy(raw["region"][1]))
    with pytest.raises(DataError, match="Duplicate"):
        gee_rain.normalize(raw)
    raw = response()
    raw["region"][1][3] += 1000
    with pytest.raises(DataError, match="cadence"):
        gee_rain.normalize(raw)
    rows = gee_rain.normalize(response())
    rows[AT]["interval_end"] += timedelta(minutes=15)
    with pytest.raises(DataError, match="Overlapping"):
        gee_rain.rainfall_at(rows, AT + timedelta(hours=1))


@pytest.mark.parametrize("changes", [
    {"provider": "gee-gsmap"}, {"band": "precipitationCal"}, {"step_minutes": 60},
    {"unit": "mm"}, {"interval": "preceding_hour"}, {"region": []},
])
def test_wrong_provider_units_and_schema_cannot_reuse_other_cache(changes):
    with pytest.raises(ValueError):
        gee_rain.normalize({**response(), **changes}, "gee-imerg")


@pytest.mark.parametrize("duration", [0, -1, True, float("nan")])
def test_invalid_windows_and_naive_times_are_rejected(duration):
    with pytest.raises(ValueError):
        gee_rain.rainfall_at({}, AT, duration)
    with pytest.raises(ValueError, match="timezone"):
        gee_rain.rainfall_at({}, "2024-10-08T16:00:00", 1)


class FakeEE:
    """A small transport double; no credential discovery or network is performed."""

    def __init__(self, raw, statuses=("provisional",)):
        self.raw = raw
        self.statuses = statuses
        self.calls = []
        self.Geometry = SimpleNamespace(Point=lambda coordinate: coordinate)
        self.Algorithms = SimpleNamespace(If=lambda condition, yes, no: yes if condition else no)

    def Initialize(self, **kwargs):
        self.calls.append(("initialize", kwargs))

    def ImageCollection(self, name):
        self.calls.append(("collection", name))
        return self

    def filterDate(self, start, end):
        self.start, self.end = datetime.fromisoformat(start), datetime.fromisoformat(end)
        self.calls.append(("filterDate", start, end))
        return self

    def sort(self, name):
        assert name == "system:time_start"
        return self

    def select(self, names):
        self.calls.append(("select", names))
        return self

    def _rows(self):
        return [row for row in self.raw["region"][1:]
                if self.start.timestamp() * 1000 <= row[3] < self.end.timestamp() * 1000]

    def size(self):
        return SimpleNamespace(gt=lambda n: len(self._rows()) > n)

    def getRegion(self, **kwargs):
        self.calls.append(("getRegion", kwargs))
        return [self.raw["region"][0], *self._rows()]

    def aggregate_array(self, name):
        assert name == "status"
        return SimpleNamespace(distinct=lambda: list(self.statuses) if self._rows() else [])

    def Dictionary(self, value):
        return SimpleNamespace(getInfo=lambda: value)


def test_transport_dataset_band_intervals_grid_metadata_and_chunking():
    client = FakeEE(response("gee-gsmap", rates=[2] * 50))
    calls = []
    raw = gee_rain.fetch_rain(10.85, 106.75, AT + timedelta(minutes=15), AT + timedelta(days=2),
                             provider="gee-gsmap", project="research-project", ee_module=client,
                             chunk_days=1, on_attempt=lambda: calls.append(1))
    assert len(calls) == 2
    assert client.calls[0] == ("initialize", {"project": "research-project"})
    assert ("select", ["hourlyPrecipRateGC", "gaugeQualityInfo"]) in client.calls
    windows = [call[1:] for call in client.calls if call[0] == "filterDate"]
    assert windows == [(AT.isoformat(), (AT + timedelta(days=1)).isoformat()),
                       ((AT + timedelta(days=1)).isoformat(), (AT + timedelta(days=2)).isoformat())]
    sampling = next(call[1] for call in client.calls if call[0] == "getRegion")
    assert sampling == {"geometry": [106.75, 10.85], "crs": "EPSG:4326",
                        "crsTransform": [0.1, 0, -180, 0, -0.1, 90]}
    assert raw["image_statuses"] == ["provisional"]
    assert len(gee_rain.normalize(raw)) == 48
    assert gee_rain.rainfall_at(gee_rain.normalize(raw), AT + timedelta(days=2), 48)[0] == 96
    json.dumps(raw, allow_nan=False)


def test_gsmap_quality_is_preserved_without_claiming_gauge_adjustment():
    raw = response("gee-gsmap", (2, 0))
    raw["region"][0].append("gaugeQualityInfo")
    raw["region"][1].append(0)
    raw["region"][2].append(1)
    rows = gee_rain.normalize(raw)
    assert rows[AT]["gauge_quality"] == 0
    assert rows[AT + timedelta(hours=1)]["gauge_quality"] == 1


def test_empty_collection_is_missing_and_environment_project_is_used(monkeypatch):
    monkeypatch.setenv("GEE_PROJECT", "test-project")
    client = FakeEE(response(rates=()))
    raw = gee_rain.fetch_rain(10.8, 106.7, AT, AT + timedelta(hours=1),
                             provider="gee-imerg", ee_module=client)
    assert gee_rain.normalize(raw) == {}
    assert raw["image_statuses"] == []
    assert client.calls[0] == ("initialize", {"project": "test-project"})


def test_missing_project_future_interval_and_bad_coordinates_fail_before_network(monkeypatch, tmp_path):
    monkeypatch.delenv("GEE_PROJECT", raising=False)
    monkeypatch.setattr(gee_rain, "PROJECT_CONFIG", tmp_path / "absent.json")
    client = FakeEE(response())
    with pytest.raises(DataError, match="GEE_PROJECT"):
        gee_rain.fetch_rain(10.8, 106.7, AT, AT + timedelta(hours=1), ee_module=client)
    with pytest.raises(ValueError, match="future"):
        gee_rain.fetch_rain(10.8, 106.7, AT, datetime.now(timezone.utc) + timedelta(days=1),
                            project="p", ee_module=client)
    with pytest.raises(ValueError):
        gee_rain.fetch_rain(float("nan"), 106.7, AT, AT + timedelta(hours=1), project="p", ee_module=client)
    assert not client.calls


def test_local_project_setting_and_override_precedence(monkeypatch, tmp_path):
    settings = tmp_path / "earth_engine.local.json"
    settings.write_text('{"project_id": "local-project"}', encoding="utf-8")
    monkeypatch.setattr(gee_rain, "PROJECT_CONFIG", settings)
    monkeypatch.delenv("GEE_PROJECT", raising=False)
    assert gee_rain.resolve_project() == "local-project"
    monkeypatch.setenv("GEE_PROJECT", "environment-project")
    assert gee_rain.resolve_project() == "environment-project"
    assert gee_rain.resolve_project("explicit-project") == "explicit-project"


def test_initialization_and_query_errors_are_actionable_without_exposing_tokens():
    client = FakeEE(response())
    client.Initialize = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("secret-token"))
    with pytest.raises(DataError, match="authenticate") as error:
        gee_rain.fetch_rain(10.8, 106.7, AT, AT + timedelta(hours=1), project="p", ee_module=client)
    assert "secret-token" not in str(error.value)
    client = FakeEE(response())
    client.Dictionary = lambda value: (_ for _ in ()).throw(RuntimeError("secret-token"))
    with pytest.raises(DataError, match="query failed") as error:
        gee_rain.fetch_rain(10.8, 106.7, AT, AT + timedelta(hours=1), project="p", ee_module=client)
    assert "secret-token" not in str(error.value)

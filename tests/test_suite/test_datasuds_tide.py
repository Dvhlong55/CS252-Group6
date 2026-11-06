import pytest

from src.flood_predictor.datasuds_tide import parse_station


def source(tmp_path, text):
    path = tmp_path / "HOBO3-post.tab"
    path.write_text(text, encoding="utf-8")
    return path


HEADER = "Date Time, GMT+07:00\tWater Level, meters\n"


def test_local_time_missing_negative_and_irregular_samples_are_preserved(tmp_path):
    path = source(tmp_path, HEADER + "2022-10-24 15:00:00\t\n"
                  "2022-10-24 15:15:00\t-0.2\n2022-10-24 15:20:04\t0.3\n")
    rows, valid, meta = parse_station(path, "HOBO3")
    assert rows[0]["time_utc"] == "2022-10-24T08:00:00+00:00"
    assert rows[0]["water_level_m"] is None
    assert valid[0]["water_level_m"] == -0.2
    assert valid[1]["time_utc"] == "2022-10-24T08:20:04+00:00"
    assert meta["missing_count"] == 1
    assert meta["cadence_seconds_counts"] == {"304.0": 1, "900.0": 1}
    assert meta["absolute_datum_verified"] is False
    assert rows[0]["station"] == "HOBO3"
    assert "mean_removed" in meta["vertical_datum"]
    assert "Phu An" not in str(meta)


@pytest.mark.parametrize("text, message", [
    ("Date Time, GMT+00:00\tWater Level, meters\n", "GMT"),
    (HEADER.replace("meters", "cm"), "meters"),
    (HEADER + "2022-10-24 15:00:00\tNaN\n", "Nonfinite"),
    (HEADER + "2022-10-24 15:00:00\t0.2\n2022-10-24 15:00:00\t0.3\n", "unique"),
    (HEADER + "2022-10-24 15:00:00\n", "Malformed"),
    (HEADER + "2022-10-24T15:00:00+07:00\t0.2\n", "naive"),
])
def test_invalid_source_cannot_silently_change_time_or_units(tmp_path, text, message):
    with pytest.raises(ValueError, match=message):
        parse_station(source(tmp_path, text), "HOBO3")


def test_station_file_identity_is_required(tmp_path):
    with pytest.raises(ValueError, match="selected station"):
        parse_station(source(tmp_path, HEADER), "HOBO2")

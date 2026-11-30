import pytest
from urllib.error import URLError

from src.input_understanding.citywide_geocoder import (
    HCMC_BBOX,
    parse_coordinate_query,
    _in_hcmc,
    search_hcmc_places,
    clear_geocode_cache,
)


@pytest.fixture(autouse=True)
def auto_clear_cache():
    clear_geocode_cache()
    yield
    clear_geocode_cache()


def test_parse_coordinate_query_valid_and_invalid():
    valid = parse_coordinate_query("10.7715, 106.6695")
    assert valid is not None
    lat, lon = valid
    assert lat == 10.7715
    assert lon == 106.6695

    assert parse_coordinate_query("invalid, query") is None
    assert parse_coordinate_query("10.7715") is None
    assert parse_coordinate_query("") is None


@pytest.mark.parametrize("short_query", ["", "a", "  "])
def test_search_short_query_returns_empty(short_query):
    mock_called = []

    def mock_fetch(url, timeout):
        mock_called.append(url)
        return {}

    res = search_hcmc_places(short_query, fetch_json=mock_fetch)
    assert res["results"] == []
    assert len(mock_called) == 0


def test_search_coordinate_passthrough():
    mock_called = []

    def mock_fetch(url, timeout):
        mock_called.append(url)
        return {}

    res = search_hcmc_places("10.7715, 106.6695", fetch_json=mock_fetch)
    assert len(res["results"]) == 1
    assert res["results"][0]["provider"] == "coords"
    assert res["results"][0]["lat"] == 10.7715
    assert res["results"][0]["lon"] == 106.6695
    assert len(mock_called) == 0


def test_photon_results_filtered_to_hcmc_bbox():
    def mock_fetch(url, timeout):
        if "photon" in url:
            return {
                "features": [
                    {
                        "geometry": {"coordinates": [105.85, 21.02]},
                        "properties": {
                            "name": "Hanoi Spot",
                            "city": "Hanoi",
                            "countrycode": "VN",
                        },
                    },
                    {
                        "geometry": {"coordinates": [106.698, 10.772]},
                        "properties": {
                            "name": "Cho Ben Thanh",
                            "district": "Quan 1",
                            "city": "Ho Chi Minh City",
                            "countrycode": "VN",
                        },
                    },
                ]
            }
        elif "nominatim" in url:
            return []
        return {}

    res = search_hcmc_places("Cho Ben Thanh", fetch_json=mock_fetch)
    results = res["results"]
    assert len(results) == 1
    assert results[0]["name"] == "Cho Ben Thanh"
    assert results[0]["lat"] == 10.772
    assert results[0]["lon"] == 106.698


def test_nominatim_fallback_when_photon_has_few_hits():
    def mock_fetch(url, timeout):
        if "photon" in url:
            return {
                "features": [
                    {
                        "geometry": {"coordinates": [106.682, 10.763]},
                        "properties": {
                            "name": "Photon Place",
                            "city": "Ho Chi Minh City",
                            "countrycode": "VN",
                        },
                    }
                ]
            }
        elif "nominatim" in url:
            return [
                {
                    "lat": "10.7629",
                    "lon": "106.6822",
                    "display_name": "Dai hoc Khoa hoc Tu nhien, Quan 5, Ho Chi Minh City",
                }
            ]
        return {}

    res = search_hcmc_places("Khoa hoc Tu nhien", fetch_json=mock_fetch)
    results = res["results"]
    assert len(results) == 2
    providers = {r["provider"] for r in results}
    assert "photon" in providers
    assert "nominatim" in providers


def test_nominatim_fallback_when_photon_raises():
    def mock_fetch(url, timeout):
        if "photon" in url:
            raise URLError("Network error")
        elif "nominatim" in url:
            return [
                {
                    "lat": "10.7715",
                    "lon": "106.6695",
                    "display_name": "Nominatim Fallback Item, Ho Chi Minh City",
                }
            ]
        return {}

    res = search_hcmc_places("Fallback Query", fetch_json=mock_fetch)
    results = res["results"]
    assert len(results) == 1
    assert results[0]["provider"] == "nominatim"
    assert results[0]["lat"] == 10.7715
    assert results[0]["lon"] == 106.6695


def test_deduplicates_nearby_photon_and_nominatim_results():
    def mock_fetch(url, timeout):
        if "photon" in url:
            return {
                "features": [
                    {
                        "geometry": {"coordinates": [106.6695, 10.7715]},
                        "properties": {
                            "name": "Exact Same Spot",
                            "city": "Ho Chi Minh City",
                            "countrycode": "VN",
                        },
                    }
                ]
            }
        elif "nominatim" in url:
            return [
                {
                    "lat": "10.77151",
                    "lon": "106.66951",
                    "display_name": "Exact Same Spot Near, Ho Chi Minh City",
                }
            ]
        return {}

    res = search_hcmc_places("Duplicate Test", fetch_json=mock_fetch)
    results = res["results"]
    assert len(results) == 1


def test_limit_enforced():
    def mock_fetch(url, timeout):
        if "photon" in url:
            features = []
            for i in range(6):
                features.append(
                    {
                        "geometry": {"coordinates": [106.6 + i * 0.01, 10.7 + i * 0.01]},
                        "properties": {
                            "name": f"Place {i}",
                            "city": "Ho Chi Minh City",
                            "countrycode": "VN",
                        },
                    }
                )
            return {"features": features}
        elif "nominatim" in url:
            return []
        return {}

    res = search_hcmc_places("Many Places", limit=3, fetch_json=mock_fetch)
    assert len(res["results"]) == 3


def test_hcmc_bbox_covers_all_key_districts():
    west, south, east, north = HCMC_BBOX
    district_coords = {
        "Q1": (10.7756, 106.7019),
        "Q7": (10.7340, 106.7217),
        "Q8": (10.7243, 106.6289),
        "Q10": (10.7761, 106.6675),
        "Binh Thanh": (10.8105, 106.7091),
        "Thu Duc": (10.8494, 106.7537),
        "Tan Binh": (10.8014, 106.6523),
    }

    for name, (lat, lon) in district_coords.items():
        assert _in_hcmc(lat, lon), f"District {name} at ({lat}, {lon}) is out of HCMC bbox"


def test_both_providers_fail_returns_empty_gracefully():
    def mock_fetch(url, timeout):
        raise URLError("Total outage")

    res = search_hcmc_places("Fail Query", fetch_json=mock_fetch)
    assert res["results"] == []
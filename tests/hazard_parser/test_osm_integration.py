from __future__ import annotations

import io
import json
import sys
from pathlib import Path
import pytest

_SRC = str(Path(__file__).resolve().parent.parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from smartroute.hazard_parser.osm_reverse import (
    OSMReverseGeocoder,
    ReverseGeocodedLocation,
    extract_street_from_address,
    teammate_forward_geocode,
)
from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver
from smartroute.hazard_parser.llm_extractor import LLMHazardParser, parse_hazard_input


class _FakeHTTPResponse:
    def __init__(self, payload: object) -> None:
        self._buffer = io.BytesIO(json.dumps(payload).encode("utf-8"))

    def read(self, *args, **kwargs):
        return self._buffer.read(*args, **kwargs)

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        self._buffer.close()
        return False


class _FakeOpener:
    def __init__(self, payload: object | None = None, exc: BaseException | None = None) -> None:
        self.payload = payload
        self.exc = exc
        self.call_count = 0

    def __call__(self, *args, **kwargs) -> _FakeHTTPResponse:
        self.call_count += 1
        if self.exc is not None:
            raise self.exc
        return _FakeHTTPResponse(self.payload)

    def open(self, *args, **kwargs) -> _FakeHTTPResponse:
        return self(*args, **kwargs)


_NOMINATIM_PAYLOAD = {
    "osm_type": "way",
    "osm_id": 123456,
    "lat": "10.77312",
    "lon": "106.70123",
    "display_name": "Đường Lê Lợi, Phường Bến Nghé, Quận 1, TP.HCM, Việt Nam",
    "address": {
        "road": "Đường Lê Lợi",
        "suburb": "Phường Bến Nghé",
        "city": "Quận 1",
        "state": "TP.HCM",
        "country": "Việt Nam",
    },
}


def test_extract_street_from_address_priority() -> None:
    assert (
        extract_street_from_address(
            {
                "road": "Đường Lê Lợi",
                "pedestrian": "Phố X",
                "suburb": "Phường Y",
            }
        )
        == "Đường Lê Lợi"
    )
    assert extract_street_from_address({"pedestrian": "Phố X", "suburb": "Phường Y"}) == "Phố X"
    assert extract_street_from_address({"suburb": "Phường Y"}) == "Phường Y"
    assert extract_street_from_address({}) == ""


def test_osm_reverse_geocoder_success_and_cache() -> None:
    fake_opener = _FakeOpener(payload=_NOMINATIM_PAYLOAD)
    geocoder = OSMReverseGeocoder(min_interval_s=0.0, opener=fake_opener)

    loc1 = geocoder.reverse(10.77312, 106.70123)
    loc2 = geocoder.reverse(10.77312, 106.70123)

    assert loc1 is not None
    assert loc1.street_name == "Đường Lê Lợi"
    assert loc1.ward == "Phường Bến Nghé"
    assert loc1.osm_id == "123456"

    assert loc2 is not None
    assert loc2.street_name == "Đường Lê Lợi"
    assert fake_opener.call_count == 1


def test_osm_reverse_geocoder_timeout_returns_none_gracefully() -> None:
    fake_opener = _FakeOpener(exc=TimeoutError("network down"))
    geocoder = OSMReverseGeocoder(min_interval_s=0.0, opener=fake_opener)

    result = geocoder.reverse(10.77, 106.70)
    assert result is None
    assert fake_opener.call_count == 1

    # Transient errors must not be cached.
    result2 = geocoder.reverse(10.77, 106.70)
    assert result2 is None
    assert fake_opener.call_count == 2


def test_osm_reverse_geocoder_invalid_coords() -> None:
    fake_opener = _FakeOpener()
    geocoder = OSMReverseGeocoder(min_interval_s=0.0, opener=fake_opener)

    assert geocoder.reverse(99.0, 106.70) is None
    assert geocoder.reverse(float("nan"), 106.70) is None
    assert geocoder.reverse(10.77, float("nan")) is None
    assert fake_opener.call_count == 0


def test_teammate_forward_geocode_bridge() -> None:
    matched_payload = {
        "status": "MATCHED",
        "latitude": 10.7769,
        "longitude": 106.7009,
        "matched_address": "Đường Lê Lợi, Quận 1, TP.HCM",
        "selected_candidate_id": "W98765",
        "provider": "Photon / OpenStreetMap",
    }

    def matched_geocoder(query: str) -> dict | None:
        return matched_payload

    def not_found_geocoder(query: str) -> dict | None:
        return {"status": "NOT_FOUND"}

    def raising_geocoder(query: str) -> dict | None:
        raise RuntimeError("geocoder down")

    res = teammate_forward_geocode("Đường Lê Lợi", geocoder_fn=matched_geocoder)
    assert res is not None
    assert res["street_name"] == "Đường Lê Lợi"
    assert res["latitude"] == 10.7769
    assert res["osm_id"] == "W98765"

    assert teammate_forward_geocode("anything", geocoder_fn=not_found_geocoder) is None
    assert teammate_forward_geocode("anything", geocoder_fn=raising_geocoder) is None


def test_street_resolver_forward_fallback_to_teammate_geocoder() -> None:
    geocoder_called = False

    def fake_geocoder(query: str) -> dict | None:
        nonlocal geocoder_called
        geocoder_called = True
        return {
            "status": "MATCHED",
            "latitude": 10.7769,
            "longitude": 106.7009,
            "matched_address": "Đường Lê Lợi, Quận 1, TP.HCM",
            "selected_candidate_id": "W98765",
            "provider": "Photon / OpenStreetMap",
        }

    resolver = BinhThanhStreetResolver(geocoder_fn=fake_geocoder)

    local_loc = resolver.resolve("Nguyễn Gia Trí trước HUTECH ngập", use_geocoder=True)
    assert local_loc is not None
    assert not geocoder_called

    geocoder_called = False
    remote_loc = resolver.resolve("Đường Lê Lợi Quận 1 ngập sâu", use_geocoder=True)
    assert remote_loc is not None
    assert remote_loc.canonical_name == "Đường Lê Lợi"
    assert remote_loc.latitude == 10.7769
    assert geocoder_called

    offline_loc = resolver.resolve("Đường Lê Lợi Quận 1 ngập sâu", use_geocoder=False)
    assert offline_loc is None


def test_street_resolver_reverse_from_coords() -> None:
    fake_opener = _FakeOpener(payload=_NOMINATIM_PAYLOAD)
    rev = OSMReverseGeocoder(min_interval_s=0.0, opener=fake_opener)
    resolver = BinhThanhStreetResolver(reverse_geocoder=rev)

    loc = resolver.resolve_from_coords(10.77312, 106.70123)
    assert loc is not None
    assert loc.canonical_name == "Đường Lê Lợi"


def test_parse_hazard_input_gps_pin_without_street_name() -> None:
    fake_opener = _FakeOpener(payload=_NOMINATIM_PAYLOAD)
    rev = OSMReverseGeocoder(min_interval_s=0.0, opener=fake_opener)
    resolver = BinhThanhStreetResolver(reverse_geocoder=rev)
    parser = LLMHazardParser(resolver=resolver)

    res = parse_hazard_input(
        "Chỗ này ngập gần nửa bánh xe",
        lat=10.77312,
        lon=106.70123,
        parser=parser,
    )
    assert res["street"] == "Đường Lê Lợi"
    assert res["depth_cm"] == 30
    assert res["hazard_type"] == "FLOOD"
    assert res["is_valid"] is True


def test_parse_hazard_input_spam_with_gps_pin_still_ignored() -> None:
    fake_opener = _FakeOpener(payload=_NOMINATIM_PAYLOAD)
    rev = OSMReverseGeocoder(min_interval_s=0.0, opener=fake_opener)
    resolver = BinhThanhStreetResolver(reverse_geocoder=rev)
    parser = LLMHazardParser(resolver=resolver)

    res = parse_hazard_input(
        "Trời mưa to quá",
        lat=10.77312,
        lon=106.70123,
        parser=parser,
    )
    assert res["is_valid"] is False
    assert res["hazard_type"] == "NONE"
    assert res["ignored"] is True
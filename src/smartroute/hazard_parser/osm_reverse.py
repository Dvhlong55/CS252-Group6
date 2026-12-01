"""OpenStreetMap Reverse Geocoding & Teammate Forward Geocoder Bridge (Module M4).

Provides:
1. OSMReverseGeocoder: Calls OpenStreetMap Nominatim Reverse API (/reverse)
   to turn GPS pin coordinates (lat, lon) into canonical street name, ward,
   and OSM metadata when a commuter report omits the street name.
2. teammate_forward_geocode: Zero-duplication bridge delegating local cache
   misses to the group's existing `input_understanding.geocoding.geocode_address`
   (Photon / OpenStreetMap forward geocoder) when available.

Author: Lê Quang Nguyên Phúc (MSSV: 25125070)
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)

DEFAULT_NOMINATIM_REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = "CS252-Group6-SmartRoute/1.0 (https://github.com/Dvhlong55/CS252-Group6)"
ATTRIBUTION = "© OpenStreetMap contributors, ODbL"

__all__ = [
    "DEFAULT_NOMINATIM_REVERSE_URL",
    "USER_AGENT",
    "ATTRIBUTION",
    "ReverseGeocodedLocation",
    "extract_street_from_address",
    "OSMReverseGeocoder",
    "teammate_forward_geocode",
    "_DEFAULT_REVERSE_GEOCODER",
    "reverse_geocode_coords",
]


@dataclass(frozen=True)
class ReverseGeocodedLocation:
    street_name: str
    latitude: float
    longitude: float
    ward: str = ""
    district: str = ""
    city: str = ""
    display_name: str = ""
    osm_type: str = ""
    osm_id: str = ""
    source: str = "osm_nominatim_reverse"


def extract_street_from_address(address: dict[str, Any]) -> str:
    for key in (
        "road",
        "pedestrian",
        "residential",
        "footway",
        "path",
        "neighbourhood",
        "suburb",
    ):
        value = address.get(key)
        if isinstance(value, str):
            stripped = value.strip()
            if stripped:
                return stripped
    return ""


class OSMReverseGeocoder:
    def __init__(
        self,
        *,
        endpoint: str = DEFAULT_NOMINATIM_REVERSE_URL,
        timeout: float = 2.0,
        min_interval_s: float = 1.1,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.timeout = timeout
        self.min_interval_s = min_interval_s
        self._opener = opener or urlopen
        self._cache: dict[tuple[float, float], ReverseGeocodedLocation | None] = {}
        self._lock = threading.Lock()
        self._last_request = 0.0

    def reverse(self, lat: float, lon: float) -> ReverseGeocodedLocation | None:
        lat_f = float(lat)
        lon_f = float(lon)

        if not math.isfinite(lat_f) or not math.isfinite(lon_f):
            return None
        if not -90.0 <= lat_f <= 90.0 or not -180.0 <= lon_f <= 180.0:
            return None

        key = (round(lat_f, 5), round(lon_f, 5))

        sleep_for = 0.0
        with self._lock:
            if key in self._cache:
                return self._cache[key]

            if self._last_request > 0.0 and self.min_interval_s > 0.0:
                now_m = time.monotonic()
                next_slot = self._last_request + self.min_interval_s
                if next_slot > now_m:
                    sleep_for = next_slot - now_m
                    self._last_request = next_slot
                else:
                    self._last_request = now_m
            else:
                self._last_request = time.monotonic()

        if sleep_for > 0.0:
            time.sleep(sleep_for)

        params = {
            "lat": str(lat_f),
            "lon": str(lon_f),
            "format": "jsonv2",
            "addressdetails": "1",
            "accept-language": "vi",
        }
        url = f"{self.endpoint}?{urlencode(params)}"
        req = Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )

        try:
            with self._opener(req, timeout=self.timeout) as resp:
                raw = resp.read()
            payload = json.loads(raw.decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
            logger.warning("OSM reverse geocode failed for %s", key, exc_info=True)
            return None

        if not isinstance(payload, dict):
            logger.warning("OSM reverse geocode returned non-dict payload for %s", key)
            return None

        address = payload.get("address") or {}
        if not isinstance(address, dict):
            address = {}

        street = extract_street_from_address(address)
        if not street:
            display_name = payload.get("display_name", "")
            if isinstance(display_name, str):
                street = display_name.split(",")[0].strip()

        if not street:
            with self._lock:
                self._cache[key] = None
            return None

        ward = address.get("suburb") or address.get("quarter") or address.get("village") or ""
        district = address.get("city_district") or address.get("county") or ""
        city = address.get("city") or address.get("state") or ""
        osm_type = str(payload.get("osm_type", ""))
        osm_id = str(payload.get("osm_id", ""))
        display_name_full = str(payload.get("display_name", ""))

        location = ReverseGeocodedLocation(
            street_name=street,
            latitude=lat_f,
            longitude=lon_f,
            ward=str(ward),
            district=str(district),
            city=str(city),
            display_name=display_name_full,
            osm_type=osm_type,
            osm_id=osm_id,
            source="osm_nominatim_reverse",
        )

        with self._lock:
            self._cache[key] = location
        return location


def teammate_forward_geocode(
    query: str,
    *,
    geocoder_fn: Callable[[str], dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    if not query or len(query.strip()) < 3:
        return None

    cleaned = query.strip()

    if geocoder_fn is None:
        resolved: Callable[[str], dict[str, Any]] | None = None
        search_fn: Callable[..., dict[str, Any]] | None = None
        try:
            from input_understanding.citywide_geocoder import search_hcmc_places as search_fn  # type: ignore[import-not-found]
        except ImportError:
            try:
                from src.input_understanding.citywide_geocoder import search_hcmc_places as search_fn  # type: ignore[import-not-found]
            except ImportError:
                search_fn = None

        if search_fn is not None:
            def _citywide_adapter(q: str) -> dict[str, Any]:
                geo = search_fn(q, limit=1)
                cands = (geo or {}).get("results") or []
                if not cands:
                    return {"status": "NOT_FOUND"}
                top = cands[0]
                return {
                    "status": "MATCHED",
                    "latitude": top.get("lat"),
                    "longitude": top.get("lon"),
                    "matched_address": top.get("name") or top.get("display_name") or q,
                    "provider": top.get("provider") or "citywide_geocoder",
                }

            resolved = _citywide_adapter
        if resolved is None:
            try:
                from input_understanding.geocoding import geocode_address as resolved  # type: ignore[import-not-found]
            except ImportError:
                try:
                    from src.input_understanding.geocoding import geocode_address as resolved  # type: ignore[import-not-found]
                except ImportError:
                    return None
        geocoder_fn = resolved

    assert geocoder_fn is not None

    try:
        res = geocoder_fn(cleaned)
    except Exception:
        logger.warning("teammate_forward_geocode raised for %r", cleaned, exc_info=True)
        return None

    try:
        if not isinstance(res, dict):
            return None
        if res.get("status") not in ("MATCHED", "SELECTED", "APPROXIMATE"):
            return None
        latitude = res.get("latitude")
        longitude = res.get("longitude")
        if latitude is None or longitude is None:
            return None

        matched = str(res.get("matched_address") or cleaned)
        street_name = matched.split(",")[0].strip() or cleaned

        return {
            "street_name": street_name,
            "latitude": float(latitude),
            "longitude": float(longitude),
            "ward": "",
            "display_name": matched,
            "osm_id": str(res.get("selected_candidate_id") or ""),
            "source": str(res.get("provider") or "Photon / OpenStreetMap"),
        }
    except Exception:
        logger.warning("teammate_forward_geocode produced invalid result for %r", cleaned, exc_info=True)
        return None


_DEFAULT_REVERSE_GEOCODER = OSMReverseGeocoder()


def reverse_geocode_coords(
    lat: float,
    lon: float,
    *,
    geocoder: OSMReverseGeocoder | None = None,
) -> ReverseGeocodedLocation | None:
    gc = geocoder or _DEFAULT_REVERSE_GEOCODER
    return gc.reverse(lat, lon)
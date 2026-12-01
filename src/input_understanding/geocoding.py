"""Address lookup for the Binh Thanh pilot using Photon/OpenStreetMap.

The search box is a prototype envelope, not an administrative boundary polygon.
Only unambiguous house/name matches are selected automatically for data ingestion.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import threading
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

DEFAULT_ENDPOINT = "https://photon.komoot.io/api/"
# Broad search envelope; includes adjacent areas. M2 may supply a precise polygon later.
PILOT_BBOX = (106.675, 10.775, 106.78, 10.87)  # west, south, east, north
USER_AGENT = "CS252-Group6/0.1 (https://github.com/Dvhlong55/CS252-Group6)"
ATTRIBUTION = "© OpenStreetMap contributors, ODbL; geocoding by Photon"
_REQUEST_LOCK = threading.Lock()
_LAST_REQUEST = 0.0


class GeocodingError(ValueError):
    pass


def _fold(text):
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9/]+", " ", text).split())


def prepare_address(address):
    if not isinstance(address, str):
        raise GeocodingError("Address must be text")
    address = " ".join(unicodedata.normalize("NFC", address).split())
    if not 3 <= len(address) <= 300:
        raise GeocodingError("Address must contain 3-300 characters")
    parts = [part.strip() for part in address.split(",") if part.strip()]
    # Old district labels can conflict with newly indexed ward names. The box/bias
    # supplies context; preserve the full original address in the result.
    locality = {"binh thanh", "quan binh thanh", "binh thanh district", "ho chi minh",
                "ho chi minh city", "thanh pho ho chi minh", "tp ho chi minh", "tp hcm",
                "tphcm", "tp hcm city", "hcm", "viet nam", "vietnam"}
    while len(parts) > 1 and (_fold(parts[-1]) in locality or
                              re.fullmatch(r"(?:phuong|p) \d+", _fold(parts[-1]))):
        parts.pop()
    query = ", ".join(parts)
    if len(query) < 3:
        raise GeocodingError("Supply a street address or named location")
    return address, query


def _street(text):
    return re.sub(r"^duong\s+", "", _fold(text))


def parse_candidates(payload, query, bbox=PILOT_BBOX):
    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
        raise GeocodingError("Invalid Photon response: expected GeoJSON FeatureCollection")
    numbered = re.match(r"^(?:số\s+)?(\d+[a-zA-Z]?(?:[/-]\d+[a-zA-Z]?)*)(?:\s+|,\s*)(.+)$", query, re.I)
    candidates, seen = [], set()
    for item in payload["features"]:
        try:
            geometry, properties = item["geometry"], item["properties"]
            if geometry["type"] != "Point" or len(geometry["coordinates"]) != 2 or not isinstance(properties, dict):
                raise ValueError("Invalid geometry or properties")
            longitude, latitude = map(float, geometry["coordinates"])
            if not all(math.isfinite(n) for n in (latitude, longitude)):
                raise ValueError("Non-finite coordinate")
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError("Invalid coordinate")
            osm_type, osm_id = str(properties["osm_type"]), str(properties["osm_id"])
            if osm_type not in ("N", "W", "R") or not osm_id.isdigit():
                raise ValueError("Invalid OSM reference")
        except (KeyError, TypeError, ValueError) as exc:
            raise GeocodingError(f"Malformed geocoding candidate: {exc}") from exc
        if str(properties.get("countrycode", "")).upper() != "VN":
            continue
        if not (bbox[0] <= longitude <= bbox[2] and bbox[1] <= latitude <= bbox[3]):
            continue
        candidate_id = osm_type + osm_id
        if candidate_id in seen:
            continue
        seen.add(candidate_id)
        name, street = str(properties.get("name", "")), str(properties.get("street", ""))
        house_number = str(properties.get("housenumber", ""))
        layer = properties.get("type", "unknown")
        if numbered and _fold(house_number) == _fold(numbered[1]) and _street(street) == _street(numbered[2]):
            quality = "house_number_and_street"
        elif not numbered and _fold(name) == _fold(query) and layer not in ("street", "locality", "district", "city", "county", "state", "country"):
            quality = "named_place"
        else:
            quality = "approximate"
        address_parts = [name, " ".join(p for p in (house_number, street) if p)]
        address_parts += [str(properties.get(key, "")) for key in ("locality", "district", "city", "state", "country")]
        matched = ", ".join(dict.fromkeys(part for part in address_parts if part))
        candidates.append({"candidate_id": candidate_id, "latitude": latitude, "longitude": longitude,
                           "matched_address": matched, "match_quality": quality, "feature_type": layer,
                           "address_components": properties,
                           "osm_url": f"https://www.openstreetmap.org/{dict(N='node', W='way', R='relation')[osm_type]}/{osm_id}"})
    return candidates


class PhotonGeocoder:
    def __init__(self, *, endpoint=None, cache_dir="data/geocoding", timeout=20,
                 bbox=PILOT_BBOX, opener=urlopen):
        self.endpoint = endpoint or os.getenv("PHOTON_ENDPOINT", DEFAULT_ENDPOINT)
        parsed = urlsplit(self.endpoint)
        if (parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1"))) or not parsed.hostname or parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise GeocodingError("Photon endpoint must be an HTTPS URL (or local HTTP), without query/credentials")
        if timeout <= 0 or not math.isfinite(timeout):
            raise GeocodingError("timeout must be positive and finite")
        if len(bbox) != 4 or not all(math.isfinite(n) for n in bbox) or not (-180 <= bbox[0] < bbox[2] <= 180 and -90 <= bbox[1] < bbox[3] <= 90):
            raise GeocodingError("Invalid search bbox: expected west,south,east,north")
        self.cache_dir, self.timeout, self.bbox, self.opener = Path(cache_dir), timeout, tuple(bbox), opener

    def _fetch(self, url):
        global _LAST_REQUEST
        # Reserve the next rate-limit slot under lock without holding it across blocking HTTP I/O.
        with _REQUEST_LOCK:
            now = time.monotonic()
            next_allowed = max(now, _LAST_REQUEST + 1.1)
            delay = next_allowed - now
            _LAST_REQUEST = next_allowed
        if delay > 0:
            time.sleep(delay)
        try:
            with self.opener(Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}), timeout=self.timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            raise GeocodingError(f"Geocoder HTTP {exc.code}; try again later or configure PHOTON_ENDPOINT") from exc
        except (URLError, TimeoutError, ConnectionError, ValueError) as exc:
            raise GeocodingError(f"Geocoder request failed: {exc}") from exc

    def geocode(self, address, *, candidate_id=None):
        original, query = prepare_address(address)
        params = {"q": query, "limit": 8, "lat": (self.bbox[1] + self.bbox[3]) / 2,
                  "lon": (self.bbox[0] + self.bbox[2]) / 2,
                  "bbox": ",".join(map(str, self.bbox)), "countrycode": "VN"}
        url = self.endpoint.rstrip("/") + "/?" + urlencode(params)
        key = hashlib.sha256(url.encode("utf-8")).hexdigest()
        cache_file = self.cache_dir / (key + ".json")
        cached, cache_hit = None, False
        try:
            saved = json.loads(cache_file.read_text(encoding="utf-8"))
            age = time.time() - saved["retrieved_at_unix"]
            if saved.get("url") == url and 0 <= age < saved["ttl_seconds"]:
                parse_candidates(saved["payload"], query, self.bbox)
                cached, cache_hit = saved, True
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if cached is None:
            payload = self._fetch(url)
            candidates = parse_candidates(payload, query, self.bbox)
            cached = {"url": url, "retrieved_at_unix": time.time(), "payload": payload,
                      "ttl_seconds": 7 * 86400 if candidates else 3600}
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            temporary = cache_file.with_suffix("." + uuid4().hex + ".tmp")
            temporary.write_text(json.dumps(cached, ensure_ascii=False, allow_nan=False), encoding="utf-8")
            temporary.replace(cache_file)
        candidates = parse_candidates(cached["payload"], query, self.bbox)
        selected = None
        if candidate_id:
            selected = next((c for c in candidates if c["candidate_id"] == candidate_id), None)
            if selected is None:
                raise GeocodingError("candidate_id was not found in this address search")
            status = "SELECTED"
        else:
            strong = [c for c in candidates if c["match_quality"] != "approximate"]
            if len(strong) == 1:
                selected, status = strong[0], "MATCHED"
            elif len(strong) > 1 or len(candidates) > 1:
                status = "AMBIGUOUS"
            elif candidates:
                selected, status = candidates[0], "APPROXIMATE"
            else:
                status = "NOT_FOUND"
        return {"input_address": original, "search_query": query, "status": status,
                "latitude": selected["latitude"] if selected else None,
                "longitude": selected["longitude"] if selected else None,
                "matched_address": selected["matched_address"] if selected else None,
                "selected_candidate_id": selected["candidate_id"] if selected else None,
                "match_quality": selected["match_quality"] if selected else None,
                "candidates": candidates, "cache_hit": cache_hit,
                "retrieved_at_unix": cached["retrieved_at_unix"], "provider": "Photon / OpenStreetMap",
                "request_url": url, "attribution": ATTRIBUTION,
                "scope": {"search_bbox": self.bbox, "boundary_verified": False,
                          "note": "Binh Thanh pilot search envelope; includes adjacent areas, not an administrative polygon."}}


def geocode_address(address, *, candidate_id=None, **options):
    """Return latitude/longitude, matched label, precision and alternatives."""
    return PhotonGeocoder(**options).geocode(address, candidate_id=candidate_id)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Resolve an address near the Binh Thanh pilot area")
    parser.add_argument("address")
    parser.add_argument("--candidate-id", help="Explicitly select an OSM candidate from the returned list")
    parser.add_argument("--cache-dir", default="data/geocoding")
    parser.add_argument("--output", help="Optional JSON output")
    args = parser.parse_args()
    try:
        result = geocode_address(args.address, candidate_id=args.candidate_id, cache_dir=args.cache_dir)
        rendered = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        if args.output:
            path = Path(args.output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rendered, encoding="utf-8")
        print(rendered)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    return 0 if result["status"] in ("MATCHED", "SELECTED") else 2


if __name__ == "__main__":
    raise SystemExit(main())

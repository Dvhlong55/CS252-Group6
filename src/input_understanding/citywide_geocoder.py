import json
import os
from pathlib import Path
import re
import threading
import time
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from typing import Any, Callable, Dict, List, Optional, Tuple

HCMC_BBOX: Tuple[float, float, float, float] = (106.35, 10.35, 107.05, 11.17)
HCMC_CENTER: Tuple[float, float] = (10.7769, 106.7009)

_CACHE_LOCK = threading.Lock()
_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHE_MAX_SIZE = 512
_CACHE_TTL_S = 600.0

def _load_env_file() -> None:
    env_path = Path(".env")
    if env_path.is_file():
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip(), v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
        except Exception:
            pass

_load_env_file()

def _in_hcmc(lat: float, lon: float, bbox: Tuple[float, float, float, float] = HCMC_BBOX) -> bool:
    west, south, east, north = bbox
    return (south <= lat <= north) and (west <= lon <= east)

def parse_coordinate_query(text: str) -> Optional[Tuple[float, float]]:
    if not text or not isinstance(text, str):
        return None
    cleaned = text.strip()
    match = re.search(r"^(-?\d+(?:\.\d+)?)[,;\s]+(-?\d+(?:\.\d+)?)$", cleaned)
    if not match:
        return None
    try:
        lat = float(match.group(1))
        lon = float(match.group(2))
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return None
        return (lat, lon)
    except ValueError:
        return None

def clear_geocode_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()

def _normalize_text(text: str) -> str:
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    stripped = "".join([c for c in nfkd if not unicodedata.combining(c)])
    return re.sub(r"\s+", " ", stripped).lower().strip()

def _token_overlap_score(query_tokens: set, text: str) -> int:
    if not query_tokens:
        return 0
    target_tokens = set(_normalize_text(text).split())
    return len(query_tokens.intersection(target_tokens))

def _call_http(url: str, timeout_s: float, data: Optional[bytes] = None, headers: Optional[Dict[str, str]] = None) -> Any:
    req_headers = {"User-Agent": "CitywideGeocoder/1.0 (contact@example.com)"}
    if headers:
        req_headers.update(headers)
    req = Request(url, data=data, headers=req_headers, method="POST" if data is not None else "GET")
    try:
        with urlopen(req, timeout=timeout_s) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body)
    except Exception:
        return None

def _fetch_google_places(query: str, api_key: str, bias_lat: float, bias_lon: float, timeout_s: float, fetch_json: Optional[Callable[[str, float], Any]] = None) -> List[Dict[str, Any]]:
    url = "https://places.googleapis.com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.location,places.primaryType"
    }
    payload = {
        "textQuery": query,
        "languageCode": "vi",
        "regionCode": "VN",
        "locationBias": {
            "circle": {
                "center": {"latitude": bias_lat, "longitude": bias_lon},
                "radius": 35000.0
            }
        }
    }
    data = json.dumps(payload).encode("utf-8")
    
    res = None
    if fetch_json is not None:
        res = fetch_json(url, timeout_s)
    else:
        res = _call_http(url, timeout_s, data=data, headers=headers)

    if not res or not isinstance(res, dict):
        return []

    places = res.get("places", [])
    results = []
    for p in places:
        loc = p.get("location", {})
        lat = loc.get("latitude")
        lon = loc.get("longitude")
        if lat is None or lon is None:
            continue
        display_name = p.get("displayName", {}).get("text", "")
        address = p.get("formattedAddress", "")
        ptype = p.get("primaryType", "establishment")
        
        results.append({
            "name": display_name,
            "subtitle": address,
            "display": f"{display_name}, {address}" if address else display_name,
            "lat": float(lat),
            "lon": float(lon),
            "type": ptype,
            "provider": "google_places"
        })
    return results

def _fetch_google_geocode(query: str, api_key: str, timeout_s: float, fetch_json: Optional[Callable[[str, float], Any]] = None) -> List[Dict[str, Any]]:
    params = urlencode({"address": query, "region": "vn", "key": api_key})
    url = f"https://maps.googleapis.com/maps/api/geocode/json?{params}"
    
    res = None
    if fetch_json is not None:
        res = fetch_json(url, timeout_s)
    else:
        res = _call_http(url, timeout_s)

    if not res or not isinstance(res, dict) or res.get("status") != "OK":
        return []

    results = []
    for item in res.get("results", []):
        geom = item.get("geometry", {}).get("location", {})
        lat = geom.get("lat")
        lon = geom.get("lng")
        if lat is None or lon is None:
            continue
        formatted = item.get("formatted_address", "")
        parts = formatted.split(",", 1)
        name = parts[0].strip()
        subtitle = parts[1].strip() if len(parts) > 1 else formatted

        results.append({
            "name": name,
            "subtitle": subtitle,
            "display": formatted,
            "lat": float(lat),
            "lon": float(lon),
            "type": item.get("types", ["geocoded"])[0],
            "provider": "google_geocode"
        })
    return results

def _fetch_photon(query: str, limit: int, timeout_s: float, fetch_json: Optional[Callable[[str, float], Any]] = None) -> List[Dict[str, Any]]:
    params = urlencode({"q": query, "limit": limit * 2, "lang": "vi"})
    url = f"https://photon.komoot.io/api/?{params}"
    
    res = None
    if fetch_json is not None:
        res = fetch_json(url, timeout_s)
    else:
        res = _call_http(url, timeout_s)

    if not res or not isinstance(res, dict):
        return []

    results = []
    for feature in res.get("features", []):
        props = feature.get("properties", {})
        coords = feature.get("geometry", {}).get("coordinates", [])
        if len(coords) < 2:
            continue
        lon, lat = coords[0], coords[1]
        name = props.get("name") or props.get("street") or "Unknown"
        city = props.get("city") or props.get("state") or "Ho Chi Minh City"
        country = props.get("country", "Vietnam")
        subtitle = f"{city}, {country}"
        
        results.append({
            "name": name,
            "subtitle": subtitle,
            "display": f"{name}, {subtitle}",
            "lat": float(lat),
            "lon": float(lon),
            "type": props.get("osm_value", "location"),
            "provider": "photon"
        })
    return results

def _fetch_nominatim(query: str, limit: int, timeout_s: float, fetch_json: Optional[Callable[[str, float], Any]] = None) -> List[Dict[str, Any]]:
    params = urlencode({"q": query, "format": "json", "limit": limit * 2, "addressdetails": 1})
    url = f"https://nominatim.openstreetmap.org/search?{params}"
    
    res = None
    if fetch_json is not None:
        res = fetch_json(url, timeout_s)
    else:
        res = _call_http(url, timeout_s)

    if not res or not isinstance(res, list):
        return []

    results = []
    for item in res:
        lat = item.get("lat")
        lon = item.get("lon")
        if lat is None or lon is None:
            continue
        display = item.get("display_name", "")
        parts = display.split(",", 1)
        name = parts[0].strip()
        subtitle = parts[1].strip() if len(parts) > 1 else display

        results.append({
            "name": name,
            "subtitle": subtitle,
            "display": display,
            "lat": float(lat),
            "lon": float(lon),
            "type": item.get("type", "location"),
            "provider": "nominatim"
        })
    return results

def search_hcmc_places(
    query: str,
    *,
    bias_lat: float = HCMC_CENTER[0],
    bias_lon: float = HCMC_CENTER[1],
    limit: int = 8,
    timeout_s: float = 4.5,
    fetch_json: Optional[Callable[[str, float], Any]] = None
) -> Dict[str, Any]:
    if not query or not isinstance(query, str) or len(query.strip()) < 2:
        return {"query": query, "results": [], "provider": "none", "cached": False}

    clean_query = query.strip()

    coords = parse_coordinate_query(clean_query)
    if coords:
        lat, lon = coords
        item = {
            "name": f"{lat}, {lon}",
            "subtitle": "Coordinates",
            "display": f"{lat}, {lon}",
            "lat": lat,
            "lon": lon,
            "type": "coordinates",
            "provider": "coords"
        }
        return {"query": query, "results": [item], "provider": "coords", "cached": False}

    cache_key = f"{clean_query}:{bias_lat}:{bias_lon}:{limit}"
    if fetch_json is None:
        with _CACHE_LOCK:
            if cache_key in _CACHE:
                ts, cached_val = _CACHE[cache_key]
                if time.time() - ts < _CACHE_TTL_S:
                    out = dict(cached_val)
                    out["cached"] = True
                    return out
                else:
                    del _CACHE[cache_key]

    results = []
    provider_str = "fallback"
    google_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()

    if fetch_json is None and google_key:
        results = _fetch_google_places(clean_query, google_key, bias_lat, bias_lon, timeout_s)
        if results:
            provider_str = "google_places"
        else:
            results = _fetch_google_geocode(clean_query, google_key, timeout_s)
            if results:
                provider_str = "google_geocode"

    if not results:
        try:
            photon_results = _fetch_photon(clean_query, limit, timeout_s, fetch_json=fetch_json)
        except Exception:
            photon_results = []
        valid_photon = [r for r in photon_results if _in_hcmc(r["lat"], r["lon"])]
        
        if len(valid_photon) < 3:
            try:
                nominatim_results = _fetch_nominatim(clean_query, limit, timeout_s, fetch_json=fetch_json)
            except Exception:
                nominatim_results = []
            valid_nominatim = [r for r in nominatim_results if _in_hcmc(r["lat"], r["lon"])]
            combined = valid_photon + valid_nominatim
        else:
            combined = valid_photon

        results = combined
        provider_str = "photon+nominatim" if combined else "none"

    seen = set()
    deduped = []
    for r in results:
        key = (round(r["lat"], 4), round(r["lon"], 4))
        if key not in seen:
            seen.add(key)
            deduped.append(r)

    q_tokens = set(_normalize_text(clean_query).split())
    deduped.sort(key=lambda x: _token_overlap_score(q_tokens, x["display"]), reverse=True)

    final_results = deduped[:limit]
    response = {
        "query": query,
        "results": final_results,
        "provider": provider_str,
        "cached": False
    }

    if fetch_json is None:
        with _CACHE_LOCK:
            if len(_CACHE) >= _CACHE_MAX_SIZE:
                oldest_key = min(_CACHE, key=lambda k: _CACHE[k][0])
                del _CACHE[oldest_key]
            _CACHE[cache_key] = (time.time(), response)

    return response
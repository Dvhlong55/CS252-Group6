import json
import os
import re
import time
import threading
import urllib.parse
import urllib.request
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

HCMC_BBOX = (106.35, 10.35, 107.05, 11.17)
HCMC_CENTER = (10.7769, 106.7009)

_SEARCH_CACHE_TTL = 600.0
_SEARCH_CACHE_MAX = 512
_PLACE_CACHE_TTL = 3600.0

_SEARCH_CACHE: "OrderedDict[str, Tuple[float, Dict[str, Any]]]" = OrderedDict()
_PLACE_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_WIKIDATA_CACHE: Dict[str, Tuple[float, Optional[str]]] = {}
_CACHE_LOCK = threading.RLock()

_ABBREVIATIONS = [
    (r"\bĐH\b", "Đại học"),
    (r"\bDH\b", "Đại học"),
    (r"\bCS1\b", "Cơ sở 1"),
    (r"\bCS2\b", "Cơ sở 2"),
    (r"\bCS3\b", "Cơ sở 3"),
    (r"\bBV\b", "Bệnh viện"),
    (r"\bKTX\b", "Ký túc xá"),
    (r"\bTTTM\b", "Trung tâm thương mại"),
    (r"\bQ\.(\d+)\b", r"Quận \1"),
    (r"\bQ(\d+)\b", r"Quận \1"),
    (r"\bQ\.\b", "Quận "),
    (r"\bP\.(\d+)\b", r"Phường \1"),
    (r"\bP\.\b", "Phường "),
    (r"\bĐ\.\b", "Đường "),
    (r"\bTPHCM\b", "Hồ Chí Minh"),
    (r"\bTP\.HCM\b", "Hồ Chí Minh"),
]

_COMPILED_ABBREVIATIONS = [(re.compile(p, re.IGNORECASE), r) for p, r in _ABBREVIATIONS]

_CAMPUS_SUFFIX_RE = re.compile(r"\b(Cơ sở|CS)\s*\d+\b", re.IGNORECASE)
_HOUSE_ALLEY_RE = re.compile(r"^\d+[A-Za-z]?(?:/\d+[A-Za-z]?)*\s+")


def _load_env() -> None:
    for env_path in (Path(".env"), Path(__file__).resolve().parents[2] / ".env"):
        if env_path.is_file():
            try:
                with env_path.open("r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        key, _, value = line.partition("=")
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        if key and key not in os.environ:
                            os.environ[key] = value
            except OSError:
                continue


def normalize_vn_query(text: str) -> str:
    if not text:
        return ""
    result = text
    for pattern, repl in _COMPILED_ABBREVIATIONS:
        result = pattern.sub(repl, result)
    result = _CAMPUS_SUFFIX_RE.sub("", result)
    result = re.sub(r"\s+", " ", result).strip()
    return result


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _in_hcmc(lat: float, lon: float) -> bool:
    min_lon, min_lat, max_lon, max_lat = HCMC_BBOX
    return min_lat <= lat <= max_lat and min_lon <= lon <= max_lon


def parse_coordinate_query(text: str) -> Optional[Tuple[float, float]]:
    if not text:
        return None
    cleaned = text.strip()
    patterns = [
        r"^\s*([-+]?\d+(?:\.\d+)?)\s*[,]\s*([-+]?\d+(?:\.\d+)?)\s*$",
        r"^\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*$",
    ]
    for pattern in patterns:
        m = re.match(pattern, cleaned)
        if m:
            try:
                lat = float(m.group(1))
                lon = float(m.group(2))
                if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                    return None
                return (lat, lon)
            except ValueError:
                continue
    return None


def _fetch(url: str, timeout: float, fetch_json: Optional[Callable[[str, float], Any]]) -> Any:
    if fetch_json is not None:
        return fetch_json(url, timeout)
    if not url.startswith("https://"):
        raise ValueError("Only HTTPS URLs are allowed")
    req = urllib.request.Request(url, headers={"User-Agent": "SmartRoute-Geocoder/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(2 * 1024 * 1024)
    return json.loads(raw.decode("utf-8"))


def _make_search_cache_key(query: str, bias_lat: float, bias_lon: float, limit: int) -> str:
    return f"{query}|{bias_lat:.4f}|{bias_lon:.4f}|{limit}"


def _extract_lat_lon(place: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
    if not isinstance(place, dict):
        return (None, None)
    lat = place.get("lat")
    lon = place.get("lon", place.get("lng"))
    if lat is None or lon is None:
        location = place.get("location")
        if isinstance(location, dict):
            lat = location.get("lat", location.get("latitude"))
            lon = location.get("lon", location.get("lng", location.get("longitude")))
    if lat is None or lon is None:
        lat = place.get("latitude")
        lon = place.get("longitude")
    if lat is None or lon is None:
        return (None, None)
    try:
        return (float(lat), float(lon))
    except (TypeError, ValueError):
        return (None, None)


def _token_overlap_score(query_tokens: set, result: Dict[str, Any]) -> float:
    if not query_tokens:
        return 0.0
    text = _normalize_text(
        result.get("display", "") + " " + result.get("name", "") + " " + result.get("subtitle", "")
    )
    result_tokens = set(text.split())
    if not result_tokens:
        return 0.0
    return len(query_tokens & result_tokens) / len(query_tokens)


def _strip_vi_accents(text: str) -> str:
    import unicodedata
    nfkd = unicodedata.normalize("NFKD", str(text or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def _is_hcmc_item(item: Dict[str, Any]) -> bool:
    if not isinstance(item, dict):
        return False
    text = _strip_vi_accents(_normalize_text(item.get("display", "") + " " + item.get("address", "")))
    if "ho chi minh" in text or "tp hcm" in text or "tphcm" in text:
        return True
    boundaries = item.get("boundaries", [])
    if isinstance(boundaries, list):
        for b in boundaries:
            if not isinstance(b, dict):
                continue
            if b.get("id") == 12:
                return True
            if "ho chi minh" in _strip_vi_accents(_normalize_text(b.get("full_name", ""))):
                return True
    return False


def _search_vietmap(
    query: str,
    bias_lat: float,
    bias_lon: float,
    limit: int,
    timeout_s: float,
    fetch_json: Optional[Callable[[str, float], Any]],
) -> List[Dict[str, Any]]:
    key = os.environ.get("VIETMAP_API_KEY", "").strip()
    if not key:
        return []

    queries_to_try = [query]
    stripped = _CAMPUS_SUFFIX_RE.sub("", query).strip()
    if stripped and stripped != query:
        queries_to_try.append(stripped)

    hcmc_items: List[Dict[str, Any]] = []
    for q in queries_to_try:
        if not q:
            continue
        try:
            params = {"apikey": key, "text": q, "focus": f"{bias_lat},{bias_lon}"}
            url = "https://maps.vietmap.vn/api/search/v3?" + urllib.parse.urlencode(params)
            data = _fetch(url, timeout_s, fetch_json)
        except Exception:
            continue
        items: List[Any] = []
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = data.get("data", data.get("results", data.get("places", [])))
            if not isinstance(items, list):
                items = []
        for item in items:
            if isinstance(item, dict) and _is_hcmc_item(item):
                hcmc_items.append(item)
        if hcmc_items:
            break

    results: List[Dict[str, Any]] = []
    for item in hcmc_items[: min(limit, 5)]:
        if not isinstance(item, dict):
            continue
        ref_id = item.get("ref_id") or item.get("refid") or item.get("id")
        if not ref_id:
            continue
        ref_str = str(ref_id)
        place: Dict[str, Any] = {}
        if fetch_json is None:
            with _CACHE_LOCK:
                entry = _PLACE_CACHE.get(ref_str)
                if entry and time.monotonic() < entry[0]:
                    place = entry[1]
        if not place:
            try:
                params = {"apikey": key, "refid": ref_str}
                url = "https://maps.vietmap.vn/api/place/v3?" + urllib.parse.urlencode(params)
                data = _fetch(url, timeout_s, fetch_json)
                if isinstance(data, dict):
                    if "lat" in data and ("lng" in data or "lon" in data):
                        place = data
                    else:
                        place = data.get("data", data.get("place", {}))
                    if not isinstance(place, dict):
                        place = {}
            except Exception:
                place = {}
        if fetch_json is None and isinstance(place, dict) and place:
            with _CACHE_LOCK:
                _PLACE_CACHE[ref_str] = (time.monotonic() + _PLACE_CACHE_TTL, place)
        lat, lon = _extract_lat_lon(place)
        if lat is None or lon is None:
            continue
        if not _in_hcmc(lat, lon):
            continue
        name = place.get("name") or item.get("name") or item.get("display") or ""
        address = place.get("address") or item.get("address") or ""
        display = item.get("display") or name or address
        rtype = "poi" if (place.get("type") or item.get("type")) else "address"
        results.append(
            {
                "name": name,
                "subtitle": address,
                "display": display,
                "lat": float(lat),
                "lon": float(lon),
                "type": rtype,
                "provider": "vietmap",
            }
        )
    return results


def _search_google(
    api_key: str,
    query: str,
    bias_lat: float,
    bias_lon: float,
    limit: int,
    timeout_s: float,
    fetch_json: Optional[Callable[[str, float], Any]],
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    try:
        params = {
            "query": query,
            "location": f"{bias_lat},{bias_lon}",
            "radius": 50000,
            "key": api_key,
        }
        url = "https://maps.googleapis.com/maps/api/place/textsearch/json?" + urllib.parse.urlencode(params)
        data = _fetch(url, timeout_s, fetch_json)
        if not isinstance(data, dict):
            return results
        place_ids = []
        for item in data.get("results", []) or []:
            if isinstance(item, dict) and item.get("place_id"):
                place_ids.append(item["place_id"])
        for place_id in place_ids[:limit]:
            try:
                params = {"place_id": place_id, "key": api_key}
                url = "https://maps.googleapis.com/maps/api/geocode/json?" + urllib.parse.urlencode(params)
                geo = _fetch(url, timeout_s, fetch_json)
                if not isinstance(geo, dict):
                    continue
                geo_results = geo.get("results", []) or []
                if not isinstance(geo_results, list) or not geo_results:
                    continue
                first = geo_results[0]
                if not isinstance(first, dict):
                    continue
                geometry = first.get("geometry", {}) or {}
                location = geometry.get("location", {}) or {}
                lat = location.get("lat")
                lon = location.get("lng")
                if lat is None or lon is None:
                    continue
                lat = float(lat)
                lon = float(lon)
                if not _in_hcmc(lat, lon):
                    continue
                formatted = first.get("formatted_address", "")
                results.append(
                    {
                        "name": formatted.split(",")[0] if formatted else "",
                        "subtitle": formatted,
                        "display": formatted,
                        "lat": lat,
                        "lon": lon,
                        "type": "address",
                        "provider": "google",
                    }
                )
            except Exception:
                continue
    except Exception:
        pass
    return results


def _search_photon(
    query: str,
    bias_lat: float,
    bias_lon: float,
    timeout_s: float,
    fetch_json: Optional[Callable[[str, float], Any]],
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    try:
        params = {"q": query, "lat": bias_lat, "lon": bias_lon, "limit": 10}
        url = "https://photon.komoot.io/api/?" + urllib.parse.urlencode(params)
        data = _fetch(url, timeout_s, fetch_json)
        if not isinstance(data, dict):
            return results
        for feature in data.get("features", []) or []:
            if not isinstance(feature, dict):
                continue
            props = feature.get("properties", {}) or {}
            geom = feature.get("geometry", {}) or {}
            coords = geom.get("coordinates", [])
            if not isinstance(coords, list) or len(coords) < 2:
                continue
            try:
                lon_v = float(coords[0])
                lat_v = float(coords[1])
            except (TypeError, ValueError):
                continue
            name = props.get("name", "")
            street = props.get("street", "")
            city = props.get("city", "")
            country = props.get("country", "")
            subtitle = ", ".join([x for x in [street, city, country] if x])
            results.append(
                {
                    "name": name,
                    "subtitle": subtitle,
                    "display": name or street or "",
                    "lat": lat_v,
                    "lon": lon_v,
                    "type": "poi",
                    "provider": "photon",
                }
            )
    except Exception:
        pass
    return results


def _search_nominatim(
    query: str,
    bias_lat: float,
    bias_lon: float,
    timeout_s: float,
    fetch_json: Optional[Callable[[str, float], Any]],
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    try:
        min_lon, min_lat, max_lon, max_lat = HCMC_BBOX
        params = {
            "format": "json",
            "q": query,
            "viewbox": f"{min_lon},{min_lat},{max_lon},{max_lat}",
            "bounded": 1,
            "limit": 10,
        }
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(params)
        data = _fetch(url, timeout_s, fetch_json)
        if not isinstance(data, list):
            return results
        for item in data:
            if not isinstance(item, dict):
                continue
            try:
                lat_v = float(item.get("lat"))
                lon_v = float(item.get("lon"))
            except (TypeError, ValueError):
                continue
            display_name = item.get("display_name", "")
            results.append(
                {
                    "name": display_name.split(",")[0] if display_name else "",
                    "subtitle": display_name,
                    "display": display_name,
                    "lat": lat_v,
                    "lon": lon_v,
                    "type": item.get("type", "address"),
                    "provider": "nominatim",
                }
            )
    except Exception:
        pass
    return results


def _resolve_wikidata_vi_alias(query: str, timeout_s: float) -> Optional[str]:
    q_key = query.strip().lower()
    if not q_key or len(q_key) > 32:
        return None
    with _CACHE_LOCK:
        cached = _WIKIDATA_CACHE.get(q_key)
        if cached and time.monotonic() < cached[0]:
            return cached[1]
    vi_label: Optional[str] = None
    try:
        u1 = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "wbsearchentities", "search": query, "language": "en", "format": "json", "limit": 5}
        )
        data = _fetch(u1, min(timeout_s, 3.0), None)
        candidates = data.get("search", []) if isinstance(data, dict) else []
        best_qid = None
        for prio in (("ho chi minh", "saigon", "hcmc"), ("vietnam", "việt nam")):
            for item in candidates:
                desc = (item.get("description") or "").lower()
                if any(k in desc for k in prio):
                    best_qid = item.get("id")
                    break
            if best_qid:
                break
        if best_qid:
            u2 = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "wbgetentities", "ids": best_qid, "props": "labels", "languages": "vi", "format": "json"}
            )
            ent = _fetch(u2, min(timeout_s, 3.0), None)
            raw_vi = (((ent or {}).get("entities") or {}).get(best_qid) or {}).get("labels", {}).get("vi", {}).get("value")
            if isinstance(raw_vi, str) and raw_vi.strip():
                vi_label = raw_vi.split(",", 1)[0].strip()
    except Exception:
        vi_label = None
    with _CACHE_LOCK:
        if len(_WIKIDATA_CACHE) >= _SEARCH_CACHE_MAX:
            oldest = min(_WIKIDATA_CACHE, key=lambda k: _WIKIDATA_CACHE[k][0])
            del _WIKIDATA_CACHE[oldest]
        _WIKIDATA_CACHE[q_key] = (time.monotonic() + _PLACE_CACHE_TTL, vi_label)
    return vi_label


def _build_fallback_queries(normalized_query: str) -> List[str]:
    queries: List[str] = [normalized_query]
    stripped_campus = _CAMPUS_SUFFIX_RE.sub("", normalized_query).strip()
    if stripped_campus and stripped_campus != normalized_query:
        queries.append(stripped_campus)
    stripped_house = _HOUSE_ALLEY_RE.sub("", normalized_query).strip()
    if stripped_house and stripped_house != normalized_query and stripped_house not in queries:
        queries.append(stripped_house)
    return queries


def search_hcmc_places(
    query: str,
    *,
    bias_lat: float = HCMC_CENTER[0],
    bias_lon: float = HCMC_CENTER[1],
    limit: int = 8,
    timeout_s: float = 4.5,
    fetch_json: Optional[Callable[[str, float], Any]] = None,
) -> Dict[str, Any]:
    if fetch_json is None:
        _load_env()

    coord = parse_coordinate_query(query)
    if coord is not None:
        lat, lon = coord
        return {
            "query": query,
            "results": [
                {
                    "name": f"{lat}, {lon}",
                    "subtitle": "Coordinates",
                    "display": f"{lat}, {lon}",
                    "lat": float(lat),
                    "lon": float(lon),
                    "type": "coords",
                    "provider": "coords",
                }
            ],
            "provider": "coords",
            "cached": False,
        }

    clean_query = query.strip() if isinstance(query, str) else ""
    if len(clean_query) < 2:
        return {"query": query, "results": [], "provider": "none", "cached": False}

    cache_key = _make_search_cache_key(clean_query, bias_lat, bias_lon, limit)
    if fetch_json is None:
        with _CACHE_LOCK:
            entry = _SEARCH_CACHE.get(cache_key)
            if entry and time.monotonic() < entry[0]:
                cached_result = dict(entry[1])
                cached_result["cached"] = True
                return cached_result

    normalized_query = normalize_vn_query(clean_query)
    provider_str = "none"
    results: List[Dict[str, Any]] = []

    vietmap_key = os.environ.get("VIETMAP_API_KEY", "").strip()
    use_vietmap = bool(vietmap_key) and (fetch_json is None or "VIETMAP_API_KEY" in os.environ)
    if use_vietmap and not results:
        try:
            viet_results = _search_vietmap(
                normalized_query, bias_lat, bias_lon, limit, timeout_s, fetch_json
            )
            if viet_results:
                results = viet_results
                provider_str = "vietmap"
        except Exception:
            results = []

    if not results and fetch_json is None:
        google_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
        if google_key:
            try:
                google_results = _search_google(
                    google_key, normalized_query, bias_lat, bias_lon, limit, timeout_s, fetch_json
                )
                if google_results:
                    results = google_results
                    provider_str = "google"
            except Exception:
                results = []

    query_tokens = set(_normalize_text(normalized_query).split())
    best_tier1_score = max((_token_overlap_score(query_tokens, r) for r in results), default=0.0)
    is_short_poi_query = (len(query_tokens) <= 2) and not _HOUSE_ALLEY_RE.match(clean_query)

    if not results or best_tier1_score < 0.5 or is_short_poi_query:
        fallback_queries = _build_fallback_queries(normalized_query)
        combined: List[Dict[str, Any]] = []
        for cand in fallback_queries:
            if not cand:
                continue
            try:
                photon_results = _search_photon(cand, bias_lat, bias_lon, timeout_s, fetch_json)
            except Exception:
                photon_results = []
            photon_valid = [r for r in photon_results if _in_hcmc(r["lat"], r["lon"])]
            if len(photon_valid) < 3:
                try:
                    nom_results = _search_nominatim(cand, bias_lat, bias_lon, timeout_s, fetch_json)
                except Exception:
                    nom_results = []
                nom_valid = [r for r in nom_results if _in_hcmc(r["lat"], r["lon"])]
                combined = photon_valid + nom_valid
            else:
                combined = photon_valid
            if combined:
                provider_str = f"{provider_str}+osm" if results else "photon+nominatim"
                break
        if combined:
            results = combined + results

    effective_tokens = set(query_tokens)
    if fetch_json is None and is_short_poi_query and clean_query.isascii():
        vi_alias = _resolve_wikidata_vi_alias(clean_query, timeout_s)
        if vi_alias and _normalize_text(vi_alias) != _normalize_text(normalized_query):
            alias_results: List[Dict[str, Any]] = []
            if use_vietmap:
                try:
                    alias_results = _search_vietmap(vi_alias, bias_lat, bias_lon, limit, timeout_s, None)
                except Exception:
                    alias_results = []
            if not alias_results:
                try:
                    alias_results = [
                        r for r in _search_photon(vi_alias, bias_lat, bias_lon, timeout_s, None)
                        if _in_hcmc(r["lat"], r["lon"])
                    ]
                except Exception:
                    alias_results = []
            if alias_results:
                effective_tokens |= set(_normalize_text(vi_alias).split())
                results = alias_results + results
                provider_str = f"{provider_str}+wikidata" if provider_str != "none" else "wikidata"

    seen: set = set()
    deduped: List[Dict[str, Any]] = []
    for r in results:
        try:
            key = (round(float(r["lat"]), 4), round(float(r["lon"]), 4))
        except (KeyError, TypeError, ValueError):
            continue
        if key in seen:
            continue
        seen.add(key)
        deduped.append(r)

    deduped.sort(key=lambda r: _token_overlap_score(effective_tokens, r), reverse=True)
    final_results = deduped[:limit]

    out: Dict[str, Any] = {
        "query": query,
        "results": final_results,
        "provider": provider_str,
        "cached": False,
    }

    if fetch_json is None:
        with _CACHE_LOCK:
            _SEARCH_CACHE[cache_key] = (time.monotonic() + _SEARCH_CACHE_TTL, out)
            if len(_SEARCH_CACHE) > _SEARCH_CACHE_MAX:
                _SEARCH_CACHE.popitem(last=False)

    return out


def clear_geocode_cache() -> None:
    with _CACHE_LOCK:
        _SEARCH_CACHE.clear()
        _PLACE_CACHE.clear()
        _WIKIDATA_CACHE.clear()


def reverse_geocode_hcmc(
    lat: float,
    lon: float,
    *,
    timeout_s: float = 4.0,
    fetch_json: Optional[Callable[[str, float], Any]] = None,
) -> Optional[Dict[str, Any]]:
    if not (-90.0 <= float(lat) <= 90.0 and -180.0 <= float(lon) <= 180.0):
        return None
    if fetch_json is None:
        _load_env()
    key = os.environ.get("VIETMAP_API_KEY", "").strip()
    if not key:
        return None
    try:
        params = {"apikey": key, "lat": lat, "lng": lon}
        url = "https://maps.vietmap.vn/api/reverse/v3?" + urllib.parse.urlencode(params)
        data = _fetch(url, timeout_s, fetch_json)
    except Exception:
        return None
    if not isinstance(data, list) or not data:
        return None
    item = data[0]
    if not isinstance(item, dict):
        return None
    return {
        "display": item.get("display", ""),
        "name": item.get("name", ""),
        "address": item.get("address", ""),
        "lat": float(lat),
        "lon": float(lon),
        "provider": "vietmap",
    }
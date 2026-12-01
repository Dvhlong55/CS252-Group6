"""Overpass API client for underpass / tunnel ways (OpenStreetMap data, ODbL).

Network code only; see tests (mocked HTTP) for behaviour. Output format::

    {"osm_id": int, "name": str | None, "tags": {...}, "geometry": [(lat, lon), ...]}
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE = ROOT / "data/cache/underpass_overpass.json"
MIRRORS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)
# W, S, E, N degrees: the Binh Thanh graph bbox (data/graphs/binh_thanh.meta.json).
BINH_THANH_BBOX = (106.6802773, 10.7842773, 106.7501274, 10.8376348)
# Acquisition bounds of data/graphs/hcmc_boundary.geojson (urban core + Thu Duc).
HCMC_BBOX = (106.5546, 10.6888, 106.8856, 10.9079)
AREA_BBOX = {"binh_thanh": BINH_THANH_BBOX, "hcmc": HCMC_BBOX}
AREA_CACHE = {
    "binh_thanh": DEFAULT_CACHE,
    "hcmc": ROOT / "data/cache/underpass_overpass_hcmc.json",
}
DEFAULT_BBOX = BINH_THANH_BBOX  # back-compat; the CLI picks AREA_BBOX[--area]
TIMEOUT_S = 60
RETRIES = 2
USER_AGENT = "SmartRoute-CS252-Group06/1.0 (university project)"
# Overpass answers HTTP 200 with a "remark" when the query failed server-side.
REMARK_ERROR_MARKERS = ("error", "timed out", "out of memory")


class OverpassError(RuntimeError):
    """Overpass could not be queried or returned unusable data (never silent)."""

    def __init__(self, message: str, attempts: list[str] | None = None):
        super().__init__(message)
        self.attempts = attempts or []


def build_query(bbox: tuple[float, float, float, float] = DEFAULT_BBOX) -> str:
    """Overpass QL for highway ways that are tunnels/passages/culverts or layer < 0.

    bbox is (west, south, east, north) degrees; Overpass wants (S,W,N,E).
    """
    west, south, east, north = bbox
    area = f"({south},{west},{north},{east})"
    return (
        f"[out:json][timeout:{TIMEOUT_S}];\n"
        "(\n"
        f'  way["highway"]["tunnel"~"^(yes|building_passage|culvert)$"]{area};\n'
        f'  way["highway"]["layer"~"^-[0-9]"]{area};\n'
        ");\n"
        "out tags geom;"
    )


def parse_elements(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert an Overpass JSON payload into the module's way dicts."""
    if not isinstance(payload, dict):
        raise OverpassError("Overpass response is not a JSON object")
    remark = str(payload.get("remark") or "")
    if any(marker in remark.lower() for marker in REMARK_ERROR_MARKERS):
        raise OverpassError(f"Overpass remark (HTTP 200 but query failed): {remark.strip()}")
    if "elements" not in payload:
        raise OverpassError("Overpass response has no 'elements' key")
    ways = []
    for element in payload["elements"]:
        if element.get("type") != "way":
            continue
        tags = element.get("tags") or {}
        geometry = [(p["lat"], p["lon"]) for p in element.get("geometry") or []]
        ways.append(
            {
                "osm_id": int(element["id"]),
                "name": tags.get("name"),
                "tags": tags,
                "geometry": geometry,
            }
        )
    return ways


def write_cache(
    ways: list[dict[str, Any]],
    path: Path | str = DEFAULT_CACHE,
    *,
    meta: dict[str, Any] | None = None,
) -> Path:
    """Write ways (+ provenance) as JSON; atomic via a temp file.

    Refuses an empty list: an empty/failed result must never replace a good cache.
    """
    if not ways:
        raise OverpassError("refusing to write an empty underpass cache")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "OpenStreetMap via Overpass API (ODbL)",
        **(meta or {}),
        "ways": ways,
    }
    import os
    import tempfile

    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(document, ensure_ascii=False, indent=1))
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return path


def read_cache(
    path: Path | str = DEFAULT_CACHE, *, expected_bbox: tuple[float, float, float, float] | None = None,
) -> list[dict[str, Any]] | None:
    """Read cached ways, verifying the recorded footprint when one is requested."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        bbox = document.get("bbox_wsen")
        if expected_bbox is not None and bbox is not None:
            west, south, east, north = map(float, bbox)
            w, s, e, n = expected_bbox
            if not (west <= w and south <= s and east >= e and north >= n):
                raise ValueError("cache bbox does not cover the requested area")
        ways = document["ways"]
        if not isinstance(ways, list):
            raise ValueError("ways must be a list")
        for way in ways:
            if not isinstance(way, dict) or not isinstance(way.get("tags"), dict):
                raise ValueError("each way must have an OSM id and tags")
            way["osm_id"] = int(way["osm_id"])
            way["geometry"] = [(float(lat), float(lon)) for lat, lon in way.get("geometry", [])]
    except (ValueError, AttributeError, KeyError, TypeError, OSError, OverflowError) as error:
        raise OverpassError(f"Corrupt or incompatible underpass cache {path}: {error}") from error
    return ways


def fetch_underpasses(
    bbox: tuple[float, float, float, float] = DEFAULT_BBOX,
    *,
    cache_path: Path | str | None = DEFAULT_CACHE,
    mirrors: tuple[str, ...] = MIRRORS,
    retries: int = RETRIES,
    timeout: float = TIMEOUT_S + 15,
    backoff_s: float = 2.0,
    session: Any = None,
    info: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Query Overpass live (retries rotate through mirrors); write the cache if given.

    Raises OverpassError after 1 + retries failed attempts. `info`, if a dict, is
    filled with http_status / elements / url of the successful call.
    """
    http = session if session is not None else requests
    query = build_query(bbox)
    attempts: list[str] = []
    for attempt in range(retries + 1):
        url = mirrors[attempt % len(mirrors)]
        try:
            response = http.post(
                url,
                data={"data": query},
                headers={"User-Agent": USER_AGENT},
                timeout=timeout,
            )
        except requests.RequestException as error:
            attempts.append(f"{url}: {type(error).__name__}: {error}")
        else:
            status = response.status_code
            if status == 200:
                try:
                    ways = parse_elements(response.json())
                except (ValueError, OverpassError) as error:
                    attempts.append(f"{url}: HTTP 200 but bad body: {error}")
                    ways = None
                if ways is not None and not ways:
                    attempts.append(f"{url}: HTTP 200 but 0 ways (not cached)")
                elif ways:
                    meta = {
                        "url": url,
                        "http_status": status,
                        "bbox_wsen": list(bbox),
                        "query": query,
                        "elements": len(ways),
                    }
                    if info is not None:
                        info.update(meta)
                    if cache_path is not None:
                        write_cache(ways, cache_path, meta=meta)
                    return ways
            else:
                attempts.append(f"{url}: HTTP {status}")
                if status == 400:  # malformed query: retrying cannot help
                    break
        if attempt < retries and backoff_s:
            time.sleep(backoff_s * (attempt + 1))
    raise OverpassError(
        "Overpass query failed after " + str(len(attempts)) + " attempt(s): "
        + " | ".join(attempts),
        attempts,
    )

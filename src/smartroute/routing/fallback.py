"""Demo-safe routing chain: offline A* -> precomputed OSRM matrix -> live OSRM.

Owner: routing engine (feat/osm-routing). Week 8 requirement: the live demo
must never freeze or draw a meaningless line when the offline graph fails.

Layers, tried in order:

1. ``astar_offline``     -- ``plan_route`` on the checksum-validated OSM graph.
2. ``osrm_precomputed``  -- ``data/precomputed_routes.json`` (built from OSRM,
   flood variants already detour around the D5 / Nguyen Gia Tri flood zone).
3. ``osrm_live``         -- public OSRM HTTP API with a short timeout; when the
   scenario is flooded, an alternative that stays outside the flood zone is
   preferred and the response says whether the zone could be avoided.

Safety rule: a genuine ``NO_SAFE_ROUTE`` from A* (every way around is flooded
beyond the vehicle clearance) is an answer, not a failure, so it is returned
as-is and never replaced by a flood-blind OSRM route.
"""

from __future__ import annotations

import json
import math
import threading
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from smartroute.geo import point_to_segment_distance

Coord = Sequence[float]  # (lat, lon)

# D5 / Nguyen Gia Tri / Ung Van Khiem flood corridor used by the demo story,
# identical to the zone used to build data/precomputed_routes.json.
FLOOD_ZONE_LAT = 10.8059
FLOOD_ZONE_LON = 106.7160
FLOOD_ZONE_RADIUS_M = 130.0

# Consecutive route points farther apart than this mean a broken polyline.
# Real OSM edges in Binh Thanh have at most ~180 m between geometry vertices.
MAX_GAP_M = 300.0

OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
OSRM_TIMEOUT_S = 2.0
# Bound abandoned DNS/socket work as well as request latency. A timed-out
# daemon can finish in the background; further live calls fail fast meanwhile.
_OSRM_LIVE_SLOT = threading.BoundedSemaphore(1)

TIER_FALLBACK_ORDER = ("SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV")
_TIER_H_SAFE_M = {
    "SCOOTER_AUTO": 0.20,
    "SEDAN": 0.25,
    "MOTORBIKE_MANUAL": 0.30,
    "SUV": 0.50,
}


def haversine_m(a: Coord, b: Coord) -> float:
    """Great-circle distance in metres between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    h = min(1.0, max(0.0, h))
    return 2 * 6_371_008.8 * math.asin(math.sqrt(h))


def max_gap_m(coords: Sequence[Coord]) -> float:
    """Largest distance between consecutive polyline points (0 for <2 points)."""
    return max((haversine_m(p, q) for p, q in zip(coords, coords[1:])), default=0.0)


def is_continuous(coords: Sequence[Coord], limit_m: float = MAX_GAP_M) -> bool:
    return len(coords) >= 2 and max_gap_m(coords) <= limit_m


def passes_zone(
    coords: Iterable[Coord],
    lat: float = FLOOD_ZONE_LAT,
    lon: float = FLOOD_ZONE_LON,
    radius_m: float = FLOOD_ZONE_RADIUS_M,
) -> bool:
    points = list(coords)
    return (len(points) == 1 and haversine_m(points[0], (lat, lon)) <= radius_m
            or intersects_report(points, lat, lon, radius_m))


def intersects_report(coords: Sequence[Coord], lat: float, lon: float, radius_m: float) -> bool:
    """Check full segments, including crossings between two outside vertices."""
    return any(
        point_to_segment_distance(lat, lon, a[0], a[1], b[0], b[1])[0] <= radius_m
        for a, b in zip(coords, coords[1:])
    )


def edges_in_zone(
    graph: Any,
    lat: float = FLOOD_ZONE_LAT,
    lon: float = FLOOD_ZONE_LON,
    radius_m: float = FLOOD_ZONE_RADIUS_M,
) -> list[tuple[int, int, int]]:
    """Directed edges whose full geometry touches the zone, including crossings."""
    inside = {
        n
        for n, d in graph.nodes(data=True)
        if haversine_m((d["y"], d["x"]), (lat, lon)) < radius_m
    }
    hits = []
    for u, v, k, d in graph.edges(keys=True, data=True):
        if u in inside or v in inside:
            hits.append((u, v, k))
            continue
        geom = d.get("geometry")
        coords = (((y, x) for x, y in geom.coords) if geom is not None else
                  [(graph.nodes[n]["y"], graph.nodes[n]["x"]) for n in (u, v)])
        if passes_zone(coords, lat, lon, radius_m):
            hits.append((u, v, k))
    return sorted(hits)


DEMO_FLOOD_STREETS = frozenset({"Nguyễn Gia Trí", "Đường D5"})


def demo_flood_edges(graph: Any) -> list[tuple[int, int, int]]:
    """Main-road edges of the D5 / Nguyen Gia Tri corridor flooded in the demo.

    Alleys inside the radius are left dry on purpose: flooding them as well makes
    wading so long that even an SUV always detours, hiding the SUV case.
    """
    candidates = []
    for u, v, key, data in graph.edges(keys=True, data=True):
        name = data.get("name")
        names = name if isinstance(name, (list, tuple)) else (name,)
        if any(street in DEMO_FLOOD_STREETS for street in names):
            candidates.append((u, v, key))
    return edges_in_zone(graph.edge_subgraph(candidates))


def astar_usable(result: Any) -> bool:
    """True when an A* RouteResult can be shown as-is (incl. honest NO_SAFE_ROUTE)."""
    status = getattr(result, "status", None)
    value = getattr(status, "value", status)
    if value == "NO_SAFE_ROUTE":
        reasons = " ".join(getattr(result, "explanation", []) or [])
        return "Offline graph unavailable" not in reasons
    if value not in ("OK", "DEGRADED_DATA"):
        return False
    if (len(getattr(result, "nodes", [])) == 1 and not result.edges
            and result.distance_m == result.total_time_s == 0 and len(result.coords) == 1):
        return True
    return is_continuous(getattr(result, "coords", []) or [])


def lookup_precomputed(
    matrix: dict[str, dict], orig: str, dest: str, tier: str, scen: str
) -> dict | None:
    """Exact key first; else only a strictly conservative tier (H_safe <= tier)."""
    exact = matrix.get(f"{orig}_{dest}_{tier}_{scen}")
    if exact and is_continuous(exact.get("coords", [])):
        return exact
    req_h = _TIER_H_SAFE_M.get(tier)
    for other in TIER_FALLBACK_ORDER:
        if other == tier:
            continue
        if req_h is not None and _TIER_H_SAFE_M.get(other, float("inf")) > req_h:
            continue
        entry = matrix.get(f"{orig}_{dest}_{other}_{scen}")
        if entry and is_continuous(entry.get("coords", [])):
            return entry
    return None


def _fetch_osrm_live(
    origin: Coord,
    destination: Coord,
    *,
    avoid_flood: bool,
    accept: Callable[[Sequence[Coord]], bool] | None = None,
    timeout_s: float = OSRM_TIMEOUT_S,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> dict | None:
    """Query public OSRM; returns a route dict or None on any failure."""
    url = (
        f"{OSRM_URL}/{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
        "?overview=full&geometries=geojson&alternatives=3"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "SmartRoute-demo"})
    try:
        with opener(request, timeout=timeout_s) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        return None
    if payload.get("code") != "Ok" or not payload.get("routes"):
        return None
    candidates = []
    for route in payload["routes"]:
        coords = [[p[1], p[0]] for p in route["geometry"]["coordinates"]]
        if is_continuous(coords) and (accept is None or accept(coords)):
            candidates.append((route, coords))
    if not candidates:
        return None
    chosen, coords = candidates[0]
    avoided = not passes_zone(coords)
    if avoid_flood and not avoided:
        for route, alt in candidates[1:]:
            if not passes_zone(alt):
                chosen, coords, avoided = route, alt, True
                break
    return {
        "distance_m": round(float(chosen["distance"]), 1),
        "total_time_s": round(float(chosen["duration"]), 1),
        "coords": coords,
        "flood_zone_avoided": avoided,
    }


def fetch_osrm_live(
    origin: Coord,
    destination: Coord,
    *,
    avoid_flood: bool,
    accept: Callable[[Sequence[Coord]], bool] | None = None,
    timeout_s: float = OSRM_TIMEOUT_S,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> dict | None:
    """Return within a wall-clock budget, even if DNS ignores socket timeout.

    Only one daemon request may be in flight. If it outlives the budget, callers
    receive None and later live requests fail fast until that worker exits.
    """
    slot = _OSRM_LIVE_SLOT
    if (
        not math.isfinite(timeout_s)
        or timeout_s <= 0
        or not slot.acquire(blocking=False)
    ):
        return None
    result: list[dict | None] = [None]

    def fetch() -> None:
        try:
            result[0] = _fetch_osrm_live(
                origin,
                destination,
                avoid_flood=avoid_flood,
                accept=accept,
                timeout_s=timeout_s,
                opener=opener,
            )
        except Exception:
            result[0] = None
        finally:
            slot.release()

    worker = threading.Thread(target=fetch, name="osrm-fallback", daemon=True)
    try:
        worker.start()
    except Exception:
        slot.release()
        return None
    worker.join(timeout_s)
    return None if worker.is_alive() else result[0]


@dataclass
class FallbackResult:
    engine: str  # osrm_precomputed | osrm_live | unavailable
    route: dict | None


def fallback_route(
    matrix: dict[str, dict],
    orig_key: str,
    dest_key: str,
    origin: Coord,
    destination: Coord,
    tier: str,
    scen: str,
    *,
    live: Callable[..., dict | None] = fetch_osrm_live,
    allow_live: bool = True,
    accept: Callable[[Sequence[Coord]], bool] | None = None,
) -> FallbackResult:
    """Second and third layers of the chain (called only when A* is unusable)."""
    pre = lookup_precomputed(matrix, orig_key, dest_key, tier, scen)
    if pre is not None and (accept is None or accept(pre["coords"])):
        return FallbackResult("osrm_precomputed", pre)
    if accept is not None:
        other = "dry" if scen == "flood" else "flood"
        alternate = matrix.get(f"{orig_key}_{dest_key}_{tier}_{other}")
        if alternate and is_continuous(alternate.get("coords", [])) and accept(alternate["coords"]):
            return FallbackResult("osrm_precomputed", alternate)
    if not allow_live:
        return FallbackResult("unavailable", None)
    if accept is not None:
        online = live(origin, destination, avoid_flood=(scen == "flood"), accept=accept)
    else:
        online = live(origin, destination, avoid_flood=(scen == "flood"))
    if online is not None and (accept is None or accept(online["coords"])):
        return FallbackResult("osrm_live", online)
    return FallbackResult("unavailable", None)

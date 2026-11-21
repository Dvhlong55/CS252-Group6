"""Fill gaps in data/precomputed_routes.json for every origin/destination on the UI.

The OSRM matrix is the second layer of the routing fallback chain
(src/smartroute/routing/fallback.py). The original build covered destinations
ftu2 / landmark81 / ung_van_khiem / thanh_da / hang_xanh but not HUTECH, which the
UI offers, so those pairs used to collapse to a straight origin-destination line.

Only missing keys and cached flood detours with a retraced segment are rebuilt.
With --repair-flood, only the six known unsafe FTU2 flood entries may change;
all bytes outside their JSON values are preserved, including on failed fetches.
Needs network access to router.project-osrm.org once, at build time.

    python scripts/complete_osrm_matrix.py
    python scripts/complete_osrm_matrix.py --repair-flood
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import time
from datetime import datetime
from pathlib import Path

from smartroute.geo import retraces_segment
from smartroute.routing.fallback import (
    FLOOD_ZONE_LAT, FLOOD_ZONE_LON, FLOOD_ZONE_RADIUS_M, intersects_report,
    is_continuous, max_gap_m, passes_zone,
)

ROOT = Path(__file__).resolve().parent.parent
MATRIX = ROOT / "data" / "precomputed_routes.json"

UI_ORIGINS = ["hang_xanh", "ba_chieu", "bx_mien_dong", "binh_trieu"]
UI_DESTS = ["ftu2", "hutech", "landmark81", "ung_van_khiem", "thanh_da"]
REPAIR_ORIGINS = ("bx_mien_dong", "binh_trieu")
LOW_TIERS = ("SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN")
REPAIR_KEYS = frozenset(
    f"{origin}_ftu2_{tier}_flood" for origin in REPAIR_ORIGINS for tier in LOW_TIERS
)
REPAIR_REPORT = ROOT / "docs/routing/week8/flood_repair.json"


def value_spans(raw: str) -> dict[str, tuple[int, int]]:
    """Locate top-level JSON values without reserializing unaffected entries."""
    decoder = json.JSONDecoder()
    spans = {}
    pos = raw.index("{") + 1
    while True:
        while raw[pos].isspace():
            pos += 1
        if raw[pos] == "}":
            break
        key, pos = decoder.raw_decode(raw, pos)
        assert key not in spans, f"Duplicate matrix key: {key}"
        while raw[pos].isspace():
            pos += 1
        assert raw[pos] == ":"
        pos += 1
        while raw[pos].isspace():
            pos += 1
        start = pos
        _, pos = decoder.raw_decode(raw, pos)
        spans[key] = (start, pos)
        while raw[pos].isspace():
            pos += 1
        if raw[pos] == "}":
            break
        assert raw[pos] == ","
        pos += 1
    return spans


def replace_values(raw: str, replacements: dict[str, dict]) -> str:
    spans = value_spans(raw)
    assert replacements.keys() <= REPAIR_KEYS & spans.keys()
    for key in sorted(replacements, key=lambda k: spans[k][0], reverse=True):
        start, end = spans[key]
        value = json.dumps(
            replacements[key], ensure_ascii=False, indent=2, allow_nan=False
        )
        raw = raw[:start] + value.replace("\n", "\n  ") + raw[end:]
    return raw


def repair_vias(gen, origin):
    """Try known waypoints, then nodes on the actual G-B flood detour lazily."""
    yield "existing_south", (10.8010, 106.7160)
    yield "dinh_bo_linh_through", gen.WEST_THROUGH_VIA

    from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
    from smartroute.routing.api import default_graph, plan_route
    from smartroute.routing.fallback import demo_flood_edges, haversine_m
    from smartroute.routing.types import Vehicle

    graph = default_graph()
    departure = datetime.fromisoformat("2026-11-16T17:30:00+07:00").timestamp()
    overlay = InMemoryDeltaOverlay()
    for edge in demo_flood_edges(graph):
        overlay.add_hazard(
            edge=edge,
            hazard_type="FLOOD",
            depth_m=0.32,
            severity="HIGH",
            t_report=departure,
        )
    args = (
        gen.LANDMARKS[origin],
        gen.LANDMARKS["ftu2"],
        departure,
        Vehicle.SCOOTER_AUTO,
    )
    dry = plan_route(*args, graph=graph, k_alternatives=0)
    wet = plan_route(*args, graph=graph, overlay=overlay, k_alternatives=0)
    if wet.status.value != "OK":
        return
    selected = []
    for node in reversed(wet.nodes[1:-1]):
        if node in dry.nodes:
            continue
        data = graph.nodes[node]
        via = (data["y"], data["x"])
        if passes_zone([via]) or any(haversine_m(via, p) < 100 for p in selected):
            continue
        selected.append(via)
        yield f"astar_GB_node_{node}", via
        if len(selected) == 12:
            break


def flood_crossings(matrix):
    return sorted(
        key
        for key, entry in matrix.items()
        if key.endswith("_flood")
        and not key.endswith("_SUV_flood")
        and passes_zone(entry["coords"])
    )


def repair_flood(raw: str, gen, vias=repair_vias) -> tuple[str, dict]:
    matrix = json.loads(raw)
    replacements, attempts = {}, []
    before = flood_crossings(matrix)
    for origin in REPAIR_ORIGINS:
        keys = [f"{origin}_ftu2_{tier}_flood" for tier in LOW_TIERS]
        affected = [key for key in keys if key in before]
        if not affected:
            continue
        for source, via in vias(gen, origin):
            started = time.perf_counter()
            coords, distance, duration = gen.fetch_osrm(
                gen.LANDMARKS[origin], gen.LANDMARKS["ftu2"], via=via
            )
            accepted = (
                bool(coords) and is_continuous(coords) and not retraces_segment(coords)
                and not intersects_report(coords, FLOOD_ZONE_LAT, FLOOD_ZONE_LON, FLOOD_ZONE_RADIUS_M)
            )
            attempt = {
                "origin": origin,
                "destination": "ftu2",
                "source": source,
                "via": via,
                "latency_ms": (time.perf_counter() - started) * 1000,
                "coordinate_count": len(coords or []),
                "max_gap_m": max_gap_m(coords) if coords else None,
                "crosses_zone": passes_zone(coords) if coords else None,
                "distance_m": distance,
                "total_time_s": duration,
                "accepted": accepted,
            }
            attempts.append(attempt)
            print(json.dumps(attempt, ensure_ascii=False), flush=True)
            if not accepted:
                continue
            for key in affected:
                replacements[key] = {
                    **matrix[key],
                    "status": "REROUTED",
                    "distance_m": distance,
                    "total_time_s": duration,
                    "breakdown": {
                        "drive_s": duration,
                        "signal_s": 0.0,
                        "hazard_s": 0.0,
                    },
                    "coords": coords,
                    "explanation": [
                        "Đã chuyển hướng né vùng ngập mô phỏng tại Nguyễn Gia Trí / Đường D5.",
                        "Tuyến OSRM dự phòng; không xác minh ngập thực tế ngoài vùng demo.",
                    ],
                    "max_depth_m": 0.0,
                    "margin_m": None,
                }
            break
    updated = replace_values(raw, replacements)
    old_spans, new_spans = value_spans(raw), value_spans(updated)
    untouched = matrix.keys() - replacements.keys()
    assert all(
        raw[slice(*old_spans[k])].encode() == updated[slice(*new_spans[k])].encode()
        for k in untouched
    )
    return updated, {
        "command": "scripts/complete_osrm_matrix.py --repair-flood",
        "source": "router.project-osrm.org; full GeoJSON via existing fetch_osrm",
        "simulated_depth_m": 0.32,
        "before_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "after_sha256": hashlib.sha256(updated.encode()).hexdigest(),
        "crossings_before": before,
        "crossings_after": flood_crossings(json.loads(updated)),
        "changed_keys": sorted(replacements),
        "unchanged_value_bytes": len(untouched),
        "attempts": attempts,
    }


def _builder():
    spec = importlib.util.spec_from_file_location(
        "generate_all_routes", ROOT / "scripts" / "generate_all_routes.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _entries(gen, orig: str, dest: str) -> dict[str, dict]:
    c1, c2 = gen.LANDMARKS[orig], gen.LANDMARKS[dest]
    direct, d_dir, t_dir = gen.fetch_osrm(c1, c2)
    if not direct:
        raise RuntimeError(f"OSRM failed for {orig}->{dest}")
    safe, d_safe, t_safe = direct, d_dir, t_dir
    if gen.passes_flood_zone(direct):
        for start, via in (
            (gen.ORIGIN_SNAPPED.get(f"{orig}_dbp", c1), (10.8010, 106.7160)),
            (c1, gen.WEST_THROUGH_VIA),
        ):
            cand, d_c, t_c = gen.fetch_osrm(start, c2, via=via)
            if gen.usable_detour(cand):
                safe, d_safe, t_safe = cand, d_c, t_c
                break
        else:
            raise RuntimeError(f"No through route avoids the flood for {orig}->{dest}; matrix was not written")
    has_detour = safe is not direct
    out = {}
    for tier in gen.TIERS:
        out[f"{orig}_{dest}_{tier}_dry"] = {
            "status": "OK",
            "distance_m": d_dir,
            "total_time_s": t_dir,
            "breakdown": {"drive_s": t_dir, "signal_s": 0.0, "hazard_s": 0.0},
            "coords": direct,
            "explanation": [
                "Tuyến đường tối ưu theo mạng lưới giao thông thực tế OpenStreetMap."
            ],
            "max_depth_m": 0.0,
            "margin_m": None,
        }
        wade = tier == "SUV" and gen.passes_flood_zone(direct)
        if tier == "SUV" or not has_detour:
            out[f"{orig}_{dest}_{tier}_flood"] = {
                "status": "OK",
                "distance_m": d_dir,
                "total_time_s": t_dir,
                "breakdown": {"drive_s": t_dir, "signal_s": 0.0, "hazard_s": 0.0},
                "coords": direct,
                "explanation": [
                    "Phương tiện gầm cao (SUV) đủ điều kiện qua điểm ngập an toàn."
                    if wade
                    else "Tuyến đường thông thoáng, không bị ngập nước."
                ],
                "max_depth_m": 0.32 if wade else 0.0,
                "margin_m": 0.18 if wade else None,
            }
        else:
            out[f"{orig}_{dest}_{tier}_flood"] = {
                "status": "REROUTED",
                "distance_m": d_safe,
                "total_time_s": t_safe,
                "breakdown": {"drive_s": t_safe, "signal_s": 0.0, "hazard_s": 0.0},
                "coords": safe,
                "explanation": [
                    "Đã tự động chuyển hướng né ngập tại trục Ung Văn Khiêm / Nguyễn Gia Trí."
                ],
                "max_depth_m": 0.0,
                "margin_m": None,
            }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repair-flood",
        action="store_true",
        help="Repair only known FTU2 flood entries",
    )
    args = parser.parse_args()
    gen = _builder()
    if args.repair_flood:
        raw = MATRIX.read_text(encoding="utf-8")
        updated, report = repair_flood(raw, gen)
        if updated != raw:
            MATRIX.write_text(updated, encoding="utf-8")
        REPAIR_REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPAIR_REPORT.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        )
        print(
            f"Repaired {len(report['changed_keys'])}; remaining crossings: {report['crossings_after']}"
        )
        return
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    rebuilt = 0
    for orig in UI_ORIGINS:
        for dest in UI_DESTS:
            keys = [
                f"{orig}_{dest}_{t}_{s}" for t in gen.TIERS for s in ("dry", "flood")
            ]
            needed = {
                k for k in keys
                if k not in matrix or (k.endswith("_flood") and retraces_segment(matrix[k]["coords"]))
            }
            if not needed:
                continue
            for key, value in _entries(gen, orig, dest).items():
                if key in needed:
                    matrix[key] = value
                    rebuilt += 1
            print(f"filled {orig} -> {dest}")
    MATRIX.write_text(
        json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"built {rebuilt} entries; matrix now has {len(matrix)}")


if __name__ == "__main__":
    main()

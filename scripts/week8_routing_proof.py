"""Reproducible routing evidence. Offline by default; --live makes one OSRM call."""

from __future__ import annotations

import argparse
import ast
import hashlib
import itertools
import json
import math
import platform
import socket
import statistics
import subprocess
import sys
import time
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/routing/week8"
ORIGINS = ("hang_xanh", "ba_chieu", "bx_mien_dong", "binh_trieu")
DESTINATIONS = ("ftu2", "hutech", "landmark81", "ung_van_khiem", "thanh_da")
# The proof cohort is exactly these landmarks (audit F-0013). Other entries in
# server.LANDMARKS (e.g. city-wide segments) are reported as exclusions with
# their distance to the nearest road node, never silently snapped.
PROOF_COHORT = tuple(dict.fromkeys(ORIGINS + DESTINATIONS))


def snap_cohort(landmarks, graph, snap, distance_m):
    """Snap the proof cohort; return (snap_m, exclusions) for every landmark.

    A cohort landmark that cannot be snapped is a hard failure. Any other
    landmark beyond the 300 m snap limit becomes an exclusion record.
    """
    snap_m, excluded = {}, {}
    for key, point in landmarks.items():
        try:
            node = snap(point, graph)
        except ValueError as error:
            if key in PROOF_COHORT:
                raise ValueError(f"Proof cohort landmark {key}: {error}") from error
            nearest = min(
                distance_m(point, (d["y"], d["x"])) for _, d in graph.nodes(data=True)
            )
            excluded[key] = {
                "reason": "outside pilot snap limit",
                "error": str(error),
                "nearest_node_m": round(nearest, 1),
            }
            continue
        snap_m[key] = distance_m(point, (graph.nodes[node]["y"], graph.nodes[node]["x"]))
    return snap_m, excluded
TIERS = ("SCOOTER_AUTO", "MOTORBIKE_MANUAL", "SEDAN", "SUV")
SNAPSHOT = "2026-11-16T17:30:00+07:00"
DEPTH_M = 0.32  # Simulated demo data, never an observed flood measurement.
MOTOR_ROAD_CLASSES = {
    "motorway",
    "trunk",
    "primary",
    "secondary",
    "tertiary",
    "unclassified",
    "residential",
    "living_street",
    "service",
    "motorway_link",
    "trunk_link",
    "primary_link",
    "secondary_link",
    "tertiary_link",
}
SUSPICIOUS_CLASSES = {"track", "path", "footway", "cycleway", "pedestrian", "steps"}
RESTRICTIVE_ACCESS = {
    "no",
    "private",
    "destination",
    "customers",
    "delivery",
    "agricultural",
    "forestry",
    "permit",
    "permissive",
}
REVIEW_SERVICE = {
    "private",
    "driveway",
    "parking",
    "parking_aisle",
    "emergency_access",
    "drive-through",
}


def tag_values(value):
    """Normalize scalar/list OSM tags, including semicolon-separated values."""
    if isinstance(value, (list, tuple)):
        return sorted({v for item in value for v in tag_values(item)})
    return sorted({v.strip().lower() for v in str(value or "").split(";") if v.strip()})


def road_proxy(graph, edges):
    lengths, flagged = Counter(), []
    non_motor_edges = []
    for edge in edges:
        data = graph.edges[edge]
        classes = tag_values(data.get("highway")) or ["unknown"]
        # A simplified mixed-class edge has no per-class sublengths. Preserve a
        # joint bucket rather than double-counting or inventing a length split.
        bucket = classes[0] if len(classes) == 1 else "mixed:" + "+".join(classes)
        lengths[bucket] += float(data["length"])
        reasons = []
        if not set(classes) <= MOTOR_ROAD_CLASSES:
            non_motor_edges.append(list(edge))
            reasons.append("non_motor_or_unknown_highway")
        if set(classes) & SUSPICIOUS_CLASSES:
            reasons.append("suspicious_highway")
        if set(tag_values(data.get("access"))) & RESTRICTIVE_ACCESS:
            reasons.append("access_requires_review")
        if set(tag_values(data.get("service"))) & REVIEW_SERVICE:
            reasons.append("service_requires_review")
        if reasons:
            flagged.append(
                {
                    "edge": list(edge),
                    "osmid": data.get("osmid"),
                    "name": data.get("name"),
                    "length_m": data["length"],
                    "highway": data.get("highway"),
                    "access": data.get("access"),
                    "service": data.get("service"),
                    "reasons": reasons,
                }
            )
    total = sum(lengths.values())
    return {
        "length_m": total,
        "length_by_highway_m": dict(sorted(lengths.items())),
        "length_share_by_highway": {k: v / total for k, v in sorted(lengths.items())}
        if total
        else {},
        "motor_road_classes_only": bool(edges) and not non_motor_edges,
        "non_motor_or_unknown_edges": non_motor_edges,
        "flagged_edges": flagged,
    }


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stats(values):
    ordered = sorted(values)
    return {
        "n": len(values),
        "max": max(values),
        "p50": statistics.median(values),
        "p95": ordered[math.ceil(len(values) * 0.95) - 1],
    }


def source_landmarks():
    """Read the server's literal without importing/starting its subsystems."""
    for node in ast.parse((ROOT / "server.py").read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "LANDMARKS" for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError("No literal LANDMARKS in server.py")


def off_chord_m(coords):
    """Maximum offset from the endpoint chord; detect synthetic straight lines."""
    if len(coords) < 3:
        return 0.0
    lat, lon = coords[0]
    scale = math.cos(math.radians(lat))
    points = [((p[1] - lon) * scale * 111195, (p[0] - lat) * 111195) for p in coords]
    x, y = points[-1]
    length = math.hypot(x, y)
    return max(abs(x * py - y * px) / length for px, py in points) if length else 0.0


def run_offline():
    imported = time.perf_counter()
    import osmnx

    from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay
    from smartroute.routing import api
    from smartroute.routing.adapters import load_integrations
    from smartroute.routing.config import CONFIG
    from smartroute.routing.fallback import (
        FLOOD_ZONE_LAT,
        FLOOD_ZONE_LON,
        FLOOD_ZONE_RADIUS_M,
        MAX_GAP_M,
        OSRM_TIMEOUT_S,
        astar_usable,
        demo_flood_edges,
        fallback_route,
        haversine_m,
        is_continuous,
        max_gap_m,
        passes_zone,
    )
    from smartroute.routing.graph_builder import DEFAULT_CACHE, load_graph
    from smartroute.routing.stubs import DictOverlay
    from smartroute.routing.types import HazardState, Vehicle

    import_s = time.perf_counter() - imported
    assert Path(api.__file__).resolve().is_relative_to(ROOT / "src")
    print(f"Imports: {import_s:.3f} s; API: {api.__file__}", flush=True)
    landmarks = source_landmarks()
    departure = datetime.fromisoformat(SNAPSHOT).timestamp()
    combinations = list(
        itertools.product(ORIGINS, DESTINATIONS, TIERS, ("dry", "flood"))
    )
    evidence = {
        "command": f"{sys.executable} scripts/week8_routing_proof.py"
        + (" --live" if "--live" in sys.argv else ""),
        "generated_at_ict": datetime.now(timezone.utc)
        .astimezone(datetime.fromisoformat(SNAPSHOT).tzinfo)
        .isoformat(),
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "python": platform.python_version(),
        "osmnx": osmnx.__version__,
        "api_source": str(api.__file__),
        "integrations": load_integrations().label,
        "import_s": import_s,
        "snapshot_ict": SNAPSHOT,
        "method": "Fresh process imports; filesystem cache not flushed. One warm-up per graph, then one measured call per combination. p95 is nearest rank. Dry/flood share departure to isolate overlay effects; latency includes snap, snapshot, search and verify, k_alternatives=0.",
        "simulated_depth_m": DEPTH_M,
        "landmarks": landmarks,
        "configuration": {
            "snap_limit_m": CONFIG["snap_limit_m"],
            "bbox_tolerance_m": CONFIG["bbox_tolerance_m"],
            "speed_kph": CONFIG["speed_kph"],
            "flood": CONFIG["flood"],
            "vehicles": CONFIG["vehicles"],
            "flood_zone": [FLOOD_ZONE_LAT, FLOOD_ZONE_LON, FLOOD_ZONE_RADIUS_M],
            "gap_limit_m": MAX_GAP_M,
            "osrm_timeout_s": OSRM_TIMEOUT_S,
        },
        "road_proxy_method": {
            "scope": "Returned offline graph routes only; OSRM geometries have no edge highway/access/service tags, so their road-class shares are NOT_VERIFIED.",
            "length": "Sum stored edge length along each route; mixed simplified classes stay in one joint bucket (no invented sublengths). Refused routes have no shares.",
            "motor_road_classes": sorted(MOTOR_ROAD_CLASSES),
            "suspicious_classes": sorted(SUSPICIOUS_CLASSES),
            "restrictive_access": sorted(RESTRICTIVE_ACCESS),
            "review_service": sorted(REVIEW_SERVICE),
            "access_limit": "Missing access/service tags do not establish public access; alley alone does not establish private access.",
            "installed_useful_tags_way": list(osmnx.settings.useful_tags_way),
            "builder_added_tags": [
                "motorcar",
                "motorcycle",
                "motor_vehicle",
                "width",
                "access",
            ],
            "surface_extraction": "graph_builder.build_graph adds vehicle/access/width tags but not surface; installed osmnx.graph._convert_path retains only useful_tags_way. The committed raw OSM tiles contain surface, but the graph extraction omits it. No graph rebuilt or downloaded.",
            "sources": [
                "src/smartroute/routing/graph_builder.py:build_graph",
                "benchmarks/routing/fresh_graphs.py:rebuild",
                "osmnx/settings.py:useful_tags_way",
                "osmnx/graph.py:_convert_path",
                "data/graphs/osm_20261102/manifest.json",
            ],
        },
        "graphs": {},
    }
    for label, path in (
        ("runtime_GB", DEFAULT_CACHE),
        ("required_drive_GA", ROOT / "data/graphs/binh_thanh_drive.graphml.gz"),
    ):
        start = time.perf_counter()
        graph = load_graph(path)
        load_s = time.perf_counter() - start
        flood_edges = set(demo_flood_edges(graph))
        overlay = InMemoryDeltaOverlay()
        for edge in sorted(flood_edges):
            overlay.add_hazard(
                edge=edge,
                hazard_type="FLOOD",
                depth_m=DEPTH_M,
                severity="HIGH",
                t_report=departure,
            )
        start = time.perf_counter()
        warm = api.plan_route(
            landmarks[ORIGINS[0]],
            landmarks[DESTINATIONS[0]],
            departure,
            Vehicle.SCOOTER_AUTO,
            graph=graph,
            k_alternatives=0,
        )
        warm_s = time.perf_counter() - start
        assert warm.status.value == "OK"
        rows, comparisons, used_edges = [], [], set()
        paths = {}
        for origin, destination, tier, scenario in combinations:
            kwargs = dict(
                origin=landmarks[origin],
                destination=landmarks[destination],
                depart_at=departure,
                vehicle=Vehicle(tier),
                graph=graph,
                overlay=overlay if scenario == "flood" else None,
                k_alternatives=0,
            )
            start = time.perf_counter()
            route = api.plan_route(**kwargs)
            elapsed_ms = (time.perf_counter() - start) * 1000
            key = f"{origin}_{destination}_{tier}_{scenario}"
            paths[key] = route
            used_edges.update(route.edges)
            connected = bool(route.edges) and all(
                a[1] == b[0] for a, b in zip(route.edges, route.edges[1:])
            )
            node_match = (
                bool(route.nodes)
                and len(route.edges) + 1 == len(route.nodes)
                and all(
                    list(e[:2]) == route.nodes[i : i + 2] and graph.has_edge(*e)
                    for i, e in enumerate(route.edges)
                )
            )
            rows.append(
                {
                    "key": key,
                    "origin": origin,
                    "destination": destination,
                    "tier": tier,
                    "scenario": scenario,
                    "status": route.status.value,
                    "latency_ms": elapsed_ms,
                    "reported_latency_ms": route.latency_ms,
                    "explanation": route.explanation,
                    "max_gap_m": max_gap_m(route.coords),
                    "polyline_continuous": is_continuous(route.coords),
                    "edge_chain_connected": connected,
                    "node_edge_match": node_match,
                    "edge_count": len(route.edges),
                    "coordinate_count": len(route.coords),
                    "crosses_flood_edges": bool(set(route.edges) & flood_edges),
                    "flood_edges_used": sorted(set(route.edges) & flood_edges),
                    "max_depth_m": route.max_depth_m,
                    "distance_m": route.distance_m,
                    "total_time_s": route.total_time_s
                    if math.isfinite(route.total_time_s)
                    else None,
                    "nodes_expanded": route.nodes_expanded,
                    "road_proxy": road_proxy(graph, route.edges),
                }
            )
            if label == "runtime_GB":
                start = time.perf_counter()
                dijkstra = api.plan_route(**kwargs, algorithm="dijkstra")
                d_ms = (time.perf_counter() - start) * 1000
                same = route.status == dijkstra.status and math.isclose(
                    route.objective_cost, dijkstra.objective_cost, abs_tol=1e-6
                )
                comparisons.append(
                    {
                        "key": key,
                        "same_optimum": same,
                        "astar_nodes": route.nodes_expanded,
                        "dijkstra_nodes": dijkstra.nodes_expanded,
                        "astar_ms": elapsed_ms,
                        "dijkstra_ms": d_ms,
                        "objective_delta_s": abs(
                            route.objective_cost - dijkstra.objective_cost
                        ),
                    }
                )
        for row in rows:
            dry = paths[f"{row['origin']}_{row['destination']}_{row['tier']}_dry"]
            wet = paths[row["key"]]
            row["dry_crosses_flood_edges"] = bool(set(dry.edges) & flood_edges)
            row["rerouted_from_dry"] = (
                row["scenario"] == "flood"
                and wet.status.value == "OK"
                and wet.edges != dry.edges
            )
        low_routes = [
            r for r in rows if r["scenario"] == "flood" and r["tier"] != "SUV"
        ]
        safety_failures = [r["key"] for r in low_routes if r["crosses_flood_edges"]]
        wading = [
            r
            for r in rows
            if r["scenario"] == "flood"
            and r["tier"] == "SUV"
            and r["crosses_flood_edges"]
        ]
        recommended = [
            r["origin"] + "→" + r["destination"]
            for r in wading
            if paths[
                f"{r['origin']}_{r['destination']}_SCOOTER_AUTO_flood"
            ].status.value
            == "OK"
            and paths[f"{r['origin']}_{r['destination']}_SCOOTER_AUTO_dry"].edges
            != paths[f"{r['origin']}_{r['destination']}_SCOOTER_AUTO_flood"].edges
        ]
        surfaces = Counter(
            str(graph.edges[e].get("surface", "unknown")) for e in used_edges
        )
        highways = Counter(
            str(graph.edges[e].get("highway", "unknown")) for e in used_edges
        )
        proxy = road_proxy(graph, sorted(used_edges))
        origin_node = api._snap(landmarks[ORIGINS[0]], graph)
        out_edges = list(graph.out_edges(origin_node, keys=True))
        closed = DictOverlay(
            {e: HazardState(0.6, t_report=departure) for e in out_edges},
            decay_per_min=0,
        )
        trapped = [
            api.plan_route(
                landmarks[ORIGINS[0]],
                landmarks[DESTINATIONS[0]],
                departure,
                v,
                graph=graph,
                overlay=closed,
                k_alternatives=0,
            )
            for v in Vehicle
        ]
        trapped_pass = all(
            r.status.value == "NO_SAFE_ROUTE" and not r.coords and astar_usable(r)
            for r in trapped
        )
        snap_m, snap_exclusions = snap_cohort(landmarks, graph, api._snap, haversine_m)
        old_edge = (366419346, 12437015526, 0)
        old_data = graph.get_edge_data(*old_edge)
        result = {
            "path": str(path.relative_to(ROOT)),
            "sha256": sha256(path),
            "metadata": json.loads(
                path.with_name(
                    path.name.split(".graphml")[0] + ".meta.json"
                ).read_text()
            ),
            "nodes": len(graph),
            "edges": graph.number_of_edges(),
            "load_s": load_s,
            "warmup_s": warm_s,
            "load_plus_first_route_s": load_s + warm_s,
            "v_max_mps": graph.graph["v_max_mps"],
            "flood_edges": sorted(flood_edges),
            "astar_latency_ms": stats([r["latency_ms"] for r in rows]),
            "max_gap_m": max(r["max_gap_m"] for r in rows),
            "status_counts": dict(Counter(r["status"] for r in rows)),
            "coverage_all_ok": all(r["status"] == "OK" for r in rows),
            "safety_checked": len(low_routes),
            "safety_violations": safety_failures,
            "suv_wading": [
                {
                    k: r[k]
                    for k in ("key", "max_depth_m", "distance_m", "flood_edges_used")
                }
                for r in wading
            ],
            "recommended_pairs": recommended,
            "proof_cohort": list(PROOF_COHORT),
            "snap_distances_m": snap_m,
            "snap_exclusions": snap_exclusions,
            "road_evidence": {
                "unique_used_edges": len(used_edges),
                "highway_counts": dict(highways),
                "surface_counts": dict(surfaces),
                "all_graph_edges": graph.number_of_edges(),
                "all_graph_edges_with_surface_key": sum(
                    "surface" in d for *_, d in graph.edges(keys=True, data=True)
                ),
                "all_graph_edges_with_surface_value": sum(
                    bool(tag_values(d.get("surface")))
                    for *_, d in graph.edges(keys=True, data=True)
                ),
                "returned_routes": sum(bool(r["edge_count"]) for r in rows),
                "motor_road_classes_only": proxy["motor_road_classes_only"],
                "non_motor_or_unknown_edges": proxy["non_motor_or_unknown_edges"],
                "flagged_edges": proxy["flagged_edges"],
                "public_access_review_pass": not proxy["flagged_edges"],
                "proxy_statement": "routes use only OSM motor-vehicle road classes; paving not verified (no surface data)"
                if proxy["motor_road_classes_only"]
                else "REVIEW: non-motor or unknown road classes; paving not verified",
                "paved_certification": "NOT_VERIFIED: OSM geometry/class does not prove current pavement; missing surface tags are unknown.",
            },
            "old_demo_edge": {
                "id": old_edge,
                "name": old_data.get("name"),
                "length_m": old_data.get("length"),
            }
            if old_data
            else None,
            "all_exits_flooded": {
                "source_node": origin_node,
                "outgoing_edges": out_edges,
                "depth_m": 0.6,
                "statuses": [r.status.value for r in trapped],
                "no_fallback_pass": trapped_pass,
            },
            "checks": {
                "load_under_1s": load_s < 1,
                "load_plus_first_route_under_1s": load_s + warm_s < 1,
                "astar_under_1s": all(r["latency_ms"] < 1000 for r in rows),
                "continuity": all(
                    r["polyline_continuous"]
                    and r["edge_chain_connected"]
                    and r["node_edge_match"]
                    for r in rows
                    if r["status"] == "OK"
                ),
                "supported_outcomes": all(
                    r["status"] == "OK"
                    or (
                        r["status"] == "NO_SAFE_ROUTE"
                        and r["coordinate_count"] == r["edge_count"] == 0
                    )
                    for r in rows
                ),
                "safety": not safety_failures and trapped_pass,
            },
            "routes": rows,
        }
        if comparisons:
            result["dijkstra_comparison"] = {
                "pairs": len(comparisons),
                "all_same_optimum": all(r["same_optimum"] for r in comparisons),
                "astar_expanded_total": sum(r["astar_nodes"] for r in comparisons),
                "dijkstra_expanded_total": sum(
                    r["dijkstra_nodes"] for r in comparisons
                ),
                "astar_nodes": stats([r["astar_nodes"] for r in comparisons]),
                "dijkstra_nodes": stats([r["dijkstra_nodes"] for r in comparisons]),
                "dijkstra_latency_ms": stats([r["dijkstra_ms"] for r in comparisons]),
                "records": comparisons,
            }
        evidence["graphs"][label] = result
        print(
            f"{label}: load={load_s:.3f}s; A* max={result['astar_latency_ms']['max']:.3f}ms; checks={result['checks']}",
            flush=True,
        )
    matrix = json.loads((ROOT / "data/precomputed_routes.json").read_text())
    fallback_rows = []
    live_skipped = 0

    def no_live(*args, **kwargs):
        nonlocal live_skipped
        live_skipped += 1
        return None  # Record unavailable coverage without using the network.

    for origin, destination, tier, scenario in combinations:
        started = time.perf_counter()
        found = fallback_route(
            matrix,
            origin,
            destination,
            landmarks[origin],
            landmarks[destination],
            tier,
            scenario,
            live=no_live,
        )
        elapsed = (time.perf_counter() - started) * 1000
        coords = found.route["coords"] if found.route else []
        fallback_rows.append(
            {
                "key": f"{origin}_{destination}_{tier}_{scenario}",
                "engine": found.engine,
                "latency_ms": elapsed,
                "max_gap_m": max_gap_m(coords),
                "continuous": is_continuous(coords),
                "straight_line": len(coords) <= 2 or off_chord_m(coords) <= 1.0,
                "coordinate_count": len(coords),
                "crosses_zone": passes_zone(coords),
                "low_clearance_flood_crossing": scenario == "flood"
                and tier != "SUV"
                and passes_zone(coords),
            }
        )
    evidence["fallback"] = {
        "graph": "treated as unavailable; bypass A*",
        "matrix_entries": len(matrix),
        "live_skipped_offline": live_skipped,
        "engine_counts": dict(Counter(r["engine"] for r in fallback_rows)),
        "unavailable": sum(r["engine"] == "unavailable" for r in fallback_rows),
        "straight_lines": sum(r["straight_line"] for r in fallback_rows),
        "coverage_pass": all(
            r["engine"] == "osrm_precomputed"
            and r["continuous"]
            and not r["straight_line"]
            for r in fallback_rows
        ),
        "low_clearance_crossings": [
            r["key"] for r in fallback_rows if r["low_clearance_flood_crossing"]
        ],
        "routes": fallback_rows,
    }
    evidence["checks"] = {
        label: all(g["checks"].values()) for label, g in evidence["graphs"].items()
    }
    evidence["checks"]["fallback_coverage"] = evidence["fallback"]["coverage_pass"]
    evidence["checks"]["fallback_flood_avoidance"] = not evidence["fallback"][
        "low_clearance_crossings"
    ]
    evidence["checks"]["runtime_ui_coverage"] = evidence["graphs"]["runtime_GB"][
        "coverage_all_ok"
    ]
    evidence["checks"]["dijkstra_same_optimum"] = evidence["graphs"]["runtime_GB"][
        "dijkstra_comparison"
    ]["all_same_optimum"]
    inputs = [
        ROOT / "server.py",
        ROOT / "data/precomputed_routes.json",
        ROOT / "benchmarks/routing/fresh_graphs.py",
        ROOT / "data/graphs/osm_20261102/manifest.json",
        Path(__file__),
        *sorted((ROOT / "src/smartroute/routing").glob("*.py")),
        ROOT / "src/smartroute/routing/routing_config.yaml",
    ]
    evidence["input_sha256"] = {str(p.relative_to(ROOT)): sha256(p) for p in inputs}
    return evidence


def markdown(data):
    def verdict(ok):
        return "PASS" if ok else "FAIL"

    lines = [
        "# Bằng chứng routing tuần 8",
        "",
        f"Lệnh: `{data['command']}`.",
        "",
        f"Snapshot `{data['snapshot_ict']}`; ngập **{data['simulated_depth_m'] * 100:.0f} cm là dữ liệu mô phỏng**, không phải đo thực địa.",
        f"Import process mới **{data['import_s']:.3f} s**; không xóa cache filesystem. Không tính import/startup vào latency request đã sẵn sàng.",
        "Dry/flood dùng cùng giờ để tách tác động overlay; một warm-up rồi đo mỗi tổ hợp một lần. p50 là median; p95 dùng nearest rank. Latency gồm snap, snapshot, search, verify; không sinh alternatives.",
        "",
        "| Đồ thị | Nodes / edges | Load (s) | Load + route đầu (s) | A* n / max / p50 / p95 (ms) | Gap max (m) | Trạng thái / kết quả |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for label, g in data["graphs"].items():
        s = g["astar_latency_ms"]
        lines.append(
            f"| {label} | {g['nodes']} / {g['edges']} | {g['load_s']:.3f} | {g['load_plus_first_route_s']:.3f} | {s['n']} / {s['max']:.3f} / {s['p50']:.3f} / {s['p95']:.3f} | {g['max_gap_m']:.3f} | {g['status_counts']} / {verdict(all(g['checks'].values()))} |"
        )
    lines += [
        "",
        "Runtime dùng `binh_thanh.graphml.gz` (G-B); file `_drive` được kiểm riêng (G-A), không dùng số của graph này để mô tả graph kia.",
        "",
    ]
    for label, g in data["graphs"].items():
        lines += [
            f"## {label}",
            "",
            f"File `{g['path']}`, SHA-256 `{g['sha256']}`.",
            f"Connectivity {verdict(g['checks']['continuity'])}: kiểm khoảng cách polyline, cặp cạnh chung node, edge tồn tại và khớp danh sách node cho mọi tuyến OK. NO_SAFE_ROUTE là từ chối an toàn, phải rỗng; không tính là tuyến thành công hay polyline đứt.",
            f"Toàn bộ tổ hợp có tuyến OK: {verdict(g['coverage_all_ok'])}; trạng thái `{g['status_counts']}`. G-A có thể cô lập điểm snap FTU2 khi ngập; không đổi NO_SAFE_ROUTE sang OSRM để che việc này.",
            f"An toàn {verdict(g['checks']['safety'])}: {g['safety_checked']} tổ hợp flood xe gầm thấp, {len(g['safety_violations'])} vi phạm; {len(g['flood_edges'])} cạnh ngập mô phỏng.",
            f"Mọi lối ra ngập: {g['all_exits_flooded']['statuses']}; giữ nguyên NO_SAFE_ROUTE, không fallback.",
            f"Cặp scooter đổi đường / SUV lội: {', '.join(g['recommended_pairs']) or 'không có'}.",
            "",
            "| SUV qua vùng | Độ sâu tại lúc đến cạnh (m) | Khoảng cách (m) |",
            "|---|---:|---:|",
        ]
        for r in g["suv_wading"]:
            lines.append(
                f"| {r['key']} | {r['max_depth_m']:.4f} | {r['distance_m']:.1f} |"
            )
        lines += [
            "",
            f"Bề mặt của {g['road_evidence']['unique_used_edges']} cạnh đã dùng: `{g['road_evidence']['surface_counts']}`. Geometry/cạnh OSM chứng minh tuyến bám mạng đường; **chưa kiểm chứng mọi đoạn là đường nhựa**.",
            "",
        ]
        road = g["road_evidence"]
        lines += [
            "### Proxy loại đường (không chứng nhận mặt nhựa)",
            "",
            f"Toàn graph: **{road['all_graph_edges_with_surface_key']} / {road['all_graph_edges']}** cạnh có key `surface`, **{road['all_graph_edges_with_surface_value']}** cạnh có giá trị surface. {verdict(road['motor_road_classes_only'])} về loại đường: **{road['proxy_statement']}**.",
            f"Có **{len(road['flagged_edges'])}** cạnh đã dùng cần xem xét highway/access/service; kiểm tag tiếp cận: **{verdict(road['public_access_review_pass'])}**. Tag bị thiếu không chứng minh đường công cộng; `service=alley` tự nó không chứng minh đường riêng.",
            "Nguồn: `graph_builder.build_graph` bổ sung motorcar/motorcycle/motor_vehicle/width/access nhưng không thêm surface; `osmnx.graph._convert_path` chỉ giữ useful_tags_way. Dữ liệu OSM raw đã lưu có surface, nhưng bước trích graph bỏ tag này; không tải hay dựng lại graph trong lần kiểm tra.",
            "Tỷ lệ dùng tổng chiều dài cạnh của từng tuyến làm mẫu số; mixed-class giữ chung một nhóm, không chia giả chiều dài. NO_SAFE_ROUTE không có tuyến để thống kê. OSRM chỉ có geometry, không có edge tags nên proxy loại đường của fallback **chưa xác minh**.",
            "",
            "| Cạnh cần xem xét | Tên | Highway / access / service | Lý do |",
            "|---|---|---|---|",
        ]
        for edge in road["flagged_edges"]:
            lines.append(
                f"| `{edge['edge']}` | {edge['name']} | `{edge['highway']}` / `{edge['access']}` / `{edge['service']}` | {', '.join(edge['reasons'])} |"
            )
        if not road["flagged_edges"]:
            lines.append("| Không có | — | — | — |")
        lines += [
            "",
            "<details>",
            f"<summary>Tỷ lệ chiều dài theo highway — {road['returned_routes']} tuyến trả về</summary>",
            "",
            "| Tuyến | Chiều dài (m) | Loại đường: tỷ lệ chiều dài | Cạnh cần xem xét |",
            "|---|---:|---|---|",
        ]
        for row in g["routes"]:
            if not row["edge_count"]:
                continue
            proxy = row["road_proxy"]
            shares = "; ".join(
                f"{k}: {v * 100:.2f}%"
                for k, v in proxy["length_share_by_highway"].items()
            )
            flags = (
                "; ".join(str(e["edge"]) for e in proxy["flagged_edges"]) or "không có"
            )
            lines.append(
                f"| `{row['key']}` | {proxy['length_m']:.1f} | {shares} | {flags} |"
            )
        lines += ["", "</details>", ""]
    f = data["fallback"]
    d = data["graphs"]["runtime_GB"]["dijkstra_comparison"]
    lines += [
        "## Fallback và đối chiếu thuật toán",
        "",
        "| Kiểm tra | Kết quả |",
        "|---|---|",
        f"| Coverage graph hỏng | {verdict(f['coverage_pass'])}; `{f['engine_counts']}`; unavailable={f['unavailable']}; đường thẳng={f['straight_lines']} |",
        f"| Giới hạn an toàn matrix | {len(f['low_clearance_crossings'])} tuyến flood xe gầm thấp còn cắt vùng: `{f['low_clearance_crossings']}`; API báo DEGRADED_DATA |",
        f"| Cùng optimum A*/Dijkstra | {verdict(d['all_same_optimum'])}; {d['pairs']} cặp đối chiếu |",
        f"| Tổng node mở rộng | A* {d['astar_expanded_total']}; Dijkstra {d['dijkstra_expanded_total']} |",
        f"| Dijkstra latency p50 / p95 / max (ms) | {d['dijkstra_latency_ms']['p50']:.3f} / {d['dijkstra_latency_ms']['p95']:.3f} / {d['dijkstra_latency_ms']['max']:.3f} |",
        "",
        "`crosses_flood_zone` của fallback dùng kiểm các đỉnh polyline trong hình tròn demo; không phải bản đồ ngập toàn thành phố hay kiểm giao đoạn liên tục. OSRM không có lớp độ sâu ngập. Coverage PASS không đồng nghĩa chứng nhận an toàn fallback ngoài mô phỏng.",
        "",
        f"Live: `{data.get('live', {'status': 'NOT_RUN (offline default)'})}`.",
        "Cohort chứng minh: " + ", ".join(f"`{k}`" for k in PROOF_COHORT) + ". Landmark khác ngoài giới hạn snap 300 m được ghi là loại trừ: "
        + ("; ".join(f"{name}: `{k}` cách node gần nhất {v['nearest_node_m']} m" for name, g in data["graphs"].items() for k, v in g.get("snap_exclusions", {}).items()) or "không có")
        + ".",
        "Chi tiết từng tuyến, snap distances, metadata, lệnh và source hashes nằm trong `routing_proof.json`. Không có tải graph/package trong lần đo này.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Add one public OSRM reachability call"
    )
    args = parser.parse_args()

    def blocked(*args, **kwargs):
        raise RuntimeError("Network forbidden during offline proof")

    with ExitStack() as stack:
        for name in ("create_connection", "getaddrinfo"):
            stack.enter_context(patch.object(socket, name, blocked))
        for name in ("connect", "connect_ex", "sendto"):
            stack.enter_context(patch.object(socket.socket, name, blocked))
        evidence = run_offline()
    if args.live:
        from smartroute.routing.fallback import fetch_osrm_live, max_gap_m

        start = time.perf_counter()
        route = fetch_osrm_live(
            evidence["landmarks"]["hang_xanh"],
            evidence["landmarks"]["hutech"],
            avoid_flood=False,
        )
        evidence["live"] = {
            "status": "PASS" if route else "UNREACHABLE_OR_INVALID",
            "calls": 1,
            "latency_ms": (time.perf_counter() - start) * 1000,
            "coordinate_count": len(route["coords"]) if route else 0,
            "max_gap_m": max_gap_m(route["coords"]) if route else None,
        }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "routing_proof.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    (OUTPUT / "routing_proof.md").write_text(markdown(evidence))
    print(
        json.dumps(
            {
                "checks": evidence["checks"],
                "fallback_engines": evidence["fallback"]["engine_counts"],
                "live": evidence.get("live", "NOT_RUN"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if all(evidence["checks"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())

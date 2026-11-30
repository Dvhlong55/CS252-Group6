"""Graph utility on a frozen independent building-centroid sample."""

import json
import random
import subprocess
import sys
import time
from pathlib import Path
from statistics import mean

import numpy as np
import osmnx as ox
from shapely.geometry import Point
from shapely.ops import unary_union

from smartroute.routing.boundary import load_boundary
from smartroute.routing.costs import ReferenceCost
from smartroute.routing.graph_builder import ROOT, load_graph
from smartroute.routing.search import astar
from smartroute.routing.types import RouteStatus, Vehicle


def snap_metrics(graph, points):
    ids, distances = ox.distance.nearest_nodes(
        graph, X=[p[1] for p in points], Y=[p[0] for p in points], return_dist=True
    )
    return (
        ids,
        distances,
        dict(
            points=len(points),
            within_50m_pct=100 * float(np.mean(distances <= 50)),
            within_100m_pct=100 * float(np.mean(distances <= 100)),
            mean_snap_m=float(np.mean(distances)),
        ),
    )


def building_points():
    """Committed independent footprint centroids; no network or road-conditioned sampling."""
    document = json.loads(
        (ROOT / "data/graphs/binh_thanh_building_origins.geojson").read_text()
    )
    if document["metadata"]["seed"] != 42 or len(document["features"]) != 600:
        raise ValueError("Expected the frozen 600-building sample, seed 42")
    return [
        (f["properties"]["origin_lat"], f["properties"]["origin_lon"])
        for f in document["features"]
    ]


def proxy_points(graph, count=600, seed=42):
    polygon, _, _ = load_boundary()
    # OSM building/residential land-use endpoints failed. Never label this as those data.
    roads = unary_union(
        [
            d["geometry"]
            for *_, d in graph.edges(keys=True, data=True)
            if "residential" in str(d.get("highway", ""))
        ]
    )
    projected, crs = ox.projection.project_geometry(roads)
    corridor, _ = ox.projection.project_geometry(
        projected.buffer(30), crs=crs, to_latlong=True
    )
    area = polygon.intersection(corridor)
    west, south, east, north = area.bounds
    rng = random.Random(seed)
    result = []
    while len(result) < count:
        x, y = rng.uniform(west, east), rng.uniform(south, north)
        if area.covers(Point(x, y)):
            result.append((y, x))
    return result


def benchmark(graph, write):
    points = building_points()
    write(
        "coverage_points.csv",
        [
            dict(
                point=i,
                latitude=p[0],
                longitude=p[1],
                source="Microsoft imagery-derived building centroids; independent of routing graph",
                seed=42,
            )
            for i, p in enumerate(points)
        ],
    )
    tracks = {
        "G-A": load_graph(ROOT / "data/graphs/binh_thanh_drive.graphml.gz"),
        "G-B": graph,
    }
    records = []
    summary = []
    for track, g in tracks.items():
        ids, distances, metrics = snap_metrics(g, points)
        for i in range(300):
            source, target = int(ids[2 * i]), int(ids[2 * i + 1])
            start = time.perf_counter()
            route = astar(
                g, source, target, ReferenceCost("V2"), 0, Vehicle.SCOOTER_AUTO
            )
            duration = (time.perf_counter() - start) * 1000
            reachable = (
                route.status == RouteStatus.OK
                and max(distances[2 * i : 2 * i + 2]) <= 300
            )
            records.append(
                dict(
                    pair=i,
                    track=track,
                    source=source,
                    target=target,
                    origin_snap_m=distances[2 * i],
                    destination_snap_m=distances[2 * i + 1],
                    reachable=reachable,
                    eta_s=route.total_time_s if reachable else "",
                    distance_m=route.distance_m if reachable else "",
                    latency_ms=duration,
                )
            )
        cache = (
            ROOT
            / "data/graphs"
            / (
                "binh_thanh_drive.graphml.gz"
                if track == "G-A"
                else "binh_thanh.graphml.gz"
            )
        )
        memory = json.loads(
            subprocess.check_output(
                [sys.executable, __file__, "--memory", str(cache)], text=True
            )
        )
        own = [r for r in records if r["track"] == track]
        summary.append(
            dict(
                track=track,
                sample_source="Microsoft imagery-derived building centroids",
                **metrics,
                pairs=300,
                reachable_pct=100 * sum(r["reachable"] for r in own) / 300,
                p50_ms=float(np.percentile([r["latency_ms"] for r in own], 50)),
                p95_ms=float(np.percentile([r["latency_ms"] for r in own], 95)),
                cache_bytes=cache.stat().st_size,
                **memory,
            )
        )
    common = {r["pair"] for r in records if r["track"] == "G-A" and r["reachable"]} & {
        r["pair"] for r in records if r["track"] == "G-B" and r["reachable"]
    }
    for row in summary:
        shared = [
            r for r in records if r["track"] == row["track"] and r["pair"] in common
        ]
        row.update(
            both_succeed_n=len(shared),
            mean_common_eta_s=mean(r["eta_s"] for r in shared),
            mean_common_distance_m=mean(r["distance_m"] for r in shared),
        )
    write("graph_coverage.csv", summary)
    write("graph_coverage_trips.csv", records)
    return summary


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--memory":
    start = time.perf_counter()
    graph = load_graph(Path(sys.argv[2]))
    try:
        import resource
        _peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
            1024**2 if sys.platform == "darwin" else 1024
        )
    except ImportError:
        import ctypes
        from ctypes import wintypes

        class _PMC(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        pmc = _PMC(cb=ctypes.sizeof(_PMC))
        h = ctypes.windll.kernel32.GetCurrentProcess()
        _peak_rss = (
            pmc.PeakWorkingSetSize / (1024**2)
            if ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
            else 0.0
        )
    print(
        json.dumps(
            dict(
                load_s=time.perf_counter() - start,
                peak_rss_mib=_peak_rss,
                nodes=len(graph),
                edges=graph.number_of_edges(),
            )
        )
    )

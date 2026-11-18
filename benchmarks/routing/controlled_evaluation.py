"""Offline controls: identical-cache loaders and identical-point historical graph replay."""

import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import networkx as nx

from smartroute.routing import graph_builder as builder


def fingerprint(graph):
    state = dict(
        nodes=sorted((n, d) for n, d in graph.nodes(data=True)),
        edges=sorted(
            (u, v, k, {name: value for name, value in d.items() if name != "id"})
            for u, v, k, d in graph.edges(keys=True, data=True)
        ),
    )
    return hashlib.sha256(
        json.dumps(state, sort_keys=True, default=str).encode()
    ).hexdigest()


def worker(path, mode):
    import resource

    if mode == "whole XML":
        builder._read_graphml_stream = lambda p: nx.read_graphml(
            p, node_type=int, force_multigraph=True
        )
    start = time.perf_counter()
    graph = builder.load_graph(path)
    elapsed = time.perf_counter() - start
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1024**2 if sys.platform == "darwin" else 1024
    )
    return dict(
        loader=mode,
        load_s=elapsed,
        peak_rss_mib=rss,
        nodes=len(graph),
        edges=graph.number_of_edges(),
        graph_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        semantic_sha256=fingerprint(graph),
        conditions="separate process; warm filesystem cache; same validation and attributes",
    )


def compare_loaders(path):
    rows = [
        json.loads(
            subprocess.check_output(
                [sys.executable, __file__, "--worker", str(path), mode], text=True
            )
        )
        for mode in ("whole XML", "streaming")
    ]
    assert rows[0]["graph_sha256"] == rows[1]["graph_sha256"]
    assert rows[0]["semantic_sha256"] == rows[1]["semantic_sha256"]
    return rows


def legacy_plan_route():
    """Load the actual round0 facade with unchanged dependencies; callers pass a graph."""
    import types

    name = "routing_benchmark_round0_api"
    if name not in sys.modules:
        source = subprocess.check_output(
            ["git", "show", "2c06742:src/smartroute/routing/api.py"],
            cwd=builder.ROOT,
            text=True,
        )
        module = types.ModuleType(name)
        module.__package__ = "smartroute.routing"
        sys.modules[name] = module
        exec(compile(source, "round0/api.py", "exec"), module.__dict__)
    return sys.modules[name].plan_route


def benchmark(write, output):
    from graph_utility import snap_metrics

    write("loader_same_graph.csv", compare_loaders(builder.DEFAULT_CACHE))
    points = [
        (float(r["latitude"]), float(r["longitude"]))
        for r in csv.DictReader((output / "coverage_points.csv").open())
    ]
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        for track, name in [("G-A", "binh_thanh_drive"), ("G-B", "binh_thanh")]:
            for suffix in (".graphml.gz", ".meta.json"):
                content = subprocess.check_output(
                    ["git", "show", f"2c06742:data/graphs/{name}{suffix}"],
                    cwd=builder.ROOT,
                )
                (Path(folder) / (name + suffix)).write_bytes(content)
            path = Path(folder) / (name + ".graphml.gz")
            graph = builder.load_graph(path)
            assert nx.is_strongly_connected(graph)
            _, distances, metrics = snap_metrics(graph, points)
            pairs = len(points) // 2
            rows.append(
                dict(
                    phase="round0 graph replay",
                    track=track,
                    **metrics,
                    pairs=pairs,
                    reachable_pct=100
                    * sum(
                        max(distances[2 * i : 2 * i + 2]) <= 300 for i in range(pairs)
                    )
                    / pairs,
                    graph_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    sample_source="same independent Microsoft building centroids for historical and current graphs",
                )
            )
    write("graph_coverage_round0_replay.csv", rows)


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "--worker":
    print(json.dumps(worker(Path(sys.argv[2]), sys.argv[3])))

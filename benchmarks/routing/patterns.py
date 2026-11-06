"""Actual graph feature distributions, with unbuffered-polygon signal density."""

from collections import Counter

import matplotlib.pyplot as plt
from shapely.geometry import Point

from smartroute.routing.boundary import load_boundary


def generate(graph, write, output):
    polygon, _, meta = load_boundary()
    edges = list(graph.edges(keys=True, data=True))
    kinds = Counter(str(d.get("highway", "unknown")) for *_, d in edges)
    degrees = Counter(dict(graph.degree()).values())
    pairs = Counter((u, v) for u, v, _, _ in edges)
    signals = sum(bool(d.get("signal")) for _, d in graph.nodes(data=True))
    pilot_signals = sum(
        bool(d.get("signal")) and polygon.covers(Point(d["x"], d["y"]))
        for _, d in graph.nodes(data=True)
    )
    row = dict(
        nodes=len(graph),
        edges=len(edges),
        maxspeed_missing_edges=sum("maxspeed" not in d for *_, d in edges),
        maxspeed_missing_pct=100
        * sum("maxspeed" not in d for *_, d in edges)
        / len(edges),
        signal_nodes=signals,
        pilot_signal_nodes=pilot_signals,
        pilot_area_km2=meta["area_km2"],
        signal_density_per_km2=pilot_signals / meta["area_km2"],
        parallel_pairs=sum(n > 1 for n in pairs.values()),
        extra_parallel_edges=sum(n - 1 for n in pairs.values()),
        car_forbidden_edges=sum(not d["car_ok"] for *_, d in edges),
        service_edges=kinds["service"],
        residential_edges=kinds["residential"],
    )
    write("graph_patterns.csv", [row])
    write(
        "highway_distribution.csv",
        [
            dict(highway=k, edges=n, percentage=100 * n / len(edges))
            for k, n in kinds.most_common()
        ],
    )
    write(
        "degree_distribution.csv",
        [dict(directed_degree=k, nodes=n) for k, n in sorted(degrees.items())],
    )
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    top = kinds.most_common(6)
    axes[0].barh([k for k, _ in top], [n for _, n in top])
    axes[0].set_title("Cached OSM: highway types")
    axes[1].bar(list(degrees), list(degrees.values()))
    axes[1].set_title("Directed degree (in + out)")
    axes[1].set_xlabel("Degree")
    axes[2].bar(
        ["Missing", "Present"],
        [row["maxspeed_missing_edges"], len(edges) - row["maxspeed_missing_edges"]],
    )
    axes[2].set_title("OSM maxspeed availability")
    fig.tight_layout()
    fig.savefig(output / "graph_patterns.png", dpi=150)
    plt.close(fig)
    return row

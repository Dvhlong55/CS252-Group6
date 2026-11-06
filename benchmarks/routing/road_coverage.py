"""Physical road-length coverage inside GADM, against retained fresh OSM ways."""

import csv
import json
from collections import defaultdict

import matplotlib
import networkx as nx
from fresh_graphs import FILTERS, PATHS, eligible, read_evidence, sha
from pyproj import Transformer
from shapely.geometry import LineString, Point, box
from shapely.ops import transform, unary_union

from smartroute.routing.boundary import load_boundary
from smartroute.routing.graph_builder import ROOT, load_graph

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

OUT = ROOT / "docs/routing/evidence"
PROJECT = Transformer.from_crs("EPSG:4326", "EPSG:32648", always_xy=True).transform
THANH_DA = box(106.720, 10.815, 106.735, 10.830)
TOLERANCE_M = 0.05  # numerical geometry tolerance, with matching OSM way IDs


def measure(graph, nodes, ways, track, polygon):
    """Union physical lines; retain missing/disconnected roads in denominator."""
    district = transform(PROJECT, polygon)
    geometries = defaultdict(list)
    for _, _, data in graph.edges(data=True):
        ids = data["osmid"] if isinstance(data["osmid"], list) else [data["osmid"]]
        geometry = transform(PROJECT, data["geometry"])
        for way_id in ids:
            geometries[way_id].append(geometry)
    raw_lines, covered_lines, diagnostics = [], [], []
    for way_id, way in sorted(ways.items()):
        if not eligible(way.get("tags", {}), FILTERS[track]):
            continue
        line = LineString([(nodes[n]["lon"], nodes[n]["lat"]) for n in way["nodes"]])
        clipped = transform(PROJECT, line).intersection(district)
        if clipped.length == 0:
            continue
        candidates = unary_union(geometries.get(way_id, []))
        matched = clipped.intersection(candidates.buffer(TOLERANCE_M, cap_style=2))
        raw_lines.append(clipped)
        covered_lines.append(matched)
        diagnostics.append(
            dict(
                osmid=way_id,
                highway=way.get("tags", {}).get("highway", ""),
                raw_length_m=clipped.length,
                matched_length_m=matched.length,
                missing_length_m=max(0.0, clipped.length - matched.length),
            )
        )
    denominator = unary_union(raw_lines)
    numerator = unary_union(covered_lines)
    assert denominator.length > 0
    peninsula = polygon.intersection(THANH_DA)
    count = sum(
        peninsula.covers(Point(d["x"], d["y"])) for _, d in graph.nodes(data=True)
    )
    result = dict(
        track=track,
        nodes=len(graph),
        edges=graph.number_of_edges(),
        thanh_da_nodes=count,
        far_east_nodes=sum(
            d["x"] > 106.743
            and d["y"] > 10.815
            and polygon.covers(Point(d["x"], d["y"]))
            for _, d in graph.nodes(data=True)
        ),
        eligible_ways_in_district=len(diagnostics),
        covered_length_m=numerator.length,
        eligible_length_m=denominator.length,
        missing_length_m=max(0.0, denominator.length - numerator.length),
        coverage_pct=100 * numerator.length / denominator.length,
        metric_crs="EPSG:32648",
        geometric_tolerance_m=TOLERANCE_M,
    )
    return result, diagnostics, denominator, denominator.difference(numerator)


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def lines(geometry):
    if geometry.geom_type in {"LineString", "LinearRing"}:
        yield list(geometry.coords)
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from lines(part)


def generate():
    nodes, ways, _ = read_evidence()
    polygon, buffered, _ = load_boundary()
    results = []
    fig, axes = plt.subplots(1, 2, figsize=(13, 7), constrained_layout=True)
    for ax, (track, name) in zip(axes, sorted(PATHS.items())):
        for phase, directory in [
            ("before_31035f1", OUT / "round2_before_refresh"),
            ("after_fresh_osm", ROOT / "data/graphs"),
        ]:
            path = directory / name
            graph = load_graph(path)
            summary, details, raw, missing = measure(graph, nodes, ways, track, polygon)
            results.append(
                dict(phase=phase, graph_sha256=sha(path.read_bytes()), **summary)
            )
            if phase.startswith("before"):
                continue
            write_csv(OUT / f"road_length_{track}.csv", details)
            assert nx.is_strongly_connected(graph)
            assert all(
                buffered.covers(Point(d["x"], d["y"]))
                for _, d in graph.nodes(data=True)
            )
            meta_path = path.with_name(path.name.split(".graphml")[0] + ".meta.json")
            meta = json.loads(meta_path.read_text())
            meta["road_coverage"] = summary
            meta["road_coverage_evidence"] = (
                "docs/routing/evidence/road_length_coverage.csv"
            )
            if summary["coverage_pct"] >= 95 and summary["thanh_da_nodes"] > 0:
                meta.pop("coverage_limitation", None)
            else:
                meta["coverage_limitation"] = (
                    "Fresh district road coverage fails the >=95% / Thanh Da acceptance criteria."
                )
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
            district = transform(PROJECT, polygon)
            ax.add_collection(
                LineCollection(
                    list(lines(raw)),
                    colors="#b5bdc8",
                    linewidths=0.7,
                    label="Eligible raw roads",
                )
            )
            covered = raw.difference(missing)
            ax.add_collection(
                LineCollection(
                    list(lines(covered)),
                    colors="#18728d",
                    linewidths=0.6,
                    label="Graph matched roads",
                )
            )
            ax.add_collection(
                LineCollection(
                    list(lines(missing)),
                    colors="#c73038",
                    linewidths=1.3,
                    label="Uncovered raw roads",
                )
            )
            ax.add_collection(
                LineCollection(
                    list(lines(district.boundary)),
                    colors="#18253a",
                    linewidths=1.4,
                    label="Existing GADM district",
                )
            )
            ax.add_collection(
                LineCollection(
                    list(lines(transform(PROJECT, buffered).boundary)),
                    colors="#8f97a4",
                    linewidths=0.8,
                    linestyles="dashed",
                    label="Existing 400 m acquisition mask",
                )
            )
            ax.add_collection(
                LineCollection(
                    list(
                        lines(
                            transform(PROJECT, THANH_DA.intersection(polygon)).boundary
                        )
                    ),
                    colors="#ce780d",
                    linewidths=1.4,
                    label="Thanh Da check region",
                )
            )
            ax.autoscale()
            ax.set_aspect("equal")
            ax.set_title(
                f"{track}: {summary['nodes']:,} nodes / {summary['edges']:,} edges\n{summary['coverage_pct']:.3f}% physical road coverage; Thanh Da nodes: {summary['thanh_da_nodes']}"
            )
            ax.set_xlabel("Easting (m), WGS84 / UTM 48N")
            ax.set_ylabel("Northing (m)")
            ax.ticklabel_format(style="plain", useOffset=False)
            ax.tick_params(labelsize=8)
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="outside lower center",
        ncol=3,
        fontsize=8,
    )
    fig.suptitle(
        "Fresh OpenStreetMap roads inside the unchanged GADM Binh Thanh polygon\nPhysical lengths exclude the buffer; reverse directed edges counted once",
        fontsize=12,
    )
    fig.savefig(OUT / "graph_extent.png", dpi=170)
    plt.close(fig)
    write_csv(OUT / "road_length_coverage.csv", results)
    print(json.dumps(results, indent=2))
    assert all(
        r["coverage_pct"] >= 95 and r["thanh_da_nodes"] > 0
        for r in results
        if r["phase"] == "after_fresh_osm"
    )


if __name__ == "__main__":
    generate()

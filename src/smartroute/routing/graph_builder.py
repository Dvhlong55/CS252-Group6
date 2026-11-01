"""Bounded OSM acquisition and checksum-validated offline GraphML caches.

The downloader uses OSMnx's internal polygon download/create steps to avoid its
public graph_from_polygon's *additional* automatic 500 m acquisition buffer.
Only the explicitly constructed 400 m pilot buffer is queried. OSM ways may
include external endpoint nodes; these are truncated before simplifying.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
import math
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx
import osmnx as ox
from shapely import wkt
from shapely.geometry import LineString, box

from .config import CONFIG
from .costs import speed_mps
from .search import great_circle_m
from .types import Vehicle, edge_to_string

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE = ROOT / "data/graphs/binh_thanh.graphml.gz"
BBOX = (106.685, 10.785, 106.735, 10.835)  # W,S,E,N degrees; user pilot fallback.
MOTORBIKE_FILTER = '["highway"~"^(trunk|primary|secondary|tertiary|unclassified|residential|living_street|service)(_link)?$"]["area"!="yes"]["access"!~"private|no"]["motor_vehicle"!="no"]'
LOG = logging.getLogger(__name__)


def acquire_area() -> tuple[Any, dict[str, Any]]:
    """Resolve a plausible ~20 km² pilot polygon; buffer it by 400 metres."""
    chosen = box(*BBOX)
    method = "fallback_bbox"
    for query in (
        "Quận Bình Thạnh, Thành phố Hồ Chí Minh, Việt Nam",
        "Binh Thanh District, Ho Chi Minh City",
    ):
        try:
            candidate = ox.geocode_to_gdf(query).geometry.iloc[0]
            projected, _ = ox.projection.project_geometry(candidate)
            centroid = candidate.centroid
            plausible = (
                12 <= projected.area / 1e6 <= 35
                and great_circle_m(centroid.y, centroid.x, 10.81, 106.71) < 2500
            )
            # Do not silently query a renamed city-wide administration boundary.
            if plausible and box(*BBOX).buffer(0.001).covers(candidate):
                chosen, method = candidate, query
                break
            LOG.warning("Rejected implausible/out-of-pilot geocode: %s", query)
        except (
            ValueError,
            TypeError,
            KeyError,
            ox._errors.InsufficientResponseError,
        ) as error:
            LOG.warning("Area lookup failed: %s: %s", query, error)
        except Exception as error:
            # Network errors also permit the next bounded acquisition method.
            LOG.warning("Area service unavailable: %s: %s", query, error)
    projected, crs = ox.projection.project_geometry(chosen)
    area_km2 = projected.area / 1e6
    buffered, _ = ox.projection.project_geometry(
        projected.buffer(float(CONFIG["area_buffer_m"])), crs=crs, to_latlong=True
    )
    return buffered, {
        "area_method": method,
        "area_km2": area_km2,
        "centroid": [chosen.centroid.y, chosen.centroid.x],
        "buffer_m": CONFIG["area_buffer_m"],
        "query_bounds": list(buffered.bounds),
    }


def preprocess(graph: nx.MultiDiGraph) -> nx.MultiDiGraph:
    """Retain largest SCC; enrich directed edges with metres, m/s, seconds."""
    if not graph or graph.number_of_edges() == 0:
        raise ValueError("Empty road graph")
    component = max(
        nx.strongly_connected_components(graph), key=lambda c: (len(c), -min(c))
    )
    result = graph.subgraph(component).copy()
    for _, data in result.nodes(data=True):
        data["signal"] = bool(
            data.get("signal", False) or data.get("highway") == "traffic_signals"
        )
    vmax = 0.0
    for u, v, key, data in result.edges(keys=True, data=True):
        a, b = result.nodes[u], result.nodes[v]
        direct = great_circle_m(a["y"], a["x"], b["y"], b["x"])
        data["length"] = max(float(data.get("length", direct)), direct, 0.01)
        data["highway"] = data.get("highway", "unclassified")
        data["name"] = data.get("name", "Unnamed OSM road")
        data["oneway"] = data.get("oneway", False)
        data["geometry"] = data.get(
            "geometry", LineString([(a["x"], a["y"]), (b["x"], b["y"])])
        )
        data["edge_id"] = edge_to_string((u, v, key))
        widths = data.get("width", [])
        widths = widths if isinstance(widths, list) else [widths]
        parsed_widths = [
            re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(?:m)?\s*", str(w)) for w in widths
        ]
        narrow = any(
            match is not None and float(match[1]) < 2.5 for match in parsed_widths
        )
        access = data.get("motorcar", [])
        access = access if isinstance(access, list) else [access]
        data["car_ok"] = not any(a in ("no", "private") for a in access) and not narrow
        data["signal"] = b["signal"]
        for vehicle in Vehicle:
            speed = speed_mps(data["highway"], vehicle, data.get("maxspeed"))
            data[f"speed_{vehicle.value}_mps"] = speed
            vmax = max(vmax, speed)
        data["speed_base_mps"] = data["speed_SCOOTER_AUTO_mps"]
        data["travel_time_s"] = data["length"] / data["speed_base_mps"]
        data["elevation_status"] = (
            "unavailable"  # No DEM; absence is not zero elevation.
        )
    result.graph["v_max_mps"] = vmax
    result.graph["bbox"] = [
        min(d["x"] for _, d in result.nodes(data=True)),
        min(d["y"] for _, d in result.nodes(data=True)),
        max(d["x"] for _, d in result.nodes(data=True)),
        max(d["y"] for _, d in result.nodes(data=True)),
    ]
    return result


def _meta_path(path: Path) -> Path:
    return path.with_name(path.name.split(".graphml")[0] + ".meta.json")


def save_graph(graph: nx.MultiDiGraph, path: Path, metadata: dict[str, Any]) -> None:
    """Persist GraphML (optionally gzip) and SHA-256 metadata; no network."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = graph.copy()
    for attrs in [
        serialized.graph,
        *(d for _, d in serialized.nodes(data=True)),
        *(d for *_, d in serialized.edges(data=True, keys=True)),
    ]:
        for key, value in list(attrs.items()):
            if hasattr(value, "wkt"):
                attrs[key] = value.wkt
            elif isinstance(value, (list, tuple, dict)):
                attrs[key] = "json:" + json.dumps(value, ensure_ascii=False)
            elif value is None:
                del attrs[key]
    nx.write_graphml(serialized, path, encoding="utf-8")
    meta = {
        **metadata,
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "osmnx_version": ox.__version__,
        "nodes": len(graph),
        "edges": graph.number_of_edges(),
        "bbox": graph.graph["bbox"],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "attribution": "© OpenStreetMap contributors, ODbL 1.0",
        "schema_version": 1,
    }
    _meta_path(path).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")


def _read_graphml_stream(path: Path) -> nx.MultiDiGraph:
    """Read typed GraphML incrementally; avoid a second full XML graph in RAM."""
    graph: nx.MultiDiGraph = nx.MultiDiGraph()
    keys: dict[str, tuple[str, str]] = {}
    stack: list[ET.Element] = []
    namespace = "{http://graphml.graphdrawing.org/xmlns}"

    def attributes(element: ET.Element) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for item in element.findall(namespace + "data"):
            name, kind = keys[item.attrib["key"]]
            raw = item.text or ""
            if kind in ("long", "int"):
                value: Any = int(raw)
            elif kind in ("float", "double"):
                value = float(raw)
            elif kind == "boolean":
                value = raw.lower() in ("true", "1")
            else:
                value = raw
            values[name] = value
        return values

    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        for event, element in ET.iterparse(stream, events=("start", "end")):
            tag = element.tag.removeprefix(namespace)
            if event == "start":
                stack.append(element)
                if tag == "graph" and element.attrib.get("edgedefault") != "directed":
                    raise ValueError("Expected directed multigraph")
                continue
            if tag == "key":
                keys[element.attrib["id"]] = (
                    element.attrib["attr.name"],
                    element.attrib["attr.type"],
                )
            elif tag == "node":
                graph.add_node(int(element.attrib["id"]), **attributes(element))
                stack[-2].remove(element)
                element.clear()
            elif tag == "edge":
                graph.add_edge(
                    int(element.attrib["source"]),
                    int(element.attrib["target"]),
                    key=int(element.attrib.get("id", "0")),
                    **attributes(element),
                )
                stack[-2].remove(element)
                element.clear()
            elif tag == "graph":
                graph.graph.update(attributes(element))
            stack.pop()
    return graph


def load_graph(path: Path | str = DEFAULT_CACHE) -> nx.MultiDiGraph:
    """Load and validate committed cache entirely offline (metres/m/s/seconds)."""
    path = Path(path)
    meta = json.loads(_meta_path(path).read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError("Graph checksum mismatch")
    graph = _read_graphml_stream(path)
    if not isinstance(graph, nx.MultiDiGraph):
        raise ValueError("Expected directed multigraph")
    for attrs in [
        graph.graph,
        *(d for _, d in graph.nodes(data=True)),
        *(d for *_, d in graph.edges(data=True, keys=True)),
    ]:
        for key, value in list(attrs.items()):
            if isinstance(value, str) and value.startswith("json:"):
                attrs[key] = json.loads(value[5:])
        if "geometry" in attrs:
            attrs["geometry"] = wkt.loads(attrs["geometry"])
    if (
        meta["schema_version"] != 1
        or len(graph) != meta["nodes"]
        or graph.number_of_edges() != meta["edges"]
        or graph.graph["bbox"] != meta["bbox"]
    ):
        raise ValueError("Graph metadata mismatch")
    vmax = graph.graph["v_max_mps"]
    if not math.isfinite(vmax) or vmax <= 0:
        raise ValueError("Invalid graph speed attributes")
    for u, v, k, d in graph.edges(keys=True, data=True):
        if (
            d["edge_id"] != edge_to_string((u, v, k))
            or any(
                not math.isfinite(d[key]) or d[key] <= 0
                for key in ("length", "travel_time_s", "speed_base_mps")
            )
            or d["speed_base_mps"] > vmax
            or any(
                not math.isfinite(d[f"speed_{vehicle.value}_mps"])
                or not 0 < d[f"speed_{vehicle.value}_mps"] <= vmax
                for vehicle in Vehicle
            )
        ):
            raise ValueError("Invalid graph edge attributes")
    return graph


def build_graph(path: Path = DEFAULT_CACHE, *, track: str = "G-B") -> nx.MultiDiGraph:
    """Download only the explicit pilot polygon, preprocess, cache and log counts."""
    if track not in {"G-A", "G-B"}:
        raise ValueError("Expected graph track G-A or G-B")
    ox.settings.requests_timeout = 45
    ox.settings.use_cache = True
    ox.settings.cache_folder = ROOT / ".cache/osmnx"
    ox.settings.useful_tags_way = sorted(
        set(
            ox.settings.useful_tags_way
            + ["motorcar", "motorcycle", "motor_vehicle", "width", "access"]
        )
    )
    polygon, meta = acquire_area()
    responses = ox._overpass._download_overpass_network(
        polygon, "drive", MOTORBIKE_FILTER if track == "G-B" else None
    )
    graph = ox.graph._create_graph(responses, bidirectional=False)
    graph = ox.truncate.truncate_graph_polygon(graph, polygon, truncate_by_edge=False)
    graph = ox.simplification.simplify_graph(graph, node_attrs_include=["highway"])
    graph = preprocess(graph)
    save_graph(
        graph,
        path,
        {
            **meta,
            "track": track,
            "maxspeed_missing_edges": sum(
                "maxspeed" not in d for *_, d in graph.edges(keys=True, data=True)
            ),
        },
    )
    LOG.info(
        "%s: %d nodes, %d edges -> %s", track, len(graph), graph.number_of_edges(), path
    )
    return graph


def extract_fixture(graph: nx.MultiDiGraph, path: Path) -> nx.MultiDiGraph:
    """Extract 150–400 connected real OSM nodes near Hàng Xanh, no synthesis."""
    signals = [n for n, d in graph.nodes(data=True) if d["signal"]]
    center = min(
        signals,
        key=lambda n: (
            great_circle_m(graph.nodes[n]["y"], graph.nodes[n]["x"], 10.8016, 106.7110),
            n,
        ),
    )
    lat, lon = graph.nodes[center]["y"], graph.nodes[center]["x"]
    ordered = sorted(
        graph,
        key=lambda n: (
            great_circle_m(graph.nodes[n]["y"], graph.nodes[n]["x"], lat, lon),
            n,
        ),
    )
    for count in range(200, 1201, 50):
        subset = graph.subgraph(ordered[:count]).copy()
        subset = preprocess(subset)
        if 150 <= len(subset) <= 400 and any(
            d["signal"] for _, d in subset.nodes(data=True)
        ):
            save_graph(
                subset,
                path,
                {
                    "area_method": "real OSM subset near Hang Xanh",
                    "source_sha256": hashlib.sha256(
                        DEFAULT_CACHE.read_bytes()
                    ).hexdigest(),
                },
            )
            return subset
    raise ValueError("Could not extract fixture of required size with a signal")


def main() -> None:
    """Build CLI, explicitly network-enabled only with --build."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--track", choices=["G-A", "G-B"], default="G-B")
    parser.add_argument("--output", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--fixture", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.build:
        graph = build_graph(args.output, track=args.track)
        if args.fixture:
            extract_fixture(
                graph, ROOT / "tests/routing/fixtures/binh_thanh_small.graphml"
            )
    else:
        graph = load_graph(args.output)
    print(f"nodes={len(graph)} edges={graph.number_of_edges()}")


if __name__ == "__main__":
    main()

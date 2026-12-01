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
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx
import osmnx as ox
from shapely import from_wkt
from shapely.geometry import LineString

from .areas import get_area
from .costs import speed_mps
from .search import great_circle_m
from .types import Vehicle, edge_to_string

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE = ROOT / "data/graphs/binh_thanh.graphml.gz"
BBOX = (106.685, 10.785, 106.735, 10.835)  # W,S,E,N degrees; user pilot fallback.
MOTORBIKE_FILTER = '["highway"~"^(trunk|primary|secondary|tertiary|unclassified|residential|living_street|service)(_link)?$"]["area"!="yes"]["access"!~"private|no"]["motor_vehicle"!="no"]'
LOG = logging.getLogger(__name__)


def acquire_area(area: str = "binh_thanh") -> tuple[Any, dict[str, Any]]:
    """Load the authoritative, committed polygon and acquisition mask of an area."""
    from .boundary import load_boundary

    _, buffered, metadata = load_boundary(area=area)
    return buffered, metadata


def default_output(area: str = "binh_thanh", track: str = "G-B") -> Path:
    """Committed cache path of an area's motorbike (G-B) or drive (G-A) graph."""
    return get_area(area).graph_path("motorbike" if track == "G-B" else "drive")


def _configure_overpass(area: str) -> None:
    """City-scale downloads: split the polygon and use a reachable mirror."""
    url = os.environ.get("SMARTROUTE_OVERPASS_URL")
    if url:
        ox.settings.overpass_url = url.rstrip("/")
    if area != "binh_thanh":
        ox.settings.requests_timeout = 300
        # Some mirrors answer queries but not /api/status; skip the slot probe.
        ox.settings.overpass_rate_limit = False
        # ~50 km² sub-queries keep each Overpass answer small enough for public mirrors.
        ox.settings.max_query_area_size = 50_000_000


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
        # End events suffice: discard each node/edge's attributes immediately.
        # Only empty element shells remain until </graph>, avoiding the start
        # event/parent-stack work for every GraphML data field.
        for _, element in ET.iterparse(stream, events=("end",)):
            tag = element.tag
            if tag == namespace + "key":
                keys[element.attrib["id"]] = (
                    element.attrib["attr.name"],
                    element.attrib["attr.type"],
                )
                element.clear()
            elif tag == namespace + "node":
                graph.add_node(int(element.attrib["id"]), **attributes(element))
                element.clear()
            elif tag == namespace + "edge":
                graph.add_edge(
                    int(element.attrib["source"]),
                    int(element.attrib["target"]),
                    key=int(element.attrib.get("id", "0")),
                    **attributes(element),
                )
                element.clear()
            elif tag == namespace + "graph":
                if element.attrib.get("edgedefault") != "directed":
                    raise ValueError("Expected directed multigraph")
                graph.graph.update(attributes(element))
                element.clear()
    return graph


def load_graph(path: Path | str = DEFAULT_CACHE) -> nx.MultiDiGraph:
    """Load and validate committed cache entirely offline (metres/m/s/seconds)."""
    path = Path(path)
    meta = json.loads(_meta_path(path).read_text())
    raw_bytes = path.read_bytes()
    if hashlib.sha256(raw_bytes).hexdigest() != meta["sha256"]:
        if path.suffix == ".gz" or hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest() != meta["sha256"]:
            raise ValueError("Graph checksum mismatch")
    graph = _read_graphml_stream(path)
    if not isinstance(graph, nx.MultiDiGraph):
        raise ValueError("Expected directed multigraph")
    geometry_attrs = []
    for attrs in [
        graph.graph,
        *(d for _, d in graph.nodes(data=True)),
        *(d for *_, d in graph.edges(data=True, keys=True)),
    ]:
        for key, value in list(attrs.items()):
            if isinstance(value, str) and value.startswith("json:"):
                attrs[key] = json.loads(value[5:])
        if "geometry" in attrs:
            geometry_attrs.append(attrs)
    # Shapely's array API avoids a Python wrapper call per edge, still raising
    # on invalid WKT (the default) and preserving the stored edge geometry.
    for attrs, geometry in zip(
        geometry_attrs, from_wkt([a["geometry"] for a in geometry_attrs])
    ):
        attrs["geometry"] = geometry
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


def build_graph(
    path: Path = DEFAULT_CACHE,
    *,
    track: str = "G-B",
    response_path: Path | None = None,
    area: str = "binh_thanh",
    save_response: Path | None = None,
) -> nx.MultiDiGraph:
    """Download only the explicit area polygon, preprocess, cache and log counts.

    ``save_response`` stores the merged raw Overpass elements (gzip JSON) so a
    city build can be replayed offline with ``response_path``.
    """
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
    _configure_overpass(area)
    # Keep the zero-argument call for the pilot (tests monkeypatch acquire_area()).
    polygon, meta = acquire_area() if area == "binh_thanh" else acquire_area(area)
    if response_path is None:
        started = datetime.now(timezone.utc).isoformat()
        responses = ox._overpass._download_overpass_network(
            polygon, "drive", MOTORBIKE_FILTER if track == "G-B" else None
        )
        if save_response is not None:
            responses = _record_responses(list(responses), save_response, meta)
            meta["download_started_at_utc"] = started
            meta["download_finished_at_utc"] = datetime.now(timezone.utc).isoformat()
            meta["network_source"] = f"Overpass API {ox.settings.overpass_url}"
            meta["eligibility_filter"] = MOTORBIKE_FILTER if track == "G-B" else "osmnx drive"
    else:
        raw = response_path.read_bytes()
        opened = gzip.decompress(raw) if response_path.suffix == ".gz" else raw
        payload = json.loads(opened)
        responses = iter([payload])
        meta["network_source"] = "cached raw OSM response"
        meta["network_source_sha256"] = hashlib.sha256(raw).hexdigest()
        if "extract" in payload:  # written by pbf_extract (Geofabrik PBF cut)
            meta["network_source"] = "OSM PBF extract cut by smartroute.routing.pbf_extract"
            meta["pbf_extract"] = payload["extract"]
        if area == "binh_thanh":
            meta["coverage_limitation"] = (
                "Cached response footprint may omit far-east Thanh Da; full refresh blocked by Overpass services."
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


def _record_responses(
    responses: list[dict[str, Any]], path: Path, meta: dict[str, Any]
) -> list[dict[str, Any]]:
    """Merge Overpass answers into one replayable gzip JSON; record provenance."""
    seen: set[tuple[str, int]] = set()
    elements = []
    for response in responses:
        for element in response.get("elements", []):
            key = (element["type"], element["id"])
            if key not in seen:
                seen.add(key)
                elements.append(element)
    bases = sorted(
        {r.get("osm3s", {}).get("timestamp_osm_base", "") for r in responses} - {""}
    )
    merged = {"elements": elements, "osm_base": bases}
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = gzip.compress(json.dumps(merged).encode(), mtime=0)
    path.write_bytes(payload)
    meta["network_source_sha256"] = hashlib.sha256(payload).hexdigest()
    meta["osm_timestamp_base"] = bases
    meta["overpass_subqueries"] = len(responses)
    return [merged]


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
    parser.add_argument("--area", default="binh_thanh")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--save-osm-response", type=Path)
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--refresh-boundary", action="store_true")
    parser.add_argument("--refresh-origins", action="store_true")
    parser.add_argument("--from-osm-response", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    args.output = args.output or default_output(args.area, args.track)
    if args.refresh_boundary:
        import runpy
        import sys

        sys.argv = ["acquire_boundary.py", "--area", args.area]
        runpy.run_path(
            str(ROOT / "benchmarks/routing/acquire_boundary.py"), run_name="__main__"
        )
    if args.refresh_origins:
        import runpy

        runpy.run_path(
            str(ROOT / "benchmarks/routing/acquire_origins.py"), run_name="__main__"
        )
    if args.build:
        graph = build_graph(
            args.output,
            track=args.track,
            response_path=args.from_osm_response,
            area=args.area,
            save_response=args.save_osm_response,
        )
        if args.fixture:
            extract_fixture(
                graph, ROOT / "tests/routing/fixtures/binh_thanh_small.graphml"
            )
    else:
        graph = load_graph(args.output)
    print(f"nodes={len(graph)} edges={graph.number_of_edges()}")


if __name__ == "__main__":
    main()

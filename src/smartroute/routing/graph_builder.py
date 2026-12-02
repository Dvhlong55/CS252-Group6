"""Bounded OSM acquisition and checksum-validated offline GraphML caches.

The downloader uses OSMnx's internal polygon download/create steps to avoid its
public graph_from_polygon's *additional* automatic 500 m acquisition buffer.
Only the explicitly constructed 400 m pilot buffer is queried. OSM ways may
include external endpoint nodes; these are truncated before simplifying.
"""

from __future__ import annotations

import argparse
import gc
import gzip
import hashlib
import json
import logging
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any

import networkx as nx
import osmnx as ox
from shapely import from_wkt
from shapely.geometry import LineString

from .areas import get_area
from .costs import speed_mps
from .search import great_circle_m
from .types import Vehicle, edge_from_string, edge_to_string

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


_SETTINGS_LOCK = RLock()


@contextmanager
def _build_settings(area: str, *, live: bool) -> Iterator[None]:
    """Scope OSMnx's process-wide switches to this build, including failures."""
    with _SETTINGS_LOCK:
        updates: dict[str, Any] = {
            "useful_tags_way": sorted(
                set(ox.settings.useful_tags_way)
                | {
                    "motorcar",
                    "motorcycle",
                    "motor_vehicle",
                    "width",
                    "access",
                    "layer",
                }
            ),
        }
        if live:
            updates.update(
                requests_timeout=45, use_cache=True, cache_folder=ROOT / ".cache/osmnx"
            )
            url = os.environ.get("SMARTROUTE_OVERPASS_URL")
            if url:
                updates["overpass_url"] = url.rstrip("/")
            if area != "binh_thanh":
                updates.update(
                    requests_timeout=300,
                    overpass_rate_limit=False,
                    max_query_area_size=50_000_000,
                )
        original = {k: getattr(ox.settings, k) for k in updates}
        try:
            for key, value in updates.items():
                setattr(ox.settings, key, value)
            yield
        finally:
            for key, value in original.items():
                setattr(ox.settings, key, value)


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


_INTERN_STR_ATTRS = frozenset({
    "highway", "name", "oneway", "access", "bridge", "tunnel", "layer",
    "elevation_status", "motor_vehicle", "motorcar", "motorcycle",
    "service", "maxspeed", "width", "junction", "landuse", "lanes", "ref",
})


def _read_graphml_stream(path: Path) -> nx.MultiDiGraph:
    """Read typed GraphML incrementally; release XML shells and batch WKT decoding."""
    graph: nx.MultiDiGraph = nx.MultiDiGraph()
    keys: dict[str, tuple[str, str]] = {}
    namespace = "{http://graphml.graphdrawing.org/xmlns}"
    data_tag = namespace + "data"
    key_tag = namespace + "key"
    node_tag = namespace + "node"
    edge_tag = namespace + "edge"
    graph_tag = namespace + "graph"
    graph_el: ET.Element | None = None
    pending_geom_attrs: list[dict[str, Any]] = []
    pending_geom_wkts: list[str] = []

    def _flush_geometries() -> None:
        if not pending_geom_wkts:
            return
        for attrs, geom in zip(pending_geom_attrs, from_wkt(pending_geom_wkts)):
            attrs["geometry"] = geom
        pending_geom_attrs.clear()
        pending_geom_wkts.clear()

    def attributes(element: ET.Element) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for item in element.findall(data_tag):
            name, kind = keys[item.attrib["key"]]
            raw = item.text or ""
            if kind in ("long", "int"):
                value: Any = int(raw)
            elif kind in ("float", "double"):
                value = float(raw)
            elif kind == "boolean":
                value = raw.lower() in ("true", "1")
            else:
                if raw.startswith("json:"):
                    value = json.loads(raw[5:])
                elif name in _INTERN_STR_ATTRS:
                    value = sys.intern(raw)
                else:
                    value = raw
            values[name] = value
        return values

    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        for event, element in ET.iterparse(stream, events=("start", "end")):
            tag = element.tag
            if event == "start":
                if tag == graph_tag:
                    if element.attrib.get("edgedefault") != "directed":
                        raise ValueError("Expected directed multigraph")
                    graph_el = element
                continue
            if tag == key_tag:
                keys[element.attrib["id"]] = (
                    sys.intern(element.attrib["attr.name"]),
                    sys.intern(element.attrib["attr.type"]),
                )
                element.clear()
            elif tag == node_tag:
                graph.add_node(int(element.attrib["id"]), **attributes(element))
                element.clear()
                if graph_el is not None and len(graph_el) and graph_el[-1] is element:
                    del graph_el[-1]
            elif tag == edge_tag:
                attrs = attributes(element)
                wkt = attrs.get("geometry")
                graph.add_edge(
                    int(element.attrib["source"]),
                    int(element.attrib["target"]),
                    key=int(element.attrib.get("id", "0")),
                    **attrs,
                )
                if isinstance(wkt, str):
                    u = int(element.attrib["source"])
                    v = int(element.attrib["target"])
                    k = int(element.attrib.get("id", "0"))
                    pending_geom_attrs.append(graph.edges[u, v, k])
                    pending_geom_wkts.append(wkt)
                    if len(pending_geom_wkts) >= 4096:
                        _flush_geometries()
                element.clear()
                if graph_el is not None and len(graph_el) and graph_el[-1] is element:
                    del graph_el[-1]
            elif tag == graph_tag:
                graph.graph.update(attributes(element))
                element.clear()
    _flush_geometries()
    return graph


def _sha256_file(path: Path, *, normalize_crlf: bool = False) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk.replace(b"\r\n", b"\n") if normalize_crlf else chunk)
    return h.hexdigest()


def load_graph(path: Path | str = DEFAULT_CACHE) -> nx.MultiDiGraph:
    """Load and validate committed cache entirely offline (metres/m/s/seconds)."""
    path = Path(path)
    meta = json.loads(_meta_path(path).read_text())
    if _sha256_file(path) != meta["sha256"]:
        if path.suffix == ".gz" or _sha256_file(path, normalize_crlf=True) != meta["sha256"]:
            raise ValueError("Graph checksum mismatch")
    graph = _read_graphml_stream(path)
    if not isinstance(graph, nx.MultiDiGraph):
        raise ValueError("Expected directed multigraph")
    from smartroute.underpass.layers import CONFIG_NAME, layer_overrides

    layers = layer_overrides(path, meta["sha256"])
    if layers:
        for edge_id, layer in layers.items():
            u, v, k = edge_from_string(edge_id)
            graph.edges[u, v, k].setdefault("layer", layer)
        graph.graph["underpass_layer_source"] = CONFIG_NAME
    gc.collect()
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
    if "area_id" in meta:
        graph.graph["area_id"] = meta["area_id"]
    return graph


def _complete_response(payload: dict[str, Any]) -> dict[str, Any]:
    # Overpass can return HTTP 200 with partial elements AND a runtime error.
    remark = str(payload.get("remark", "")).lower()
    if any(message in remark for message in ("error", "timed out", "out of memory")):
        raise ValueError("Incomplete Overpass response: " + str(payload["remark"]))
    return payload


_CAPTURE_FIELDS = (
    "network_source",
    "eligibility_filter",
    "osm_timestamp_base",
    "overpass_subqueries",
    "download_started_at_utc",
    "download_finished_at_utc",
)


def _read_response(
    path: Path, area: str, track: str, meta: dict[str, Any]
) -> dict[str, Any]:
    raw = path.read_bytes()
    payload: dict[str, Any] = _complete_response(
        json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)
    )
    meta.update(
        network_source="cached raw OSM response",
        network_source_sha256=hashlib.sha256(raw).hexdigest(),
    )
    for key in ("extract", "acquisition"):
        if key in payload:
            identity = payload[key]
            if identity.get("area_id") != area or identity.get("track") != track:
                raise ValueError(
                    f"Saved {key} area/track does not match {area}/{track}"
                )
    if "extract" in payload:
        meta["network_source"] = "OSM PBF extract cut by smartroute.routing.pbf_extract"
        meta["pbf_extract"] = payload["extract"]
    elif "acquisition" in payload:
        saved = payload["acquisition"]
        meta.update({k: saved[k] for k in _CAPTURE_FIELDS if k in saved})
    else:
        # Legacy Overpass or map-API capture without a declared area or filter.
        meta["coverage_limitation"] = (
            "Source response has no area or track declaration; footprint and filter are unverified."
        )
        if "osm_base" in payload:
            meta["osm_timestamp_base"] = payload["osm_base"]
    return payload


def build_graph(
    path: Path | None = None,
    *,
    track: str = "G-B",
    response_path: Path | None = None,
    area: str = "binh_thanh",
    save_response: Path | None = None,
) -> nx.MultiDiGraph:
    """Build one area and track from its polygon or an explicitly supplied capture."""
    if track not in {"G-A", "G-B"}:
        raise ValueError("Expected graph track G-A or G-B")
    area = get_area(area).area_id
    path = path or default_output(area, track)
    polygon, meta = acquire_area() if area == "binh_thanh" else acquire_area(area)
    meta.update(
        area_id=area,
        track=track,
        eligibility_filter=(
            MOTORBIKE_FILTER
            if track == "G-B"
            else ox._overpass._get_network_filter("drive")
        ),
    )
    with _build_settings(area, live=response_path is None):
        responses: Iterable[dict[str, Any]]
        if response_path is None:
            meta["download_started_at_utc"] = datetime.now(timezone.utc).isoformat()
            meta["network_source"] = f"Overpass API {ox.settings.overpass_url}"
            downloaded = ox._overpass._download_overpass_network(
                polygon, "drive", MOTORBIKE_FILTER if track == "G-B" else None
            )
            responses = map(_complete_response, downloaded)
            if save_response is not None:
                pages = list(responses)
                meta["download_finished_at_utc"] = datetime.now(
                    timezone.utc
                ).isoformat()
                responses = [_record_responses(pages, save_response, meta)]
        else:
            responses = [_read_response(response_path, area, track, meta)]
        graph = ox.graph._create_graph(responses, bidirectional=False)
        if response_path is None and save_response is None:
            meta["download_finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    graph = ox.truncate.truncate_graph_polygon(graph, polygon, truncate_by_edge=False)
    graph = ox.simplification.simplify_graph(graph, node_attrs_include=["highway"])
    graph = preprocess(graph)
    save_graph(
        graph,
        path,
        {
            **meta,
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
) -> dict[str, Any]:
    """Preserve scope and acquisition times both in the capture and its graph."""
    seen: set[tuple[str, int]] = set()
    elements = []
    for response in responses:
        for element in response["elements"]:
            key = (element["type"], element["id"])
            if key not in seen:
                seen.add(key)
                elements.append(element)
    bases = sorted(
        {r.get("osm3s", {}).get("timestamp_osm_base", "") for r in responses} - {""}
    )
    meta.update(osm_timestamp_base=bases, overpass_subqueries=len(responses))
    acquisition = {k: meta[k] for k in ("area_id", "track", *_CAPTURE_FIELDS)}
    merged = {"elements": elements, "osm_base": bases, "acquisition": acquisition}
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = gzip.compress(json.dumps(merged).encode(), mtime=0)
    path.write_bytes(payload)
    meta["network_source_sha256"] = hashlib.sha256(payload).hexdigest()
    return merged


def extract_fixture(
    graph: nx.MultiDiGraph, path: Path, *, source_path: Path = DEFAULT_CACHE
) -> nx.MultiDiGraph:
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
                        source_path.read_bytes()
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
    if args.fixture and (args.area != "binh_thanh" or args.track != "G-B"):
        parser.error("--fixture requires the binh_thanh G-B graph")
    if args.refresh_origins and args.area != "binh_thanh":
        parser.error("--refresh-origins is available only for binh_thanh")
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
                graph,
                ROOT / "tests/routing/fixtures/binh_thanh_small.graphml",
                source_path=args.output,
            )
    else:
        graph = load_graph(args.output)
    print(f"nodes={len(graph)} edges={graph.number_of_edges()}")


if __name__ == "__main__":
    main()

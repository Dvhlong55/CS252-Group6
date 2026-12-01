"""Offline underpass extraction from OSM tags stored in the project's graph files.

Reads the GraphML with networkx directly (osmnx.load_graphml fails on these files).
Node ids are strings in the raw file; they are converted to int so the edge ids
match the routing package's (u, v, key) tuples.
"""

from __future__ import annotations

import gzip
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import networkx as nx

from .layers import layer_overrides

ROOT = Path(__file__).resolve().parents[3]
# Pilot files (kept for the L06 Binh Thanh evidence); graph_files(area) for others.
GRAPH_FILES = {
    "motorbike": ROOT / "data/graphs/binh_thanh.graphml.gz",
    "drive": ROOT / "data/graphs/binh_thanh_drive.graphml.gz",
}


# Mirrors smartroute.routing.areas; this package must not import routing modules.
AREA_GRAPH_FILES = {
    "binh_thanh": GRAPH_FILES,
    "hcmc": {
        "motorbike": ROOT / "data/graphs/hcmc.graphml.gz",
        "drive": ROOT / "data/graphs/hcmc_drive.graphml.gz",
    },
}


def graph_files(area: str = "binh_thanh") -> dict[str, Path]:
    """motorbike/drive GraphML paths of a routing area."""
    if area not in AREA_GRAPH_FILES:
        raise ValueError(f"area must be one of {sorted(AREA_GRAPH_FILES)}")
    return AREA_GRAPH_FILES[area]


PLACEHOLDER_NAME = "Unnamed OSM road"  # inserted by the project's graph builder
_FALSY = {"", "no", "none", "false", "0", "nan"}


def decode(value: Any) -> Any:
    """Decode the project's 'json:[...]' serialisation; pass other values through."""
    if isinstance(value, str) and value.startswith("json:"):
        try:
            return json.loads(value[5:])
        except ValueError:
            return value
    return value


def osm_ids(value: Any) -> list[int]:
    """Normalise an osmid attribute (int, list, 'json:[..]', '123') to a list of ints."""
    value = decode(value)
    items = value if isinstance(value, (list, tuple)) else [value]
    ids = []
    for item in items:
        try:
            ids.append(int(item))
        except (TypeError, ValueError):
            continue
    return ids


def clean_name(value: Any) -> str | None:
    """First real name; None for missing or the builder's placeholder."""
    value = decode(value)
    names = value if isinstance(value, (list, tuple)) else [value]
    for name in names:
        if isinstance(name, str) and name.strip() and name != PLACEHOLDER_NAME:
            return name.strip()
    return None


def tunnel_kind(data: dict[str, Any]) -> str | None:
    """'tunnel' / 'building_passage' / 'culvert' / 'layer<0', else None."""
    tunnel = decode(data.get("tunnel"))
    values = tunnel if isinstance(tunnel, (list, tuple)) else [tunnel]
    excluded_seen: str | None = None
    for item in values:
        text = str(item).strip().lower() if item is not None else ""
        if text in ("building_passage", "culvert"):
            if excluded_seen is None:
                excluded_seen = text
            continue
        if text not in _FALSY:
            return "tunnel"
    layer = decode(data.get("layer"))
    layers = layer if isinstance(layer, (list, tuple)) else [layer]
    for x in layers:
        if isinstance(x, bool) or x is None:
            continue
        try:
            if float(str(x).strip()) < 0.0:
                return "layer<0"
        except (ValueError, TypeError):
            continue
    return excluded_seen


def wkt_coords(wkt: Any) -> list[tuple[float, float]]:
    """(lat, lon) pairs of a WKT LINESTRING; [] if unparsable."""
    if not isinstance(wkt, str):
        return []
    pairs = re.findall(r"(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s+(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)", wkt)
    return [(float(y), float(x)) for x, y in pairs]


def edge_coords(graph: nx.MultiDiGraph, u: Any, v: Any, data: dict[str, Any]):
    geometry = data.get("geometry")
    if hasattr(geometry, "coords"):  # shapely, as returned by routing's load_graph
        coords = [(y, x) for x, y in geometry.coords]
    else:
        coords = wkt_coords(geometry)
    if len(coords) >= 2:
        return coords
    return [(float(graph.nodes[n]["y"]), float(graph.nodes[n]["x"])) for n in (u, v)]


def extract_from_graph(graph: nx.MultiDiGraph) -> list[dict[str, Any]]:
    """One record per tunnel/layer<0 edge (directed edges kept: routes use edge ids).

    Record: edge (u,v,key), edge_id 'u:v:k', osm_ids, name (None if unnamed), kind,
    highway, length_m, tags {tunnel, layer, bridge}, geometry [(lat, lon), ...].
    """
    records = []
    for u, v, key, data in graph.edges(keys=True, data=True):
        kind = tunnel_kind(data)
        # QĐ12: tunnel or layer<0 only; building_passage / culvert are not road underpasses.
        if kind is None or kind in ("building_passage", "culvert"):
            continue
        records.append(
            {
                "edge": (int(u), int(v), int(key)),
                "edge_id": f"{int(u)}:{int(v)}:{int(key)}",
                "osm_ids": osm_ids(data.get("osmid")),
                "name": clean_name(data.get("name")),
                "kind": kind,
                "highway": str(decode(data.get("highway"))),
                "length_m": float(data.get("length", 0.0)),
                "tags": {k: decode(data.get(k)) for k in ("tunnel", "layer", "bridge")},
                "geometry": edge_coords(graph, u, v, data),
            }
        )
    return records


def read_graph(path: Path | str) -> nx.MultiDiGraph:
    """Raw GraphML read (gzip), nodes relabelled to int."""
    with gzip.open(path) as stream:
        graph = nx.read_graphml(stream)
    return nx.relabel_nodes(graph, int)


def _read_underpass_graph(path: Path) -> nx.MultiDiGraph:
    """Stream the GraphML and materialize just the underpass edges and endpoints."""
    namespace = "{http://graphml.graphdrawing.org/xmlns}"
    keys: dict[str, str] = {}
    positions: dict[int, tuple[float, float]] = {}
    subset: nx.MultiDiGraph = nx.MultiDiGraph()
    layers = layer_overrides(path)
    with gzip.open(path, "rb") as stream:
        for _, element in ET.iterparse(stream, events=("end",)):
            if element.tag == namespace + "key":
                keys[element.attrib["id"]] = element.attrib["attr.name"]
            elif element.tag == namespace + "node":
                node = {keys[d.attrib["key"]]: d.text for d in element}
                positions[int(element.attrib["id"])] = (float(node["x"]), float(node["y"]))
            elif element.tag == namespace + "edge":
                attrs = {keys[d.attrib["key"]]: d.text for d in element if d.text is not None and d.text != ""}
                u, v = int(element.attrib["source"]), int(element.attrib["target"])
                key = int(element.attrib.get("id", "0"))
                if layers and (layer := layers.get(f"{u}:{v}:{key}")) is not None:
                    attrs.setdefault("layer", layer)
                if tunnel_kind(attrs) not in {None, "building_passage", "culvert"}:
                    subset.add_edge(u, v, key=key, **attrs)
            else:
                continue
            element.clear()
    for n in subset:
        subset.nodes[n]["x"], subset.nodes[n]["y"] = positions[n]
    return subset


def load_underpass_edges(
    which: str = "motorbike", area: str = "binh_thanh"
) -> list[dict[str, Any]]:
    """Underpass edges of an area's 'motorbike' or 'drive' graph (offline)."""
    files = graph_files(area)
    if which not in files:
        raise ValueError(f"graph must be one of {sorted(files)}")
    return extract_from_graph(_read_underpass_graph(files[which]))


def unique_underpasses(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Dedupe edge records by OSM way id set (reverse edges / loops collapse)."""
    seen: dict[tuple[int, ...], dict[str, Any]] = {}
    for rec in records:
        key = tuple(sorted(rec["osm_ids"])) or (hash(rec["edge_id"]),)
        if key not in seen:
            seen[key] = {**rec, "edge_ids": [rec["edge_id"]]}
        else:
            seen[key]["edge_ids"].append(rec["edge_id"])
    return list(seen.values())

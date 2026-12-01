"""Cut an area's road network out of an OSM PBF extract, without osmium.

Public Overpass mirrors cannot serve a ~500 km² city reliably (timeouts, 429),
so the city graph can instead be built from a Geofabrik country extract. This
module reads the PBF wire format directly (zlib blobs, dense nodes, ways),
applies the same tag filters as the Overpass queries of ``graph_builder``
(G-B motorbike filter / G-A OSMnx ``drive`` filter) and writes an
Overpass-shaped ``{"elements": [...]}`` gzip JSON. ``build_graph`` replays that
file through the unchanged OSMnx create → truncate → simplify → preprocess
path (``--from-osm-response``).

Selection mirrors ``way(poly:...); >;``: a way is kept when one of its nodes
lies in the acquisition polygon, with all of its nodes inside a margin box
(nodes beyond it are truncated by the polygon step anyway; a way leaving the
margin is cut to its longest contiguous in-margin run that touches the polygon).

Run:  PYTHONPATH=src python -m smartroute.routing.pbf_extract \\
          --pbf vietnam-latest.osm.pbf --area hcmc --track G-B --output out.json.gz
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import struct
import zlib
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import shapely

from .boundary import load_boundary

# G-B: same expression as graph_builder.MOTORBIKE_FILTER, evaluated in Python.
_GB_HIGHWAY = re.compile(
    r"^(trunk|primary|secondary|tertiary|unclassified|residential|living_street|service)(_link)?$"
)
# G-A: OSMnx 2.1.1 network_type="drive" filter (Overpass `!~` is an unanchored match).
_GA_HIGHWAY_EXCLUDE = re.compile(
    "abandoned|bridleway|bus_guideway|construction|corridor|cycleway|elevator|"
    "escalator|footway|no|path|pedestrian|planned|platform|proposed|raceway|razed|"
    "rest_area|service|services|steps|track"
)
_GA_SERVICE_EXCLUDE = re.compile(
    "alley|driveway|emergency_access|parking|parking_aisle|private"
)


def way_selected(tags: dict[str, str], track: str) -> bool:
    """Python form of the Overpass tag filter for track G-B or G-A."""
    highway = tags.get("highway")
    if highway is None:
        return False
    if track == "G-B":
        return (
            bool(_GB_HIGHWAY.search(highway))
            and tags.get("area") != "yes"
            and not re.search("private|no", tags.get("access", "\0"))
            and tags.get("motor_vehicle") != "no"
        )
    if track == "G-A":
        return (
            not re.search("yes", tags.get("area", "\0"))
            and not re.search("private", tags.get("access", "\0"))
            and not _GA_HIGHWAY_EXCLUDE.search(highway)
            and not re.search("no", tags.get("motor_vehicle", "\0"))
            and not re.search("no", tags.get("motorcar", "\0"))
            and not _GA_SERVICE_EXCLUDE.search(tags.get("service", "\0"))
        )
    raise ValueError("Expected graph track G-A or G-B")


# --- protobuf wire format -------------------------------------------------------


def _varint(buf: bytes, pos: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        byte = buf[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if byte < 0x80:
            return result, pos
        shift += 7


def _fields(buf: bytes) -> Iterator[tuple[int, int, Any]]:
    """Yield (field number, wire type, value); length-delimited values are memoryviews."""
    pos, end = 0, len(buf)
    view = memoryview(buf)
    while pos < end:
        key, pos = _varint(buf, pos)
        number, wire = key >> 3, key & 7
        if wire == 0:
            value, pos = _varint(buf, pos)
        elif wire == 2:
            size, pos = _varint(buf, pos)
            value = view[pos : pos + size]
            pos += size
        elif wire == 1:
            value = buf[pos : pos + 8]
            pos += 8
        elif wire == 5:
            value = buf[pos : pos + 4]
            pos += 4
        else:
            raise ValueError(f"Unsupported protobuf wire type {wire}")
        yield number, wire, value


def _packed(view: memoryview) -> np.ndarray:
    """Vectorised decode of a packed varint field to uint64."""
    data = np.frombuffer(view, dtype=np.uint8)
    if data.size == 0:
        return np.zeros(0, dtype=np.uint64)
    ends = np.flatnonzero(data < 0x80)
    starts = np.concatenate(([0], ends[:-1] + 1))
    group = np.repeat(np.arange(ends.size), ends - starts + 1)
    shift = (np.arange(data.size) - starts[group]).astype(np.uint64) * np.uint64(7)
    parts = (data & 0x7F).astype(np.uint64) << shift
    return np.add.reduceat(parts, starts)


def _zigzag(values: np.ndarray) -> np.ndarray:
    v = values.astype(np.int64)
    return (v >> 1) ^ -(v & 1)


def _packed_py(view: memoryview) -> list[int]:
    buf, pos, out = bytes(view), 0, []
    while pos < len(buf):
        value, pos = _varint(buf, pos)
        out.append(value)
    return out


def _blocks(path: Path) -> Iterator[bytes]:
    """Yield decompressed OSMData blobs of a .osm.pbf file."""
    with path.open("rb") as stream:
        while header_size := stream.read(4):
            (size,) = struct.unpack(">I", header_size)
            kind, data_size = "", 0
            for number, _, value in _fields(stream.read(size)):
                if number == 1:
                    kind = bytes(value).decode()
                elif number == 3:
                    data_size = value
            blob = stream.read(data_size)
            if len(blob) != data_size:
                raise ValueError(f"Truncated PBF file {path}")
            if kind != "OSMData":
                continue
            raw = None
            for number, _, value in _fields(blob):
                if number == 1:
                    raw = bytes(value)
                elif number == 3:
                    raw = zlib.decompress(value)
                elif number in (4, 5, 6, 7):
                    raise ValueError("Only raw/zlib PBF blobs are supported")
            if raw is not None:
                yield raw


# --- extraction -----------------------------------------------------------------


def extract(pbf: Path, area: str, track: str) -> dict[str, Any]:
    """Return Overpass-shaped elements for ``area`` and ``track`` from ``pbf``."""
    _, polygon, meta = load_boundary(area=area)
    shapely.prepare(polygon)
    west, south, east, north = polygon.bounds
    margin = 0.02  # degrees (~2.2 km) of nodes kept around the polygon
    box = (west - margin, south - margin, east + margin, north + margin)

    node_ids: list[np.ndarray] = []
    node_lat: list[np.ndarray] = []
    node_lon: list[np.ndarray] = []
    node_tags: dict[int, dict[str, str]] = {}
    ways: list[tuple[int, list[int], dict[str, str]]] = []
    stats = {"blocks": 0, "dense_nodes_seen": 0, "ways_seen": 0}

    for block in _blocks(pbf):
        stats["blocks"] += 1
        strings: list[str] = []
        groups = []
        granularity, lat_off, lon_off = 100, 0, 0
        for number, _, value in _fields(block):
            if number == 1:
                strings = [bytes(s).decode("utf-8", "replace") for n, _, s in _fields(bytes(value)) if n == 1]
            elif number == 2:
                groups.append(bytes(value))
            elif number == 17:
                granularity = value
            elif number == 19:
                lat_off = value
            elif number == 20:
                lon_off = value
        highway_idx = strings.index("highway") if "highway" in strings else -1
        for group in groups:
            for number, _, value in _fields(group):
                if number == 2:  # DenseNodes
                    ids = lats = lons = kv = None
                    for f, _, v in _fields(bytes(value)):
                        if f == 1:
                            ids = np.cumsum(_zigzag(_packed(v)))
                        elif f == 8:
                            lats = np.cumsum(_zigzag(_packed(v)))
                        elif f == 9:
                            lons = np.cumsum(_zigzag(_packed(v)))
                        elif f == 10:
                            kv = _packed(v).astype(np.int64)
                    if ids is None:
                        continue
                    stats["dense_nodes_seen"] += ids.size
                    lat = 1e-9 * (lat_off + granularity * lats)
                    lon = 1e-9 * (lon_off + granularity * lons)
                    keep = (lon >= box[0]) & (lat >= box[1]) & (lon <= box[2]) & (lat <= box[3])
                    if not keep.any():
                        continue
                    node_ids.append(ids[keep])
                    node_lat.append(lat[keep])
                    node_lon.append(lon[keep])
                    if kv is not None and kv.size:
                        zeros = np.flatnonzero(kv == 0)
                        starts = np.concatenate(([0], zeros[:-1] + 1))
                        for i in np.flatnonzero(keep & (zeros > starts)):
                            pairs = kv[starts[i] : zeros[i]]
                            node_tags[int(ids[i])] = {
                                strings[pairs[j]]: strings[pairs[j + 1]]
                                for j in range(0, pairs.size - 1, 2)
                            }
                elif number == 1:
                    raise ValueError("Non-dense PBF nodes are not supported")
                elif number == 3:  # Way
                    stats["ways_seen"] += 1
                    if highway_idx < 0:
                        continue
                    way_id, keys, vals, refs = 0, None, None, None
                    for f, _, v in _fields(bytes(value)):
                        if f == 1:
                            way_id = v
                        elif f == 2:
                            keys = _packed_py(v)
                            if highway_idx not in keys:
                                break
                        elif f == 3:
                            vals = _packed_py(v)
                        elif f == 8:
                            refs = v
                    if keys is None or highway_idx not in keys or vals is None or refs is None:
                        continue
                    tags = {strings[k]: strings[x] for k, x in zip(keys, vals)}
                    if not way_selected(tags, track):
                        continue
                    nodes, acc = [], 0
                    for delta in _packed_py(refs):
                        acc += (delta >> 1) ^ -(delta & 1)
                        nodes.append(acc)
                    ways.append((way_id, nodes, tags))

    ids = np.concatenate(node_ids)
    lat = np.concatenate(node_lat)
    lon = np.concatenate(node_lon)
    inside = shapely.contains_xy(polygon, lon, lat)
    index = {int(n): i for i, n in enumerate(ids)}
    elements: list[dict[str, Any]] = []
    used: set[int] = set()
    cut = 0
    for way_id, refs, tags in ways:
        present = [n in index for n in refs]
        runs, run = [], []
        for n, ok in zip(refs, present):
            if ok:
                run.append(n)
            elif run:
                runs.append(run)
                run = []
        if run:
            runs.append(run)
        runs = [r for r in runs if len(r) >= 2 and any(inside[index[n]] for n in r)]
        if not runs:
            continue
        best = max(runs, key=len)
        cut += len(best) != len(refs)
        used.update(best)
        elements.append({"type": "way", "id": way_id, "nodes": best, "tags": tags})
    nodes = []
    for n in sorted(used):
        i = index[n]
        node = {"type": "node", "id": n, "lat": round(float(lat[i]), 7), "lon": round(float(lon[i]), 7)}
        if n in node_tags:
            node["tags"] = node_tags[n]
        nodes.append(node)
    stats.update(ways_selected=len(elements), ways_cut_at_margin=cut, nodes_output=len(nodes))
    return {
        "elements": nodes + elements,
        "extract": {
            "area_id": area,
            "track": track,
            "boundary_source": meta.get("source"),
            "margin_deg": margin,
            **stats,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pbf", type=Path, required=True)
    parser.add_argument("--area", default="hcmc")
    parser.add_argument("--track", choices=["G-A", "G-B"], default="G-B")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    result = extract(args.pbf, args.area, args.track)
    digest = hashlib.sha256()
    with args.pbf.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    result["extract"].update(
        pbf_file=args.pbf.name,
        pbf_sha256=digest.hexdigest(),
        started_at_utc=started,
        finished_at_utc=datetime.now(timezone.utc).isoformat(),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(gzip.compress(json.dumps(result).encode(), mtime=0))
    print(json.dumps(result["extract"], indent=1))


if __name__ == "__main__":
    main()

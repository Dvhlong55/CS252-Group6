"""Cut an area's road network out of an OSM PBF extract, without osmium.

Public Overpass mirrors cannot serve a ~500 km² city reliably (timeouts, 429),
so the city graph can instead be built from a Geofabrik country extract. This
module reads the PBF wire format directly (zlib blobs, dense nodes, ways),
applies the same tag filters as the Overpass queries of ``graph_builder``
(G-B motorbike filter / G-A OSMnx ``drive`` filter) and writes an
Overpass-shaped ``{"elements": [...]}`` gzip JSON. ``build_graph`` replays that
file through the unchanged OSMnx create → truncate → simplify → preprocess
path (``--from-osm-response``).

The polygon includes its boundary. Ways leaving the node margin keep every
portion needed by the downstream polygon truncation. When a way re-enters,
its original outside nodes are recovered to avoid inventing a connection.
Only raw or zlib-compressed blobs with dense nodes are supported.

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
from itertools import accumulate, groupby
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
        value: int | memoryview | bytes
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
    return (values >> 1).astype(np.int64) ^ -(values & 1).astype(np.int64)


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


def _groups(
    path: Path, stats: dict[str, int] | None = None
) -> Iterator[tuple[list[str], int, int, int, bytes]]:
    """Read string tables and coordinate parameters once per primitive block."""
    for block in _blocks(path):
        if stats is not None:
            stats["blocks"] += 1
        strings: list[str] = []
        groups = []
        granularity, lat_off, lon_off = 100, 0, 0
        for number, _, value in _fields(block):
            if number == 1:
                strings = [
                    bytes(s).decode("utf-8")
                    for n, _, s in _fields(bytes(value))
                    if n == 1
                ]
            elif number == 2:
                groups.append(bytes(value))
            elif number == 17:
                granularity = value
            elif number in (19, 20):
                # PrimitiveBlock offsets are int64 (two's complement), not sint64.
                signed = value - (1 << 64) if value >= 1 << 63 else value
                if number == 19:
                    lat_off = signed
                else:
                    lon_off = signed
        for group in groups:
            yield strings, granularity, lat_off, lon_off, group


def _node_batches(
    path: Path, stats: dict[str, int] | None = None
) -> Iterator[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray | None, list[str]]]:
    for strings, granularity, lat_off, lon_off, group in _groups(path, stats):
        for number, _, value in _fields(group):
            if number == 1:
                raise ValueError("Non-dense PBF nodes are not supported")
            if number != 2:
                continue
            cols = {}
            tags = None
            for field, _, packed in _fields(bytes(value)):
                if field in (1, 8, 9):
                    cols[field] = np.cumsum(_zigzag(_packed(packed)))
                elif field == 10:
                    tags = _packed(packed).astype(np.int64)
            if not cols:
                continue
            if not (
                cols.keys() == {1, 8, 9}
                and len(cols[1]) == len(cols[8]) == len(cols[9])
            ):
                raise ValueError("Mismatched DenseNodes ID/coordinate fields")
            if stats is not None:
                stats["dense_nodes_seen"] += len(cols[1])
            lat = (lat_off + granularity * cols[8]) / 1e9
            lon = (lon_off + granularity * cols[9]) / 1e9
            yield cols[1], lat, lon, tags, strings


def _keep_tags(
    out: dict[int, dict[str, str]],
    ids: np.ndarray,
    keep: np.ndarray,
    kv: np.ndarray | None,
    strings: list[str],
) -> None:
    if kv is None or not kv.size:
        return
    ends = np.flatnonzero(kv == 0)
    if len(ends) != len(ids):
        raise ValueError("Mismatched DenseNodes tag delimiters")
    starts = np.concatenate(([0], ends[:-1] + 1))
    for idx in np.flatnonzero(keep & (ends > starts)):
        pairs = kv[starts[idx] : ends[idx]]
        out[int(ids[idx])] = {
            strings[k]: strings[v] for k, v in zip(pairs[::2], pairs[1::2], strict=True)
        }


def _ways(
    path: Path, track: str, stats: dict[str, int]
) -> Iterator[tuple[int, list[int], dict[str, str]]]:
    for strings, _, _, _, group in _groups(path):
        highway = strings.index("highway") if "highway" in strings else -1
        for number, _, value in _fields(group):
            if number != 3:
                continue
            stats["ways_seen"] += 1
            if highway < 0:
                continue
            way_id, keys, vals, refs = 0, [], [], None
            for field, _, packed in _fields(bytes(value)):
                if field == 1:
                    way_id = packed
                elif field == 2:
                    keys = _packed_py(packed)
                    if highway not in keys:
                        break
                elif field == 3:
                    vals = _packed_py(packed)
                elif field == 8:
                    refs = packed
            if highway not in keys or refs is None:
                continue
            tags = {strings[k]: strings[v] for k, v in zip(keys, vals, strict=True)}
            if way_selected(tags, track):
                deltas = ((d >> 1) ^ -(d & 1) for d in _packed_py(refs))
                yield way_id, list(accumulate(deltas)), tags


def extract(pbf: Path, area: str, track: str) -> dict[str, Any]:
    """Clip complete road segments to the acquisition mask, keeping source way IDs."""
    if track not in {"G-A", "G-B"}:
        raise ValueError("Expected graph track G-A or G-B")
    _, polygon, meta = load_boundary(area=area)
    shapely.prepare(polygon)
    west, south, east, north = polygon.bounds
    margin = 0.02
    stats = {"blocks": 0, "dense_nodes_seen": 0, "ways_seen": 0}
    id_batches, lat_batches, lon_batches = [], [], []
    node_tags: dict[int, dict[str, str]] = {}
    for ids, lat, lon, kv, strings in _node_batches(pbf, stats):
        keep = (
            (lon >= west - margin)
            & (lat >= south - margin)
            & (lon <= east + margin)
            & (lat <= north + margin)
        )
        if keep.any():
            id_batches.append(ids[keep])
            lat_batches.append(lat[keep])
            lon_batches.append(lon[keep])
            _keep_tags(node_tags, ids, keep, kv, strings)

    local_ids = (
        np.concatenate(id_batches) if id_batches else np.empty(0, dtype=np.int64)
    )
    local_lat = np.concatenate(lat_batches) if lat_batches else np.empty(0)
    local_lon = np.concatenate(lon_batches) if lon_batches else np.empty(0)
    inside = shapely.intersects_xy(polygon, local_lon, local_lat)
    index = {int(n): i for i, n in enumerate(local_ids)}
    del id_batches, lat_batches, lon_batches
    ways = []
    used: set[int] = set()
    cut = 0
    # A second scan is independent of primitive-block ordering and retains only local ways.
    for way_id, refs, tags in _ways(pbf, track, stats):
        runs = [
            list(group)
            for present, group in groupby(refs, key=index.__contains__)
            if present
        ]
        runs = [r for r in runs if len(r) >= 2 and any(inside[index[n]] for n in r)]
        if not runs:
            continue
        # A way that exits the margin and returns must keep BOTH interior portions.
        # Its real outside references separate them during OSMnx polygon truncation.
        selected = refs if len(runs) > 1 else runs[0]
        cut += len(selected) != len(refs)
        used.update(selected)
        ways.append({"type": "way", "id": way_id, "nodes": selected, "tags": tags})

    missing = used.difference(index)
    extra: dict[int, tuple[float, float]] = {}
    if missing:
        wanted = np.array(sorted(missing), dtype=np.int64)
        for ids, lat, lon, kv, strings in _node_batches(pbf):
            keep = np.isin(ids, wanted)
            if keep.any():
                extra.update(
                    (int(n), (float(y), float(x)))
                    for n, y, x in zip(ids[keep], lat[keep], lon[keep])
                )
                _keep_tags(node_tags, ids, keep, kv, strings)
                if len(extra) == len(missing):
                    break
        if len(extra) != len(missing):
            raise ValueError("PBF way references missing nodes")

    nodes: list[dict[str, Any]] = []
    for node_id in sorted(used):
        if node_id in extra:
            y, x = extra[node_id]
        else:
            pos = index[node_id]
            y, x = float(local_lat[pos]), float(local_lon[pos])
        node: dict[str, Any] = {"type": "node", "id": node_id, "lat": y, "lon": x}
        if node_id in node_tags:
            node["tags"] = node_tags[node_id]
        nodes.append(node)
    stats.update(
        ways_selected=len(ways), ways_cut_at_margin=cut, nodes_output=len(nodes)
    )
    return {
        "elements": nodes + ways,
        "extract": {
            "area_id": area,
            "track": track,
            "boundary_source": meta.get("source"),
            "margin_deg": margin,
            **stats,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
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

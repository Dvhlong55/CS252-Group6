"""Fresh official OSM map-API acquisition; offline replay through the existing builder.

This explicitly bypasses OSMnx's HTTP cache. Raw, complete map responses are
retained, including ways outside the district: coverage must clip them itself.
No boundary refresh, filter changes, or routing changes are performed.
"""

import argparse
import gzip
import hashlib
import json
import math
import re
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import osmnx as ox
import requests
from shapely.geometry import box
from shapely.ops import unary_union

from smartroute.routing.boundary import BOUNDARY, load_boundary
from smartroute.routing.graph_builder import MOTORBIKE_FILTER, ROOT, build_graph

EVIDENCE = ROOT / "data/graphs/osm_20261102"
ENDPOINT = "https://api.openstreetmap.org/api/0.6/map"
FILTERS = {"G-B": MOTORBIKE_FILTER, "G-A": ox._overpass._get_network_filter("drive")}
PATHS = {"G-B": "binh_thanh.graphml.gz", "G-A": "binh_thanh_drive.graphml.gz"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def eligible(tags, expression):
    """Evaluate exactly the bracket predicates in the established Overpass filters."""
    predicates = re.findall(r'\["([^"\]]+)"(?:(=|!=|~|!~)"([^"\]]*)")?\]', expression)
    rebuilt = "".join(
        f'["{key}"{op}"{value}"]' if op else f'["{key}"]'
        for key, op, value in predicates
    )
    if rebuilt != expression:
        raise ValueError("Unsupported filter; refusing an approximate eligibility rule")
    for key, op, value in predicates:
        actual = tags.get(key)
        if not op:
            matches = actual is not None
        elif op in ("=", "!="):
            matches = actual == value
        else:
            matches = actual is not None and re.search(value, actual) is not None
        if op in ("!=", "!~"):
            matches = not matches
        if not matches:
            return False
    return True


def acquire(directory=EVIDENCE):
    """Download sequential bounded tiles, with no disk or HTTP-cache fallback."""
    if directory.exists():
        raise ValueError("Use a new evidence directory for a new acquisition")
    directory.mkdir(parents=True)
    _, polygon, _ = load_boundary()
    west, south, east, north = polygon.bounds
    manifest = dict(
        source="OpenStreetMap official map API 0.6",
        endpoint=ENDPOINT,
        started_at_utc=now(),
        boundary_sha256=sha(BOUNDARY.read_bytes()),
        filters=FILTERS,
        osmnx_version=ox.__version__,
        tiles=[],
        complete=False,
        attribution="© OpenStreetMap contributors, ODbL 1.0",
    )
    manifest_path = directory / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    nx, ny = math.ceil((east - west) / 0.015), math.ceil((north - south) / 0.015)
    for i in range(nx):
        for j in range(ny):
            bounds = [
                west + (east - west) * i / nx - 1e-7,
                south + (north - south) * j / ny - 1e-7,
                west + (east - west) * (i + 1) / nx + 1e-7,
                south + (north - south) * (j + 1) / ny + 1e-7,
            ]
            if not box(*bounds).intersects(polygon):
                continue
            query = ",".join(f"{v:.9f}" for v in bounds)
            started = now()
            response = requests.get(
                ENDPOINT,
                params={"bbox": query},
                headers={
                    "User-Agent": "CS252-SmartRoute/1.0 (bounded research acquisition)",
                    "Cache-Control": "no-cache",
                },
                timeout=(10, 45),
            )
            response.raise_for_status()
            raw = response.content
            xml = ET.fromstring(raw)
            if xml.tag != "osm" or xml.find("bounds") is None:
                raise ValueError("Incomplete OSM map response")
            name = f"tile_{i}_{j}.osm.gz"
            compressed = gzip.compress(raw, mtime=0)
            (directory / name).write_bytes(compressed)
            record = dict(
                file=name,
                url=response.url,
                bbox=[float(x) for x in query.split(",")],
                started_at_utc=started,
                downloaded_at_utc=now(),
                server_date=response.headers.get("Date"),
                generator=xml.attrib.get("generator"),
                raw_sha256=sha(raw),
                gzip_sha256=sha(compressed),
                bytes=len(raw),
            )
            manifest["tiles"].append(record)
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
            print(name, len(raw), record["downloaded_at_utc"], flush=True)
    tiles = unary_union([box(*t["bbox"]) for t in manifest["tiles"]])
    if not tiles.covers(polygon):
        raise ValueError("Acquisition tiles do not cover the committed buffer")
    manifest.update(complete=True, finished_at_utc=now())
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def read_evidence(directory=EVIDENCE):
    """Validate raw checksums, completeness and duplicate versions before replay."""
    manifest = json.loads((directory / "manifest.json").read_text())
    assert manifest["complete"]
    raw_boundary = BOUNDARY.read_bytes()
    assert manifest["boundary_sha256"] in {
        sha(raw_boundary),
        sha(raw_boundary.replace(b"\r\n", b"\n")),
    }
    assert manifest["filters"] == FILTERS
    assert unary_union([box(*t["bbox"]) for t in manifest["tiles"]]).covers(
        load_boundary()[1]
    )
    records = {}
    versions = {}
    for tile in manifest["tiles"]:
        compressed = (directory / tile["file"]).read_bytes()
        assert sha(compressed) == tile["gzip_sha256"]
        raw = gzip.decompress(compressed)
        assert sha(raw) == tile["raw_sha256"]
        for element in ET.fromstring(raw):
            if element.tag not in {"node", "way"}:
                continue
            key = element.tag, int(element.attrib["id"])
            version = int(element.attrib["version"])
            if key in versions and versions[key] != version:
                raise ValueError(
                    f"OSM edit during acquisition: {key}; reacquire coherently"
                )
            versions[key] = version
            record = dict(type=key[0], id=key[1])
            tags = {t.attrib["k"]: t.attrib["v"] for t in element.findall("tag")}
            if tags:
                record["tags"] = tags
            if element.tag == "node":
                record.update(
                    lat=float(element.attrib["lat"]), lon=float(element.attrib["lon"])
                )
            else:
                record["nodes"] = [int(n.attrib["ref"]) for n in element.findall("nd")]
            if key in records and records[key] != record:
                raise ValueError(f"Conflicting OSM element: {key}")
            records[key] = record
    nodes = {i: r for (kind, i), r in records.items() if kind == "node"}
    ways = {i: r for (kind, i), r in records.items() if kind == "way"}
    assert all(n in nodes for w in ways.values() for n in w["nodes"])
    return nodes, ways, manifest


def rebuild(directory=EVIDENCE):
    nodes, ways, manifest = read_evidence(directory)
    for track, expression in FILTERS.items():
        selected = [w for w in ways.values() if eligible(w.get("tags", {}), expression)]
        used = {n for w in selected for n in w["nodes"]}
        raw = dict(
            elements=[nodes[n] for n in sorted(used)]
            + sorted(selected, key=lambda w: w["id"])
        )
        # Explicit response replay performs no HTTP operation, regardless of OSMnx cache settings.
        with tempfile.TemporaryDirectory(prefix="cs252-fresh-") as temp:
            response = Path(temp) / "response.json"
            response.write_text(json.dumps(raw))
            target = ROOT / "data/graphs" / PATHS[track]
            graph = build_graph(target, track=track, response_path=response)
        meta_path = target.with_name(target.name.split(".graphml")[0] + ".meta.json")
        meta = json.loads(meta_path.read_text())
        meta.update(
            network_source="fresh official OSM map API responses; offline deterministic replay",
            network_source_sha256=sha(json.dumps(raw).encode()),
            provenance_manifest=str((directory / "manifest.json").relative_to(ROOT)),
            provenance_sha256=sha((directory / "manifest.json").read_bytes()),
            download_started_at_utc=manifest["started_at_utc"],
            download_finished_at_utc=manifest["finished_at_utc"],
            eligibility_filter=expression,
            coverage_limitation="Fresh acquisition complete; district road-length verification pending.",
        )
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
        print(track, len(graph), graph.number_of_edges(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquire", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    args = parser.parse_args()
    if args.acquire:
        acquire(args.evidence)
    if args.rebuild:
        rebuild(args.evidence)

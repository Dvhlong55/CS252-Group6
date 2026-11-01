"""Explicit network acquisition of a seeded independent building-origin sample."""

import csv
import gzip
import hashlib
import json
import math
import random
import shutil

import requests
from shapely.geometry import shape

from smartroute.routing.boundary import load_boundary
from smartroute.routing.graph_builder import ROOT

CATALOG = "https://bfppub.blob.core.windows.net/%24web/2026-08-13/dataset-links.csv"
LICENSE = "https://raw.githubusercontent.com/Community-Data-License-Agreements/Releases/main/CDLA-Permissive-2.0.txt"
SEED = 42
COUNT = 600


def acquire():
    polygon, _, _ = load_boundary()
    west, south, east, north = polygon.bounds
    response = requests.get(CATALOG, timeout=30)
    response.raise_for_status()
    rows = list(csv.DictReader(response.text.splitlines()))

    def quadkey(lon, lat):
        z = 9
        x = int((lon + 180) / 360 * (2**z))
        angle = math.radians(lat)
        y = int((1 - math.asinh(math.tan(angle)) / math.pi) / 2 * (2**z))
        return "".join(
            str(((x >> i) & 1) + 2 * ((y >> i) & 1)) for i in range(z - 1, -1, -1)
        )

    keys = {quadkey(lon, lat) for lon in (west, east) for lat in (south, north)}
    if len(keys) != 1:
        raise ValueError("This bounded builder expects one footprint tile")
    key = keys.pop()
    row = next(r for r in rows if r["Location"] == "Vietnam" and r["QuadKey"] == key)
    cache = ROOT / ".cache/building_132230111_2026-08-13.geojsonl.gz"
    if not cache.exists():
        assert shutil.disk_usage(cache.parent).free > 1024**3
        total = 0
        digest = hashlib.sha256()
        with requests.get(row["Url"], stream=True, timeout=(15, 30)) as response:
            response.raise_for_status()
            with cache.with_suffix(".part").open("wb") as stream:
                for chunk in response.raw.stream(1024 * 1024, decode_content=False):
                    stream.write(chunk)
                    digest.update(chunk)
                    total += len(chunk)
                    if total > 512 * 1024**2:
                        raise ValueError("Unexpected tile size")
                    if total // (20 * 1024**2) != (total - len(chunk)) // (
                        20 * 1024**2
                    ):
                        print("Downloaded MiB", round(total / 1024**2), flush=True)
        cache.with_suffix(".part").replace(cache)
    else:
        digest = hashlib.sha256()
        with cache.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    print("Tile ready", cache.stat().st_size, flush=True)
    rng = random.Random(SEED)
    sample = []
    eligible = invalid = 0
    with gzip.open(cache, "rt") as stream:
        for i, line in enumerate(stream, 1):
            f = json.loads(line)
            geometry = f["geometry"]
            coords = geometry["coordinates"]
            exterior = (
                coords[0]
                if geometry["type"] == "Polygon"
                else [p for part in coords for p in part[0]]
            )
            xs, ys = zip(*[(p[0], p[1]) for p in exterior])
            if max(xs) < west or min(xs) > east or max(ys) < south or min(ys) > north:
                continue
            g = shape(geometry)
            if not g.is_valid or g.is_empty:
                invalid += 1
                continue
            point = g.centroid
            if not polygon.covers(point):
                continue
            eligible += 1
            feature = dict(
                type="Feature",
                geometry=geometry,
                properties=dict(source_line=i, origin_lat=point.y, origin_lon=point.x),
            )
            if eligible <= COUNT:
                sample.append(feature)
            else:
                j = rng.randrange(eligible)
                if j < COUNT:
                    sample[j] = feature
            if eligible % 10000 == 0:
                print("Eligible building centroids", eligible, flush=True)
    assert len(sample) == COUNT
    rng.shuffle(sample)
    metadata = dict(
        source="Microsoft Global ML Building Footprints",
        source_url=row["Url"],
        catalog_url=CATALOG,
        release="2026-08-13",
        license="CDLA-Permissive-2.0",
        license_url=LICENSE,
        source_sha256=digest.hexdigest(),
        source_quadkey=row["QuadKey"],
        seed=SEED,
        sample_count=COUNT,
        eligible_buildings=eligible,
        invalid_geometries=invalid,
        sampling="Uniform seeded reservoir over all valid footprint centroids inside GADM polygon; then seeded shuffle. Independent of routing graph.",
        caveat="Imagery-derived ML footprints, not field-surveyed addresses or verified entrances.",
    )
    (ROOT / "data/graphs/binh_thanh_building_origins.geojson").write_text(
        json.dumps(
            dict(type="FeatureCollection", metadata=metadata, features=sample),
            ensure_ascii=False,
        )
        + "\n"
    )
    r = requests.get(LICENSE, timeout=20)
    r.raise_for_status()
    (ROOT / "data/graphs/BUILDING_ORIGINS_LICENSE.txt").write_text(r.text)
    print("Saved", metadata, flush=True)


if __name__ == "__main__":
    acquire()

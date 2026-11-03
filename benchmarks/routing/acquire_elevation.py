"""Acquire one official FABDEM tile by ZIP range requests and retain a pilot crop.

Explicit network opt-in: pip install -r requirements-elevation-download.txt,
then run this file with --download. Without that flag only cached inputs work.
"""

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone

import rasterio
import requests
from rasterio.windows import Window, from_bounds

from smartroute.routing.graph_builder import ROOT, load_graph

BASE = "https://data.bris.ac.uk/datasets/s5hqmjcdj8yo2ibzi9b4ew3sn/"
ARCHIVE = "N10E100-N20E110_FABDEM_V1-2.zip"
TILE = "N10E106_FABDEM_V1-2.tif"
CACHE = ROOT / ".cache/elevation"
OUTPUT = ROOT / "data/elevation"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if args.download:
        from remotezip import RemoteZip

        for name in ("readme.txt", "license.txt"):
            response = requests.get(BASE + name, timeout=30)
            response.raise_for_status()
            (CACHE / name).write_bytes(response.content)
        response = requests.head(BASE + ARCHIVE, timeout=30)
        response.raise_for_status()
        with RemoteZip(BASE + ARCHIVE, timeout=60) as archive:
            info = archive.getinfo(TILE)
            content = archive.read(info)  # zipfile checks the member CRC32.
            temporary = CACHE / (TILE + ".partial")
            temporary.write_bytes(content)
            temporary.replace(CACHE / TILE)
            receipt = {
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "archive_url": BASE + ARCHIVE,
                "archive_etag": response.headers.get("ETag"),
                "archive_bytes": int(response.headers["Content-Length"]),
                "member": TILE,
                "member_crc32": f"{info.CRC:08x}",
                "member_bytes": info.file_size,
                "member_sha256": sha(CACHE / TILE),
            }
            (CACHE / "download.json").write_text(json.dumps(receipt, indent=2) + "\n")
    for name in (TILE, "readme.txt", "license.txt", "download.json"):
        if not (CACHE / name).exists():
            raise FileNotFoundError(
                f"Missing {name}; explicitly use --download to acquire"
            )
    receipt = json.loads((CACHE / "download.json").read_text())
    if sha(CACHE / TILE) != receipt["member_sha256"]:
        raise ValueError("Cached FABDEM tile checksum mismatch")
    bounds = []
    for name in ("binh_thanh", "binh_thanh_drive"):
        graph = load_graph(ROOT / "data/graphs" / (name + ".graphml.gz"))
        bounds.extend(d["geometry"].bounds for *_, d in graph.edges(data=True))
    west, south = min(b[0] for b in bounds), min(b[1] for b in bounds)
    east, north = max(b[2] for b in bounds), max(b[3] for b in bounds)
    target = OUTPUT / "binh_thanh_fabdem.tif"
    with rasterio.open(CACHE / TILE) as source:
        raw = from_bounds(west, south, east, north, source.transform)
        # Whole native cells + two cells of padding; no resampling or smoothing.
        col, row = math.floor(raw.col_off) - 2, math.floor(raw.row_off) - 2
        end_col = math.ceil(raw.col_off + raw.width) + 2
        end_row = math.ceil(raw.row_off + raw.height) + 2
        if col < 0 or row < 0 or end_col > source.width or end_row > source.height:
            raise ValueError("Pilot requires more than the selected FABDEM tile")
        window = Window(col, row, end_col - col, end_row - row)
        profile = source.profile.copy()
        profile.update(
            width=int(window.width),
            height=int(window.height),
            transform=source.window_transform(window),
            compress="deflate",
        )
        with rasterio.open(target, "w", **profile) as crop:
            crop.write(source.read(window=window))
            crop.update_tags(**source.tags())
        metadata = {
            **receipt,
            "dataset": "FABDEM V1-2",
            "source_readme_url": BASE + "readme.txt",
            "license": "CC BY-NC-SA 4.0",
            "horizontal_crs": "EPSG:4326",
            "vertical_datum": "EGM2008",
            "vertical_crs": "EPSG:3855",
            "vertical_units": "m",
            "resolution_arcsec": 1,
            "native_pixel_size_deg": list(source.res),
            "crop_window": [
                int(window.col_off),
                int(window.row_off),
                int(window.width),
                int(window.height),
            ],
            "crop_bounds": list(rasterio.windows.bounds(window, source.transform)),
            "resampled": False,
            "sha256": sha(target),
            "local_vertical_accuracy_m": None,
        }
    target.with_suffix(".meta.json").write_text(json.dumps(metadata, indent=2) + "\n")
    for name in ("readme.txt", "license.txt"):
        # Keep the original download in cache; normalize only text whitespace.
        text = "\n".join(
            line.rstrip() for line in (CACHE / name).read_text().splitlines()
        )
        # The upstream seven-equals heading otherwise resembles a merge marker.
        text = text.replace("\n=======\n", "\n-------\n")
        (OUTPUT / ("FABDEM_" + name)).write_text(text.rstrip() + "\n")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()

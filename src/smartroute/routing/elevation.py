"""Offline along-edge terrain minima from a provenance-checked FABDEM raster.

These are estimated terrain heights in EGM2008, not surveyed road/deck heights
or centimetre-accurate flood inputs. No gauge-datum conversion is inferred.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import rasterio
from rasterio.features import geometry_mask, geometry_window
from shapely.geometry import box, mapping

from .graph_builder import ROOT, load_graph, save_graph

DEFAULT_DEM = ROOT / "data/elevation/binh_thanh_fabdem.tif"
DEFAULT_OUTPUT = ROOT / "data/graphs/elevation"
METHOD = "minimum of all FABDEM cells touched by the edge centerline"


def sha256(path: Path) -> str:
    """Fingerprint the exact input/output bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def road_structure(data: Mapping[str, Any]) -> str:
    """Conservatively exclude tagged structures from terrain-as-road estimates."""

    def values(key: str) -> list[str]:
        value = data.get(key, [])
        return [str(v).lower() for v in (value if isinstance(value, list) else [value])]

    def tagged(key: str) -> bool:
        return any(v not in {"", "no", "false", "0", "none"} for v in values(key))

    if tagged("bridge"):
        return "bridge"
    if tagged("tunnel"):
        return "tunnel"
    if any(v not in {"", "0", "0.0"} for v in values("layer")):
        return "unknown"
    return "ground"


def enrich_elevation(
    graph: nx.MultiDiGraph, dem_path: Path = DEFAULT_DEM
) -> nx.MultiDiGraph:
    """Copy a WGS84 graph and attach z_e_m/road_elevation_m in EGM2008 metres.

    Canonical geometry makes the raster mask direction-independent. Every
    touched cell participates; endpoints alone can miss an interior low point.
    Missing/partial raster coverage and bridges/tunnels produce no road height.
    Missing values are absent from GraphML and explicit null in RoadInput JSON.
    """
    dem_path = Path(dem_path)
    provenance = json.loads(dem_path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    if sha256(dem_path) != provenance["sha256"]:
        raise ValueError("DEM checksum mismatch")
    if (
        provenance["vertical_datum"] != "EGM2008"
        or provenance["vertical_units"] != "m"
        or provenance["dataset"] != "FABDEM V1-2"
    ):
        raise ValueError("Unsupported DEM provenance/datum/units")
    if rasterio.crs.CRS.from_user_input(
        graph.graph.get("crs")
    ) != rasterio.crs.CRS.from_epsg(4326):
        raise ValueError("Elevation input graph must use EPSG:4326")
    result = graph.copy()
    cached: dict[bytes, dict[str, Any]] = {}
    with rasterio.open(dem_path) as dem:
        if dem.crs != rasterio.crs.CRS.from_epsg(4326) or dem.count != 1:
            raise ValueError("DEM must have one WGS84 band")
        if (
            dem.transform.b
            or dem.transform.d
            or dem.transform.a <= 0
            or dem.transform.e >= 0
        ):
            raise ValueError("DEM must use a north-up pixel grid")
        raster = dem.read(1, masked=True)
        raw_data = np.asarray(raster.data, dtype=np.float64)
        valid_raster = ~np.ma.getmaskarray(raster) & np.isfinite(raw_data)
        # FABDEM flattens rivers/canals to exact 0.0 m; compute a 7x7 (~210 m) local land
        # mean for topographic position index (TPI) and runoff accumulation ratios.
        has_zero_water_mask = bool(
            np.any(valid_raster & (raw_data == 0.0)) and np.any(valid_raster & (raw_data > 0.1))
        )
        land_mask = valid_raster & (raw_data != 0.0) if has_zero_water_mask else valid_raster
        land_vals = np.where(land_mask, raw_data, 0.0)
        # Box-filter neighborhood mean without requiring scipy (pure NumPy integral image).
        pad = 3
        val_pad = np.pad(land_vals, ((pad, pad), (pad, pad)), mode="edge")
        cnt_pad = np.pad(land_mask.astype(np.float64), ((pad, pad), (pad, pad)), mode="edge")
        iv = np.pad(val_pad, ((1, 0), (1, 0)), mode="constant").cumsum(axis=0).cumsum(axis=1)
        ic = np.pad(cnt_pad, ((1, 0), (1, 0)), mode="constant").cumsum(axis=0).cumsum(axis=1)
        h_r, w_r = raw_data.shape
        k_sz = 2 * pad + 1
        win_sum = iv[k_sz:k_sz + h_r, k_sz:k_sz + w_r] - iv[:h_r, k_sz:k_sz + w_r] - iv[k_sz:k_sz + h_r, :w_r] + iv[:h_r, :w_r]
        win_cnt = ic[k_sz:k_sz + h_r, k_sz:k_sz + w_r] - ic[:h_r, k_sz:k_sz + w_r] - ic[k_sz:k_sz + h_r, :w_r] + ic[:h_r, :w_r]
        local_mean_grid = np.where(win_cnt > 0.0, win_sum / np.maximum(win_cnt, 1e-9), raw_data)

        extent = box(*dem.bounds)
        for _, _, _, data in result.edges(keys=True, data=True):
            geometry = data["geometry"].normalize()
            if geometry.is_empty or geometry.geom_type != "LineString":
                raise ValueError("Expected nonempty LineString road geometry")
            if geometry.wkb not in cached:
                sample: dict[str, Any] = {
                    "dem_sample_count": 0,
                    "dem_valid_sample_count": 0,
                    "elevation_reason": "outside_dem",
                }
                if extent.contains(geometry):
                    window = geometry_window(dem, [mapping(geometry)], pad_x=1, pad_y=1)
                    rows, cols = window.toslices()
                    values = raster[rows, cols]
                    local_means = local_mean_grid[rows, cols]
                    touched = geometry_mask(
                        [mapping(geometry)],
                        out_shape=values.shape,
                        transform=dem.window_transform(window),
                        all_touched=True,
                        invert=True,
                    )
                    valid = (
                        touched & ~np.ma.getmaskarray(values) & np.isfinite(values.data)
                    )
                    sample["dem_sample_count"] = int(touched.sum())
                    sample["dem_valid_sample_count"] = int(valid.sum())
                    complete = bool(touched.any() and np.array_equal(touched, valid))
                    sample["elevation_reason"] = (
                        "terrain_estimate" if complete else "dem_nodata"
                    )
                    if valid.any():
                        vals_valid = np.asarray(values.data[valid], dtype=np.float64)
                        # Mask exact 0.0 m water-body pixels adjacent to embankments when land
                        # pixels are present in the touched footprint or 1-pixel neighborhood.
                        if has_zero_water_mask and np.any(vals_valid == 0.0):
                            land_touched = valid & (values.data != 0.0)
                            if land_touched.any():
                                chosen = np.asarray(values.data[land_touched], dtype=np.float64)
                                chosen_local = np.asarray(local_means[land_touched], dtype=np.float64)
                            else:
                                ring_land = (~np.ma.getmaskarray(values)) & np.isfinite(values.data) & (values.data > 0.1)
                                if ring_land.any():
                                    chosen = np.asarray(values.data[ring_land], dtype=np.float64)
                                    chosen_local = np.asarray(local_means[ring_land], dtype=np.float64)
                                else:
                                    chosen = vals_valid
                                    chosen_local = np.asarray(local_means[valid], dtype=np.float64)
                        else:
                            chosen = vals_valid
                            chosen_local = np.asarray(local_means[valid], dtype=np.float64)
                        dem_min = float(chosen.min())
                        sample["dem_min_m"] = dem_min
                        mean_local = float(chosen_local.mean())
                        tpi = mean_local - dem_min
                        # Smoothly map local topographic depression (TPI) to catchment runoff ratio:
                        # ridges/hills drain away (0.6-1.2), flats (1.5-2.5), depressions pool (3.0-8.0).
                        if tpi >= 0.0:
                            alpha = 1.5 + 6.0 * tpi
                        else:
                            alpha = 1.5 + 1.2 * tpi
                        if dem_min >= 5.0 and tpi <= 0.05:
                            alpha = min(alpha, 1.2)
                        sample["local_depression_m"] = round(tpi, 3)
                        sample["topographic_runoff_ratio"] = round(float(np.clip(alpha, 0.6, 8.0)), 3)
                        spread = float(chosen.std()) if chosen.size > 1 else 0.0
                        sample["dem_uncertainty_m"] = round(float(np.clip(0.25 + 0.5 * spread, 0.25, 1.5)), 3)
                cached[geometry.wkb] = sample
            sample = cached[geometry.wkb]
            # Re-enrichment must not retain old estimates after an input changes.
            for field in (
                "z_e_m",
                "road_elevation_m",
                "dem_min_m",
                "elevation_uncertainty_m",
                "local_depression_m",
                "topographic_runoff_ratio",
                "dem_uncertainty_m",
            ):
                data.pop(field, None)
            data.update(sample)
            structure = road_structure(data)
            data.update(
                road_structure_class=structure,
                elevation_dataset=provenance["dataset"],
                vertical_datum="EGM2008",
                elevation_source="missing",
                elevation_status="unavailable",
            )
            if structure != "ground":
                data["elevation_reason"] = "structure_requires_survey"
                data.pop("dem_uncertainty_m", None)
            elif sample["elevation_reason"] == "terrain_estimate":
                data.update(
                    z_e_m=sample["dem_min_m"],
                    road_elevation_m=sample["dem_min_m"],
                    elevation_uncertainty_m=sample.get("dem_uncertainty_m"),
                    elevation_source="estimated",
                    elevation_status="estimated",
                )
    result.graph["elevation"] = {
        "dataset": provenance["dataset"],
        "dem_sha256": provenance["sha256"],
        "vertical_datum": "EGM2008",
        "vertical_units": "m",
        "method": METHOD,
        "resolution_arcsec": provenance["resolution_arcsec"],
        "gauge_datum_conversion": "not_applied; Hon Dau offset requires validation",
        "local_vertical_accuracy_m": None,
        "limitations": "Terrain estimate only; no road survey, basin connectivity or flood certification",
        "status_counts": dict(
            Counter(d["elevation_status"] for *_, d in result.edges(data=True))
        ),
        "reason_counts": dict(
            Counter(d["elevation_reason"] for *_, d in result.edges(data=True))
        ),
    }
    return result


def road_input(graph: nx.MultiDiGraph, graph_version: str) -> dict[str, Any]:
    """Export teammate's RoadInput v1.0 without invented water or basin values."""
    edges = []
    for u, v, key, data in sorted(graph.edges(keys=True, data=True)):
        geometry = data["geometry"]
        if not geometry.is_simple or geometry.is_empty:
            raise ValueError(f"RoadInput requires simple edge geometry: {(u, v, key)}")
        edges.append(
            {
                "edge_id": data["edge_id"],
                "u": u,
                "v": v,
                "key": key,
                "geometry": mapping(geometry),
                "name": data.get("name", "Unnamed OSM road"),
                "length_m": data["length"],
                "road_elevation_m": data.get("road_elevation_m"),
                "elevation_source": data["elevation_source"],
                "elevation_dataset": data["elevation_dataset"],
                "vertical_datum": data["vertical_datum"],
                "road_structure_class": data["road_structure_class"],
                "elevation_uncertainty_m": data.get("elevation_uncertainty_m"),
                "elevation_reason": data["elevation_reason"],
                **(
                    {
                        "local_depression_m": data["local_depression_m"],
                        "topographic_runoff_ratio": data["topographic_runoff_ratio"],
                    }
                    if "topographic_runoff_ratio" in data and data["elevation_source"] == "estimated"
                    else {}
                ),
            }
        )
    return {
        "schema_version": "1.0",
        "crs": "EPSG:4326",
        "graph_version": graph_version,
        "edges": edges,
        "elevation_metadata": graph.graph["elevation"],
    }


def build_elevation_exports(
    source: Path, output_dir: Path = DEFAULT_OUTPUT, dem_path: Path = DEFAULT_DEM
) -> dict[str, Any]:
    """Write enriched GraphML, M5 JSON, CSV and metadata for one frozen graph."""
    source = Path(source)
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = source.name.split(".graphml")[0]
    target = output_dir / (stem + ".graphml.gz")
    if target.resolve() == source.resolve():
        raise ValueError("Write enriched outputs separately from the base graph")
    graph = enrich_elevation(load_graph(source), dem_path)
    original = json.loads(source.with_name(stem + ".meta.json").read_text(encoding="utf-8"))
    save_graph(
        graph,
        target,
        {
            **original,
            "base_graph_sha256": sha256(source),
            "elevation": graph.graph["elevation"],
            "elevation_license": "CC BY-NC-SA 4.0 (FABDEM-derived attributes); ODbL 1.0 (OSM graph)",
        },
    )
    payload = road_input(graph, "sha256:" + sha256(target))
    json_path = output_dir / (stem + ".road_input.json.gz")
    json_path.write_bytes(
        gzip.compress(
            (
                json.dumps(
                    payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                )
                + "\n"
            ).encode(),
            mtime=0,
        )
    )
    csv_path = output_dir / (stem + ".elevation.csv.gz")
    with gzip.open(csv_path, "wt", encoding="utf-8", newline="") as stream:
        fields = [
            "edge_id",
            "road_elevation_m",
            "elevation_source",
            "vertical_datum",
            "road_structure_class",
            "elevation_reason",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(payload["edges"])
    values = [
        d["road_elevation_m"]
        for *_, d in graph.edges(data=True)
        if "road_elevation_m" in d
    ]
    return {
        "graph": (
            target.relative_to(ROOT).as_posix()
            if target.is_relative_to(ROOT)
            else target.as_posix()
        ),
        "nodes": len(graph),
        "edges": graph.number_of_edges(),
        **graph.graph["elevation"],
        "estimated_min_m": min(values) if values else None,
        "estimated_median_m": float(np.median(values)) if values else None,
        "estimated_max_m": max(values) if values else None,
        "files": {
            p.name: sha256(p)
            for p in [
                target,
                target.with_name(stem + ".meta.json"),
                json_path,
                csv_path,
            ]
        },
    }


def main() -> None:
    """Build reproducible offline elevation derivatives for both routing tracks."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dem", type=Path, default=DEFAULT_DEM)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--area",
        default="binh_thanh",
        help="routing area; edges outside the DEM keep elevation_reason=outside_dem",
    )
    args = parser.parse_args()
    from .areas import get_area

    spec = get_area(args.area)
    summaries = [
        build_elevation_exports(path, args.output_dir, args.dem)
        for path in (spec.motorbike_graph, spec.drive_graph)
    ]
    report = json.dumps(summaries, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    summary_name = (
        "summary.json"
        if spec.area_id == "binh_thanh"
        else f"{spec.area_id}.summary.json"
    )
    (args.output_dir / summary_name).write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()

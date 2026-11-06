"""Compare an entire local day on identical M2 roads and calibrated tide."""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import json
import math
from pathlib import Path

from . import gee_rain, open_meteo
from .area_config import atomic_json, fingerprint, load_area_config
from .area_inputs import prepare_area_inputs
from .harmonic_tide import load_model
from .response_groups import predict_area
from .road_provider import M2RoadProvider
from .zoning import build_area_mapping

LOCAL = timezone(timedelta(hours=7))


def pixel(lat, lon):
    # Exact centres for the explicit 0.1-degree GRID_TRANSFORM used by fetch_rain.
    return round(math.floor(lat * 10) / 10 + .05, 6), round(math.floor(lon * 10) / 10 + .05, 6)


def compare(day, output, tide_model):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    config = load_area_config("configs/areas/binh_thanh_m2.json")
    model = load_model(tide_model)
    start = datetime.fromisoformat(day).replace(tzinfo=LOCAL)
    times = [start + timedelta(hours=h) for h in range(24)]
    begin, end = (start - timedelta(hours=1)).astimezone(timezone.utc), times[-1].astimezone(timezone.utc)
    roads = M2RoadProvider().load_edges("binh_thanh")
    mapping = build_area_mapping(config, roads, output / "mapping")
    rawdir = output / "raw"
    rawdir.mkdir(exist_ok=True)
    om, gs = {}, {}

    def archived(key, fetch):
        path = rawdir / (fingerprint(key) + ".json")
        if path.exists():
            record = json.loads(path.read_text(encoding="utf-8"))
        else:
            try:
                record = {"key": key, "response": fetch()}
            except (ValueError, OSError) as exc:
                record = {"key": key, "error": str(exc)}
            record["retrieved_at"] = datetime.now(timezone.utc).isoformat()
            atomic_json(path, record)
        return record

    urls = sorted({open_meteo.request_url("rain", z["representative_lat"], z["representative_lon"],
                                        begin.date(), end.date()) for z in mapping["zones"]})
    def download_om(url):
        return url, archived({"url": url}, lambda: open_meteo.fetch_json(url))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i, (url, record) in enumerate(pool.map(download_om, urls), 1):
            om[url] = record
            if i % 20 == 0:
                print(f"Open-Meteo archived {i}/{len(urls)} points", flush=True)
    cells = sorted({pixel(z["representative_lat"], z["representative_lon"]) for z in mapping["zones"]})
    for lat, lon in cells:
        gs[lat, lon] = archived({"provider": "gee-gsmap", "lat": lat, "lon": lon,
                                "start": begin.isoformat(), "end": end.isoformat(),
                                "sampling_transform": gee_rain.GRID_TRANSFORM},
                               lambda: gee_rain.fetch_rain(lat, lon, begin, end, provider="gee-gsmap"))
        print(f"GSMaP archived cell {lat},{lon}", flush=True)

    def response(record):
        if "error" in record:
            raise ValueError(record["error"])
        return record["response"]

    def om_fetch(url, **kwargs):
        from urllib.parse import parse_qs, urlsplit
        q = parse_qs(urlsplit(url).query)
        full = open_meteo.request_url("rain", float(q["latitude"][0]), float(q["longitude"][0]),
                                     begin.date(), end.date())
        return response(om[full])

    def gee_fetch(lat, lon, *args, **kwargs):
        return response(gs[pixel(lat, lon)])

    summaries, zone_rows = [], []
    with gzip.open(output / "edge_comparison.csv.gz", "wt", newline="", encoding="utf-8") as f:
        fields = ["time_local", "edge_id", "name", "open_meteo_h_m", "gsmap_h_m", "delta_gsmap_minus_open_meteo_m"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for at in times:
            predictions, inputs = {}, {}
            summary = {"time_local": at.isoformat(), "tide_phu_an_m": model.predict([at])[0]}
            for provider, label in (("open-meteo", "open_meteo"), ("gee-gsmap", "gsmap")):
                inp = prepare_area_inputs(mapping, config, at=at, rain_source=provider,
                                          tide_source="harmonic", tide_model=tide_model,
                                          fetcher=om_fetch, gee_fetcher=gee_fetch, request_pause_s=0)
                pred = predict_area(mapping, inp, config)
                inputs[label], predictions[label] = inp, pred
                zones = [v["properties"] for v in pred["zone_summary"]["features"]]
                known = sum(z["known_length_m"] for z in zones)
                total = sum(z["total_length_m"] for z in zones)
                mean = sum(z["known_length_m"] * (z["known_mean_length_weighted_m"] or 0) for z in zones) / known if known else None
                maxima = [z["known_max_depth_m"] for z in zones if z["known_max_depth_m"] is not None]
                summary.update({label + "_known_mean_length_weighted_m": mean,
                                label + "_known_max_m": max(maxima) if maxima else None,
                                label + "_coverage_fraction": known / total if total else 0,
                                label + "_available_edges": pred["metrics"]["edge_count_with_depth"]})
                atomic_json(output / "inputs" / f"{at.hour:02d}_{label}.json", inp)
            left, right = (summary[k + "_known_mean_length_weighted_m"] for k in ("open_meteo", "gsmap"))
            summary["delta_mean_gsmap_minus_open_meteo_m"] = right - left if left is not None and right is not None else None
            summaries.append(summary)
            other = {r["edge_id"]: r for r in predictions["gsmap"]["edge_depths"]}
            for edge in predictions["open_meteo"]["edge_depths"]:
                a, b = edge["h_telemetry_m"], other[edge["edge_id"]]["h_telemetry_m"]
                writer.writerow(dict(zip(fields, [at.isoformat(), edge["edge_id"], edge["name"], a, b,
                                                  b - a if a is not None and b is not None else None])))
            for index, zone in enumerate(mapping["zones"]):
                row = {"time_local": at.isoformat(), "zone_id": zone["zone_id"]}
                for label in ("open_meteo", "gsmap"):
                    inp = inputs[label]
                    z = predictions[label]["zone_summary"]["features"][index]["properties"]
                    row[label + "_rain_mm"] = inp["rain_sources"][inp["zone_rain_sources"][zone["zone_id"]]]["rainfall_mm"]
                    row[label + "_h_mean_m"] = z["known_mean_length_weighted_m"]
                    row[label + "_coverage_fraction"] = z["coverage_fraction"]
                zone_rows.append(row)
            print(f"Calculated {at.hour:02d}:00: OM mean={left}, GSMaP mean={right}", flush=True)
    for name, rows in (("hourly_comparison.csv", summaries), ("zone_comparison.csv", zone_rows)):
        with (output / name).open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    manifest = {"date_local": day, "timezone": "UTC+07:00", "hours": 24,
                "rain_window": "one hour preceding each timestamp (00:00 includes previous day)",
                "config": config, "graph_version": mapping["graph_version"],
                "tide_metadata": model.metadata, "routing_ready": False,
                "statistics_basis": "length-weighted available in-area physical segments, directed fallback",
                "road_edge_count": len(roads["edges"]), "zone_count": len(mapping["zones"]),
                "gsmap_cells": cells, "gsmap_sampling": "same explicit 0.1-degree pixel, fetched once at its centre",
                "rain_errors": [r for r in list(om.values()) + list(gs.values()) if "error" in r],
                "limitations": ["unverified +0.89m tide datum scenario", "UTide 2026 not independently validated",
                                "no drainage or retained-water state", "not observed flood depths"],
                "hourly": summaries}
    atomic_json(output / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--tide-model", default="data/flood/phu_an_2022/calibrated/model.json")
    args = parser.parse_args()
    compare(args.date, args.output, args.tide_model)


if __name__ == "__main__":
    main()

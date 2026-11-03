"""Run area H_water on fixture roads or the offline M2 graph."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from time import perf_counter

from .area_config import load_area_config, validate_area_config
from .area_inputs import prepare_area_inputs
from .response_groups import effective_parameters, predict_area
from .road_provider import FixtureRoadProvider, M2RoadProvider
from .snapshot import lookup_edge_depth, publish_snapshot
from .zoning import build_area_mapping


def run_area(*, config, road_provider, at, output="data/flood/areas", road_source="fixture",
             elevation_mode="provided", rain_source="open-meteo", phu_an_csv=None,
             mode="historical_reconstruction", run_issued_at=None, data_revision="archive-v1",
             refresh=False, fetcher=None, rain_forecasts=()):
    started = perf_counter()
    config = validate_area_config(deepcopy(config))
    if mode not in {"historical_reconstruction", "forecast"}:
        raise ValueError("Unknown M5 mode")
    if elevation_mode not in {"provided", "assumed"} or road_source not in {"fixture", "m2"}:
        raise ValueError("Invalid elevation_mode or road_source")
    if rain_source != "open-meteo":
        raise ValueError("H_water requires Open-Meteo rainfall")
    if not phu_an_csv:
        raise ValueError("Provide the Phu An CSV for the selected mode with --phu-an-csv")
    if mode == "forecast" and not run_issued_at:
        raise ValueError("Forecast requires --as-of")
    roads = road_provider.load_edges(config["area_id"])
    area_root = Path(output) / config["area_id"]
    mapping = build_area_mapping(config, roads, area_root / "mapping")
    for key, valid in (("edge_overrides", {e["edge_id"] for e in roads["edges"]}),
                       ("zone_overrides", {z["zone_id"] for z in mapping["zones"]})):
        unknown = set(config.get(key, {})) - valid
        if unknown:
            raise ValueError(f"Unknown IDs in {key}: {sorted(unknown)}")
    # Resolve all parameters before fetching data, including the selected elevation mode.
    edge_index = {e["edge_id"]: e for e in roads["edges"]}
    for piece in mapping["pieces"]:
        effective_parameters(config, edge_index[piece["parent_edge_id"]], piece["zone_id"], elevation_mode)
    mapped = perf_counter()
    extra = {"fetcher": fetcher, "request_pause_s": 0} if fetcher else {}
    inputs = prepare_area_inputs(mapping, config, at=at, run_issued_at=run_issued_at, mode=mode,
                                 rain_source=rain_source, phu_an_csv=phu_an_csv,
                                  cache_dir=area_root / "rain_cache", data_revision=data_revision,
                                  refresh=refresh, rain_forecasts=rain_forecasts, **extra)
    prepared = perf_counter()
    predictions = predict_area(mapping, inputs, config, elevation_mode=elevation_mode)
    calculated = perf_counter()
    path, manifest = publish_snapshot(output, config, mapping, inputs, predictions, road_source=road_source,
                                      elevation_mode=elevation_mode,
                                      timings={"mapping": mapped - started, "prepare_inputs": prepared - mapped,
                                               "prediction": calculated - prepared, "before_export": calculated - started})
    return {"snapshot_path": str(path.resolve()), "map_path": str((path / "map.html").resolve()),
            "rain_map_path": str((path / "rain-map.svg").resolve()),
            "manifest": manifest}


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Area H_water: M2 or fixture roads, shared rainfall/Phu An, offline map")
    parser.add_argument("--area-config", help="Override the area config selected by --road-source")
    parser.add_argument("--road-source", choices=("fixture", "m2"), default="fixture")
    parser.add_argument("--fixture-path", default="tests/fixtures/area_roads.json")
    parser.add_argument("--at", "--valid-at", help="Target ISO timestamp including timezone")
    parser.add_argument("--mode", choices=("historical_reconstruction", "forecast"), default="historical_reconstruction")
    parser.add_argument("--run-issued-at", "--as-of", help="Forecast availability cutoff including timezone")
    parser.add_argument("--elevation-mode", choices=("provided", "assumed"), default="provided")
    parser.add_argument("--assumed-elevation-m", type=float, help="Area default; edge/zone overrides still take precedence")
    parser.add_argument("--rain-window-hours", type=float)
    parser.add_argument("--rain-source", choices=("open-meteo",), default="open-meteo")
    parser.add_argument("--phu-an-csv", help="Phu An observed CSV for history or forecast CSV for forecast mode")
    parser.add_argument("--rain-forecast", action="append", default=[],
                        help="Saved Open-Meteo forecast capture; repeat to supply older/newer editions")
    parser.add_argument("--data-revision", default="archive-v1", help="Part of the weather cache key; change to isolate a new revision")
    parser.add_argument("--refresh", action="store_true", help="Refresh weather even if the 24h cache is warm")
    parser.add_argument("--output", default="data/flood/areas")
    parser.add_argument("--snapshot", help="Existing snapshot directory for lookup (no network)")
    parser.add_argument("--edge-id", help="Lookup one input edge in --snapshot")
    args = parser.parse_args()
    try:
        if args.snapshot or args.edge_id:
            if not args.snapshot or not args.edge_id:
                raise ValueError("Lookup requires both --snapshot and --edge-id")
            print(json.dumps(lookup_edge_depth(args.snapshot, args.edge_id), ensure_ascii=False, indent=2))
            return 0
        if not args.at:
            raise ValueError("Supply --at including timezone")
        default_config = ("configs/areas/binh_thanh_m2.json" if args.road_source == "m2"
                          else "configs/areas/binh_thanh.json")
        config = load_area_config(args.area_config or default_config)
        if args.assumed_elevation_m is not None:
            if args.elevation_mode != "assumed":
                raise ValueError("--assumed-elevation-m requires --elevation-mode assumed")
            config.setdefault("defaults", {})["assumed_elevation_m"] = args.assumed_elevation_m
        if args.rain_window_hours is not None:
            config["rain_window_hours"] = args.rain_window_hours
        provider = FixtureRoadProvider(args.fixture_path) if args.road_source == "fixture" else M2RoadProvider()
        result = run_area(config=config, road_provider=provider, at=args.at, output=args.output,
                          road_source=args.road_source, elevation_mode=args.elevation_mode,
                          mode=args.mode, run_issued_at=args.run_issued_at, rain_source=args.rain_source,
                          phu_an_csv=args.phu_an_csv,
                          data_revision=args.data_revision, refresh=args.refresh, rain_forecasts=args.rain_forecast)
        manifest = result["manifest"]
        print(json.dumps({"snapshot_id": manifest["snapshot_id"], "status": manifest["status"],
                          "model_status": manifest["model_status"], "mode": manifest["mode"],
                          "road_source": manifest["road_source"], "rain_source": manifest["rain_source"],
                          "rain_model": manifest["rain_model"],
                          "metrics": manifest["metrics"], "snapshot_path": result["snapshot_path"],
                          "map_path": result["map_path"], "rain_map_path": result["rain_map_path"]},
                         ensure_ascii=False, indent=2))
        return 2 if manifest["status"] == "NO_DATA" else 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())

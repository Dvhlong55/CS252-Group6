"""Run area H_water on fixture roads or the offline M2 graph."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from time import perf_counter

from .area_config import (
    DEFAULT_AREA_ID,
    load_area_config,
    resolve_area_config_path,
    validate_area_config,
)
from .area_inputs import prepare_area_inputs
from .forecast import RAIN_PROVIDERS, validate_rain_source
from .response_groups import effective_parameters, predict_area
from .road_provider import FixtureRoadProvider, M2RoadProvider
from .snapshot import lookup_edge_depth, publish_snapshot
from .water_depth import _utc
from .zoning import build_area_mapping


def run_area(*, config, road_provider, at, output="data/flood/areas", road_source="fixture",
             elevation_mode="provided", rain_source="open-meteo", phu_an_csv=None,
             mode="historical_reconstruction", run_issued_at=None, data_revision="archive-v1",
             refresh=False, fetcher=None, rain_forecasts=(), edge_id=None,
             tide_source=None, tide_model=None, gee_project=None, gee_fetcher=None):
    started = perf_counter()
    at = _utc(at)
    config = validate_area_config(deepcopy(config))
    if mode not in {"historical_reconstruction", "forecast"}:
        raise ValueError("Unknown M5 mode")
    if elevation_mode not in {"provided", "assumed"} or road_source not in {"fixture", "m2"}:
        raise ValueError("Invalid elevation_mode or road_source")
    validate_rain_source(mode, rain_source)
    if not phu_an_csv and not tide_model:
        raise ValueError("Provide --tide-model for harmonic tide or --phu-an-csv for bulletin data")
    if mode == "forecast" and not run_issued_at:
        raise ValueError("Forecast requires --as-of")
    roads = road_provider.load_edges(config["area_id"])
    area_root = Path(output) / config["area_id"]
    edge_index = {e["edge_id"]: e for e in roads["edges"]}
    unknown = set(config.get("edge_overrides", {})) - edge_index.keys()
    if unknown:
        raise ValueError(f"Unknown IDs in edge_overrides: {sorted(unknown)}")
    if edge_id is None:
        mapping = build_area_mapping(config, roads, area_root / "mapping")
        unknown = set(config.get("zone_overrides", {})) - {z["zone_id"] for z in mapping["zones"]}
        if unknown:
            raise ValueError(f"Unknown IDs in zone_overrides: {sorted(unknown)}")
    else:
        if edge_id not in edge_index:
            raise KeyError(f"Unknown edge_id in graph: {edge_id}")
        mapping = build_area_mapping(config, {**roads, "edges": [edge_index[edge_id]]})
    # Resolve all parameters before fetching data, including the selected elevation mode.
    for piece in mapping["pieces"]:
        effective_parameters(config, edge_index[piece["parent_edge_id"]], piece["zone_id"], elevation_mode)
    mapped = perf_counter()
    extra = {"fetcher": fetcher, "request_pause_s": 0} if fetcher else {}
    inputs = prepare_area_inputs(mapping, config, at=at, run_issued_at=run_issued_at, mode=mode,
                                 rain_source=rain_source, phu_an_csv=phu_an_csv,
                                  cache_dir=area_root / "rain_cache", data_revision=data_revision,
                                  refresh=refresh, rain_forecasts=rain_forecasts,
                                  tide_source=tide_source, tide_model=tide_model,
                                  gee_project=gee_project, gee_fetcher=gee_fetcher, **extra)
    prepared = perf_counter()
    predictions = predict_area(mapping, inputs, config, elevation_mode=elevation_mode)
    if edge_id is not None:
        return {"telemetry": {
            **predictions["edge_depths"][0], "routing_ready": False,
            "forecast_policy": inputs.get("forecast_policy"),
            "tide_method": inputs["tide_metadata"].get("method"),
        }}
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
    parser = argparse.ArgumentParser(description="M5 H_telemetry: area snapshot or direct edge estimate")
    parser.add_argument("--area", default=DEFAULT_AREA_ID, help="Configured area_id (e.g. binh_thanh, hcmc)")
    parser.add_argument("--area-config", help="Override the area config selected by --area and --road-source")
    parser.add_argument("--road-source", choices=("fixture", "m2"), default="fixture")
    parser.add_argument("--fixture-path", default="tests/fixtures/area_roads.json")
    parser.add_argument("--at", "--valid-at", "--t0", help="Target t0 ISO timestamp including timezone")
    parser.add_argument("--mode", choices=("historical_reconstruction", "forecast"), default="historical_reconstruction")
    parser.add_argument("--run-issued-at", "--as-of", help="Forecast availability cutoff including timezone")
    parser.add_argument("--elevation-mode", choices=("provided", "assumed"), default="provided")
    parser.add_argument("--assumed-elevation-m", type=float, help="Area default; edge/zone overrides still take precedence")
    datum_policy = parser.add_mutually_exclusive_group()
    datum_policy.add_argument("--allow-assumed-tide-datum", action="store_true",
                              help="Scenario only: use the configured tide offset when datum alignment is unverified")
    datum_policy.add_argument("--require-matching-tide-datum", action="store_false", dest="allow_assumed_tide_datum",
                              help="Require matching tide and road datums even if the area enables a scenario")
    parser.set_defaults(allow_assumed_tide_datum=None)
    parser.add_argument("--rain-window-hours", type=float)
    parser.add_argument("--rain-source", choices=RAIN_PROVIDERS, default="gee-gsmap")
    parser.add_argument("--gee-project", help="Earth Engine enabled Cloud project; defaults to GEE_PROJECT")
    parser.add_argument("--tide-source", choices=("harmonic", "phu-an-csv"),
                        help="Defaults to harmonic; passing --phu-an-csv selects the CSV source")
    parser.add_argument("--tide-model", help="Phu An UTide model JSON from harmonic_tide fit")
    parser.add_argument("--phu-an-csv", help="Phu An observed CSV for history or forecast CSV for forecast mode")
    parser.add_argument("--rain-forecast", action="append", default=[],
                        help="Saved forecast capture from --rain-source; repeat for older/newer editions")
    parser.add_argument("--data-revision", default="archive-v1", help="Part of the weather cache key; change to isolate a new revision")
    parser.add_argument("--refresh", action="store_true", help="Refresh weather even if the 24h cache is warm")
    parser.add_argument("--output", default="data/flood/areas")
    parser.add_argument("--snapshot", help="Existing snapshot directory for lookup (no network)")
    parser.add_argument("--edge-id", help="Lookup in --snapshot, or estimate one graph edge directly at --at")
    args = parser.parse_args()
    try:
        if args.snapshot:
            if not args.edge_id:
                raise ValueError("Snapshot lookup requires --edge-id")
            row = lookup_edge_depth(args.snapshot, args.edge_id, t0=args.at)
            print(json.dumps(row, ensure_ascii=False, indent=2))
            return 2 if row["h_telemetry_m"] is None else 0
        if not args.at:
            raise ValueError("Supply --at including timezone")
        default_config = resolve_area_config_path(args.area, road_source=args.road_source)
        config = load_area_config(args.area_config or default_config)
        if args.allow_assumed_tide_datum is not None:
            config["allow_assumed_tide_datum"] = args.allow_assumed_tide_datum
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
                          tide_source=args.tide_source or ("phu-an-csv" if args.phu_an_csv else "harmonic"),
                          tide_model=args.tide_model, gee_project=args.gee_project,
                          data_revision=args.data_revision, refresh=args.refresh, rain_forecasts=args.rain_forecast,
                          edge_id=args.edge_id)
        if args.edge_id is not None:
            row = result["telemetry"]
            print(json.dumps(row, ensure_ascii=False, indent=2))
            return 2 if row["h_telemetry_m"] is None else 0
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

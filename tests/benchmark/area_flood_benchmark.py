"""Offline benchmark: replicated synthetic roads, instrumented mock HTTP transport.

Run from repo root: python -m tests.benchmark.area_flood_benchmark --copies 100
This measures local code/cache costs, not real network latency or forecast accuracy.
"""

import argparse
from copy import deepcopy
from pathlib import Path
import tempfile
from time import perf_counter
import tracemalloc

from src.flood_predictor.area_config import atomic_json, load_area_config, read_json
from src.flood_predictor.area_inputs import prepare_area_inputs
from src.flood_predictor.response_groups import predict_area
from src.flood_predictor.water_depth import calculate_h_water
from src.flood_predictor.zoning import build_area_mapping


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copies", type=int, default=100)
    parser.add_argument("--output", default="data/flood/benchmarks/area_flood.json")
    args = parser.parse_args()
    if args.copies < 1:
        parser.error("copies must be positive")
    config = load_area_config("configs/areas/binh_thanh.json")
    roads = read_json("tests/fixtures/area_roads.json")
    base = roads["edges"]
    roads["edges"] = []
    for i in range(args.copies):
        for original in base:
            edge = deepcopy(original)
            edge["edge_id"] += f"-{i}"
            if edge.get("physical_segment_id"):
                edge["physical_segment_id"] += f"-{i}"
            roads["edges"].append(edge)
            if original["edge_id"] in config["edge_overrides"]:
                config["edge_overrides"][edge["edge_id"]] = config["edge_overrides"][original["edge_id"]]
    raw = read_json("tests/fixtures/area_rain.json")["sources"]["rain-west"]
    def fetcher(url, on_attempt):
        on_attempt()
        return deepcopy(raw)
    report = {"transport": "mock; no real HTTP or network latency", "copies": args.copies}
    tracemalloc.start()
    with tempfile.TemporaryDirectory() as directory:
        for run in ("cold", "warm"):
            started = perf_counter()
            mapping = build_area_mapping(config, roads, Path(directory) / "mapping")
            mapped = perf_counter()
            inputs = prepare_area_inputs(mapping, config, at="2026-02-21T07:00:00+07:00",
                       rain_source="open-meteo", phu_an_csv="tests/fixtures/area_phu_an_observed.csv",
                       cache_dir=Path(directory) / "rain", fetcher=fetcher, request_pause_s=0)
            prepared = perf_counter()
            result = predict_area(mapping, inputs, config)
            predicted = perf_counter()
            count = 0
            for feature in result["edge_pieces"]["features"]:
                params = feature["properties"]["effective_parameters"]
                if all(v is not None for v in params.values()):
                    args_for_formula = {k: v for k, v in params.items() if k != "local_tide_transfer_id"}
                    key = feature["properties"]["rain_source_key"]
                    baseline = calculate_h_water(**args_for_formula, tide_level_m=inputs["tide_level_m"],
                                rainfall_mm=inputs["rain_sources"][key]["rainfall_mm"], duration_hours=1)
                    if baseline.h_water_m != feature["properties"]["h_water_m"]:
                        raise AssertionError("Grouped prediction differs from per-piece baseline")
                    count += 1
            report[run] = {**inputs["metrics"], **result["metrics"], "mapping_cache_hit": mapping["cache_hit"],
                           "mapping_seconds": mapped - started, "input_seconds": prepared - mapped,
                           "grouping_and_aggregation_seconds": predicted - prepared,
                           "independent_formula_count": count, "matches_independent_baseline": True}
    _, report["peak_python_allocated_bytes"] = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    report["memory_note"] = "tracemalloc Python allocations only; excludes native GEOS/PROJ and process RSS"
    atomic_json(args.output, report)
    import json
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

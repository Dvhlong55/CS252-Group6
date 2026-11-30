"""Publish immutable artifacts first, then atomically move the latest pointer."""

import csv
from datetime import datetime, timezone
import hashlib
from pathlib import Path
from uuid import uuid4

from .area_config import atomic_json, fingerprint, read_json
from .map_export import export_map, export_overview
from .water_depth import _utc


def publish_snapshot(output, config, mapping, inputs, predictions, *, road_source,
                     elevation_mode, timings=None):
    expected = {e["edge_id"] for e in mapping["road_input"]["edges"]}
    rows = predictions["edge_depths"]
    if len(rows) != len(expected) or {row["edge_id"] for row in rows} != expected:
        raise ValueError("Snapshot edge coverage mismatch")
    snapshot_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:12]
    area_root = Path(output) / config["area_id"]
    final = area_root / "snapshots" / snapshot_id
    stage = final.with_name(".pending_" + snapshot_id)
    stage.mkdir(parents=True, exist_ok=False)
    available = predictions["metrics"]["edge_count_with_depth"]
    scenario = config.get("allow_assumed_tide_datum", False)
    manifest = {"schema_version": "1.0", "snapshot_id": snapshot_id, "area_id": config["area_id"],
                "time_utc": inputs["time_utc"], "run_issued_at": inputs["run_issued_at"], "mode": inputs["mode"],
                "status": "COMPLETE" if available == len(rows) else "PARTIAL" if available else "NO_DATA",
                "model_status": "UNCALIBRATED", "model_version": "b0-v1", "road_source": road_source,
                "output_quantity": "h_telemetry_m",
                "rain_source": inputs["rain_source"],
                "rain_model": inputs["rain_model"],
                "tide_source": inputs.get("tide_source", "phu-an-csv"),
                "tide_metadata": inputs["tide_metadata"],
                "elevation_mode": elevation_mode, "graph_version": mapping["graph_version"],
                "elevation_metadata": mapping["road_input"].get("elevation_metadata"),
                "tide_datum_policy": "assumed_offset_scenario" if scenario else "require_matching_datum",
                "mapping_version": mapping["mapping_version"], "mapping_cache_hit": mapping["cache_hit"],
                "polygon_source": config["polygon_source"], "polygon_version": config["polygon_version"],
                "parameter_version": config["parameter_version"], "config_sha256": fingerprint(config),
                "metrics": {**inputs["metrics"], **predictions["metrics"]}, "timings_seconds": timings or {},
                "source_revisions": {"tide": inputs["tide_source_key"], "rain": {
                    key: row["metadata"] for key, row in inputs["rain_sources"].items()}},
                "assumptions": ["Coverage refers only to the supplied road payload, not all real Binh Thanh roads.",
                    "Grid size is a computational partition, not the weather product resolution.",
                    "Elevation inherited from each edge; provided values may themselves be assumed.",
                    "Datum offsets, drainage and tidal connection are configured assumptions.",
                    "Phu An identity transfer; additive B0 with no retained water state or hydraulic simulation.",
                    ("Forecast uses one representative rain point and data selected at as_of."
                     if inputs["mode"] == "forecast" else
                     "Historical reconstruction may use observations issued after t0; not an as-issued forecast."),
                    "Partial edges have null H_water; known maximum is diagnostic only."]}
    if scenario:
        manifest["routing_ready"] = False
        manifest["default_tide_to_road_offset_m"] = config.get("defaults", {}).get("tide_to_road_offset_m")
        manifest["tide_datum_offset_reference"] = config.get("tide_datum_offset_reference")
        manifest["assumptions"].append("Unverified tide offset enabled for a scenario, not for routing.")
    for row in rows:
        row["snapshot_id"] = snapshot_id
    for layer in ("edge_pieces", "zone_summary"):
        for feature in predictions[layer]["features"]:
            feature["properties"]["snapshot_id"] = snapshot_id
    artifacts = {"edge_depths.json": rows, "edge_pieces.geojson": predictions["edge_pieces"],
                 "zone_summary.geojson": predictions["zone_summary"], "response_groups.json": predictions["response_groups"],
                 "inputs.json": inputs, "config.json": config, "road_input.json": mapping["road_input"]}
    for name, data in artifacts.items():
        atomic_json(stage / name, data)
    columns = ("edge_id", "graph_version", "snapshot_id", "time_utc", "h_water_m", "known_max_depth_m",
               "known_length_fraction", "total_length_m", "inside_length_m", "outside_length_m", "data_status", "model_status",
               "road_elevation_m", "elevation_source", "elevation_dataset", "vertical_datum",
               "elevation_reason", "tide_datum_assumed", "reason_codes", "valid_at", "mode",
               "h_telemetry_m", "tidal_depth_m", "rain_ponding_m", "governing_zone_id", "rain_window_hours")
    if inputs["mode"] == "forecast":
        columns += ("as_of", "forecast_lead_hours")
        manifest["as_of"] = inputs["run_issued_at"]
        manifest["valid_at"] = inputs["time_utc"]
        manifest["tide_metadata"] = inputs["tide_metadata"]
        manifest["forecast_policy"] = inputs["forecast_policy"]
        manifest["routing_ready"] = False
        hourly = inputs["hourly_forecast"]
        with (stage / "hourly_forecast.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=("as_of", *hourly[0]))
            writer.writeheader()
            writer.writerows({"as_of": manifest["as_of"], **row} for row in hourly)
    with (stage / "edge_depths.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    export_map(stage / "map.html", predictions, manifest, inputs)
    export_overview(stage / "map-overview.svg", predictions["edge_pieces"], manifest, inputs)
    export_overview(stage / "rain-map.svg", predictions["edge_pieces"], manifest, inputs,
                    rain_zones=predictions["zone_summary"])
    # Read back serialized JSON and verify complete edge identity before publishing.
    if {e["edge_id"] for e in read_json(stage / "edge_depths.json")} != expected:
        raise ValueError("Serialized snapshot coverage mismatch")
    for name in artifacts:
        read_json(stage / name)
    manifest["artifacts"] = {path.name: {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                       "bytes": path.stat().st_size} for path in sorted(stage.iterdir())}
    atomic_json(stage / "manifest.json", manifest)
    stage.rename(final)
    pointer = "latest_forecast" if inputs["mode"] == "forecast" else "latest"
    pointer += "_scenario.json" if scenario else ".json"
    atomic_json(area_root / pointer, {"snapshot_id": snapshot_id, "relative_path": f"snapshots/{snapshot_id}",
                                           "time_utc": inputs["time_utc"], "status": manifest["status"]})
    return final, manifest


class SnapshotReader:
    """Verify snapshot integrity once and serve O(1) edge lookups."""

    def __init__(self, snapshot_path):
        self.directory = Path(snapshot_path)
        self.manifest = read_json(self.directory / "manifest.json")
        self.time_utc = _utc(self.manifest["time_utc"])
        edge_file = self.directory / "edge_depths.json"
        raw_bytes = edge_file.read_bytes()
        if hashlib.sha256(raw_bytes).hexdigest() != self.manifest["artifacts"]["edge_depths.json"]["sha256"]:
            raise ValueError("Snapshot integrity mismatch")
        rows = read_json(edge_file)
        self._by_edge_id = {row["edge_id"]: {"h_telemetry_m": row["h_water_m"], **row} for row in rows}

    def lookup(self, edge_id, *, t0=None):
        requested = _utc(t0) if t0 is not None else None
        if requested is not None and requested != self.time_utc:
            raise ValueError("Snapshot timestamp does not match requested t0; calculate a new estimate")
        try:
            return dict(self._by_edge_id[edge_id])
        except KeyError:
            raise KeyError(f"Unknown edge_id in snapshot: {edge_id}") from None

    def __len__(self):
        return len(self._by_edge_id)


def lookup_edge_depth(snapshot_path, edge_id, *, t0=None):
    """Read a snapshot, optionally requiring its time to equal the requested t0.

    This is an exact-time lookup, with no interpolation or weather API access.
    For repeated lookups against the same snapshot, prefer ``SnapshotReader``.
    """
    return SnapshotReader(snapshot_path).lookup(edge_id, t0=t0)

"""Exact response grouping, edge aggregation and physical-length zone summaries."""

from collections import defaultdict
from dataclasses import asdict

from .area_config import fingerprint
from .forecast import validate_rain_source
from .water_depth import calculate_h_water
from .zoning import LENGTH_TOLERANCE_M

HYDRO_FIELDS = ("basin_connected", "drainage_capacity_mm_h", "tide_to_road_offset_m", "local_tide_transfer_id", "runoff_accumulation_ratio")


def _edge_midpoint_lonlat(edge):
    geom = edge.get("geometry")
    if not isinstance(geom, dict):
        return None
    coords = geom.get("coordinates")
    if not coords:
        return None
    if geom.get("type") == "LineString" and isinstance(coords[0], (list, tuple)):
        pt = coords[len(coords) // 2]
        return float(pt[0]), float(pt[1])
    if geom.get("type") == "MultiLineString" and coords[0]:
        line = coords[0]
        pt = line[len(line) // 2]
        return float(pt[0]), float(pt[1])
    return None


def match_subregion_overrides(config, edge=None, *, lon=None, lat=None):
    """Return matching ``(subregion_id, parameters)`` pairs for a point or edge midpoint."""
    entries = config.get("subregion_overrides")
    if not entries:
        return []
    if (lon is None or lat is None) and edge is not None:
        mid = _edge_midpoint_lonlat(edge)
        if mid is not None:
            lon, lat = mid
    if lon is None or lat is None:
        return []
    matches = []
    pt = None
    for entry in entries:
        bbox = entry.get("bbox")
        if bbox is not None:
            west, south, east, north = bbox
            if not (west <= lon <= east and south <= lat <= north):
                continue
        poly = entry.get("polygon")
        if poly is not None:
            from shapely.geometry import Point, shape as _shape
            if pt is None:
                pt = Point(lon, lat)
            if not _shape(poly).covers(pt):
                continue
        matches.append((entry["id"], entry["parameters"]))
    return matches


def effective_parameters(config, edge, zone_id, elevation_mode, *, subregion_matches=None):
    values, provenance = {}, {}
    layers = [("area_default", config.get("defaults", {}))]
    if subregion_matches is None and config.get("subregion_overrides"):
        subregion_matches = match_subregion_overrides(config, edge)
    for sub_id, sub_patch in (subregion_matches or ()):
        layers.append((f"subregion:{sub_id}", sub_patch))
    layers.append((f"zone:{zone_id}", config.get("zone_overrides", {}).get(zone_id, {})))
    layers.append((f"edge:{edge['edge_id']}", config.get("edge_overrides", {}).get(edge["edge_id"], {})))
    for origin, patch in layers:
        values.update(patch)
        provenance.update({key: origin for key in patch})
    result = {name: values.get(name) for name in HYDRO_FIELDS}
    # When enabled, let per-edge FABDEM topographic runoff ratio refine the flat area default
    # while still honoring explicit subregion/zone/edge overrides.
    if (
        config.get("use_edge_runoff_ratio", False)
        and provenance.get("runoff_accumulation_ratio") in (None, "area_default")
        and edge.get("topographic_runoff_ratio") is not None
    ):
        result["runoff_accumulation_ratio"] = float(edge["topographic_runoff_ratio"])
        provenance["runoff_accumulation_ratio"] = "payload:topographic_runoff_ratio"
    if result.get("runoff_accumulation_ratio") is None:
        result["runoff_accumulation_ratio"] = 1.0
        provenance["runoff_accumulation_ratio"] = "default_unit_ratio"
    if elevation_mode == "provided":
        result["road_elevation_m"] = edge["road_elevation_m"]
        provenance["road_elevation_m"] = "payload:inherited_edge_minimum"
    elif elevation_mode == "assumed":
        result["road_elevation_m"] = values.get("assumed_elevation_m")
        provenance["road_elevation_m"] = provenance.get("assumed_elevation_m", "missing")
    else:
        raise ValueError("Unsupported elevation_mode")
    return result, provenance


def predict_area(mapping, inputs, model_config, *, elevation_mode="provided"):
    product = {"historical_reconstruction": "archive", "forecast": "forecast"}.get(inputs["mode"])
    if product is None:
        raise ValueError("Unknown M5 mode")
    forecast_policy = inputs["forecast_policy"] if product == "forecast" else None
    validate_rain_source(inputs["mode"], inputs.get("rain_source"))
    if any(
        source["metadata"].get("provider") != inputs["rain_source"]
        or source["metadata"].get("product") != product
        for source in inputs["rain_sources"].values()
    ):
        raise ValueError("Rainfall metadata must match the selected provider and mode")
    edge_index = {edge["edge_id"]: edge for edge in mapping["road_input"]["edges"]}
    tide_datums = set(inputs.get("tide_metadata", {}).get("vertical_datums", []))
    allow_assumed = model_config.get("allow_assumed_tide_datum", False)
    groups, pieces, edge_pieces, zone_pieces = {}, [], defaultdict(list), defaultdict(list)
    calculation_count = 0
    for piece in mapping["pieces"]:
        edge = edge_index[piece["parent_edge_id"]]
        params, provenance = effective_parameters(model_config, edge, piece["zone_id"], elevation_mode)
        datum = edge["vertical_datum"]
        check_datum = (elevation_mode == "provided" and params["basin_connected"] is True
                       and edge["elevation_source"] in ("estimated", "measured"))
        needs_alignment = check_datum and (datum == "unknown" or tide_datums != {datum})
        if check_datum and not needs_alignment:
            params["tide_to_road_offset_m"] = 0.0
            provenance["tide_to_road_offset_m"] = "matching_vertical_datum"
        datum_assumed = bool(needs_alignment and allow_assumed)
        rain_key = inputs["zone_rain_sources"][piece["zone_id"]]
        rain = inputs["rain_sources"][rain_key]
        identity = {"forcing_zone_id": piece["zone_id"], "rain_source_key": rain_key,
                    "tide_source_key": inputs["tide_source_key"], "parameters": params,
                    "drainage_model": model_config.get("drainage_model"),
                    "road_structure_class": edge["road_structure_class"], "layer": edge.get("layer"),
                    "vertical_datum": datum, "datum_unverified": needs_alignment,
                    "tide_datum_assumed": datum_assumed, "parameter_version": model_config["parameter_version"]}
        if edge["road_structure_class"] == "unknown":
            identity["unknown_edge_id"] = edge["edge_id"]
        group_id = fingerprint(identity)
        if group_id not in groups:
            missing = [f"MISSING_{name.upper()}" for name, value in params.items() if value is None]
            if (product == "forecast" and elevation_mode == "provided" and params["basin_connected"]
                    and edge["vertical_datum"] == "unknown"):
                missing.append("UNKNOWN_ROAD_VERTICAL_DATUM")
            elif needs_alignment and not datum_assumed:
                missing.append("UNVERIFIED_TIDE_DATUM")
            if forecast_policy is not None and not forecast_policy["within_horizon"]:
                missing.append("FORECAST_HORIZON_EXCEEDED")
            if missing:
                result = {"h_water_m": None, "tidal_depth_m": None, "rain_ponding_m": None,
                          "status": "NO_DATA", "reason_codes": missing}
            else:
                args = {k: v for k, v in params.items() if k != "local_tide_transfer_id"}
                result = asdict(calculate_h_water(**args, rainfall_mm=rain["rainfall_mm"],
                                tide_level_m=inputs["tide_level_m"], duration_hours=inputs["rain_window_hours"],
                                drainage_model=model_config.get("drainage_model")))
                calculation_count += 1
            if forecast_policy is not None:
                reasons = list(result["reason_codes"])
                if "MISSING_RAIN" in reasons:
                    reasons.append(rain["rain_method"])
                if "MISSING_TIDE" in reasons and inputs["tide_metadata"].get("reason"):
                    reasons.append(inputs["tide_metadata"]["reason"])
                result["reason_codes"] = reasons
            groups[group_id] = {**result, "h_telemetry_m": result["h_water_m"],
                                "response_group_id": group_id, "identity": identity,
                                "effective_parameters": params, "rainfall_mm": rain["rainfall_mm"],
                                "rain_method": rain["rain_method"], "model_status": "UNCALIBRATED",
                                "data_status": "AVAILABLE" if result["h_water_m"] is not None else "NO_DATA"}
        result = groups[group_id]
        properties = {k: v for k, v in piece.items() if k != "geometry"}
        properties.update({k: result[k] for k in ("response_group_id", "h_telemetry_m", "h_water_m", "tidal_depth_m",
                           "rain_ponding_m", "model_status", "data_status", "reason_codes")})
        properties.update(name=edge.get("name", edge["edge_id"]), effective_parameters=params,
                          tide_datum_assumed=datum_assumed,
                          elevation_dataset=edge.get("elevation_dataset") if elevation_mode == "provided" else None,
                          elevation_reason=edge.get("elevation_reason") if elevation_mode == "provided" else None,
                          parameter_provenance=provenance, elevation_mode=elevation_mode,
                          elevation_source=edge["elevation_source"] if elevation_mode == "provided" else "assumed",
                          vertical_datum=edge["vertical_datum"] if elevation_mode == "provided" else "scenario_assumed_datum",
                          road_structure_class=edge["road_structure_class"],
                          physical_segment_id=edge.get("physical_segment_id"),
                          time_utc=inputs["time_utc"], rain_source_key=rain_key,
                          tide_source_key=inputs["tide_source_key"])
        feature = {"type": "Feature", "geometry": piece["geometry"], "properties": properties}
        pieces.append(feature)
        edge_pieces[edge["edge_id"]].append(properties)
        zone_pieces[piece["zone_id"]].append(properties)
    edges = []
    for edge_id, edge in edge_index.items():
        parts, lengths = edge_pieces[edge_id], mapping["edge_lengths"][edge_id]
        known = [p for p in parts if p["h_water_m"] is not None]
        known_length = sum(p["length_m"] for p in known)
        deepest = max(known, key=lambda p: p["h_telemetry_m"], default=None)
        known_max = deepest["h_telemetry_m"] if deepest is not None else None
        reasons = {r for p in parts for r in p["reason_codes"]}
        if lengths["outside_length_m"] > LENGTH_TOLERANCE_M or not parts:
            reasons.add("OUTSIDE_AREA")
        available = bool(parts) and len(known) == len(parts) and not reasons
        governing = deepest if available else None
        edges.append({"edge_id": edge_id, "name": edge.get("name"), "graph_version": mapping["graph_version"],
                      "time_utc": inputs["time_utc"], "valid_at": inputs["time_utc"], "mode": inputs["mode"],
                      "h_telemetry_m": known_max if available else None, "h_water_m": known_max if available else None,
                      "tidal_depth_m": governing["tidal_depth_m"] if governing else None,
                      "rain_ponding_m": governing["rain_ponding_m"] if governing else None,
                      "governing_zone_id": governing["zone_id"] if governing else None,
                      "rain_window_hours": inputs["rain_window_hours"],
                      **({"as_of": inputs["run_issued_at"], "forecast_lead_hours": forecast_policy["lead_hours"]}
                         if forecast_policy is not None else {}),
                      "known_max_depth_m": known_max,
                      "road_elevation_m": edge["road_elevation_m"] if elevation_mode == "provided" else None,
                      "elevation_source": edge["elevation_source"] if elevation_mode == "provided" else "assumed",
                      "elevation_dataset": edge.get("elevation_dataset") if elevation_mode == "provided" else None,
                      "vertical_datum": edge["vertical_datum"] if elevation_mode == "provided" else "scenario_assumed_datum",
                      "elevation_reason": edge.get("elevation_reason") if elevation_mode == "provided" else None,
                      "tide_datum_assumed": any(p["tide_datum_assumed"] for p in parts),
                      "known_length_fraction": min(1.0, known_length / lengths["total_length_m"]),
                      **lengths, "model_status": "UNCALIBRATED", "data_status": "AVAILABLE" if available else "NO_DATA",
                      "reason_codes": sorted(reasons), "edge_piece_ids": [p["edge_piece_id"] for p in parts]})
    zone_features = []
    for zone in mapping["zones"]:
        parts = zone_pieces[zone["zone_id"]]
        # Sum pieces of each directed edge first, then deduplicate only declared
        # physical segments. Anonymous coincident edges remain separate.
        by_edge = defaultdict(list)
        for p in parts:
            by_edge[p["parent_edge_id"]].append(p)
        units = {}
        for edge_id, edge_parts in by_edge.items():
            physical = edge_index[edge_id].get("physical_segment_id")
            key = ("physical", physical) if physical else ("directed_edge", edge_id)
            summary = (sum(p["length_m"] for p in edge_parts), edge_parts[0]["h_water_m"])
            if key in units:
                previous = units[key]
                if abs(previous[0] - summary[0]) > LENGTH_TOLERANCE_M or previous[1] != summary[1]:
                    raise ValueError(f"Conflicting predictions for physical segment {physical} in {zone['zone_id']}")
            else:
                units[key] = summary
        total = sum(length for length, _ in units.values())
        available_units = [(length, depth) for length, depth in units.values() if depth is not None]
        known_length = sum(length for length, _ in available_units)
        known_max = max((depth for _, depth in available_units), default=None)
        known_mean = sum(length * depth for length, depth in available_units) / known_length if known_length else None
        complete = len(available_units) == len(units)
        properties = {"zone_id": zone["zone_id"], "h_max_m": known_max if complete else None,
                      "h_mean_length_weighted_m": known_mean if complete else None,
                      "known_max_depth_m": known_max, "known_mean_length_weighted_m": known_mean,
                      "coverage_fraction": known_length / total if total else 0,
                      "total_length_m": total, "known_length_m": known_length,
                      "statistics_basis": "declared_physical_segments_else_directed_edges",
                      "edge_count": len(by_edge), "piece_count": len(parts), "length_unit_count": len(units),
                      "data_status": "AVAILABLE" if complete else "NO_DATA", "model_status": "UNCALIBRATED"}
        zone_features.append({"type": "Feature", "geometry": zone["geometry"], "properties": properties})
    return {"edge_depths": edges, "response_groups": list(groups.values()),
            "edge_pieces": {"type": "FeatureCollection", "features": pieces},
            "zone_summary": {"type": "FeatureCollection", "features": zone_features},
            "metrics": {"edge_count_expected": len(edge_index), "edge_count_returned": len(edges),
                        "edge_count_with_depth": sum(e["h_water_m"] is not None for e in edges),
                        "piece_count": len(pieces), "zone_count": len(zone_features),
                        "response_group_count": len(groups), "formula_evaluation_count": calculation_count}}

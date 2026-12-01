"""Validated area/model configuration and deterministic JSON/cache helpers."""

import hashlib
import json
import os
import re
from pathlib import Path
from uuid import uuid4

from pyproj import CRS
from shapely.geometry import shape

from .water_depth import _number, validate_drainage_model

DEFAULT_AREA_ID = "binh_thanh"
DEFAULT_AREA_CONFIG_DIR = Path(__file__).resolve().parents[2] / "configs/areas"

PARAMETERS = {"basin_connected", "drainage_capacity_mm_h", "tide_to_road_offset_m",
              "local_tide_transfer_id", "assumed_elevation_m", "runoff_accumulation_ratio"}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def atomic_json(path, value, *, compact=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temp.open("w", encoding="utf-8") as stream:
            if compact:
                json.dump(value, stream, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            else:
                json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def validate_geometry(value, allowed):
    if not isinstance(value, dict) or value.get("type") not in allowed:
        raise ValueError(f"Geometry must be one of {sorted(allowed)}")

    def coordinates(items):
        if not isinstance(items, (list, tuple)) or not items:
            raise ValueError("Empty/malformed coordinates")
        if isinstance(items[0], (int, float)):
            if len(items) != 2:
                raise ValueError("Use 2D longitude/latitude coordinates; elevation is a separate field")
            x, y = items
            _number("longitude", x)
            _number("latitude", y)
            if not -180 <= x <= 180 or not -90 <= y <= 90:
                raise ValueError("Longitude/latitude out of range")
        else:
            for child in items:
                coordinates(child)
    coordinates(value.get("coordinates"))
    geometry = shape(value)
    if geometry.is_empty or not geometry.is_valid or geometry.length == 0:
        raise ValueError("Invalid or zero-length geometry")
    return geometry


def validate_parameters(values, *, allowed_tide_transfers=None):
    if not isinstance(values, dict) or set(values) - PARAMETERS:
        raise ValueError(f"Unsupported model parameters: {values}")
    for name, value in values.items():
        if value is None:
            continue  # Explicit missing is preserved, never replaced with a default.
        if name == "basin_connected":
            if not isinstance(value, bool):
                raise ValueError("basin_connected must be boolean")
        elif name == "local_tide_transfer_id":
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
                raise ValueError("local_tide_transfer_id must be a valid identifier")
            if value != "identity":
                if allowed_tide_transfers is None or value not in allowed_tide_transfers:
                    raise ValueError(
                        f"Unknown local_tide_transfer_id={value!r}; "
                        "only 'identity' or a configured tide_stations key is supported"
                    )
        else:
            _number(name, value, minimum=0 if name in ("drainage_capacity_mm_h", "runoff_accumulation_ratio") else None)


def validate_b1_parameters(warmup_hours, step_minutes, recession_scale):
    if warmup_hours is not None:
        _number("b1_warmup_hours", warmup_hours, minimum=0)
        if warmup_hours == 0:
            raise ValueError("b1_warmup_hours must be positive")
    if step_minutes is not None and (
        isinstance(step_minutes, bool) or not isinstance(step_minutes, int) or step_minutes <= 0
    ):
        raise ValueError("b1_step_minutes must be a positive integer")
    if recession_scale is not None:
        _number("b1_recession_scale", recession_scale, minimum=0)


def validate_area_config(config):
    if not isinstance(config, dict):
        raise ValueError("Area config must be an object")
    for name in ("area_id", "polygon_version", "parameter_version"):
        if not isinstance(config.get(name), str) or not config[name].strip():
            raise ValueError(f"Missing {name}")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", config["area_id"]):
        raise ValueError("area_id may contain only letters, digits, underscore and dash")
    if config.get("polygon_source") not in ("synthetic", "provided"):
        raise ValueError("Declare polygon_source=synthetic or provided")
    polygon = validate_geometry(config.get("polygon"), {"Polygon", "MultiPolygon"})
    crs = CRS.from_user_input(config.get("projected_crs"))
    if not crs.is_projected or any(a.unit_conversion_factor != 1 for a in crs.axis_info[:2]):
        raise ValueError("projected_crs must be projected with metre units")
    bounds = crs.area_of_use
    if bounds and not (bounds.west <= polygon.bounds[0] <= polygon.bounds[2] <= bounds.east
                       and bounds.south <= polygon.bounds[1] <= polygon.bounds[3] <= bounds.north):
        raise ValueError("Area polygon is outside the projected CRS area of use")
    for name in ("grid_size_m", "rain_window_hours", "max_tide_gap_hours"):
        _number(name, config.get(name), minimum=0)
        if config[name] == 0:
            raise ValueError(f"{name} must be positive")
    for name in ("forecast_max_lead_hours", "max_rain_capture_age_hours", "max_tide_bulletin_age_hours"):
        if name in config:
            _number(name, config[name], minimum=0)
            if config[name] == 0:
                raise ValueError(f"{name} must be positive")
    if config.get("phu_an_alert_level_m") is not None:
        _number("phu_an_alert_level_m", config["phu_an_alert_level_m"])
    if not isinstance(config.get("allow_assumed_tide_datum", False), bool):
        raise ValueError("allow_assumed_tide_datum must be boolean")
    origin = config.get("grid_origin_m")
    if not isinstance(origin, list) or len(origin) != 2:
        raise ValueError("grid_origin_m must be [x, y]")
    for v in origin:
        _number("grid origin", v)
    if config.get("outside_area_policy") != "no_data":
        raise ValueError("Declare outside_area_policy=no_data (retain all input edges)")
    if "rain_bias_correction" in config:
        from .rain_bias import validate_bias_config
        validate_bias_config(config["rain_bias_correction"])
    if "drainage_model" in config:
        validate_drainage_model(config["drainage_model"])
    if "forecast_location" in config and config["forecast_location"] is not None:
        loc = config["forecast_location"]
        if not isinstance(loc, dict):
            raise ValueError("forecast_location must be an object with latitude and longitude")
        lat, lon = loc.get("latitude"), loc.get("longitude")
        _number("forecast_location.latitude", lat)
        _number("forecast_location.longitude", lon)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("forecast_location latitude/longitude out of range")
    if "tide_station" in config and config["tide_station"] is not None:
        if not isinstance(config["tide_station"], str) or not config["tide_station"].strip():
            raise ValueError("tide_station must be a non-empty string")
    if "default_tide_model" in config and config["default_tide_model"] is not None:
        if not isinstance(config["default_tide_model"], str) or not config["default_tide_model"].strip():
            raise ValueError("default_tide_model must be a non-empty string")
    if "hydrology_mode" in config and config["hydrology_mode"] is not None:
        if config["hydrology_mode"] not in ("b0", "b1_stateful"):
            raise ValueError("hydrology_mode must be 'b0' or 'b1_stateful'")
    validate_b1_parameters(
        config.get("b1_warmup_hours"), config.get("b1_step_minutes"), config.get("b1_recession_scale")
    )
    if "max_grid_cells" in config and config["max_grid_cells"] is not None:
        max_cells = config["max_grid_cells"]
        if isinstance(max_cells, bool) or not isinstance(max_cells, int) or max_cells < 1:
            raise ValueError("max_grid_cells must be a positive integer")
    if "forecast_locations" in config and config["forecast_locations"] is not None:
        locs = config["forecast_locations"]
        if not isinstance(locs, list) or not locs:
            raise ValueError("forecast_locations must be a non-empty list of {latitude, longitude} objects")
        seen_loc_ids = set()
        for idx, item in enumerate(locs):
            if not isinstance(item, dict):
                raise ValueError("Each forecast_locations entry must be an object")
            loc_id = item.get("id", f"p{idx}")
            if not isinstance(loc_id, str) or not loc_id.strip():
                raise ValueError("forecast_locations.id must be a non-empty string")
            if loc_id in seen_loc_ids:
                raise ValueError(f"Duplicate forecast_locations.id={loc_id!r}")
            seen_loc_ids.add(loc_id)
            lat, lon = item.get("latitude"), item.get("longitude")
            _number("forecast_locations.latitude", lat)
            _number("forecast_locations.longitude", lon)
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("forecast_locations latitude/longitude out of range")
    allowed_tide_transfers = None
    if "tide_stations" in config and config["tide_stations"] is not None:
        stations = config["tide_stations"]
        if not isinstance(stations, dict) or not stations:
            raise ValueError("tide_stations must be a non-empty object")
        for sid, spec in stations.items():
            if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
                raise ValueError(f"Invalid tide_stations key: {sid!r}")
            if not isinstance(spec, dict):
                raise ValueError(f"tide_stations[{sid!r}] must be an object")
            if not isinstance(spec.get("station"), str) or not spec["station"].strip():
                raise ValueError(f"tide_stations[{sid!r}].station must be a non-empty string")
            if not isinstance(spec.get("model_path"), str) or not spec["model_path"].strip():
                raise ValueError(f"tide_stations[{sid!r}].model_path must be a non-empty string")
            if spec.get("latitude") is not None or spec.get("longitude") is not None:
                _number(f"tide_stations.{sid}.latitude", spec.get("latitude"))
                _number(f"tide_stations.{sid}.longitude", spec.get("longitude"))
                if not (-90 <= spec["latitude"] <= 90 and -180 <= spec["longitude"] <= 180):
                    raise ValueError(f"tide_stations[{sid!r}] latitude/longitude out of range")
        allowed_tide_transfers = set(stations.keys())
    validate_parameters(config.get("defaults", {}), allowed_tide_transfers=allowed_tide_transfers)
    if "subregion_overrides" in config and config["subregion_overrides"] is not None:
        subregions = config["subregion_overrides"]
        if not isinstance(subregions, list):
            raise ValueError("subregion_overrides must be a list of subregion objects")
        seen_sub_ids = set()
        for entry in subregions:
            if not isinstance(entry, dict):
                raise ValueError("Each subregion_overrides entry must be an object")
            sub_id = entry.get("id")
            if not isinstance(sub_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", sub_id):
                raise ValueError(f"Invalid subregion_overrides id: {sub_id!r}")
            if sub_id in seen_sub_ids:
                raise ValueError(f"Duplicate subregion_overrides id: {sub_id!r}")
            seen_sub_ids.add(sub_id)
            bbox = entry.get("bbox")
            poly = entry.get("polygon")
            if bbox is None and poly is None:
                raise ValueError(f"subregion_overrides[{sub_id!r}] requires bbox or polygon")
            if bbox is not None:
                if not isinstance(bbox, list) or len(bbox) != 4:
                    raise ValueError(f"subregion_overrides[{sub_id!r}].bbox must be [west, south, east, north]")
                for v in bbox:
                    _number(f"subregion_overrides.{sub_id}.bbox", v)
                if not (-180 <= bbox[0] <= bbox[2] <= 180 and -90 <= bbox[1] <= bbox[3] <= 90):
                    raise ValueError(f"subregion_overrides[{sub_id!r}].bbox out of range")
            if poly is not None:
                validate_geometry(poly, {"Polygon", "MultiPolygon"})
            validate_parameters(entry.get("parameters", {}), allowed_tide_transfers=allowed_tide_transfers)
    for level in ("zone_overrides", "edge_overrides"):
        if not isinstance(config.get(level, {}), dict):
            raise ValueError(f"{level} must be an object")
        for values in config.get(level, {}).values():
            validate_parameters(values, allowed_tide_transfers=allowed_tide_transfers)
    return config


def resolve_area_config_path(area_id: str = DEFAULT_AREA_ID, *, road_source: str = "m2",
                             config_dir: str | Path | None = None) -> Path:
    """Resolve ``configs/areas/<area_id>(_m2).json`` for any configured area."""
    if not isinstance(area_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", area_id):
        raise ValueError("area_id may contain only letters, digits, underscore and dash")
    if road_source not in ("m2", "fixture"):
        raise ValueError("road_source must be 'm2' or 'fixture'")
    base = Path(config_dir) if config_dir is not None else DEFAULT_AREA_CONFIG_DIR
    candidates = (
        (base / f"{area_id}_m2.json", base / f"{area_id}.json")
        if road_source == "m2"
        else (base / f"{area_id}.json", base / f"{area_id}_m2.json")
    )
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(f"No area config found for area_id={area_id!r} in {base}")


def resolve_area_forecast_location(config: dict) -> tuple[float, float]:
    """Return representative ``(latitude, longitude)`` from config or polygon interior."""
    loc = config.get("forecast_location")
    if isinstance(loc, dict):
        lat, lon = loc.get("latitude"), loc.get("longitude")
        _number("forecast_location.latitude", lat)
        _number("forecast_location.longitude", lon)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("forecast_location latitude/longitude out of range")
        return float(lat), float(lon)
    point = shape(config["polygon"]).representative_point()
    return round(float(point.y), 6), round(float(point.x), 6)


def resolve_area_forecast_locations(config: dict) -> list[tuple[str, float, float]]:
    """Return all configured forecast rain points as ``[(id, lat, lon), ...]``."""
    locs = config.get("forecast_locations")
    if isinstance(locs, list) and locs:
        resolved: list[tuple[str, float, float]] = []
        for idx, item in enumerate(locs):
            loc_id = str(item.get("id") or f"p{idx}")
            resolved.append((loc_id, float(item["latitude"]), float(item["longitude"])))
        return resolved
    lat, lon = resolve_area_forecast_location(config)
    return [("default", lat, lon)]


def load_area_config(path):
    path = Path(path)
    config = read_json(path)
    if isinstance(config, dict) and "polygon_file" in config:
        if "polygon" in config:
            raise ValueError("Specify either polygon or polygon_file")
        boundary = read_json(path.parent / config.pop("polygon_file"))
        role = config.pop("polygon_feature_role")
        geometries = [feature["geometry"] for feature in boundary["features"]
                      if feature["properties"].get("role") == role]
        if len(geometries) != 1:
            raise ValueError(f"Expected exactly one boundary feature with role={role}")
        config["polygon"] = geometries[0]
    return validate_area_config(config)

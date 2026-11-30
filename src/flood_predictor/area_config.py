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


def validate_parameters(values):
    if not isinstance(values, dict) or set(values) - PARAMETERS:
        raise ValueError(f"Unsupported model parameters: {values}")
    for name, value in values.items():
        if value is None:
            continue  # Explicit missing is preserved, never replaced with a default.
        if name == "basin_connected":
            if not isinstance(value, bool):
                raise ValueError("basin_connected must be boolean")
        elif name == "local_tide_transfer_id":
            if value != "identity":
                raise ValueError("Only local_tide_transfer_id=identity is implemented")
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
    if "forecast_locations" in config and config["forecast_locations"] is not None:
        locs = config["forecast_locations"]
        if not isinstance(locs, list) or not locs:
            raise ValueError("forecast_locations must be a non-empty list of {latitude, longitude} objects")
        for item in locs:
            if not isinstance(item, dict):
                raise ValueError("Each forecast_locations entry must be an object")
            lat, lon = item.get("latitude"), item.get("longitude")
            _number("forecast_locations.latitude", lat)
            _number("forecast_locations.longitude", lon)
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("forecast_locations latitude/longitude out of range")
    validate_parameters(config.get("defaults", {}))
    for level in ("zone_overrides", "edge_overrides"):
        if not isinstance(config.get(level, {}), dict):
            raise ValueError(f"{level} must be an object")
        for values in config.get(level, {}).values():
            validate_parameters(values)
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

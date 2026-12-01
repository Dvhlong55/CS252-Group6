"""Single configuration source; units and assumptions are in routing_config.yaml."""

import math
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

try:
    yaml: ModuleType | None = import_module("yaml")
except ImportError:
    yaml = None

_DEFAULT_CONFIG: dict[str, Any] = {
    "vehicles": {
        "SCOOTER_AUTO": {"h_safe_m": 0.20, "car_like": False, "speed_factor": 1.0},
        "SEDAN": {"h_safe_m": 0.25, "car_like": True, "speed_factor": 1.0},
        "MOTORBIKE_MANUAL": {"h_safe_m": 0.30, "car_like": False, "speed_factor": 1.0},
        "SUV": {"h_safe_m": 0.50, "car_like": True, "speed_factor": 1.0},
    },
    "speed_kph": {
        "motorway": 60, "trunk": 50, "primary": 40, "secondary": 35,
        "tertiary": 30, "residential": 25, "living_street": 15,
        "service": 15, "unclassified": 25, "default": 20,
    },
    "signal": {"red_s": 90, "green_s": 30},
    "signal_by_highway": {
        "primary": {"red_s": 90, "green_s": 30},
        "secondary": {"red_s": 60, "green_s": 40},
    },
    "traffic": {"peak_hours": [8.0, 17.75], "sigma_hours": 1.0, "min_speed_factor": 0.4},
    "queue": {"peak_hours": [8.0, 17.75], "sigma_hours": 1.0, "min_factor": 0.4},
    "flood": {"threshold_m": 0.05, "universal_limit_m": 0.50, "tier_multiplier": 2.0},
    "pothole": {
        "affected_length_factor": 20.0,
        "crossing_speed_mps": 4.0,
        "estimated_diameter_m": {"LOW": 0.20, "MEDIUM": 0.50, "HIGH": 0.80, "CRITICAL": 0.80},
    },
    "overlay": {"decay_per_min": 0.018, "ttl_s": 7200, "stale_after_s": 900},
    "alternatives": {"penalty": 1.4, "max_overlap": 0.7, "max_eta_ratio": 1.5, "attempts": 6},
    "earth_radius_m": 6371009.0,
    "area_buffer_m": 400,
    "snap_limit_m": 300,
    "bbox_tolerance_m": 1000,
}


def gaussian_traffic_factor(hour: float, traffic: dict[str, Any]) -> float:
    """Speed factor at a fractional local hour on the repeating daily profile."""
    distance_h = min(
        abs((hour - peak + 12) % 24 - 12) for peak in traffic["peak_hours"]
    )
    peak_weight = math.exp(-0.5 * (distance_h / traffic["sigma_hours"]) ** 2)
    return 1.0 - (1.0 - traffic["min_speed_factor"]) * peak_weight


def gaussian_queue_factor(hour: float, queue: dict[str, Any]) -> float:
    """C_queue at a fractional local hour, in [min_factor, 1] (QĐ8)."""
    return gaussian_traffic_factor(
        hour,
        {
            "peak_hours": queue["peak_hours"],
            "sigma_hours": queue["sigma_hours"],
            "min_speed_factor": queue["min_factor"],
        },
    )


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load routing assumptions (metres, seconds, km/h as labelled)."""
    cfg_path = path or Path(__file__).with_name("routing_config.yaml")
    if yaml is not None and cfg_path.exists():
        with cfg_path.open(encoding="utf-8") as stream:
            result: dict[str, Any] = yaml.safe_load(stream)
    else:
        import copy
        result = copy.deepcopy(_DEFAULT_CONFIG)

    traffic = result["traffic"]
    if (
        not traffic["peak_hours"]
        or any(not 0 <= hour < 24 for hour in traffic["peak_hours"])
        or not math.isfinite(traffic["sigma_hours"])
        or traffic["sigma_hours"] <= 0
        or not 0.4 <= traffic["min_speed_factor"] <= 1
    ):
        raise ValueError("Invalid Gaussian rush-hour speed profile")
    queue = result.setdefault("queue", copy_queue(_DEFAULT_CONFIG["queue"]))
    if (
        not queue["peak_hours"]
        or any(not 0 <= hour < 24 for hour in queue["peak_hours"])
        or not math.isfinite(queue["sigma_hours"])
        or queue["sigma_hours"] <= 0
        or not 0.4 <= queue["min_factor"] <= 1
    ):
        raise ValueError("Invalid junction queue profile: C_queue must stay in [0.4, 1]")
    pothole = result["pothole"]
    estimates = pothole["estimated_diameter_m"]
    for value in (
        pothole["crossing_speed_mps"],
        pothole["affected_length_factor"],
        *(estimates[level] for level in ("LOW", "MEDIUM", "HIGH", "CRITICAL")),
    ):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(
                "Pothole speeds, lengths and scale must be positive and finite"
            )
    # The historical routing facade used by replay benchmarks reads this table.
    result["congestion_by_hour"] = [
        gaussian_traffic_factor(h, traffic) for h in range(24)
    ]
    return result


def copy_queue(queue: dict[str, Any]) -> dict[str, Any]:
    return {**queue, "peak_hours": list(queue["peak_hours"])}


CONFIG = load_config()


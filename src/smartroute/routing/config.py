"""Single configuration source; units and assumptions are in routing_config.yaml."""

import math
from pathlib import Path
from typing import Any

import yaml


def gaussian_traffic_factor(hour: float, traffic: dict[str, Any]) -> float:
    """Speed factor at a fractional local hour on the repeating daily profile."""
    distance_h = min(
        abs((hour - peak + 12) % 24 - 12) for peak in traffic["peak_hours"]
    )
    peak_weight = math.exp(-0.5 * (distance_h / traffic["sigma_hours"]) ** 2)
    return 1.0 - (1.0 - traffic["min_speed_factor"]) * peak_weight


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load routing assumptions (metres, seconds, km/h as labelled)."""
    with (path or Path(__file__).with_name("routing_config.yaml")).open() as stream:
        result: dict[str, Any] = yaml.safe_load(stream)
    traffic = result["traffic"]
    if (
        not traffic["peak_hours"]
        or any(not 0 <= hour < 24 for hour in traffic["peak_hours"])
        or not math.isfinite(traffic["sigma_hours"])
        or traffic["sigma_hours"] <= 0
        or not 0.4 <= traffic["min_speed_factor"] <= 1
    ):
        raise ValueError("Invalid Gaussian rush-hour speed profile")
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


CONFIG = load_config()

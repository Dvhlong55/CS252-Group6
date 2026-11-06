"""Single configuration source; units and assumptions are in routing_config.yaml."""

from pathlib import Path
from typing import Any

import yaml


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load routing assumptions (metres, seconds, km/h as labelled)."""
    with (path or Path(__file__).with_name("routing_config.yaml")).open() as stream:
        result: dict[str, Any] = yaml.safe_load(stream)
    factors = result["congestion_by_hour"]
    if len(factors) != 24 or any(not 0 < x <= 1 for x in factors):
        raise ValueError("Expected 24 hourly speed factors in (0, 1]")
    return result


CONFIG = load_config()

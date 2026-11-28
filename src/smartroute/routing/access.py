"""Motor-vehicle access from OSM tags on a simplified directed edge."""

from collections.abc import Mapping
from typing import Any

from .types import Vehicle

FORBIDDEN, PUBLIC, DESTINATION = 0, 1, 2


def road_access(data: Mapping[str, Any], vehicle: Vehicle) -> int:
    car = vehicle.car_like
    if car and not data.get("car_ok", True):
        return FORBIDDEN
    tag = data.get("motorcar" if car else "motorcycle",
                   data.get("motor_vehicle", data.get("vehicle", data.get("access"))))
    if tag is None:
        return PUBLIC
    values = tag if isinstance(tag, (list, tuple)) else (tag,)
    if any(v in ("no", "private", "permit") for v in values):
        return FORBIDDEN
    return DESTINATION if "destination" in values else PUBLIC


def advance_access(phase: int, access: int) -> int:
    """Destination-only roads can form a prefix and/or suffix, never a shortcut."""
    if access == FORBIDDEN or (phase == 2 and access == PUBLIC):
        return -1
    if access == DESTINATION:
        return 0 if phase == 0 else 2
    return 1

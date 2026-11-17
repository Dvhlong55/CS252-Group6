"""Crowd probability consensus filter and vehicle clearance profiler (Module M1/M4).

Author: Pham Trung Duy (25125010) - feat/crowd-probability
"""

from __future__ import annotations

from .clearance import (
    DEFAULT_TIER_H_SAFE,
    VehicleDatabase,
    VehicleProfile,
    get_vehicle_clearance,
    load_user_vehicle_profile,
    save_user_vehicle_profile,
)
from .filter import (
    CrowdConsensusFilter,
    HazardReport,
    haversine_distance_m,
    verify_crowd_consensus,
)

__all__ = [
    "DEFAULT_TIER_H_SAFE",
    "VehicleDatabase",
    "VehicleProfile",
    "get_vehicle_clearance",
    "load_user_vehicle_profile",
    "save_user_vehicle_profile",
    "CrowdConsensusFilter",
    "HazardReport",
    "haversine_distance_m",
    "verify_crowd_consensus",
]

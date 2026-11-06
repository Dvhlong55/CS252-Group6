"""Clearance integration bridge for SmartRoute (Data Layer 4 / Module M1).

Author: Pham Trung Duy (25125010) - feat/crowd-probability
Maintained for cross-module compatibility with Le Quang Nguyen Phuc (feat/llm-hazard-parser)
and Nguyen Thai Bao (feat/osm-routing).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure src is in sys.path if running standalone
_SRC_DIR = str(Path(__file__).resolve().parent.parent / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from smartroute.crowd_consensus.clearance import (
    DEFAULT_TIER_H_SAFE,
    VehicleDatabase,
    VehicleProfile,
    get_vehicle_clearance,
    load_user_vehicle_profile,
    save_user_vehicle_profile,
    sync_unlisted_queue,
)

# Standard vehicle clearance profile dictionary required by adapters.py
H_SAFE: dict[str, float] = dict(DEFAULT_TIER_H_SAFE)

__all__ = [
    "H_SAFE",
    "get_vehicle_clearance",
    "load_user_vehicle_profile",
    "save_user_vehicle_profile",
    "sync_unlisted_queue",
    "VehicleDatabase",
    "VehicleProfile",
]

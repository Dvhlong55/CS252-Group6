"""Clearance integration bridge for SmartRoute (Data Layer 4 / Module M1).

Maintained for cross-module compatibility with Trung Duy (feat/crowd-probability)
and Thái Bảo (feat/osm-routing).
"""

from __future__ import annotations

# Standard vehicle clearance profile dictionary required by adapters.py
H_SAFE: dict[str, float] = {
    "SCOOTER_AUTO": 0.20,
    "SEDAN": 0.25,
    "MOTORBIKE_MANUAL": 0.30,
    "SUV": 0.50,
}

__all__ = ["H_SAFE"]

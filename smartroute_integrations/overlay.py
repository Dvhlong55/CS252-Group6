"""Overlay integration bridge for SmartRoute.

Fulfills the HazardOverlay protocol required by Thái Bảo's routing engine
(src/smartroute/routing/adapters.py):
    overlay.get((u, v, key), t) -> HazardState | None
    overlay.is_stale(now) -> bool

Maintained by: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
Layer: Data Layer 3 (Fast-dynamic Delta Overlay)
Module: M6 (Dynamic Override)
"""

from typing import Optional, Tuple, Protocol, runtime_checkable
from smartroute.hazard_parser.delta_overlay import (
    InMemoryDeltaOverlay,
    HazardState,
    get_global_overlay,
)

# Export the globally shared overlay singleton for direct use by the routing engine
overlay: InMemoryDeltaOverlay = get_global_overlay()

__all__ = [
    "overlay",
    "InMemoryDeltaOverlay",
    "HazardState",
    "get_global_overlay",
]

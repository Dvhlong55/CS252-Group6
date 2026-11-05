"""Traffic signal delay integration bridge for SmartRoute (Data Layer 2 / Module M3).

Maintained for cross-module compatibility with Trần Đức Toàn (feat/traffic-alert-system)
and Thái Bảo (feat/osm-routing).
"""

from __future__ import annotations

import math


def signal_delay(red_s: float, green_s: float, congestion_factor: float = 1.0) -> float:
    """Calculate expected intersection delay in seconds according to Webster formula.

    Report Section 4.1 Track S-B Eq. (1):
    d_signal = (R^2 / (2 * (R + G))) * CongestionFactor
    """
    if (
        not all(math.isfinite(x) for x in (red_s, green_s, congestion_factor))
        or min(red_s, green_s, congestion_factor) < 0
        or (red_s + green_s) <= 0
    ):
        return 0.0
    return (red_s * red_s) / (2.0 * (red_s + green_s)) * congestion_factor


__all__ = ["signal_delay"]

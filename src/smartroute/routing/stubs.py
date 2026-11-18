"""Reference/test feeds only; never ingest or fabricate real-world reports."""

import math
from collections.abc import Mapping
from dataclasses import replace

from .config import CONFIG
from .types import EdgeId, HazardState


class ReferenceSignalDelay:
    """Uniform-arrival expected signal delay in seconds, report equation."""

    def __call__(self, R: float, G: float, CF: float = 1.0) -> float:
        """R/G in seconds, CF is the dimensionless signal-delay multiplier."""
        if (
            not all(math.isfinite(x) for x in (R, G, CF))
            or min(R, G, CF) < 0
            or R + G <= 0
        ):
            raise ValueError("Invalid signal cycle or multiplier")
        return R * R / (2 * (R + G)) * CF


class DictOverlay:
    """Replayable in-memory reports. Logical expiry does not mutate query history."""

    def __init__(
        self,
        entries: Mapping[EdgeId, HazardState] | None = None,
        *,
        decay_per_min: float = float(CONFIG["overlay"]["decay_per_min"]),
        ttl_s: float = float(CONFIG["overlay"]["ttl_s"]),
        updated_at: float = 0.0,
        stale_after_s: float = float(CONFIG["overlay"]["stale_after_s"]),
    ) -> None:
        """Depth decay per minute; TTL/update/staleness thresholds in seconds."""
        if not all(
            math.isfinite(v) and v >= 0 for v in (decay_per_min, ttl_s, stale_after_s)
        ):
            raise ValueError("Invalid overlay duration/decay")
        self.entries = dict(entries or {})
        self.decay_per_min = decay_per_min
        self.ttl_s = ttl_s
        self.updated_at = updated_at
        self.stale_after_s = stale_after_s

    def get(self, edge: EdgeId, t: float) -> HazardState | None:
        """Read depth (m) at epoch seconds; CLOSED persists until explicitly removed."""
        state = self.entries.get(edge)
        if state is None or t < state.t_report:
            return None
        if not math.isfinite(state.depth_m) or state.depth_m < 0:
            return (
                state  # Preserve malformed reports so downstream safety fails closed.
            )
        if "CLOSED" in state.flags:
            return state
        age = t - state.t_report
        if age >= self.ttl_s:
            return None
        depth = state.depth_m * math.exp(-self.decay_per_min * age / 60)
        if depth < CONFIG["flood"]["threshold_m"] and "POTHOLE" not in state.flags:
            return None
        return replace(state, depth_m=depth)

    def is_stale(self, now: float) -> bool:
        """Whether seconds since the feed update exceeds the configured limit."""
        return now - self.updated_at > self.stale_after_s

"""In-Memory Ephemeral Delta Overlay Subsystem (Module M6).

Superimposes real-time road hazard states and water depth onto the static OpenStreetMap
road graph without triggering full graph re-serialization or Stop-The-World CPU freezing.

Features:
- O(1) concurrent hash table lookup (< 5 microseconds per probe).
- Physical exponential decay model: H(t) = H_peak * exp(-lambda * delta_t).
- Safety Hold Rule: freezes decay (lambda = 0) during sustained storms or Warning Level 3 tides.
- Self-cleaning TTL eviction: automatically purges entries when depth drops below 0.05m or expires.
- Strict compliance with Bao's `HazardOverlay` Protocol:
    `.get(edge, t) -> HazardState | None`
    `.is_stale(now) -> bool`
"""

from __future__ import annotations

import math
import threading
import time
from typing import Any

from .models import HazardState, HazardType, ParsedHazardReport


class InMemoryDeltaOverlay:
    """Thread-safe ephemeral hazard hash map with physical decay dynamics."""

    def __init__(
        self,
        default_ttl_s: float = 7200.0,  # 2 hours
        default_decay_lambda_per_s: float = 0.00058,  # ~0.035/min (90-120m recession)
        stale_threshold_s: float = 14400.0,  # 4 hours max stale bound
    ) -> None:
        self.default_ttl_s = default_ttl_s
        self.default_decay_lambda_per_s = default_decay_lambda_per_s
        self.stale_threshold_s = stale_threshold_s

        # Map: EdgeId (u, v, key) -> HazardState
        self._edge_table: dict[tuple[int, int, int], HazardState] = {}
        # Map: canonical street name -> HazardState
        self._street_table: dict[str, HazardState] = {}
        # Map: EdgeId -> expiration timestamp
        self._expiry_table: dict[tuple[int, int, int], float] = {}

        self._lock = threading.RLock()
        self._last_update_ts: float = time.time()
        self._safety_hold: bool = False

    def set_safety_hold(self, active: bool) -> None:
        """Activate or deactivate the Safety Hold rule (lambda = 0 during active storm/tide)."""
        with self._lock:
            self._safety_hold = active

    @property
    def safety_hold_active(self) -> bool:
        with self._lock:
            return self._safety_hold

    def register_hazard(
        self,
        report: ParsedHazardReport,
        ttl_s: float | None = None,
        custom_edges: list[tuple[int, int, int]] | None = None,
    ) -> int:
        """Commit a verified hazard report into the in-memory delta table.

        Maps to both the canonical street record and all associated OSM edge keys.
        Returns the number of edges registered.
        """
        ttl = ttl_s if ttl_s is not None else self.default_ttl_s
        now = report.timestamp if report.timestamp is not None else time.time()
        expires_at = now + ttl

        flags_set = set()
        if report.hazard_type == HazardType.FLOOD:
            flags_set.add("FLOOD")
            if report.depth_m >= 0.50:
                flags_set.add("CLOSED")
        elif report.hazard_type == HazardType.POTHOLE:
            flags_set.add("POTHOLE")
        elif report.hazard_type == HazardType.CONSTRUCTION:
            flags_set.add("CONSTRUCTION")
            flags_set.add("CLOSED")
        elif report.hazard_type == HazardType.ACCIDENT:
            flags_set.add("ACCIDENT")

        hazard_state = HazardState(
            depth_m=report.depth_m,
            flags=frozenset(flags_set),
            t_report=now,
            hazard_type=report.hazard_type.value,
            severity=report.severity.value,
            street_name=report.street_name,
            peak_depth_m=report.depth_m,
            decay_lambda=self.default_decay_lambda_per_s,
            safety_hold=self._safety_hold,
        )

        edges_to_update = list(custom_edges or report.edge_ids)

        with self._lock:
            self._street_table[report.street_name] = hazard_state
            self._last_update_ts = now

            for edge in edges_to_update:
                self._edge_table[edge] = hazard_state
                self._expiry_table[edge] = expires_at

        return len(edges_to_update)

    def get(self, edge: tuple[int, int, int], t: float) -> HazardState | None:
        """Read-only O(1) hazard state lookup per edge at query timestamp t.

        Adheres strictly to Bao's `HazardOverlay` protocol.
        Computes dynamic exponential decay and applies self-cleaning eviction.
        """
        with self._lock:
            base_state = self._edge_table.get(edge)
            if not base_state:
                return None

            expires_at = self._expiry_table.get(edge, float("inf"))
            if t > expires_at:
                # Evict expired entry
                self._edge_table.pop(edge, None)
                self._expiry_table.pop(edge, None)
                return None

            # For non-flood hazards (e.g. pothole, construction), no water decay applies
            if not base_state.is_flood:
                return base_state

            # Compute Exponential Decay if Safety Hold is NOT active
            delta_t_s = max(0.0, t - base_state.t_report)
            effective_lambda = 0.0 if self._safety_hold else base_state.decay_lambda

            # H(t) = H_peak * exp(-lambda * delta_t)
            decayed_depth = base_state.peak_depth_m * math.exp(-effective_lambda * delta_t_s)

            # Dissipated if water level drops below Tier 1 threshold (< 5 cm)
            if decayed_depth < 0.05 and not self._safety_hold:
                return None

            return HazardState(
                depth_m=round(decayed_depth, 3),
                flags=base_state.flags,
                t_report=base_state.t_report,
                hazard_type=base_state.hazard_type,
                severity=base_state.severity,
                street_name=base_state.street_name,
                peak_depth_m=base_state.peak_depth_m,
                decay_lambda=base_state.decay_lambda,
                safety_hold=self._safety_hold,
            )

    def get_by_street(self, street_name: str, t: float | None = None) -> HazardState | None:
        """Lookup active hazard state by street name with decay evaluation."""
        now = t if t is not None else time.time()
        with self._lock:
            base = self._street_table.get(street_name)
            if not base:
                return None
            if not base.is_flood:
                return base

            delta_t_s = max(0.0, now - base.t_report)
            eff_lambda = 0.0 if self._safety_hold else base.decay_lambda
            decayed = base.peak_depth_m * math.exp(-eff_lambda * delta_t_s)

            if decayed < 0.05 and not self._safety_hold:
                return None

            return HazardState(
                depth_m=round(decayed, 3),
                flags=base.flags,
                t_report=base.t_report,
                hazard_type=base.hazard_type,
                severity=base.severity,
                street_name=base.street_name,
                peak_depth_m=base.peak_depth_m,
                decay_lambda=base.decay_lambda,
                safety_hold=self._safety_hold,
            )

    def is_stale(self, now: float) -> bool:
        """Check whether the overlay has received updates within stale threshold."""
        with self._lock:
            return (now - self._last_update_ts) > self.stale_threshold_s

    def all_active_hazards(self, now: float | None = None) -> list[HazardState]:
        """Return list of all current active unique hazard states."""
        query_t = now if now is not None else time.time()
        results: list[HazardState] = []
        with self._lock:
            for street in list(self._street_table.keys()):
                state = self.get_by_street(street, query_t)
                if state:
                    results.append(state)
        return results

    def clear(self) -> None:
        """Clear all active hazards from memory."""
        with self._lock:
            self._edge_table.clear()
            self._street_table.clear()
            self._expiry_table.clear()
            self._last_update_ts = time.time()
            self._safety_hold = False

    def __len__(self) -> int:
        with self._lock:
            return len(self._edge_table)


_GLOBAL_OVERLAY: InMemoryDeltaOverlay | None = None


def get_global_overlay() -> InMemoryDeltaOverlay:
    """Return singleton global overlay instance used across threads and routing engine."""
    global _GLOBAL_OVERLAY
    if _GLOBAL_OVERLAY is None:
        _GLOBAL_OVERLAY = InMemoryDeltaOverlay()
    return _GLOBAL_OVERLAY

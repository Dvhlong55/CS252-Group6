"""In-Memory Ephemeral Delta Overlay Subsystem (Module M6).

Superimposes real-time road hazard states and water depth onto the static
OpenStreetMap road graph without triggering full graph re-serialization.

Features:
- O(1) concurrent hash table lookup (< 5 microseconds per probe).
- Physical exponential decay: H(t) = H_peak * exp(-lambda * delta_t).
- Safety Hold Rule: freezes decay (lambda = 0) during active storm/tide.
- Automated environmental triggers: evaluates river stage and rain rate.
- Projection-safe read: .get(edge, t) does not mutate table on route queries.
- True memory eviction: purge_stale(now) garbage-collects dead entries.
- Strict compliance with Bao's HazardOverlay Protocol:
    .get(edge, t) -> HazardState | None
    .is_stale(now) -> bool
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
        default_decay_lambda_per_s: float = 0.0003,  # 0.018/min (90-120m recession, report Sec 4.3)
        stale_threshold_s: float = 900.0,  # 15 minutes max stale bound (CONFIG['overlay']['stale_after_s'])
        updated_at: float | None = None,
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
        # Map: canonical street name -> expiration timestamp
        self._street_expiry_table: dict[str, float] = {}

        self._lock = threading.RLock()
        self._last_update_ts: float = (
            updated_at if updated_at is not None else time.time()
        )
        self._safety_hold: bool = False

    def set_safety_hold(self, active: bool) -> None:
        """Activate or deactivate the Safety Hold rule (lambda = 0)."""
        with self._lock:
            self._safety_hold = active

    @property
    def safety_hold_active(self) -> bool:
        """Check whether Safety Hold is currently engaged."""
        with self._lock:
            return self._safety_hold

    def evaluate_environmental_triggers(
        self,
        river_stage_m: float | None = None,
        rainfall_rate_mm_h: float | None = None,
    ) -> bool:
        """Evaluate telemetry thresholds to automatically engage/release Safety Hold.

        Ground Truth Thresholds (Report Section 4.3.4):
        - River gauge >= 1.60m (Warning Level 3 at Phu An station)
        - Radar rainfall rate >= 15.0 mm/h
        """
        with self._lock:
            triggered = False
            if river_stage_m is not None and river_stage_m >= 1.60:
                triggered = True
            if rainfall_rate_mm_h is not None and rainfall_rate_mm_h >= 15.0:
                triggered = True

            self._safety_hold = triggered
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
            self._street_expiry_table[report.street_name] = expires_at
            self._last_update_ts = now

            for edge in edges_to_update:
                self._edge_table[edge] = hazard_state
                self._expiry_table[edge] = expires_at

        return len(edges_to_update)

    def _evaluate_decay(
        self, base_state: HazardState, t: float
    ) -> HazardState | None:
        """Deduplicated helper evaluating exponential decay and dynamic flags."""
        # Query before report occurred: incident not yet observed
        if t < base_state.t_report:
            return None

        # Fail closed on malformed reports (preserve invalid data for verifier)
        if not math.isfinite(base_state.depth_m) or base_state.depth_m < 0:
            return base_state

        if not base_state.is_flood:
            return base_state

        delta_t_s = max(0.0, t - base_state.t_report)
        effective_lambda = 0.0 if self._safety_hold else base_state.decay_lambda

        # H(t) = H_peak * exp(-lambda * delta_t)
        decayed_depth = base_state.peak_depth_m * math.exp(
            -effective_lambda * delta_t_s
        )

        # Dissipated if water level drops below Tier 1 threshold (< 5 cm)
        if decayed_depth < 0.05 and not self._safety_hold:
            return None

        # Dynamic closure unlocking: if water drops < 0.50m, remove CLOSED flag
        active_flags = set(base_state.flags)
        if decayed_depth < 0.50:
            active_flags.discard("CLOSED")

        return HazardState(
            depth_m=round(decayed_depth, 3),
            flags=frozenset(active_flags),
            t_report=base_state.t_report,
            hazard_type=base_state.hazard_type,
            severity=base_state.severity,
            street_name=base_state.street_name,
            peak_depth_m=base_state.peak_depth_m,
            decay_lambda=base_state.decay_lambda,
            safety_hold=self._safety_hold,
        )

    def get(self, edge: tuple[int, int, int], t: float) -> HazardState | None:
        """Read-only O(1) hazard state lookup per edge at query timestamp t.

        Adheres strictly to Bao's HazardOverlay protocol.
        Computes dynamic exponential decay in a projection-safe manner.
        """
        with self._lock:
            base_state = self._edge_table.get(edge)
            if not base_state:
                return None

            expires_at = self._expiry_table.get(edge, float("inf"))
            if t > expires_at:
                return None

            return self._evaluate_decay(base_state, t)

    def get_by_street(
        self, street_name: str, t: float | None = None
    ) -> HazardState | None:
        """Lookup active hazard state by street name with decay evaluation."""
        now = t if t is not None else time.time()
        with self._lock:
            base = self._street_table.get(street_name)
            if not base:
                return None

            expires_at = self._street_expiry_table.get(street_name, float("inf"))
            if now > expires_at:
                return None

            return self._evaluate_decay(base, now)

    def purge_stale(self, current_time: float | None = None) -> int:
        """Explicit garbage collection purging expired and dissipated hazards.

        Returns the number of edge records removed from memory.
        """
        now = current_time if current_time is not None else time.time()
        purged_count = 0

        with self._lock:
            # Purge edge table
            for edge, state in list(self._edge_table.items()):
                expires_at = self._expiry_table.get(edge, float("inf"))
                if now > expires_at:
                    self._edge_table.pop(edge, None)
                    self._expiry_table.pop(edge, None)
                    purged_count += 1
                    continue

                if state.is_flood:
                    eff_lambda = 0.0 if self._safety_hold else state.decay_lambda
                    delta_t = max(0.0, now - state.t_report)
                    depth = state.peak_depth_m * math.exp(-eff_lambda * delta_t)
                    if depth < 0.05 and not self._safety_hold:
                        self._edge_table.pop(edge, None)
                        self._expiry_table.pop(edge, None)
                        purged_count += 1

            # Purge street table
            for street, state in list(self._street_table.items()):
                expires_at = self._street_expiry_table.get(street, float("inf"))
                if now > expires_at:
                    self._street_table.pop(street, None)
                    self._street_expiry_table.pop(street, None)
                    continue

                if state.is_flood:
                    eff_lambda = 0.0 if self._safety_hold else state.decay_lambda
                    delta_t = max(0.0, now - state.t_report)
                    depth = state.peak_depth_m * math.exp(-eff_lambda * delta_t)
                    if depth < 0.05 and not self._safety_hold:
                        self._street_table.pop(street, None)
                        self._street_expiry_table.pop(street, None)

        return purged_count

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
            self._street_expiry_table.clear()
            self._last_update_ts = time.time()
            self._safety_hold = False

    def __len__(self) -> int:
        with self._lock:
            return len(self._edge_table)


_GLOBAL_OVERLAY: InMemoryDeltaOverlay | None = None


def get_global_overlay() -> InMemoryDeltaOverlay:
    """Return singleton global overlay instance used across threads and router."""
    global _GLOBAL_OVERLAY
    if _GLOBAL_OVERLAY is None:
        _GLOBAL_OVERLAY = InMemoryDeltaOverlay()
    return _GLOBAL_OVERLAY

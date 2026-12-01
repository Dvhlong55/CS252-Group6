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
from pathlib import Path
import threading
import time
from collections.abc import Mapping
from typing import Any

from .models import HazardState, HazardType, ParsedHazardReport


class InMemoryDeltaOverlay:
    """Thread-safe ephemeral hazard hash map with physical decay dynamics."""

    def __init__(
        self,
        entries: Mapping[tuple[int, int, int], HazardState] | None = None,
        *,
        default_ttl_s: float | None = None,
        ttl_s: float | None = None,
        default_decay_lambda_per_s: float | None = None,
        decay_per_min: float | None = None,
        stale_threshold_s: float | None = None,
        stale_after_s: float | None = None,
        updated_at: float | None = None,
    ) -> None:
        # Resolve TTL (default: 7200s = 2h)
        if ttl_s is not None:
            self.default_ttl_s = float(ttl_s)
        elif default_ttl_s is not None:
            self.default_ttl_s = float(default_ttl_s)
        else:
            self.default_ttl_s = 7200.0

        # Resolve decay rate (default: 0.018/min = 0.0003/s, report Sec 4.3)
        if decay_per_min is not None:
            self.default_decay_lambda_per_s = float(decay_per_min) / 60.0
        elif default_decay_lambda_per_s is not None:
            self.default_decay_lambda_per_s = float(default_decay_lambda_per_s)
        else:
            self.default_decay_lambda_per_s = 0.0003

        # Resolve staleness bound (default: 900s = 15m, CONFIG['overlay']['stale_after_s'])
        if stale_after_s is not None:
            self.stale_threshold_s = float(stale_after_s)
        elif stale_threshold_s is not None:
            self.stale_threshold_s = float(stale_threshold_s)
        else:
            self.stale_threshold_s = 900.0

        # QĐ13 copy-on-write snapshot: writers build new tables and swap this one
        # tuple reference atomically; readers take the tuple once, lock-free, and
        # therefore always see one consistent version.
        # (EdgeId -> HazardState, street -> HazardState, EdgeId -> expiry, street -> expiry)
        edges = dict(entries or {})
        self._tables: tuple[
            dict[tuple[int, int, int], HazardState],
            dict[str, HazardState],
            dict[tuple[int, int, int], float],
            dict[str, float],
        ] = (edges, {}, {e: (s.t_report + self.default_ttl_s) for e, s in edges.items()}, {})
        self._version = 0
        # QĐ11/QĐ13: while input feeds are degraded, TTL expiry never clears a record.
        self._data_degraded = False

        self._lock = threading.RLock()
        if updated_at is not None:
            self._last_update_ts = float(updated_at)
        elif self._edge_table:
            # When preloaded with historical/simulated entries, anchor to latest report epoch
            self._last_update_ts = max(
                (s.t_report for s in self._edge_table.values()), default=0.0
            )
        else:
            self._last_update_ts = time.time()
        self._safety_hold: bool = False

    # Read-only views of the current snapshot (kept for callers and tests).
    @property
    def _edge_table(self) -> dict[tuple[int, int, int], HazardState]:
        return self._tables[0]

    @property
    def _street_table(self) -> dict[str, HazardState]:
        return self._tables[1]

    @property
    def _expiry_table(self) -> dict[tuple[int, int, int], float]:
        return self._tables[2]

    @property
    def _street_expiry_table(self) -> dict[str, float]:
        return self._tables[3]

    @property
    def version(self) -> int:
        """Monotonic snapshot version, bumped on every copy-on-write swap."""
        return self._version

    def _swap(self, edges, streets, expiry, street_expiry) -> None:
        """Publish a new immutable snapshot with one reference assignment."""
        self._tables = (edges, streets, expiry, street_expiry)
        self._version += 1

    def set_data_status(self, degraded: bool) -> None:
        """Mark input feeds DEGRADED_DATA (True) or OK (False); see QĐ11/QĐ13."""
        with self._lock:
            self._data_degraded = bool(degraded)

    @property
    def data_degraded(self) -> bool:
        return self._data_degraded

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
            if report.depth_m >= 0.50:  # H >= 0.50 m blocks every class, incl. SUV (QĐ3B/3C)
                flags_set.add("CLOSED")
        elif report.hazard_type == HazardType.POTHOLE:
            flags_set.add("POTHOLE")
        elif report.hazard_type == HazardType.CONSTRUCTION:
            flags_set.add("CONSTRUCTION")
            flags_set.add("CLOSED")
        elif report.hazard_type == HazardType.ACCIDENT:
            flags_set.add("ACCIDENT")

        edges_to_update = list(custom_edges or report.edge_ids)

        with self._lock:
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
            edges, streets, expiry, street_expiry = (dict(t) for t in self._tables)
            streets[report.street_name] = hazard_state
            street_expiry[report.street_name] = expires_at
            for edge in edges_to_update:
                edges[edge] = hazard_state
                expiry[edge] = expires_at
            self._swap(edges, streets, expiry, street_expiry)
            self._last_update_ts = max(self._last_update_ts, now)

        return len(edges_to_update)

    def add_hazard(
        self,
        edge: tuple[int, int, int],
        hazard_type: str = "FLOOD",
        depth_m: float = 0.0,
        severity: str = "MEDIUM",
        t_report: float | None = None,
        decay_rate: float | None = None,
        confidence: float = 0.95,
        ttl_s: float | None = None,
        *,
        closed_for_vehicle: bool = False,
    ) -> None:
        """Convenience method to register a single edge hazard into the live overlay."""
        now = t_report if t_report is not None else time.time()
        ttl = ttl_s if ttl_s is not None else self.default_ttl_s
        expires_at = now + ttl

        flags_set = set()
        norm_type = (hazard_type or "FLOOD").upper()
        if "FLOOD" in norm_type or "NGAP" in norm_type:
            flags_set.add("FLOOD")
            if depth_m >= 0.50 or closed_for_vehicle:
                flags_set.add("CLOSED")
        elif "CONSTRUCTION" in norm_type or "LO_COT" in norm_type:
            flags_set.add("CONSTRUCTION")
            flags_set.add("CLOSED")
        elif "POTHOLE" in norm_type or "O_GA" in norm_type:
            flags_set.add("POTHOLE")
        elif "ACCIDENT" in norm_type:
            flags_set.add("ACCIDENT")

        with self._lock:
            hazard_state = HazardState(
                depth_m=depth_m,
                flags=frozenset(flags_set),
                t_report=now,
                hazard_type=norm_type,
                severity=(severity or "MEDIUM").upper(),
                street_name=f"Edge {edge}",
                peak_depth_m=depth_m,
                decay_lambda=decay_rate if decay_rate is not None else self.default_decay_lambda_per_s,
                safety_hold=self._safety_hold,
            )
            edges, streets, expiry, street_expiry = (dict(t) for t in self._tables)
            edges[edge] = hazard_state
            expiry[edge] = expires_at
            self._swap(edges, streets, expiry, street_expiry)
            self._last_update_ts = max(self._last_update_ts, now)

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
        effective_lambda = (
            0.0
            if (self._safety_hold or self.default_decay_lambda_per_s == 0.0)
            else base_state.decay_lambda
        )
        peak_depth = (
            base_state.peak_depth_m
            if base_state.peak_depth_m > 0
            else base_state.depth_m
        )

        # H(t) = H_peak * exp(-lambda * delta_t)
        decayed_depth = peak_depth * math.exp(
            -effective_lambda * delta_t_s
        )

        # Dissipated if water level drops below Tier 1 threshold (< 5 cm)
        if decayed_depth < 0.05 and not self._safety_hold:
            return None

        # Dynamic closure unlocking: if flood was CLOSED due to deep water (>= 0.50m)
        # and receded below 0.50m, discard CLOSED to allow SUVs to pass with Tier 2 drag penalty.
        # Hard non-flood closures (CONSTRUCTION or manual barricades) MUST retain CLOSED.
        active_flags = set(base_state.flags)
        is_deep_flood_closure = (
            base_state.is_flood
            and base_state.peak_depth_m >= 0.50
            and "CONSTRUCTION" not in base_state.flags
        )
        if is_deep_flood_closure and decayed_depth < 0.50:
            active_flags.discard("CLOSED")

        return HazardState(
            depth_m=decayed_depth,
            flags=frozenset(active_flags),
            t_report=base_state.t_report,
            hazard_type=base_state.hazard_type,
            severity=base_state.severity,
            street_name=base_state.street_name,
            peak_depth_m=base_state.peak_depth_m,
            decay_lambda=base_state.decay_lambda,
            safety_hold=self._safety_hold,
        )

    @staticmethod
    def _is_persistent_closure(state: HazardState) -> bool:
        """Non-flood CLOSED barricades persist until explicitly cleared (F-0021)."""
        return "CLOSED" in state.flags and not (
            state.is_flood and state.peak_depth_m >= 0.50
        )

    def _is_expired_or_dissipated(
        self, state: HazardState, expires_at: float, query_t: float
    ) -> bool:
        """Unified expiration/dissipation check shared by get, get_by_street, and purge_stale."""
        if not math.isfinite(state.depth_m) or state.depth_m < 0:
            return False
        if self._is_persistent_closure(state):
            return False
        if query_t > expires_at:
            # QĐ13: TTL clean-up only while feeds are OK. When data is degraded
            # (or a safety hold is on) the last known hazard is kept (fail-closed).
            return not (self._data_degraded or self._safety_hold)
        if state.is_flood and not self._safety_hold:
            effective_lambda = (
                0.0 if self.default_decay_lambda_per_s == 0.0 else state.decay_lambda
            )
            peak_depth = state.peak_depth_m if state.peak_depth_m > 0 else state.depth_m
            delta_t = max(0.0, query_t - state.t_report)
            depth = peak_depth * math.exp(-effective_lambda * delta_t)
            if depth < 0.05:
                return True
        return False

    def get(self, edge: tuple[int, int, int], t: float | None = None) -> HazardState | None:
        """Read-only O(1) hazard state lookup per edge at query timestamp t.

        Adheres strictly to Bao's HazardOverlay protocol.
        Computes dynamic exponential decay in a projection-safe manner.
        """
        query_t = t if t is not None else time.time()
        edges, _, expiry, _ = self._tables  # one consistent snapshot, no lock
        base_state = edges.get(edge)
        if not base_state:
            return None

        # Historical query check: incident not yet reported at query time t
        if query_t < base_state.t_report:
            return None

        if self._is_persistent_closure(base_state):
            return base_state

        expires_at = expiry.get(edge, float("inf"))
        if self._is_expired_or_dissipated(base_state, expires_at, query_t):
            return None

        return self._evaluate_decay(base_state, query_t)

    def get_by_street(
        self, street_name: str, t: float | None = None
    ) -> HazardState | None:
        """Lookup active hazard state by street name with decay evaluation."""
        now = t if t is not None else time.time()
        _, streets, _, street_expiry = self._tables
        base = streets.get(street_name)
        if not base:
            return None

        if now < base.t_report:
            return None

        if self._is_persistent_closure(base):
            return base

        expires_at = street_expiry.get(street_name, float("inf"))
        if self._is_expired_or_dissipated(base, expires_at, now):
            return None

        return self._evaluate_decay(base, now)

    def purge_stale(self, current_time: float | None = None) -> int:
        """Explicit garbage collection purging expired and dissipated hazards.

        Uses the exact same persistence/expiry policy as get() and get_by_street() (F-0021).
        Returns the number of edge records removed from memory.
        """
        now = current_time if current_time is not None else time.time()
        purged_count = 0

        with self._lock:
            edges, streets, expiry, street_expiry = (dict(t) for t in self._tables)
            # Purge edge table
            for edge, state in list(edges.items()):
                expires_at = expiry.get(edge, float("inf"))
                if self._is_expired_or_dissipated(state, expires_at, now):
                    edges.pop(edge, None)
                    expiry.pop(edge, None)
                    purged_count += 1

            # Purge street table
            for street, state in list(streets.items()):
                expires_at = street_expiry.get(street, float("inf"))
                if self._is_expired_or_dissipated(state, expires_at, now):
                    streets.pop(street, None)
                    street_expiry.pop(street, None)
            if purged_count or len(streets) != len(self._tables[1]):
                self._swap(edges, streets, expiry, street_expiry)

        return purged_count

    def is_stale(self, now: float) -> bool:
        """Check whether the overlay has received updates within stale threshold."""
        with self._lock:
            return (now - self._last_update_ts) > self.stale_threshold_s

    def all_active_hazards(self, now: float | None = None) -> list[HazardState]:
        """Return list of all current active unique hazard states (street + edge tables)."""
        query_t = now if now is not None else time.time()
        results: list[HazardState] = []
        seen_streets: set[str] = set()
        edges, streets, _, _ = self._tables
        for street in list(streets.keys()):
            state = self.get_by_street(street, query_t)
            if state:
                results.append(state)
                seen_streets.add(state.street_name)
        for edge in list(edges.keys()):
            state = self.get(edge, query_t)
            if state and state.street_name not in seen_streets:
                results.append(state)
                seen_streets.add(state.street_name)
        return results

    def clear(self) -> None:
        """Clear all active hazards from memory."""
        with self._lock:
            self._swap({}, {}, {}, {})
            self._last_update_ts = time.time()
            self._safety_hold = False

    def __len__(self) -> int:
        with self._lock:
            return len(self._edge_table)

    def snapshot(
        self, t: float | None = None
    ) -> dict[tuple[int, int, int], HazardState]:
        """Produce an immutable snapshot of all active edge hazards evaluated at epoch t.

        Guarantees First-In-First-Out (FIFO) property during route search expansion
        per Report Section 3 (Table 1 M6/M8).
        """
        query_t = t if t is not None else time.time()
        snap = {}
        with self._lock:
            for edge in list(self._edge_table.keys()):
                state = self.get(edge, query_t)
                if state is not None:
                    snap[edge] = state
        return snap

    def create_snapshot_overlay(self, t0: float) -> InMemoryDeltaOverlay:
        """Create a frozen, immutable snapshot overlay fixed at departure time t0."""
        frozen_entries = {}
        with self._lock:
            for edge in list(self._edge_table.keys()):
                state = self.get(edge, t0)
                if state is not None:
                    # Freeze at evaluated depth with lambda = 0
                    frozen_entries[edge] = HazardState(
                        depth_m=state.depth_m,
                        flags=state.flags,
                        t_report=t0,
                        hazard_type=state.hazard_type,
                        severity=state.severity,
                        street_name=state.street_name,
                        peak_depth_m=state.depth_m,
                        decay_lambda=0.0,
                        safety_hold=True,
                    )
        return InMemoryDeltaOverlay(
            entries=frozen_entries,
            default_decay_lambda_per_s=0.0,
            updated_at=t0,
        )


def estimate_flood_depth_with_datum(
    tide_gauge_m: float,
    ground_elevation_m: float,
    datum_offset_m: float = 0.0,
    basin_mask: float = 1.0,
    rain_ponding_m: float = 0.0,
) -> float:
    """Calculate water depth according to Report Section 4.3 Eq. (26) with datum offset.

    H_water = I_basin * max(0, H_tide - (z_dem + datum_offset)) + P_rain
    """
    effective_ground_m = ground_elevation_m + datum_offset_m
    submergence = max(0.0, tide_gauge_m - effective_ground_m)
    return round(basin_mask * submergence + rain_ponding_m, 3)


class PhysicsFloodLoader:
    """Reads Dũng's M5 flood snapshot and populates the Delta Overlay.

    This serves as the PRIMARY flood data source (Ground Truth).
    Community reports (M4) act as secondary delta patches that supplement
    local micro-incidents (blocked drains, potholes, fallen trees).
    """

    @staticmethod
    def load_from_m5_snapshot(
        snapshot_path: str | Path,
        overlay: InMemoryDeltaOverlay,
        graph_edge_map: dict[str, tuple[int, int, int]],
        t_snapshot: float,
        decay_lambda_per_s: float = 0.00028,
        default_ttl_s: float = 7200.0,
        min_depth_threshold_m: float = 0.05,
    ) -> int:
        """Load M5 edge_depths.json into the live overlay.

        Args:
            snapshot_path: Directory containing edge_depths.json (or direct JSON file path).
            overlay: Live InMemoryDeltaOverlay instance to populate.
            graph_edge_map: Mapping from M5 edge_id strings to OSMnx (u, v, key) tuples.
            t_snapshot: Epoch seconds when M5 snapshot was computed.
            decay_lambda_per_s: Flood recession rate (default ~60 min half-life).
            default_ttl_s: TTL before snapshot expires (default 2 hours).
            min_depth_threshold_m: Minimum depth in metres to register as a hazard (default 0.05m).

        Returns:
            Number of edges successfully loaded into the overlay.
        """
        import json

        p = Path(snapshot_path)
        edge_file = p if p.is_file() and p.name.endswith(".json") else p / "edge_depths.json"
        if not edge_file.exists():
            raise FileNotFoundError(f"M5 snapshot edge file not found: {edge_file}")

        rows = json.loads(edge_file.read_text(encoding="utf-8"))
        loaded = 0

        for row in rows:
            if row.get("data_status") in ("NO_DATA", "PARTIAL") and not row.get("h_water_m"):
                continue

            h_water = row.get("h_water_m")
            if h_water is None or float(h_water) < min_depth_threshold_m:
                continue

            depth_val = float(h_water)
            edge_id = row.get("edge_id")
            if not edge_id:
                continue

            uvk = graph_edge_map.get(edge_id)
            if uvk is None:
                continue

            severity = (
                "HIGH"
                if depth_val > 0.35
                else "MEDIUM"
                if depth_val > 0.15
                else "LOW"
            )

            overlay.add_hazard(
                edge=uvk,
                hazard_type="FLOOD",
                depth_m=depth_val,
                severity=severity,
                t_report=t_snapshot,
                decay_rate=decay_lambda_per_s,
                ttl_s=default_ttl_s,
            )
            loaded += 1

        return loaded


_GLOBAL_OVERLAY: InMemoryDeltaOverlay | None = None


def get_global_overlay() -> InMemoryDeltaOverlay:
    """Return singleton global overlay instance used across threads and router."""
    global _GLOBAL_OVERLAY
    if _GLOBAL_OVERLAY is None:
        _GLOBAL_OVERLAY = InMemoryDeltaOverlay()
    return _GLOBAL_OVERLAY

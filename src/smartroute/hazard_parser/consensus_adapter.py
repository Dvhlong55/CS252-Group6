"""Consensus Adapter and Teammate Integration Bridge (Phuc <-> Duy <-> Bao).

Provides the unified pipeline connecting:
1. Phuc's parsed report (`ParsedHazardReport`)
2. Duy's probability consensus filter (`P7` spatiotemporal quorum)
3. Phuc's In-Memory Delta Overlay (`InMemoryDeltaOverlay`)
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from typing import Any

from .delta_overlay import InMemoryDeltaOverlay
from .models import GeoPoint, HazardType, ParsedHazardReport, SeverityLevel


def _coerce_report(item: ParsedHazardReport | dict[str, Any]) -> ParsedHazardReport:
    """Convert parse_hazard_input() dict into ParsedHazardReport when needed."""
    if isinstance(item, ParsedHazardReport):
        return item
    coords = item.get("coordinates") or [None, None]
    lat = item.get("latitude", item.get("lat", coords[0]))
    lon = item.get("longitude", item.get("lon", coords[1]))
    depth_m = item.get("depth_m")
    if depth_m is None:
        depth_m = float(item.get("depth_cm", 0.0)) / 100.0
    source_type = item.get("source_type")
    source_id = item.get("source_id") or item.get("url") or item.get("article_url") or item.get("user_id")
    reporter_id = item.get("reporter_id")
    return ParsedHazardReport(
        street_name=str(item.get("street_name") or item.get("street") or "Không rõ"),
        hazard_type=HazardType.from_string(str(item.get("hazard_type", "FLOOD"))),
        depth_m=float(depth_m),
        severity=SeverityLevel.from_string(str(item.get("severity", "MEDIUM"))),
        location_desc=str(item.get("location_desc", "")),
        latitude=float(lat) if lat is not None else None,
        longitude=float(lon) if lon is not None else None,
        timestamp=float(item.get("timestamp", time.time())),
        confidence=float(item.get("confidence", 0.85 if source_type == "rss_news" else 0.9)),
        source_type=source_type,
        source_id=str(source_id) if source_id is not None else None,
        reporter_id=str(reporter_id) if reporter_id is not None else None,
        raw_text=str(item.get("raw_text", "")),
        verified=bool(item.get("verified", False)),
        is_official_bulletin=bool(item.get("is_official_bulletin", False)),
        edge_ids=list(item.get("edge_ids") or []),
    )


def haversine_distance_m(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Calculate the great-circle distance between two GPS coordinates in metres."""
    r = 6371000.0  # Earth radius in metres
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


try:
    from smartroute.crowd_consensus.filter import CrowdConsensusFilter, MockDuyConsensusFilter
except ImportError:
    CrowdConsensusFilter = None  # type: ignore[assignment,misc]

    class MockDuyConsensusFilter:
        """Reference implementation of Trung Duy's P7 Spatiotemporal Consensus Filter.

        Enforces:
        - Spatiotemporal quorum: At least N >= 2 matching reports within radius <= 50m
          in a rolling time window of <= 300s (5 minutes).
        - Distance priority: If coordinates are present, distance check is strictly
          enforced even on identical street names.
        - Official authority bypass: Broadcast alerts (is_official_bulletin=True)
          commit immediately without crowd consensus delay.
        """

        def __init__(
            self,
            quorum_count: int = 2,
            max_distance_m: float = 50.0,
            max_time_window_s: float = 300.0,
        ) -> None:
            self.quorum_count = quorum_count
            self.max_distance_m = max_distance_m
            self.max_time_window_s = max_time_window_s

        def evaluate(
            self,
            candidate: ParsedHazardReport | dict[str, Any],
            history: list[ParsedHazardReport | dict[str, Any]],
        ) -> tuple[bool, float]:
            """Check if candidate report meets spatiotemporal consensus.

            Returns (is_verified: bool, consensus_probability: float).
            """
            candidate_rep = _coerce_report(candidate)
            # Official municipal bulletins bypass crowd quorum immediately
            if candidate_rep.is_official_bulletin:
                return True, 0.99

            matching_count = 1  # includes candidate itself

            has_cand_geo = (
                candidate_rep.latitude is not None and candidate_rep.longitude is not None
            )

            for raw_prior in history:
                prior = _coerce_report(raw_prior)
                # Check temporal window (Report Sec 4.3: 5 minutes)
                if abs(candidate_rep.timestamp - prior.timestamp) > self.max_time_window_s:
                    continue

                has_prior_geo = (
                    prior.latitude is not None and prior.longitude is not None
                )

                # Spatial check: enforce physical distance <= 50m when GPS is available
                if has_cand_geo and has_prior_geo:
                    dist = haversine_distance_m(
                        candidate_rep.latitude,
                        candidate_rep.longitude,
                        prior.latitude,
                        prior.longitude,
                    )
                    if dist <= self.max_distance_m:
                        matching_count += 1
                elif candidate_rep.street_name == prior.street_name:
                    # Fallback to street name match only when GPS coordinates are missing
                    matching_count += 1

                if matching_count >= self.quorum_count:
                    # Joint probability calculation: P = 1 - (1 - p1) * (1 - p2)
                    p = 1.0 - (1.0 - candidate_rep.confidence) * (1.0 - prior.confidence)
                    return True, min(0.99, p)

            return False, candidate_rep.confidence * 0.5


class ConsensusBridge:
    """Coordinator mediating between LLM parser, Duy's filter, and Delta Overlay."""

    def __init__(
        self,
        overlay: InMemoryDeltaOverlay | None = None,
        duy_filter_fn: Callable[
            [ParsedHazardReport, list[ParsedHazardReport]], Any
        ]
        | None = None,
    ) -> None:
        self.overlay = overlay if overlay is not None else InMemoryDeltaOverlay()
        if duy_filter_fn is not None:
            self.duy_filter = duy_filter_fn
        elif CrowdConsensusFilter is not None:
            self.duy_filter = CrowdConsensusFilter().evaluate
        else:
            self.duy_filter = MockDuyConsensusFilter().evaluate
        self.pending_reports: list[ParsedHazardReport] = []
        self.verified_reports: list[ParsedHazardReport] = []
        self._lock = threading.Lock()
        self._max_history = 1000

    def ingest_report(
        self, report: ParsedHazardReport | dict[str, Any]
    ) -> tuple[bool, ParsedHazardReport]:
        """Process incoming parsed report through Duy's filter and commit if verified."""
        coerced = _coerce_report(report)
        with self._lock:
            history_pool = self.pending_reports + self.verified_reports
            res = self.duy_filter(coerced, history_pool)
            if len(res) == 3:
                is_verified, prob, agg_depth = res
            else:
                is_verified, prob = res
                agg_depth = coerced.depth_m

            if is_verified:
                coerced.verified = True
                coerced.confidence = prob
                coerced.depth_m = agg_depth
                # Remove corroborated pending entries for the same street/hazard type
                self.pending_reports = [
                    p
                    for p in self.pending_reports
                    if not (
                        p.hazard_type == coerced.hazard_type
                        and p.street_name == coerced.street_name
                    )
                ]
                self.verified_reports.append(coerced)
                if len(self.verified_reports) > self._max_history:
                    self.verified_reports = self.verified_reports[-self._max_history :]
                # Commit to live overlay
                self.overlay.register_hazard(coerced)
                return True, coerced

            # Keep in pending history for future correlation within rolling window
            self.pending_reports.append(coerced)
            if len(self.pending_reports) > self._max_history:
                self.pending_reports = self.pending_reports[-self._max_history :]
            return False, coerced


# Compatibility aliases
ConsensusOverlayBridge = ConsensusBridge
ConsensusFilterAdapter = ConsensusBridge

"""Consensus Adapter and Teammate Integration Bridge (Phuc <-> Duy <-> Bao).

Provides the unified pipeline connecting:
1. Phuc's parsed report (`ParsedHazardReport`)
2. Duy's probability consensus filter (`P7` spatiotemporal quorum)
3. Phuc's In-Memory Delta Overlay (`InMemoryDeltaOverlay`)
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from .delta_overlay import InMemoryDeltaOverlay
from .models import GeoPoint, ParsedHazardReport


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
    from smartroute.crowd_consensus.filter import MockDuyConsensusFilter
except ImportError:
    class MockDuyConsensusFilter:
        """Reference implementation of Trung Duy's P7 Spatiotemporal Consensus Filter."""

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
            candidate: ParsedHazardReport,
            history: list[ParsedHazardReport],
        ) -> tuple[bool, float]:
            if candidate.is_official_bulletin:
                return True, 0.99
            matching_count = 1
            has_cand_geo = (
                candidate.latitude is not None and candidate.longitude is not None
            )
            for prior in history:
                if abs(candidate.timestamp - prior.timestamp) > self.max_time_window_s:
                    continue
                has_prior_geo = (
                    prior.latitude is not None and prior.longitude is not None
                )
                if has_cand_geo and has_prior_geo:
                    dist = haversine_distance_m(
                        candidate.latitude,
                        candidate.longitude,
                        prior.latitude,
                        prior.longitude,
                    )
                    if dist <= self.max_distance_m:
                        matching_count += 1
                elif candidate.street_name == prior.street_name:
                    matching_count += 1
                if matching_count >= self.quorum_count:
                    p = 1.0 - (1.0 - candidate.confidence) * (1.0 - prior.confidence)
                    return True, min(0.99, p)
            return False, candidate.confidence * 0.5


class ConsensusBridge:
    """Coordinator mediating between LLM parser, Duy's filter, and Delta Overlay."""

    def __init__(
        self,
        overlay: InMemoryDeltaOverlay | None = None,
        duy_filter_fn: Callable[
            [ParsedHazardReport, list[ParsedHazardReport]], tuple[bool, float]
        ]
        | None = None,
    ) -> None:
        self.overlay = overlay if overlay is not None else InMemoryDeltaOverlay()
        self.duy_filter = duy_filter_fn or MockDuyConsensusFilter().evaluate
        self.pending_reports: list[ParsedHazardReport] = []
        self.verified_reports: list[ParsedHazardReport] = []

    def ingest_report(
        self, report: ParsedHazardReport
    ) -> tuple[bool, ParsedHazardReport]:
        """Process incoming parsed report through Duy's filter and commit if verified."""
        history_pool = self.pending_reports + self.verified_reports
        is_verified, prob = self.duy_filter(report, history_pool)

        if is_verified:
            report.verified = True
            report.confidence = prob
            self.verified_reports.append(report)
            # Commit to live overlay
            self.overlay.register_hazard(report)
            return True, report

        # Keep in pending history for future correlation within rolling window
        self.pending_reports.append(report)
        return False, report


# Compatibility aliases
ConsensusOverlayBridge = ConsensusBridge
ConsensusFilterAdapter = ConsensusBridge

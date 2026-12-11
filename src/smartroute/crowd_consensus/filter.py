"""P7 Spatiotemporal Crowd Consensus Noise Filter (Module M1 / Data Layer 4).

Filters noisy or spurious citizen hazard reports by enforcing:
1. Spatial proximity: Haversine distance <= 50 metres.
2. Temporal proximity: Rolling time window <= 300 seconds (5 minutes).
3. Quorum threshold: At least K >= 2 independent corroborating reports.
4. Official authority bypass: Official bulletins (traffic police, VOV, municipal flood boards)
   bypass crowd quorum immediately with P = 0.99.
5. Multi-source probability aggregation: P = 1 - PROD(1 - p_i).
"""

from __future__ import annotations

import datetime
import math
from dataclasses import dataclass, field
from typing import Any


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


def parse_timestamp_seconds(val: Any) -> float:
    """Parse various timestamp representations into POSIX seconds."""
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        val_clean = val.replace("Z", "+00:00")
        try:
            dt = datetime.datetime.fromisoformat(val_clean)
            return dt.timestamp()
        except ValueError:
            try:
                return float(val)
            except ValueError:
                return 0.0
    return 0.0


@dataclass
class HazardReport:
    """Unified hazard report representation supporting both raw JSON and ParsedHazardReport."""

    street: str
    depth_m: float = 0.0
    severity: str = "medium"
    timestamp: float = 0.0
    latitude: float | None = None
    longitude: float | None = None
    confidence: float = 0.80
    is_official_bulletin: bool = False
    verified: bool = False
    consensus_probability: float = 0.0
    edge_ids: list[Any] = field(default_factory=list)
    hazard_type: str = "FLOOD"
    reporter_id: str | None = None
    source_type: str = "citizen"
    source_id: str | None = None

    @classmethod
    def from_source(cls, obj: Any) -> HazardReport:
        """Create a HazardReport from a dict, ParsedHazardReport, or existing HazardReport."""
        if isinstance(obj, HazardReport):
            return obj

        if isinstance(obj, dict):
            # Coordinates can be [lat, lon] list/tuple
            coords = obj.get("coordinates")
            lat, lon = None, None
            if coords and len(coords) >= 2:
                lat, lon = float(coords[0]), float(coords[1])
            elif "latitude" in obj and "longitude" in obj:
                lat = float(obj["latitude"]) if obj["latitude"] is not None else None
                lon = float(obj["longitude"]) if obj["longitude"] is not None else None

            # Explicit unit contract: depth_cm (cm -> m) or depth_m / depth (m). No magic cutoff.
            if obj.get("depth_cm") is not None:
                depth = float(obj["depth_cm"]) / 100.0
            elif obj.get("depth_m") is not None:
                depth = float(obj["depth_m"])
            elif obj.get("depth") is not None:
                depth = float(obj["depth"])
            else:
                depth = 0.0
            if not math.isfinite(depth) or depth < 0.0:
                raise ValueError(f"Invalid hazard depth: {depth!r}")

            ts = parse_timestamp_seconds(obj.get("timestamp", 0.0))
            is_off = bool(obj.get("is_official_bulletin", obj.get("is_official", False)))
            source_type = str(obj.get("source_type", "official" if is_off else "citizen"))
            default_conf = 0.95 if is_off else (0.85 if source_type == "rss_news" else 0.80)
            conf = float(obj.get("confidence", default_conf))
            raw_sid = obj.get("source_id") or obj.get("url") or obj.get("article_url") or obj.get("user_id")
            source_id = str(raw_sid) if raw_sid is not None else None

            kind = obj.get("hazard_type", "FLOOD")
            return cls(
                street=str(obj.get("street", obj.get("street_name", ""))),
                depth_m=depth,
                severity=str(obj.get("severity", "medium")),
                timestamp=ts,
                latitude=lat,
                longitude=lon,
                confidence=conf,
                is_official_bulletin=is_off,
                verified=bool(obj.get("verified", False)),
                edge_ids=list(obj.get("edge_ids", [])),
                hazard_type=str(getattr(kind, "value", kind)).upper(),
                reporter_id=(str(obj["reporter_id"]) if obj.get("reporter_id") is not None else None),
                source_type=source_type,
                source_id=source_id,
            )

        # Object duck-typing (e.g. Phuc's ParsedHazardReport)
        street = getattr(obj, "street_name", getattr(obj, "street", ""))
        raw_cm = getattr(obj, "depth_cm", None)
        raw_m = getattr(obj, "depth_m", None)
        raw_d = getattr(obj, "depth", None)
        if raw_cm is not None:
            depth = float(raw_cm) / 100.0
        elif raw_m is not None:
            depth = float(raw_m)
        elif raw_d is not None:
            depth = float(raw_d)
        else:
            depth = 0.0
        if not math.isfinite(depth) or depth < 0.0:
            raise ValueError(f"Invalid hazard depth: {depth!r}")

        ts = parse_timestamp_seconds(getattr(obj, "timestamp", 0.0))
        lat = getattr(obj, "latitude", None)
        lon = getattr(obj, "longitude", None)
        is_off = getattr(obj, "is_official_bulletin", False)
        source_type = str(getattr(obj, "source_type", None) or ("official" if is_off else "citizen"))
        default_conf = 0.95 if is_off else (0.85 if source_type == "rss_news" else 0.80)
        conf = float(getattr(obj, "confidence", default_conf))
        edges = getattr(obj, "edge_ids", [])
        kind = getattr(obj, "hazard_type", "FLOOD")
        raw_sid = getattr(obj, "source_id", None) or getattr(obj, "url", None)

        return cls(
            street=street,
            depth_m=float(depth),
            severity=str(getattr(obj, "severity", "medium")),
            timestamp=ts,
            latitude=float(lat) if lat is not None else None,
            longitude=float(lon) if lon is not None else None,
            confidence=conf,
            is_official_bulletin=bool(is_off),
            verified=bool(getattr(obj, "verified", False)),
            edge_ids=list(edges),
            hazard_type=str(getattr(kind, "value", kind)).upper(),
            reporter_id=(
                str(getattr(obj, "reporter_id"))
                if getattr(obj, "reporter_id", None) is not None
                else None
            ),
            source_type=source_type,
            source_id=str(raw_sid) if raw_sid is not None else None,
        )


# QĐ14: a cluster is committed only if P_event = 1 - prod(1 - p_i) >= TAU_CONF.
# 0.80 is the report's example threshold, a design assumption to calibrate.
TAU_CONF = 0.80
OFFICIAL_P = 0.99


class UserTrustStore:
    """Bank credit-score trust model for citizen reporters (D5).

    Scores sit in [0, 1000]:
    - Cold-start S_0 = 350 -> p ~ 0.30 (needs 5 new accounts to pass 0.80).
    - High-trust S >= 750 -> p >= 0.75 (2 trusted accounts pass 0.80).
    - Shadow-ban S < 200 -> p = 0.0 (zero contribution).
    - Asymmetric update: false/spam penalty is 3x confirmed reward.
    """

    def __init__(
        self,
        *,
        initial_score: float = 350.0,
        base_score: float = 500.0,
        min_score: float = 0.0,
        max_score: float = 1000.0,
        shadow_ban_score: float = 200.0,
        reward_delta: float = 15.0,
        penalty_delta: float = 45.0,
        decay_half_life_s: float = 30.0 * 86400.0,
    ) -> None:
        self.initial_score = initial_score
        self.base_score = base_score
        self.min_score = min_score
        self.max_score = max_score
        self.shadow_ban_score = shadow_ban_score
        self.reward_delta = reward_delta
        self.penalty_delta = penalty_delta
        self.decay_half_life_s = decay_half_life_s
        self._scores: dict[str, tuple[float, float | None]] = {}

    def set_score(self, reporter_id: str, score: float, *, now: float | None = None) -> float:
        clamped = max(self.min_score, min(self.max_score, float(score)))
        self._scores[reporter_id] = (clamped, now)
        return clamped

    def get_score(self, reporter_id: str, *, now: float | None = None) -> float:
        if reporter_id not in self._scores:
            return self.initial_score
        score, last_ts = self._scores[reporter_id]
        if now is not None and last_ts is not None and now > last_ts and self.decay_half_life_s > 0:
            decay = 0.5 ** ((now - last_ts) / self.decay_half_life_s)
            score = self.base_score + (score - self.base_score) * decay
        return max(self.min_score, min(self.max_score, score))

    def score_to_probability(self, score: float) -> float:
        if score < self.shadow_ban_score:
            return 0.0
        # Logistic mapping centered at S_mid=550, k=0.0049 -> S=350 => ~0.30, S=750 => ~0.75
        p_min, p_max, s_mid, k = 0.05, 0.95, 550.0, 0.0049
        return p_min + (p_max - p_min) / (1.0 + math.exp(-k * (score - s_mid)))

    def get_trust_probability(self, reporter_id: str, *, now: float | None = None) -> float:
        return self.score_to_probability(self.get_score(reporter_id, now=now))

    def record_outcome(
        self,
        reporter_id: str,
        confirmed: bool,
        *,
        now: float | None = None,
    ) -> float:
        current = self.get_score(reporter_id, now=now)
        delta = self.reward_delta if confirmed else -self.penalty_delta
        return self.set_score(reporter_id, current + delta, now=now)


class CrowdConsensusFilter:
    """Spatiotemporal quorum filter for crowd-sourced flood & hazard reports."""

    def __init__(
        self,
        quorum_count: int = 2,
        max_distance_m: float = 50.0,
        max_time_window_s: float = 300.0,
        tau_conf: float = TAU_CONF,
        trust_store: UserTrustStore | None = None,
    ) -> None:
        if not 0.0 < tau_conf <= 1.0:
            raise ValueError("tau_conf must be in (0, 1]")
        self.quorum_count = quorum_count
        self.max_distance_m = max_distance_m
        self.max_time_window_s = max_time_window_s
        self.tau_conf = tau_conf
        self.trust_store = trust_store

    def _effective_confidence(self, report: HazardReport, *, now: float | None = None) -> float:
        if report.is_official_bulletin:
            return OFFICIAL_P
        if report.source_type == "rss_news":
            return min(0.95, report.confidence)
        if self.trust_store is not None and report.reporter_id:
            return self.trust_store.get_trust_probability(report.reporter_id, now=now)
        return min(0.95, report.confidence)

    def record_feedback(
        self,
        reporter_ids: list[str],
        confirmed: bool,
        *,
        now: float | None = None,
    ) -> None:
        if self.trust_store is None:
            return
        for rid in reporter_ids:
            if rid:
                self.trust_store.record_outcome(rid, confirmed, now=now)

    def evaluate(
        self,
        candidate_obj: Any,
        history_objs: list[Any],
        *,
        require_distinct_reporters: bool = True,
    ) -> tuple[bool, float, float]:
        """Check if candidate report meets spatiotemporal consensus (QĐ14).

        Cluster = same hazard type, Haversine d <= 50 m, |dt| <= 300 s, reports
        from distinct accounts (by default), K >= quorum_count; committed only
        when the Noisy-OR P_event >= tau_conf. Official bulletins bypass with 0.99.

        Returns:
            (is_verified: bool, consensus_probability: float, aggregated_depth_m: float)
        """
        candidate = HazardReport.from_source(candidate_obj)

        # Principle: Official authoritative broadcasts bypass citizen quorum
        if candidate.is_official_bulletin:
            return True, OFFICIAL_P, candidate.depth_m

        has_cand_geo = candidate.latitude is not None and candidate.longitude is not None
        matches: list[HazardReport] = [candidate]
        seen_sources = {candidate.source_id} if candidate.source_id else set()
        seen_reporters: set[str] = set()
        if require_distinct_reporters and candidate.reporter_id:
            seen_reporters.add(candidate.reporter_id)

        for item in history_objs:
            prior = HazardReport.from_source(item)
            if prior.hazard_type != candidate.hazard_type:
                continue
            # Deduplicate same RSS article / user submission so it cannot self-quorum
            if prior.source_id and prior.source_id in seen_sources:
                continue

            # Anti-spam / Sybil guard: ignore duplicate corroborations from the same reporter
            if require_distinct_reporters and prior.reporter_id and prior.reporter_id in seen_reporters:
                continue

            # Check temporal window (Report QĐ14: <= 300s / 5 minutes)
            if abs(candidate.timestamp - prior.timestamp) > self.max_time_window_s:
                continue

            has_prior_geo = prior.latitude is not None and prior.longitude is not None
            matched_prior = False

            # Spatial check: enforce physical distance <= 50m when GPS is available
            if has_cand_geo and has_prior_geo:
                dist = haversine_distance_m(
                    candidate.latitude,  # type: ignore[arg-type]
                    candidate.longitude,  # type: ignore[arg-type]
                    prior.latitude,  # type: ignore[arg-type]
                    prior.longitude,  # type: ignore[arg-type]
                )
                if dist <= self.max_distance_m:
                    matched_prior = True
            else:
                # Fallback to street name match only when GPS coordinates are absent
                s1 = candidate.street.lower().strip()
                s2 = prior.street.lower().strip()
                if s1 and s2 and s1 == s2:
                    matched_prior = True

            if matched_prior:
                matches.append(prior)
                if prior.source_id:
                    seen_sources.add(prior.source_id)
                if require_distinct_reporters and prior.reporter_id:
                    seen_reporters.add(prior.reporter_id)

        if len(matches) >= self.quorum_count:
            # Noisy-OR: P = 1 - PROD(1 - p_i), using credit-score trust when enabled.
            unreliable_prod = 1.0
            depth_sum = 0.0
            weight_sum = 0.0
            for m in matches:
                p_i = self._effective_confidence(m, now=candidate.timestamp)
                unreliable_prod *= (1.0 - min(0.95, p_i))
                depth_sum += m.depth_m * p_i
                weight_sum += p_i
            consensus_prob = min(0.99, 1.0 - unreliable_prod)
            # Weighted average depth with conservative floor to maximum depth reported
            agg_depth = depth_sum / weight_sum if weight_sum > 0 else candidate.depth_m
            agg_depth = max(agg_depth, max(m.depth_m for m in matches))
            if consensus_prob >= self.tau_conf:
                return True, consensus_prob, agg_depth
            return False, consensus_prob, candidate.depth_m

        # Uncorroborated single citizen report (attenuated confidence)
        single_p = self._effective_confidence(candidate, now=candidate.timestamp)
        return False, single_p * 0.5, candidate.depth_m

    def ingest_report(
        self,
        candidate_obj: Any,
        pending_pool: list[Any],
        verified_pool: list[Any],
    ) -> tuple[bool, HazardReport]:
        """Ingest incoming report, evaluating against historical pools and mutating state."""
        report = HazardReport.from_source(candidate_obj)
        history = pending_pool + verified_pool

        is_verified, prob, depth = self.evaluate(report, history)
        report.verified = is_verified
        report.consensus_probability = prob
        report.depth_m = depth

        if is_verified:
            verified_pool.append(report)
            return True, report

        pending_pool.append(report)
        return False, report


# Teammate backward-compatibility alias matching MockDuyConsensusFilter
class MockDuyConsensusFilter:
    """Drop-in adapter matching Le Quang Nguyen Phuc's consensus_adapter.py interface."""

    def __init__(
        self,
        quorum_count: int = 2,
        max_distance_m: float = 50.0,
        max_time_window_s: float = 300.0,
    ) -> None:
        self._filter = CrowdConsensusFilter(
            quorum_count=quorum_count,
            max_distance_m=max_distance_m,
            max_time_window_s=max_time_window_s,
        )

    def evaluate(
        self,
        candidate: Any,
        history: list[Any],
    ) -> tuple[bool, float]:
        is_verified, prob, _ = self._filter.evaluate(candidate, history)
        return is_verified, prob


_DEFAULT_FILTER = CrowdConsensusFilter(
    quorum_count=2,
    max_distance_m=50.0,
    max_time_window_s=300.0,
)


def verify_crowd_consensus(
    new_report: dict[str, Any] | Any,
    pending_reports: list[Any],
) -> tuple[bool, float]:
    """Verify citizen hazard report via P7 spatiotemporal consensus (task.md Week 8 contract).

    Enforces:
    - Spatial clustering: Haversine distance <= 50 metres.
    - Temporal window: Rolling time window <= 300 seconds (5 minutes).
    - Quorum validation: At least K >= 2 corroborating reports (or official bulletin bypass).
    - Probability aggregation: P = 1 - PROD(1 - p_i).

    Returns:
        tuple[bool, float]: (is_verified, consensus_probability)
    """
    is_verified, prob, _ = _DEFAULT_FILTER.evaluate(new_report, pending_reports)
    return is_verified, prob

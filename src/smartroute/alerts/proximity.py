"""Proximity Hazard Alert and Multi-Modal Notification Trigger System.

Monitors real-time commuter proximity to road obstacles, floods, and closures,
evaluating Deontic safety constraints against vehicle clearance thresholds (H_safe).

Report reference: Section 4.3 (Flooding & Clearance Dynamics), Section 2.2.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any

from smartroute.routing.types import EdgeId, HazardOverlay, HazardState, Vehicle


class AlertLevel(str, Enum):
    """Categorized hazard severity levels."""

    INFO = "INFO"           # Minor road defects (pothole, construction, puddles < 5cm)
    WARNING = "WARNING"     # Manageable flood (5cm <= depth < H_safe), reduced speed
    CRITICAL = "CRITICAL"   # Unpassable barrier (depth >= H_safe or CLOSED), reroute needed (QĐ3C/QĐ15)


# QĐ15 activation zone: within LOOKAHEAD_DISTANCE_M (slow traffic) OR within
# LOOKAHEAD_TIME_S of arrival (fast traffic: 100 m at 40 km/h is only ~9 s).
# 30 s is a design assumption, not a calibrated reaction time.
LOOKAHEAD_DISTANCE_M = 100.0
LOOKAHEAD_TIME_S = 30.0


class AlertModality(str, Enum):
    """UI notification output channels."""

    POPUP = "popup"
    SOUND = "sound"
    VIBRATION = "vibration"
    VISUAL_FLASH = "visual_flash"
    SPEECH = "speech"


def resolve_platform_modalities(
    modalities: Sequence[AlertModality],
    platform: str = "android",
) -> tuple[AlertModality, ...]:
    """Adapt alert output channels for cross-platform mobile and desktop telemetry.

    - ``android``: preserves hardware vibration (``VIBRATION``), audio chime, and popup.
    - ``ios``: Safari blocks ``navigator.vibrate``, so ``VIBRATION`` is replaced with
      ``VISUAL_FLASH`` and ``SOUND`` (Web Audio API beep fallback).
    - ``desktop``: replaces ``VIBRATION`` with ``VISUAL_FLASH`` while retaining ``SOUND``.
    """
    norm_platform = (platform or "android").strip().lower()
    if norm_platform == "android":
        return tuple(modalities)

    adapted: list[AlertModality] = []
    for mod in modalities:
        if mod == AlertModality.VIBRATION:
            if AlertModality.VISUAL_FLASH not in adapted:
                adapted.append(AlertModality.VISUAL_FLASH)
            if AlertModality.SOUND not in adapted:
                adapted.append(AlertModality.SOUND)
        elif mod not in adapted:
            adapted.append(mod)
    return tuple(adapted)


@dataclass(frozen=True)
class AlertPayload:
    """Standardized alert payload delivered to frontend UI and voice assistants."""

    triggered: bool
    level: AlertLevel | None
    hazard_type: str | None
    distance_m: float
    time_to_hazard_s: float
    water_depth_m: float
    clearance_margin_m: float | None
    modalities: tuple[AlertModality, ...]
    message_vi: str
    reroute_suggested: bool
    edge_id: EdgeId | None = None
    hazard_coord: tuple[float, float] | None = None

    @property
    def channels(self) -> tuple[str, ...]:
        """Report schema channel names: POPUP, SOUND, VIBRATION."""
        return tuple(m.name for m in self.modalities)

    @property
    def message(self) -> str:
        return self.message_vi

    def to_dict(self) -> dict[str, Any]:
        """AlertPayload in the report's schema {level, channels, distance_m, time_to_hazard_s, message}."""

        def finite(value: float) -> float | None:
            return value if math.isfinite(value) else None

        return {
            "triggered": self.triggered,
            "level": self.level.value if self.level is not None else None,
            "channels": list(self.channels),
            "distance_m": finite(self.distance_m),
            "time_to_hazard_s": finite(self.time_to_hazard_s),
            "message": self.message_vi,
            "hazard_type": self.hazard_type,
            "water_depth_m": self.water_depth_m,
            "clearance_margin_m": self.clearance_margin_m,
            "reroute_suggested": self.reroute_suggested,
        }


def haversine_distance_m(
    coord1: tuple[float, float], coord2: tuple[float, float]
) -> float:
    """Calculate the great-circle distance between two (lat, lon) points in metres."""
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    r = 6371000.0  # Earth radius in metres

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def evaluate_edge_hazard(
    edge: EdgeId,
    hazard_state: HazardState,
    vehicle: Vehicle,
    distance_m: float,
    speed_mps: float = 8.33,
    hazard_coord: tuple[float, float] | None = None,
    clearance_m: float | None = None,
) -> AlertPayload:
    """Evaluate Deontic rules and generate an AlertPayload for an edge.

    clearance_m overrides the vehicle class H_safe (custom vehicle). Boundaries
    match QĐ3C/QĐ7A: H >= H_safe is CRITICAL, 0.05 <= H < H_safe WARNING.
    """
    h_safe = min(float(clearance_m), 0.50) if clearance_m is not None else min(float(vehicle.h_safe), 0.50)
    speed = max(speed_mps, 1.0)
    time_to_hazard = distance_m / speed
    raw_depth = hazard_state.depth_m
    flags = hazard_state.flags

    # Fail closed on malformed/non-finite/negative water depths (matches router hard gate)
    if not math.isfinite(raw_depth) or raw_depth < 0.0:
        return AlertPayload(
            triggered=True,
            level=AlertLevel.CRITICAL,
            hazard_type="FLOOD_CRITICAL",
            distance_m=distance_m,
            time_to_hazard_s=time_to_hazard,
            water_depth_m=None,
            clearance_margin_m=None,
            modalities=(AlertModality.POPUP, AlertModality.SOUND, AlertModality.VIBRATION),
            message_vi=f"NGUY HIỂM: Phía trước {distance_m:.0f}m dữ liệu mực nước bất thường! Vui lòng chuyển hướng!",
            reroute_suggested=True,
            edge_id=edge,
            hazard_coord=hazard_coord,
        )

    depth = float(raw_depth)

    # Case 1: Road explicitly closed / blocked
    if "CLOSED" in flags:
        return AlertPayload(
            triggered=True,
            level=AlertLevel.CRITICAL,
            hazard_type="BLOCKED",
            distance_m=distance_m,
            time_to_hazard_s=time_to_hazard,
            water_depth_m=depth,
            clearance_margin_m=None,
            modalities=(AlertModality.POPUP, AlertModality.SOUND, AlertModality.VIBRATION),
            message_vi=f"NGUY HIỂM: Phía trước {distance_m:.0f}m đường bị chặn hoàn toàn! Vui lòng chuyển hướng!",
            reroute_suggested=True,
            edge_id=edge,
            hazard_coord=hazard_coord,
        )

    # Case 2: Water depth exceeds vehicle clearance threshold (H_safe)
    if depth >= h_safe:
        deficit = depth - h_safe
        return AlertPayload(
            triggered=True,
            level=AlertLevel.CRITICAL,
            hazard_type="FLOOD_CRITICAL",
            distance_m=distance_m,
            time_to_hazard_s=time_to_hazard,
            water_depth_m=depth,
            clearance_margin_m=-deficit,
            modalities=(AlertModality.POPUP, AlertModality.SOUND, AlertModality.VIBRATION),
            message_vi=(
                f"NGUY HIỂM: Phía trước {distance_m:.0f}m ngập sâu {depth * 100:.0f}cm "
                f"(chạm/vượt ngưỡng xe {deficit * 100:.0f}cm)! Dừng xe hoặc chuyển hướng ngay!"
            ),
            reroute_suggested=True,
            edge_id=edge,
            hazard_coord=hazard_coord,
        )

    # Case 3: Water depth is passable with caution (0.05m <= depth < H_safe)
    if depth >= 0.05:
        margin = h_safe - depth
        return AlertPayload(
            triggered=True,
            level=AlertLevel.WARNING,
            hazard_type="FLOOD_PASSABLE",
            distance_m=distance_m,
            time_to_hazard_s=time_to_hazard,
            water_depth_m=depth,
            clearance_margin_m=margin,
            modalities=(AlertModality.POPUP, AlertModality.SOUND),
            message_vi=(
                f"CHÚ Ý: Phía trước {distance_m:.0f}m ngập {depth * 100:.0f}cm. "
                f"Gầm xe còn an toàn ({margin * 100:.0f}cm), hãy giảm tốc độ."
            ),
            reroute_suggested=False,
            edge_id=edge,
            hazard_coord=hazard_coord,
        )

    # Case 4: Physical road defects (pothole, construction, minor puddle)
    defect_label = "ổ gà / mặt đường xấu"
    if "POTHOLE" in flags:
        defect_label = "ổ gà sâu"
    elif "CONSTRUCTION" in flags:
        defect_label = "công trình rào chắn"

    return AlertPayload(
        triggered=True,
        level=AlertLevel.INFO,
        hazard_type="ROAD_DEFECT",
        distance_m=distance_m,
        time_to_hazard_s=time_to_hazard,
        water_depth_m=depth,
        clearance_margin_m=h_safe,
        modalities=(AlertModality.POPUP,),
        message_vi=f"THÔNG BÁO: Phía trước {distance_m:.0f}m có {defect_label}. Vui lòng chú ý quan sát.",
        reroute_suggested=False,
        edge_id=edge,
        hazard_coord=hazard_coord,
    )


def check_route_proximity_alerts(
    current_coord: tuple[float, float],
    upcoming_edges: Sequence[EdgeId],
    overlay: HazardOverlay | Mapping[EdgeId, HazardState],
    vehicle: Vehicle,
    current_time: float,
    edge_coords_map: Mapping[EdgeId, tuple[float, float]] | None = None,
    edge_lengths_map: Mapping[EdgeId, float] | None = None,
    current_speed_mps: float = 8.33,
    lookahead_distance_m: float = LOOKAHEAD_DISTANCE_M,
    lookahead_time_s: float = LOOKAHEAD_TIME_S,
    clearance_m: float | None = None,
) -> AlertPayload:
    """Scan upcoming route edges within look-ahead horizon and trigger highest-priority alert.

    An edge is inside the activation zone when d_rem <= lookahead_distance_m OR
    tau_arr = d_rem / speed <= lookahead_time_s (QĐ15).
    Priority order: CRITICAL > WARNING > INFO. Within same level, closer distance wins.
    """
    speed = max(current_speed_mps, 1.0)
    severity_order = {AlertLevel.CRITICAL: 3, AlertLevel.WARNING: 2, AlertLevel.INFO: 1}
    best_alert: AlertPayload | None = None
    accumulated_distance = 0.0

    for idx, edge in enumerate(upcoming_edges):
        edge_len = 30.0
        if edge_lengths_map and edge in edge_lengths_map:
            edge_len = edge_lengths_map[edge]

        edge_coord = edge_coords_map.get(edge) if edge_coords_map else None

        # Distance to the start of the segment (0 for first edge) and midpoint
        start_dist = accumulated_distance
        if edge_coord is not None:
            dist = haversine_distance_m(current_coord, edge_coord)
        else:
            dist = start_dist + (edge_len / 2.0)

        accumulated_distance += edge_len

        # Check horizon against segment entry distance so long first edges (>200m) are never skipped.
        # On coordinate-mapped routes that may curve closer later, continue instead of breaking early.
        entry_dist = dist if edge_coord is not None else start_dist
        if entry_dist > lookahead_distance_m and entry_dist / speed > lookahead_time_s:
            if edge_coord is None:
                break
            continue

        # Check hazard state (support any Mapping, not only plain dict)
        if isinstance(overlay, Mapping):
            state = overlay.get(edge)
        elif hasattr(overlay, "get"):
            try:
                state = overlay.get(edge, current_time)
            except TypeError:
                state = overlay.get(edge)
        else:
            state = None

        if state is None:
            continue

        # Ignore clean roads with non-negative finite water < 5cm and no flags
        if math.isfinite(state.depth_m) and 0.0 <= state.depth_m < 0.05 and not state.flags:
            continue

        alert = evaluate_edge_hazard(
            edge=edge,
            hazard_state=state,
            vehicle=vehicle,
            distance_m=dist,
            speed_mps=current_speed_mps,
            hazard_coord=edge_coord,
            clearance_m=clearance_m,
        )

        if best_alert is None:
            best_alert = alert
        else:
            cur_prio = severity_order.get(alert.level, 0)
            best_prio = severity_order.get(best_alert.level, 0)
            if cur_prio > best_prio:
                best_alert = alert
            elif cur_prio == best_prio and alert.distance_m < best_alert.distance_m:
                best_alert = alert

    if best_alert is not None:
        return best_alert

    # No hazard within lookahead range
    return AlertPayload(
        triggered=False,
        level=None,
        hazard_type=None,
        distance_m=math.inf,
        time_to_hazard_s=math.inf,
        water_depth_m=0.0,
        clearance_margin_m=clearance_m if clearance_m is not None else vehicle.h_safe,
        modalities=(),
        message_vi="Lộ trình an toàn, không có chướng ngại vật phía trước.",
        reroute_suggested=False,
    )

"""Point of No Return (PNR) hazard alert engine for SmartRoute (Module M3/Alerts).

Owner: Tran Duc Toan (25125091) - Group 06 (Week 09 Task Division)
Combines the vehicle's live position with M5 water rising rate (dH/dt) and
Safety Buffer outputs (from Pham Tien Dung's ``src/flood_predictor/safety_buffer.py``)
to warn drivers at the *last safe escape intersection* before entering a rising
flood trap where water would exceed ``H_safe`` mid-segment.

Designed to stay dependency-light (pure Python stdlib + optional ``networkx``/M5
duck typing) so it works both in full scientific environments and lightweight
server/fallback deployments.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from smartroute.alerts.proximity import (
    AlertLevel,
    AlertModality,
    AlertPayload,
    haversine_distance_m,
    resolve_platform_modalities,
)
from smartroute.alerts.voice import get_point_of_no_return_voice_text
from smartroute.routing.types import EdgeId

DEFAULT_SPEED_MPS: float = 8.33
DEFAULT_WARNING_BUFFER_S: float = 300.0
DEFAULT_LOOKAHEAD_M: float = 1500.0
STEADY_RATE_TOL_MPS: float = 1e-7


@dataclass(frozen=True)
class PointOfNoReturnAlert:
    """Structured Point-of-No-Return alert with escape-junction guidance."""

    triggered: bool
    point_of_no_return: bool
    level: AlertLevel | None
    threat_status: str
    reroute_suggested: bool
    current_depth_m: float | None
    depth_at_exit_m: float | None
    dh_dt_mps: float | None
    dh_dt_cm_per_min: float | None
    trend: str
    time_to_unsafe_s: float | None
    safety_buffer_s: float | None
    distance_to_threat_m: float | None
    time_to_threat_s: float | None
    first_threat_edge_id: str | None
    decision_node_id: int | None
    decision_coord: tuple[float, float] | None
    distance_to_decision_node_m: float | None
    decision_window_s: float | None
    escape_edge_ids: tuple[str, ...]
    escape_coords: tuple[tuple[float, float], ...]
    escape_street_name: str | None
    modalities: tuple[AlertModality, ...]
    message_vi: str
    voice_prompt_vi: str
    escape_instruction_vi: str
    model_status: str = "ANALYTICAL"

    def to_payload(self) -> AlertPayload:
        """Convert into a standard ``AlertPayload`` for unified alert consumers."""
        depth = self.current_depth_m if self.current_depth_m is not None else 0.0
        dist = (
            self.distance_to_decision_node_m
            if self.distance_to_decision_node_m is not None
            else (self.distance_to_threat_m if self.distance_to_threat_m is not None else math.inf)
        )
        tta = (
            self.decision_window_s
            if self.decision_window_s is not None
            else (self.time_to_threat_s if self.time_to_threat_s is not None else math.inf)
        )
        parsed_edge: EdgeId | None = None
        if self.first_threat_edge_id and ":" in self.first_threat_edge_id:
            parts = self.first_threat_edge_id.split(":")
            if len(parts) == 3:
                try:
                    parsed_edge = (int(parts[0]), int(parts[1]), int(parts[2]))
                except ValueError:
                    parsed_edge = None

        return AlertPayload(
            triggered=self.triggered,
            level=self.level,
            hazard_type="POINT_OF_NO_RETURN" if self.point_of_no_return else ("RISING_FLOOD_WARNING" if self.triggered else None),
            distance_m=dist,
            time_to_hazard_s=tta,
            water_depth_m=depth,
            clearance_margin_m=None,
            modalities=self.modalities,
            message_vi=self.message_vi,
            reroute_suggested=self.reroute_suggested,
            edge_id=parsed_edge,
            hazard_coord=self.decision_coord,
        )

    def to_dict(self, *, platform: str = "android") -> dict[str, Any]:
        """Serialize to JSON-safe dictionary with platform-adapted modalities."""
        adapted = resolve_platform_modalities(self.modalities, platform=platform)
        return {
            "triggered": self.triggered,
            "point_of_no_return": self.point_of_no_return,
            "alert_level": self.level.value if self.level is not None else None,
            "threat_status": self.threat_status,
            "reroute_suggested": self.reroute_suggested,
            "current_depth_m": self.current_depth_m,
            "depth_at_exit_m": self.depth_at_exit_m,
            "dh_dt_mps": self.dh_dt_mps,
            "dh_dt_cm_per_min": self.dh_dt_cm_per_min,
            "trend": self.trend,
            "time_to_unsafe_s": self.time_to_unsafe_s,
            "safety_buffer_s": self.safety_buffer_s,
            "distance_to_threat_m": self.distance_to_threat_m,
            "time_to_threat_s": self.time_to_threat_s,
            "first_threat_edge_id": self.first_threat_edge_id,
            "decision_node_id": self.decision_node_id,
            "decision_coord": list(self.decision_coord) if self.decision_coord else None,
            "distance_to_decision_node_m": self.distance_to_decision_node_m,
            "decision_window_s": self.decision_window_s,
            "escape_edge_ids": list(self.escape_edge_ids),
            "escape_coords": [list(c) for c in self.escape_coords],
            "escape_street_name": self.escape_street_name,
            "modalities": [m.value for m in adapted],
            "platform": platform,
            "message_vi": self.message_vi,
            "voice_prompt_vi": self.voice_prompt_vi,
            "escape_instruction_vi": self.escape_instruction_vi,
            "model_status": self.model_status,
        }


def _resolve_clearance_m(vehicle_or_h_safe: float | Any) -> float:
    raw = vehicle_or_h_safe
    if isinstance(raw, bool):
        raise ValueError("h_safe must be a numeric clearance or Vehicle, not bool")
    if not isinstance(raw, (int, float)):
        if hasattr(raw, "h_safe") and not callable(raw.h_safe):
            raw = raw.h_safe
        elif hasattr(raw, "h_safe_m") and not callable(raw.h_safe_m):
            raw = raw.h_safe_m
        else:
            raise ValueError("Expected numeric h_safe_m or Vehicle/VehicleProfile")
    val = float(raw)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"Clearance H_safe must be finite and >= 0, got {val}")
    return val


def _norm_edge_str(edge: EdgeId | str) -> str:
    if isinstance(edge, str):
        return edge
    return f"{int(edge[0])}:{int(edge[1])}:{int(edge[2])}"


def _parse_edge_tuple(edge: EdgeId | str) -> tuple[int, int, int] | None:
    if isinstance(edge, tuple) and len(edge) == 3:
        return int(edge[0]), int(edge[1]), int(edge[2])
    if isinstance(edge, str) and ":" in edge:
        parts = edge.split(":")
        if len(parts) == 3:
            try:
                return int(parts[0]), int(parts[1]), int(parts[2])
            except ValueError:
                return None
    return None


def _get_node_coord(
    node_id: int | None,
    graph: Any = None,
    node_coords_map: Mapping[int, tuple[float, float]] | None = None,
) -> tuple[float, float] | None:
    if node_id is None:
        return None
    if node_coords_map and node_id in node_coords_map:
        c = node_coords_map[node_id]
        return float(c[0]), float(c[1])
    if graph is not None and node_id in graph:
        data = graph.nodes[node_id]
        if "y" in data and "x" in data:
            return float(data["y"]), float(data["x"])
    return None


def _resolve_escape_details(
    escape_edge_ids: Sequence[str],
    graph: Any = None,
    node_coords_map: Mapping[int, tuple[float, float]] | None = None,
) -> tuple[tuple[tuple[float, float], ...], str | None]:
    if not escape_edge_ids or graph is None:
        return (), None
    best_edge = _parse_edge_tuple(escape_edge_ids[0])
    if best_edge is None:
        return (), None
    u, v, k = best_edge
    street_name: str | None = None
    coords: list[tuple[float, float]] = []
    if graph.has_edge(u, v, k):
        edata = graph.edges[u, v, k]
        raw_name = edata.get("name")
        if isinstance(raw_name, (list, tuple)):
            raw_name = next((str(x) for x in raw_name if x), None)
        if raw_name:
            street_name = str(raw_name)
        geom = edata.get("geometry")
        if geom is not None and hasattr(geom, "coords"):
            coords = [(float(y), float(x)) for x, y in geom.coords]
    if not coords:
        cu = _get_node_coord(u, graph, node_coords_map)
        cv = _get_node_coord(v, graph, node_coords_map)
        if cu and cv:
            coords = [cu, cv]
    return tuple(coords), street_name


def estimate_rain_rising_rate_mps(
    rainfall_mm_h: float,
    *,
    drainage_capacity_mm_h: float = 18.0,
    ponding_amplification: float = 4.5,
    tidal_slope_mps: float = 0.0,
) -> float:
    """Analytical local dH/dt estimator (m/s) for flash-rain surge scenarios.

    When net rainfall exceeds storm-sewer drainage capacity in low-lying basins,
    local street ponding accumulates faster than flat rainfall due to catchment runoff.
    """
    if not math.isfinite(rainfall_mm_h) or rainfall_mm_h < 0.0:
        raise ValueError("rainfall_mm_h must be finite and >= 0")
    net_mm_h = max(0.0, rainfall_mm_h - drainage_capacity_mm_h)
    rain_m_per_s = (net_mm_h / 1000.0 / 3600.0) * ponding_amplification
    return rain_m_per_s + tidal_slope_mps


def alert_from_safety_assessment(
    assessment: Any,
    *,
    current_coord: tuple[float, float] | None = None,
    speed_mps: float = DEFAULT_SPEED_MPS,
    graph: Any = None,
    node_coords_map: Mapping[int, tuple[float, float]] | None = None,
) -> PointOfNoReturnAlert:
    """Convert an M5 ``RouteSafetyAssessment`` + live car GPS into a ``PointOfNoReturnAlert``."""
    alert_level_obj = getattr(assessment, "alert_level", "NONE")
    alert_level_raw = (
        alert_level_obj.value
        if hasattr(alert_level_obj, "value")
        else str(alert_level_obj)
    )
    point_of_no_return = bool(getattr(assessment, "point_of_no_return", False))
    reroute = bool(getattr(assessment, "reroute_suggested", False))
    threat_status_obj = getattr(assessment, "threat_status", "SAFE")
    threat_status = (
        threat_status_obj.value
        if hasattr(threat_status_obj, "value")
        else str(threat_status_obj)
    )
    first_threat = getattr(assessment, "first_threat", None)
    cur_depth = getattr(first_threat, "current_depth_m", None) if first_threat else None
    exit_depth = getattr(first_threat, "depth_at_exit_m", None) if first_threat else None
    dh_dt_mps = getattr(first_threat, "dh_dt_mps", None) if first_threat else getattr(assessment, "max_dh_dt_mps", None)
    dh_dt_cm_min = (
        getattr(first_threat, "dh_dt_cm_per_min", None)
        if first_threat
        else (dh_dt_mps * 6000.0 if dh_dt_mps is not None else None)
    )
    trend_obj = getattr(first_threat, "trend", "NO_DATA") if first_threat else "STEADY"
    trend = trend_obj.value if hasattr(trend_obj, "value") else str(trend_obj)
    ttu_s = getattr(first_threat, "time_to_unsafe_s", None) if first_threat else None
    buf_s = getattr(assessment, "min_safety_buffer_s", None)
    if buf_s is None and first_threat is not None:
        buf_s = getattr(first_threat, "safety_buffer_s", None)

    decision_node_id = getattr(assessment, "decision_node_id", None)
    decision_coord = _get_node_coord(decision_node_id, graph, node_coords_map)
    dist_decision = getattr(assessment, "distance_to_decision_node_m", None)
    window_s = getattr(assessment, "decision_window_s", None)
    if dist_decision is None and current_coord is not None and decision_coord is not None:
        live_dist = haversine_distance_m(current_coord, decision_coord)
        dist_decision = live_dist
        window_s = live_dist / max(speed_mps, 1.0)

    escape_ids = tuple(str(e) for e in (getattr(assessment, "escape_edge_ids", ()) or ()))
    escape_coords, escape_street = _resolve_escape_details(escape_ids, graph, node_coords_map)
    message_vi = str(getattr(assessment, "message_vi", ""))
    model_status = str(getattr(assessment, "model_status", "FORECAST"))

    if alert_level_raw == "CRITICAL" or point_of_no_return:
        level: AlertLevel | None = AlertLevel.CRITICAL
        triggered = True
        modalities = (
            AlertModality.POPUP,
            AlertModality.SOUND,
            AlertModality.VIBRATION,
            AlertModality.SPEECH,
        )
        escape_instr = (
            f"Rẽ thoát hiểm tại ngã tư phía trước (~{int(round(dist_decision or 0))}m)"
            + (f" vào {escape_street}" if escape_street else "")
            if decision_node_id is not None or escape_street
            else "Dừng xe hoặc quay đầu ngay trước đoạn ngập!"
        )
        voice_prompt = get_point_of_no_return_voice_text(
            distance_to_junction_m=dist_decision,
            dh_dt_cm_per_min=dh_dt_cm_min,
            escape_street=escape_street,
            safety_buffer_s=buf_s,
            critical=True,
        )
    elif alert_level_raw == "WARNING":
        level = AlertLevel.WARNING
        triggered = True
        modalities = (
            AlertModality.POPUP,
            AlertModality.SOUND,
            AlertModality.SPEECH,
        )
        escape_instr = (
            f"Cân nhắc rẽ sớm sau {int(round(dist_decision or 0))}m"
            + (f" vào {escape_street}" if escape_street else "")
        )
        voice_prompt = get_point_of_no_return_voice_text(
            distance_to_junction_m=dist_decision,
            dh_dt_cm_per_min=dh_dt_cm_min,
            escape_street=escape_street,
            safety_buffer_s=buf_s,
            critical=False,
        )
    else:
        level = None
        triggered = False
        modalities = ()
        escape_instr = "Tiếp tục lộ trình hiện tại."
        voice_prompt = ""

    return PointOfNoReturnAlert(
        triggered=triggered,
        point_of_no_return=point_of_no_return,
        level=level,
        threat_status=threat_status,
        reroute_suggested=reroute,
        current_depth_m=cur_depth,
        depth_at_exit_m=exit_depth,
        dh_dt_mps=dh_dt_mps,
        dh_dt_cm_per_min=dh_dt_cm_min,
        trend=trend,
        time_to_unsafe_s=ttu_s,
        safety_buffer_s=buf_s,
        distance_to_threat_m=getattr(assessment, "distance_to_threat_m", None),
        time_to_threat_s=getattr(assessment, "time_to_threat_s", None),
        first_threat_edge_id=getattr(assessment, "first_threat_edge_id", None),
        decision_node_id=decision_node_id,
        decision_coord=decision_coord,
        distance_to_decision_node_m=dist_decision,
        decision_window_s=window_s,
        escape_edge_ids=escape_ids,
        escape_coords=escape_coords,
        escape_street_name=escape_street,
        modalities=modalities,
        message_vi=message_vi or escape_instr,
        voice_prompt_vi=voice_prompt,
        escape_instruction_vi=escape_instr,
        model_status=model_status,
    )


def evaluate_point_of_no_return(
    current_coord: tuple[float, float],
    upcoming_edges: Sequence[EdgeId | str],
    vehicle_or_h_safe: float | Any,
    *,
    forecaster: Any = None,
    assessment: Any = None,
    current_time: Any = None,
    edge_depths_m: Mapping[EdgeId | str, float] | None = None,
    edge_rates_mps: Mapping[EdgeId | str, float] | float = 0.0,
    edge_lengths_m: Mapping[EdgeId | str, float] | Sequence[float] | None = None,
    speed_mps: float = DEFAULT_SPEED_MPS,
    lookahead_distance_m: float = DEFAULT_LOOKAHEAD_M,
    warning_buffer_s: float = DEFAULT_WARNING_BUFFER_S,
    graph: Any = None,
    node_coords_map: Mapping[int, tuple[float, float]] | None = None,
) -> PointOfNoReturnAlert:
    """Evaluate Point of No Return along ``upcoming_edges`` combining live GPS + ``dH/dt``.

    Supports both:
    1. M5 ``RouteSafetyAssessment`` / ``FutureFloodForecaster`` delegation (from
       ``src/flood_predictor/safety_buffer.py``) when ``assessment`` or ``forecaster``
       is supplied.
    2. Dependency-light linear rising-water analytical scan when running on the
       lightweight server or offline graph without numpy/shapely/utide.
    """
    if assessment is not None:
        return alert_from_safety_assessment(
            assessment,
            current_coord=current_coord,
            speed_mps=speed_mps,
            graph=graph,
            node_coords_map=node_coords_map,
        )

    if forecaster is not None:
        m5_assessment = forecaster.evaluate_route_safety(
            upcoming_edges,
            current_time,
            vehicle_or_h_safe,
            edge_lengths_m=edge_lengths_m,
            speed_mps=speed_mps,
            lookahead_distance_m=lookahead_distance_m,
            warning_buffer_s=warning_buffer_s,
            graph=graph,
        )
        return alert_from_safety_assessment(
            m5_assessment,
            current_coord=current_coord,
            speed_mps=speed_mps,
            graph=graph,
            node_coords_map=node_coords_map,
        )

    clearance = _resolve_clearance_m(vehicle_or_h_safe)
    speed = max(float(speed_mps), 0.5)
    if not upcoming_edges:
        return PointOfNoReturnAlert(
            triggered=False,
            point_of_no_return=False,
            level=None,
            threat_status="SAFE",
            reroute_suggested=False,
            current_depth_m=0.0,
            depth_at_exit_m=0.0,
            dh_dt_mps=0.0,
            dh_dt_cm_per_min=0.0,
            trend="STEADY",
            time_to_unsafe_s=None,
            safety_buffer_s=None,
            distance_to_threat_m=None,
            time_to_threat_s=None,
            first_threat_edge_id=None,
            decision_node_id=None,
            decision_coord=None,
            distance_to_decision_node_m=None,
            decision_window_s=None,
            escape_edge_ids=(),
            escape_coords=(),
            escape_street_name=None,
            modalities=(),
            message_vi="Không có đoạn đường phía trước để đánh giá.",
            voice_prompt_vi="",
            escape_instruction_vi="Tiếp tục lộ trình hiện tại.",
            model_status="ANALYTICAL",
        )

    norm_depths: dict[str, float] = (
        {_norm_edge_str(k): float(v) for k, v in edge_depths_m.items()}
        if edge_depths_m
        else {}
    )
    if isinstance(edge_rates_mps, Mapping):
        norm_rates: dict[str, float] | None = {
            _norm_edge_str(k): float(v) for k, v in edge_rates_mps.items()
        }
        default_rate = 0.0
    else:
        norm_rates = None
        default_rate = float(edge_rates_mps)

    cum_dist = 0.0
    cum_time = 0.0
    # Adjust starting offset if we know first node coordinate vs live GPS
    first_tuple = _parse_edge_tuple(upcoming_edges[0])
    if first_tuple is not None:
        u0_coord = _get_node_coord(first_tuple[0], graph, node_coords_map)
        if u0_coord is not None:
            gap_m = haversine_distance_m(current_coord, u0_coord)
            if gap_m <= 200.0:
                cum_dist = gap_m
                cum_time = gap_m / speed

    entries: list[dict[str, Any]] = []
    threat_pos: int | None = None
    threat_severity = 0  # 0=SAFE, 1=WARNING, 2=CRITICAL, 3=UNSAFE_NOW

    for idx, raw_edge in enumerate(upcoming_edges):
        e_str = _norm_edge_str(raw_edge)
        e_tup = _parse_edge_tuple(raw_edge)
        edge_len = 35.0
        if isinstance(edge_lengths_m, Sequence) and idx < len(edge_lengths_m):
            edge_len = float(edge_lengths_m[idx])
        elif isinstance(edge_lengths_m, Mapping):
            if raw_edge in edge_lengths_m:
                edge_len = float(edge_lengths_m[raw_edge])
            elif e_str in edge_lengths_m:
                edge_len = float(edge_lengths_m[e_str])
        elif graph is not None and e_tup is not None and graph.has_edge(*e_tup):
            edge_len = float(graph.edges[e_tup].get("length", 35.0))

        if idx > 0 and cum_dist > lookahead_distance_m:
            break

        cross_s = edge_len / speed
        h0 = norm_depths.get(e_str, 0.0)
        rate_mps = norm_rates.get(e_str, default_rate) if norm_rates is not None else default_rate
        h_entry = max(0.0, h0 + rate_mps * cum_time)
        h_exit = max(0.0, h0 + rate_mps * (cum_time + cross_s))

        if h_entry >= clearance:
            status = "UNSAFE_NOW"
            sev = 3
            ttu_s: float | None = 0.0
            buf_s: float | None = -cross_s
        elif rate_mps > STEADY_RATE_TOL_MPS:
            ttu_s = max(0.0, (clearance - h_entry) / rate_mps)
            buf_s = ttu_s - cross_s
            if buf_s <= 0.0:
                status = "CRITICAL"
                sev = 2
            elif buf_s <= warning_buffer_s:
                status = "WARNING"
                sev = 1
            else:
                status = "SAFE"
                sev = 0
        else:
            status = "SAFE"
            sev = 0
            ttu_s = None
            buf_s = None

        entries.append(
            {
                "edge_id": e_str,
                "edge_tuple": e_tup,
                "dist_m": cum_dist,
                "time_s": cum_time,
                "cross_s": cross_s,
                "h_entry": h_entry,
                "h_exit": h_exit,
                "rate_mps": rate_mps,
                "status": status,
                "sev": sev,
                "ttu_s": ttu_s,
                "buf_s": buf_s,
            }
        )

        # Prefer first CRITICAL/UNSAFE_NOW edge over an earlier WARNING edge
        if sev > 0 and (threat_pos is None or (threat_severity == 1 and sev >= 2)):
            threat_pos = len(entries) - 1
            threat_severity = sev

        cum_dist += edge_len
        cum_time += cross_s

    if threat_pos is None:
        return PointOfNoReturnAlert(
            triggered=False,
            point_of_no_return=False,
            level=None,
            threat_status="SAFE",
            reroute_suggested=False,
            current_depth_m=entries[0]["h_entry"] if entries else 0.0,
            depth_at_exit_m=entries[0]["h_exit"] if entries else 0.0,
            dh_dt_mps=default_rate,
            dh_dt_cm_per_min=default_rate * 6000.0,
            trend="RISING" if default_rate > STEADY_RATE_TOL_MPS else "STEADY",
            time_to_unsafe_s=None,
            safety_buffer_s=None,
            distance_to_threat_m=None,
            time_to_threat_s=None,
            first_threat_edge_id=None,
            decision_node_id=None,
            decision_coord=None,
            distance_to_decision_node_m=None,
            decision_window_s=None,
            escape_edge_ids=(),
            escape_coords=(),
            escape_street_name=None,
            modalities=(),
            message_vi="Lộ trình phía trước an toàn trong tầm quét dự báo.",
            voice_prompt_vi="",
            escape_instruction_vi="Tiếp tục lộ trình hiện tại.",
            model_status="ANALYTICAL",
        )

    th = entries[threat_pos]
    # Walk backwards from threat_pos to find last safe escape junction upstream
    decision_node_id: int | None = None
    decision_coord: tuple[float, float] | None = None
    dist_decision: float | None = th["dist_m"]
    window_s: float | None = th["time_s"]
    escape_ids: tuple[str, ...] = ()

    for j in range(threat_pos, -1, -1):
        cand_tup = entries[j]["edge_tuple"]
        if cand_tup is None:
            continue
        node_u = cand_tup[0]
        if graph is None or node_u not in graph or not hasattr(graph, "out_edges"):
            if decision_node_id is None:
                decision_node_id = node_u
                decision_coord = _get_node_coord(node_u, graph, node_coords_map)
                dist_decision = entries[j]["dist_m"]
                window_s = entries[j]["time_s"]
            continue

        prev_u = entries[j - 1]["edge_tuple"][0] if j > 0 and entries[j - 1]["edge_tuple"] else None
        turnoffs: list[str] = []
        uturns: list[str] = []
        t_enter_j = entries[j]["time_s"]
        from ..routing.access import road_access
        from ..routing.types import Vehicle as _Vehicle

        veh_for_access = (
            vehicle_or_h_safe
            if isinstance(vehicle_or_h_safe, _Vehicle)
            else (_Vehicle(vehicle_or_h_safe) if isinstance(vehicle_or_h_safe, str) and vehicle_or_h_safe in _Vehicle._value2member_map_ else None)
        )

        for u, v, k in graph.out_edges(node_u, keys=True):
            cand_id = f"{u}:{v}:{k}"
            if cand_id == entries[j]["edge_id"]:
                continue
            cand_data = graph.edges[u, v, k]
            if veh_for_access is not None and not road_access(cand_data, veh_for_access):
                continue
            cand_len = float(cand_data.get("length", 35.0))
            cand_cross = cand_len / speed
            c_h0 = norm_depths.get(cand_id, 0.0)
            c_rate = norm_rates.get(cand_id, default_rate) if norm_rates is not None else default_rate
            c_h_entry = c_h0 + c_rate * t_enter_j
            c_h_exit = c_h0 + c_rate * (t_enter_j + cand_cross)
            # An escape edge is safe if water stays strictly below clearance (QĐ3C) with margin > warning_buffer_s
            if c_h_entry >= clearance or c_h_exit >= clearance:
                continue
            if c_rate > STEADY_RATE_TOL_MPS:
                c_ttu = max(0.0, (clearance - c_h_entry) / c_rate)
                if c_ttu - cand_cross <= min(warning_buffer_s, 60.0):
                    continue
            if prev_u is not None and v == prev_u:
                uturns.append(cand_id)
            else:
                turnoffs.append(cand_id)

        chosen = tuple(sorted(turnoffs)) if turnoffs else tuple(sorted(uturns))
        if chosen:
            decision_node_id = node_u
            decision_coord = _get_node_coord(node_u, graph, node_coords_map)
            dist_decision = entries[j]["dist_m"]
            window_s = entries[j]["time_s"]
            escape_ids = chosen
            break

    if decision_node_id is None and th["edge_tuple"] is not None:
        decision_node_id = th["edge_tuple"][0]
        decision_coord = _get_node_coord(decision_node_id, graph, node_coords_map)

    escape_coords, escape_street = _resolve_escape_details(escape_ids, graph, node_coords_map)
    rate_cm_min = th["rate_mps"] * 6000.0
    trend = "RISING" if th["rate_mps"] > STEADY_RATE_TOL_MPS else ("FALLING" if th["rate_mps"] < -STEADY_RATE_TOL_MPS else "STEADY")
    is_critical = th["sev"] >= 2
    pnr_flag = is_critical
    level = AlertLevel.CRITICAL if is_critical else AlertLevel.WARNING
    modalities = (
        (AlertModality.POPUP, AlertModality.SOUND, AlertModality.VIBRATION, AlertModality.SPEECH)
        if is_critical
        else (AlertModality.POPUP, AlertModality.SOUND, AlertModality.SPEECH)
    )

    street_clause = f" vào {escape_street}" if escape_street else ""
    j_dist_int = int(round(dist_decision or 0.0))
    depth_cm_int = int(round(th["h_entry"] * 100.0))
    h_safe_cm_int = int(round(clearance * 100.0))

    if th["status"] == "CRITICAL":
        escape_instr = f"Rẽ thoát hiểm ngay tại ngã tư phía trước ({j_dist_int}m){street_clause}!"
        message_vi = (
            f"NGUY HIỂM (POINT OF NO RETURN): Phía trước {int(round(th['dist_m']))}m hiện ngập {depth_cm_int}cm"
            f" (nước dâng +{rate_cm_min:.1f}cm/phút), sẽ vượt gầm xe {h_safe_cm_int}cm sau {int(round(th['ttu_s'] or 0))}s "
            f"— không đủ thời gian vượt qua! {escape_instr}"
        )
    elif th["status"] == "UNSAFE_NOW":
        escape_instr = f"Rẽ nhánh thoát hiểm ngay tại ngã tư phía trước ({j_dist_int}m){street_clause}!"
        message_vi = (
            f"NGUY HIỂM (POINT OF NO RETURN): Phía trước {int(round(th['dist_m']))}m đã ngập {depth_cm_int}cm "
            f"(vượt gầm xe {h_safe_cm_int}cm)! {escape_instr}"
        )
    else:
        escape_instr = f"Cân nhắc rẽ sớm tại ngã tư phía trước ({j_dist_int}m){street_clause}."
        message_vi = (
            f"CẢNH BÁO AN TOÀN: Nước dâng +{rate_cm_min:.1f}cm/phút, Safety Buffer chỉ còn "
            f"{int(round(th['buf_s'] or 0))}s trước khi vượt gầm {h_safe_cm_int}cm. {escape_instr}"
        )

    voice_prompt = get_point_of_no_return_voice_text(
        distance_to_junction_m=dist_decision,
        dh_dt_cm_per_min=rate_cm_min,
        escape_street=escape_street,
        safety_buffer_s=th["buf_s"],
        critical=is_critical,
    )

    return PointOfNoReturnAlert(
        triggered=True,
        point_of_no_return=pnr_flag,
        level=level,
        threat_status=th["status"],
        reroute_suggested=True,
        current_depth_m=th["h_entry"],
        depth_at_exit_m=th["h_exit"],
        dh_dt_mps=th["rate_mps"],
        dh_dt_cm_per_min=rate_cm_min,
        trend=trend,
        time_to_unsafe_s=th["ttu_s"],
        safety_buffer_s=th["buf_s"],
        distance_to_threat_m=th["dist_m"],
        time_to_threat_s=th["time_s"],
        first_threat_edge_id=th["edge_id"],
        decision_node_id=decision_node_id,
        decision_coord=decision_coord,
        distance_to_decision_node_m=dist_decision,
        decision_window_s=window_s,
        escape_edge_ids=escape_ids,
        escape_coords=escape_coords,
        escape_street_name=escape_street,
        modalities=modalities,
        message_vi=message_vi,
        voice_prompt_vi=voice_prompt,
        escape_instruction_vi=escape_instr,
        model_status="ANALYTICAL",
    )

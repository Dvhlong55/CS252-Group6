"""Traffic alert and proximity warning module for SmartRoute."""

from .point_of_no_return import (
    PointOfNoReturnAlert,
    alert_from_safety_assessment,
    estimate_rain_rising_rate_mps,
    evaluate_point_of_no_return,
)
from .proximity import (
    AlertLevel,
    AlertModality,
    AlertPayload,
    check_route_proximity_alerts,
    evaluate_edge_hazard,
    haversine_distance_m,
    resolve_platform_modalities,
)
from .voice import (
    POTHOLE_VOICE_ALERT_VI,
    generate_ios_audio_unlock_script,
    generate_mobile_telemetry_script,
    generate_web_speech_script,
    get_point_of_no_return_voice_text,
    get_pothole_voice_text,
)

__all__ = [
    "AlertLevel",
    "AlertModality",
    "AlertPayload",
    "PointOfNoReturnAlert",
    "alert_from_safety_assessment",
    "check_route_proximity_alerts",
    "estimate_rain_rising_rate_mps",
    "evaluate_edge_hazard",
    "evaluate_point_of_no_return",
    "haversine_distance_m",
    "resolve_platform_modalities",
    "POTHOLE_VOICE_ALERT_VI",
    "generate_ios_audio_unlock_script",
    "generate_mobile_telemetry_script",
    "generate_web_speech_script",
    "get_point_of_no_return_voice_text",
    "get_pothole_voice_text",
]

"""Collect historical hydrometeorological inputs and forecast flood depths (M5)."""

from .area_config import (
    DEFAULT_AREA_ID,
    resolve_area_config_path,
    resolve_area_forecast_location,
    resolve_area_forecast_locations,
)
from .citywide import (
    CitywideFloodForecaster,
    FABDEMSampler,
    PointFloodForecast,
    PolylineFloodSummary,
)
from .forecast import (
    capture_rain_grid,
    compute_idw_weights,
    select_rain_grid,
)
from .future_forecast import (
    EdgeIdLike,
    EdgeWaterForecast,
    FloodHazardOverlay,
    ForecastOverlayBundle,
    FutureFloodForecaster,
    NoDataPolicy,
    RainForecastCaptureResult,
    TimestampLike,
    ensure_rain_forecast,
    ensure_rain_grid_forecast,
)
from .tide_network import MultiStationTideBank, TideStationSpec
from .safety_buffer import (
    EdgeSafetyBuffer,
    RateMethod,
    RouteAlertLevel,
    RouteEdgeSafetyEntry,
    RouteSafetyAssessment,
    SafetyBufferStatus,
    WaterRisingRate,
    WaterTrend,
    compute_edge_safety_buffer,
    compute_rising_rate,
    evaluate_route_safety_buffer,
    resolve_h_safe_m,
)
from .snapshot import SnapshotReader
from .telemetry import EdgeTelemetryEstimator
from .water_depth import (
    DepthUncertainty,
    effective_drainage_capacity_mm_h,
    estimate_depth_uncertainty,
    simulate_ponding_state,
    validate_drainage_model,
)

__all__ = [
    "CitywideFloodForecaster",
    "DEFAULT_AREA_ID",
    "DepthUncertainty",
    "EdgeIdLike",
    "EdgeSafetyBuffer",
    "EdgeTelemetryEstimator",
    "EdgeWaterForecast",
    "FABDEMSampler",
    "FloodHazardOverlay",
    "ForecastOverlayBundle",
    "FutureFloodForecaster",
    "MultiStationTideBank",
    "NoDataPolicy",
    "PointFloodForecast",
    "PolylineFloodSummary",
    "RainForecastCaptureResult",
    "RateMethod",
    "RouteAlertLevel",
    "RouteEdgeSafetyEntry",
    "RouteSafetyAssessment",
    "SafetyBufferStatus",
    "SnapshotReader",
    "TideStationSpec",
    "TimestampLike",
    "WaterRisingRate",
    "WaterTrend",
    "capture_rain_grid",
    "compute_edge_safety_buffer",
    "compute_idw_weights",
    "compute_rising_rate",
    "effective_drainage_capacity_mm_h",
    "ensure_rain_forecast",
    "ensure_rain_grid_forecast",
    "estimate_depth_uncertainty",
    "evaluate_route_safety_buffer",
    "resolve_h_safe_m",
    "resolve_area_config_path",
    "resolve_area_forecast_location",
    "resolve_area_forecast_locations",
    "select_rain_grid",
    "simulate_ponding_state",
    "validate_drainage_model",
]


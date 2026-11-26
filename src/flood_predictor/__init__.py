"""Collect historical hydrometeorological inputs and forecast flood depths (M5)."""

from .area_config import (
    DEFAULT_AREA_ID,
    resolve_area_config_path,
    resolve_area_forecast_location,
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
)
from .telemetry import EdgeTelemetryEstimator

__all__ = [
    "DEFAULT_AREA_ID",
    "EdgeIdLike",
    "EdgeTelemetryEstimator",
    "EdgeWaterForecast",
    "FloodHazardOverlay",
    "ForecastOverlayBundle",
    "FutureFloodForecaster",
    "NoDataPolicy",
    "RainForecastCaptureResult",
    "TimestampLike",
    "ensure_rain_forecast",
    "resolve_area_config_path",
    "resolve_area_forecast_location",
]


"""Empirical bias correction for gridded and satellite rainfall products.

ECMWF IFS (Open-Meteo) and satellite products (GSMaP, IMERG) systematically
underestimate peak rainfall rates for localized tropical convective storms
due to coarse spatial resolution (~9-11 km grid averaging) and satellite sensor
blind spots for warm rain processes.

This module provides configurable scaling factors and convective burst
disaggregation to adjust estimated rainfall amounts before hydrodynamic calculation,
while maintaining full provenance of raw observations.
"""

from typing import Any

DEFAULT_BIAS_FACTORS = {
    "open-meteo": 2.0,
    "gee-gsmap": 2.5,
    "gee-imerg": 1.3,
    "gee-imerg-final": 1.3,
    "tomorrow-io": 1.0,
    "gauge-csv": 1.0,
}

SUPPORTED_METHODS = ("linear", "convective_burst")


def validate_bias_config(config: Any) -> None:
    """Validate rain_bias_correction config format and values."""
    if config is None or isinstance(config, bool):
        return
    if isinstance(config, (int, float)):
        if config < 0:
            raise ValueError("Bias correction factor must be non-negative")
        return
    if isinstance(config, dict):
        if "enabled" in config and not isinstance(config["enabled"], bool):
            raise ValueError("rain_bias_correction 'enabled' must be boolean")
        if "method" in config:
            method = config["method"]
            if method not in SUPPORTED_METHODS:
                raise ValueError(f"rain_bias_correction method must be one of {SUPPORTED_METHODS}")
        if "burst_threshold_mm" in config:
            bt = config["burst_threshold_mm"]
            if bt is not None:
                if isinstance(bt, bool) or not isinstance(bt, (int, float)) or bt < 0:
                    raise ValueError("burst_threshold_mm must be a non-negative number")
        if "burst_factor" in config:
            bf = config["burst_factor"]
            if bf is not None:
                if isinstance(bf, bool) or not isinstance(bf, (int, float)) or bf < 0:
                    raise ValueError("burst_factor must be a non-negative number")
        if "default_factor" in config:
            df = config["default_factor"]
            if df is not None:
                if isinstance(df, bool) or not isinstance(df, (int, float)) or df < 0:
                    raise ValueError("default_factor must be a non-negative number")
        if "factors" in config:
            factors = config["factors"]
            if not isinstance(factors, dict):
                raise ValueError("rain_bias_correction 'factors' must be a dictionary")
            for provider, factor in factors.items():
                if not isinstance(provider, str) or not provider.strip():
                    raise ValueError("Bias factor provider name must be a non-empty string")
                if isinstance(factor, bool) or not isinstance(factor, (int, float)) or factor < 0:
                    raise ValueError(f"Bias factor for '{provider}' must be a non-negative number")
        return
    raise ValueError(f"Unsupported rain_bias_correction configuration type: {type(config)}")


def get_bias_factor(provider: str, config: Any = None) -> float:
    """Return the base multiplier for a given rainfall provider.

    Args:
        provider: Provider identifier (e.g., 'open-meteo', 'gee-gsmap').
        config: None/False for no correction (1.0), True for defaults,
            float for global factor, or dict with per-provider factors.

    Returns:
        float: Multiplier >= 0.0.
    """
    if config is None or config is False:
        return 1.0
    if config is True:
        return float(DEFAULT_BIAS_FACTORS.get(provider, 1.0))
    if isinstance(config, (int, float)):
        if config < 0:
            raise ValueError("Bias factor must be non-negative")
        return float(config)
    if isinstance(config, dict):
        if not config.get("enabled", True):
            return 1.0
        factors = config.get("factors")
        if isinstance(factors, dict) and provider in factors:
            factor = factors[provider]
            if isinstance(factor, bool) or not isinstance(factor, (int, float)) or factor < 0:
                raise ValueError(f"Bias factor for {provider} must be non-negative")
            return float(factor)
        default_factor = config.get("default_factor")
        if default_factor is not None:
            if isinstance(default_factor, bool) or not isinstance(default_factor, (int, float)) or default_factor < 0:
                raise ValueError("default_factor must be non-negative")
            return float(default_factor)
        return float(DEFAULT_BIAS_FACTORS.get(provider, 1.0))
    raise ValueError(f"Unsupported rain_bias_correction config type: {type(config)}")


def apply_bias_correction(
    raw_amount_mm: float | None,
    provider: str,
    config: Any = None,
) -> tuple[float | None, dict[str, Any]]:
    """Scale rainfall_mm by provider bias factor and optional convective burst scaling.

    Args:
        raw_amount_mm: Raw integrated rainfall in mm, or None if missing.
        provider: Provider identifier.
        config: Bias correction configuration.

    Returns:
        tuple: (corrected_rainfall_mm, bias_metadata_dict)
    """
    factor = get_bias_factor(provider, config)
    method = "linear"
    burst_threshold = 2.0
    burst_factor = 6.0
    if isinstance(config, dict):
        method = config.get("method", "linear")
        burst_threshold = float(config.get("burst_threshold_mm", 2.0))
        burst_factor = float(config.get("burst_factor", 6.0))

    if raw_amount_mm is None:
        return None, {
            "bias_factor": factor,
            "effective_factor": factor,
            "raw_rainfall_mm": None,
            "bias_applied": False,
            "burst_applied": False,
            "method": method,
        }

    burst_applied = False
    effective_factor = factor
    if method == "convective_burst" and raw_amount_mm >= burst_threshold:
        effective_factor = factor * burst_factor
        burst_applied = True

    corrected = round(raw_amount_mm * effective_factor, 4)
    metadata = {
        "bias_factor": factor,
        "effective_factor": effective_factor,
        "raw_rainfall_mm": raw_amount_mm,
        "bias_applied": effective_factor != 1.0,
        "burst_applied": burst_applied,
        "method": method,
    }
    return corrected, metadata

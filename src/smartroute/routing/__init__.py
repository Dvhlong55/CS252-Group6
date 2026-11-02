"""Deterministic graph routing; see docs/routing for model assumptions."""

try:
    from .api import plan_route
except ImportError:
    plan_route = None  # type: ignore[assignment]

from .types import RouteResult, RouteStatus, Vehicle

__all__ = ["plan_route", "RouteResult", "RouteStatus", "Vehicle"]

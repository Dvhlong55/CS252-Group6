"""Deterministic graph routing; see docs/routing for model assumptions."""

from typing import Any

from .types import RouteResult, RouteStatus, Vehicle

__all__ = ["plan_route", "RouteResult", "RouteStatus", "Vehicle"]


def __getattr__(name: str) -> Any:
    """Lazy-load plan_route so importing types/temporal never pulls in osmnx."""
    if name == "plan_route":
        try:
            from .api import plan_route
        except ImportError:
            plan_route = None  # type: ignore[assignment]
        globals()["plan_route"] = plan_route
        return plan_route
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

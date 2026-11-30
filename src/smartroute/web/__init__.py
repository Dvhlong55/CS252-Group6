"""Production FastAPI web package for SmartRoute."""

from .app import create_app
from .config import WebSettings
from .services import RuntimeResources

__all__ = ["RuntimeResources", "WebSettings", "create_app"]

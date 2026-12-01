"""Persistent SQLite WAL database layer for SmartRoute."""

from .connection import DEFAULT_DB_PATH, SCHEMA_VERSION, Database
from .repositories import (
    HazardRepository,
    RssArticleRepository,
    TripFeedbackRepository,
    UserRepository,
    VehicleRepository,
    WeatherSnapshotRepository,
    hash_password,
    verify_password,
)

__all__ = [
    "DEFAULT_DB_PATH",
    "SCHEMA_VERSION",
    "Database",
    "HazardRepository",
    "RssArticleRepository",
    "TripFeedbackRepository",
    "UserRepository",
    "VehicleRepository",
    "WeatherSnapshotRepository",
    "hash_password",
    "verify_password",
]

"""Environment configuration for SmartRoute FastAPI web application."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class WebSettings:
    """Centralized runtime settings enforcing strict prod vs. dev mode policies."""

    env: str = "production"
    enable_dev_mode: bool = False
    dev_key: str = ""
    db_path: Path = ROOT_DIR / "data" / "smartroute.db"
    cors_origins: tuple[str, ...] = (
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    )
    allow_live_network: bool = True
    enable_scheduler: bool = False
    rate_limit_hazards_per_10m: int = 10
    rate_limit_routes_per_min: int = 120
    dev_admin_username: str = ""
    dev_admin_password: str = ""
    static_dir: Path = ROOT_DIR / "web" / "static"
    assets_dir: Path = ROOT_DIR / "assets"
    extra_allowed_files: tuple[str, ...] = field(default_factory=lambda: ("smartroute_demo.html",))

    @classmethod
    def from_env(cls) -> WebSettings:
        env = os.environ.get("SMARTROUTE_ENV", "production").strip().lower()
        if env not in ("production", "development", "test"):
            env = "production"
        default_dev = env == "development"
        enable_dev = _env_bool("SMARTROUTE_ENABLE_DEV_MODE", default_dev)
        dev_key = os.environ.get("SMARTROUTE_DEV_KEY", "").strip()
        raw_db = os.environ.get("SMARTROUTE_DB_PATH", "").strip()
        db_path = Path(raw_db) if raw_db else (ROOT_DIR / "data" / "smartroute.db")
        raw_cors = os.environ.get("SMARTROUTE_CORS_ORIGINS", "").strip()
        cors_origins = (
            tuple(o.strip() for o in raw_cors.split(",") if o.strip())
            if raw_cors
            else cls.cors_origins
        )
        return cls(
            env=env,
            enable_dev_mode=enable_dev,
            dev_key=dev_key,
            db_path=db_path,
            cors_origins=cors_origins,
            allow_live_network=_env_bool("SMARTROUTE_LIVE_WEATHER", True),
            enable_scheduler=_env_bool("SMARTROUTE_ENABLE_SCHEDULER", True),
            rate_limit_hazards_per_10m=max(1, int(os.environ.get("SMARTROUTE_RL_HAZARDS_10M", "10"))),
            rate_limit_routes_per_min=max(10, int(os.environ.get("SMARTROUTE_RL_ROUTES_1M", "120"))),
            dev_admin_username=os.environ.get("SMARTROUTE_DEV_ADMIN_USER", "").strip(),
            dev_admin_password=os.environ.get("SMARTROUTE_DEV_ADMIN_PASSWORD", "").strip(),
        )

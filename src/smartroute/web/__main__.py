"""CLI entrypoint: python -m smartroute.web [--host 127.0.0.1] [--port 8000]."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from smartroute.web.app import create_app  # noqa: E402
from smartroute.web.config import WebSettings  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SmartRoute FastAPI production/dev server.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Bind port (default: 8000)")
    args = parser.parse_args()

    settings = WebSettings.from_env()
    app = create_app(settings=settings)
    print(f"SmartRoute FastAPI running on http://{args.host}:{args.port}/")
    print(f"  ENV={settings.env} | DEV_MODE={'ENABLED (/dev)' if settings.enable_dev_mode else 'DISABLED'} | DB={settings.db_path}")
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()

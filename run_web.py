"""Root launcher for SmartRoute FastAPI server (no PYTHONPATH needed).

Usage:
    .venv\\Scripts\\python.exe run_web.py [--host 127.0.0.1] [--port 8000] [--demo] [--area binh_thanh|hcmc]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

if "--demo" in sys.argv:
    sys.argv.remove("--demo")
    os.environ.setdefault("SMARTROUTE_ENV", "development")
    os.environ.setdefault("SMARTROUTE_ENABLE_DEV_MODE", "1")

if "--area" in sys.argv:
    idx = sys.argv.index("--area")
    if idx + 1 < len(sys.argv):
        os.environ["SMARTROUTE_AREA"] = sys.argv[idx + 1]
        del sys.argv[idx : idx + 2]

from smartroute.web.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()

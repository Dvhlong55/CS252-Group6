"""Root launcher for SmartRoute FastAPI server (no PYTHONPATH needed).

Usage:
    .venv\\Scripts\\python.exe run_web.py [--host 127.0.0.1] [--port 8000]
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from smartroute.web.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()

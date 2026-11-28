"""Launcher: `python run_underpass.py list|refresh|route ...` (no PYTHONPATH needed).

Works on Windows/PowerShell, macOS and Linux: it only puts ./src on sys.path.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from smartroute.underpass.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())

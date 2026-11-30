"""Root launcher for SmartRoute Hugging Face Hazard Analyzer CLI (no PYTHONPATH needed)."""

from __future__ import annotations

import sys
from pathlib import Path


def _run() -> int:
    root = Path(__file__).resolve().parent
    src = str(root / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from smartroute.hf_analyzer.__main__ import main

    return main()


if __name__ == "__main__":
    raise SystemExit(_run())

"""Demo-readiness regressions found while exercising server.py for the W10 demo."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _run_without_utf8_mode(code: str) -> subprocess.CompletedProcess[str]:
    """Run ``code`` the way a default Windows console does (no UTF-8 mode).

    ``-X warn_default_encoding -W error::EncodingWarning`` turns any ``open()``
    that relies on the locale code page into an error on every OS, so the test
    also catches the Windows cp1252 crash on Linux/macOS CI.
    """
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), env.get("PYTHONPATH", "")])
    return subprocess.run(
        [sys.executable, "-X", "utf8=0", "-X", "warn_default_encoding",
         "-W", "error::EncodingWarning", "-c", code],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120,
    )


def test_routing_config_loads_without_utf8_mode():
    """routing_config.yaml contains Vietnamese (QĐ…) text; loading it must not
    depend on the OS locale, otherwise `python server.py` dies on Windows."""
    proc = _run_without_utf8_mode(
        "from smartroute.routing.config import CONFIG; assert CONFIG['traffic']"
    )
    assert proc.returncode == 0, proc.stderr[-2000:]

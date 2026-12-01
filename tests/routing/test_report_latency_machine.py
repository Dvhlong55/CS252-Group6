"""report_latency.py must write its machine line even when RAM size is unknown (Windows)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location(
        "report_latency", ROOT / "benchmarks" / "routing" / "report_latency.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_machine_line_handles_unknown_ram():
    mod = _load()
    assert mod.machine_line("x86", None, "3.11.4") == "Machine: x86, RAM unknown, Python 3.11.4. "


def test_machine_line_with_ram():
    mod = _load()
    assert mod.machine_line("arm", 36.0, "3.11.17") == "Machine: arm, 36 GiB RAM, Python 3.11.17. "

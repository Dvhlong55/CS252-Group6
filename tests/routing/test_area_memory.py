import ctypes
import logging
from dataclasses import replace
from types import SimpleNamespace

import pytest

from smartroute.routing import areas


def test_windows_physical_memory_selects_pilot(monkeypatch):
    def global_memory_status(pointer):
        status = pointer._obj
        assert status.length == ctypes.sizeof(status)
        status.total_phys = 4 * 2**30
        return 1

    monkeypatch.setattr(areas.sys, "platform", "win32")
    monkeypatch.setattr(
        ctypes, "windll",
        SimpleNamespace(kernel32=SimpleNamespace(GlobalMemoryStatusEx=global_memory_status)),
        raising=False,
    )
    monkeypatch.delenv("SMARTROUTE_MEMORY_LIMIT_MIB", raising=False)
    monkeypatch.setenv(areas.ENV_VAR, "hcmc")
    areas._system_memory_limit.cache_clear()
    try:
        assert areas._system_memory_limit() == 4 * 2**30
        assert areas.default_area_id() == "binh_thanh"
    finally:
        areas._system_memory_limit.cache_clear()


@pytest.mark.parametrize("requested", ["", "hcmc"])
def test_low_memory_city_server_selects_pilot_before_loading(
    monkeypatch, caplog, requested
):
    monkeypatch.setenv(areas.ENV_VAR, requested)
    monkeypatch.setenv("SMARTROUTE_MEMORY_LIMIT_MIB", "1024")
    with caplog.at_level(logging.WARNING):
        assert areas.default_area_id() == "binh_thanh"
    assert any(
        "binh_thanh" in r.getMessage() and "1024" in r.getMessage()
        for r in caplog.records
    )


def test_finite_cgroup_limit_detected_below_unlimited_parent(tmp_path):
    root = tmp_path / "cgroup"
    leaf = root / "tenant" / "service"
    leaf.mkdir(parents=True)
    (root / "memory.max").write_text("max")
    (leaf.parent / "memory.max").write_text(str(2**30))
    member = tmp_path / "self.cgroup"
    member.write_text("0::/tenant/service\n")
    assert areas._cgroup_memory_limit(root, member) == 2**30


def test_v1_unlimited_sentinel_and_missing_mount(tmp_path):
    root = tmp_path / "root"
    mem = root / "memory"
    mem.mkdir(parents=True)
    (mem / "memory.limit_in_bytes").write_text(str(2**63 - 4096))
    membership = tmp_path / "membership"
    assert areas._cgroup_memory_limit(root, membership) is None
    membership.write_text("invalid\n9:cpu:/a\n8:memory:/a\n")
    (mem / "a").mkdir()
    (mem / "a" / "memory.limit_in_bytes").write_text(str(2**30))
    assert areas._cgroup_memory_limit(root, membership) == 2**30


def test_declared_budget_cannot_override_lower_system_cap(monkeypatch, tmp_path):
    monkeypatch.setenv(areas.ENV_VAR, "hcmc")
    monkeypatch.setenv("SMARTROUTE_MEMORY_LIMIT_MIB", "20000")
    monkeypatch.setattr(areas, "_system_memory_limit", lambda: 2**30)
    assert areas.get_area().area_id == "binh_thanh"
    monkeypatch.setitem(
        areas.AREAS,
        "binh_thanh",
        replace(areas.AREAS["binh_thanh"], motorbike_graph=tmp_path / "missing"),
    )
    with pytest.raises(RuntimeError, match="graph is missing"):
        areas.get_area()
    monkeypatch.setenv("SMARTROUTE_MEMORY_LIMIT_MIB", "-1")
    with pytest.raises(ValueError, match="positive integer"):
        areas.default_area_id()


def test_demo_launcher_refuses_if_both_areas_exceed_budget(tmp_path):
    import os
    import subprocess
    import sys

    env = {
        **os.environ,
        "SMARTROUTE_MEMORY_LIMIT_MIB": "256",
        "SMARTROUTE_ROUTING_AREA": "hcmc",
        "SMARTROUTE_DB_PATH": str(tmp_path / "demo.db"),
        "PYTHON_DOTENV_DISABLED": "1",
        "SMARTROUTE_LIVE_WEATHER": "0",
    }
    process = subprocess.Popen(
        [sys.executable, "run_web.py", "--host", "127.0.0.1", "--port", "0"],
        cwd=areas.ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        output, _ = process.communicate(timeout=12)
        assert process.returncode != 0
        assert "256 MiB" in output and "binh_thanh" in output
    finally:
        if process.poll() is None:
            process.terminate()
            process.communicate(timeout=10)

"""Routing area registry: which polygon, graph caches and map view an area uses.

``binh_thanh`` is the original 20.7 km² pilot. ``hcmc`` is the urban core of
Ho Chi Minh City inside its pre-2025-merger boundary: the 19 GADM level-2
units Quận 1–12, Bình Thạnh, Gò Vấp, Phú Nhuận, Tân Bình, Tân Phú, Bình Tân
and Thủ Đức city (GADM still lists the former Quận 2 / Quận 9 / Thủ Đức
separately). The rural districts Bình Chánh, Củ Chi, Hóc Môn, Nhà Bè and
Cần Giờ are outside this extent.

The routing default is ``SMARTROUTE_ROUTING_AREA`` when set, otherwise
``hcmc`` if its graph cache is present, otherwise ``binh_thanh``.
"""

from __future__ import annotations

import ctypes
import logging
import os
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GRAPHS = ROOT / "data/graphs"
ENV_VAR = "SMARTROUTE_ROUTING_AREA"
MEMORY_LIMIT_ENV_VAR = "SMARTROUTE_MEMORY_LIMIT_MIB"
PILOT_MIN_MEMORY_ENV_VAR = "SMARTROUTE_PILOT_MIN_MEMORY_MIB"
CITY_MIN_MEMORY_MIB = 5 * 1024
PILOT_MIN_MEMORY_MIB = 1024


@dataclass(frozen=True)
class AreaSpec:
    """Validation bounds, committed files and display defaults of one area."""

    area_id: str
    label: str
    boundary_path: Path
    area_km2_range: tuple[float, float]
    centroid: tuple[float, float]  # latitude, longitude degrees
    centroid_tolerance_m: float
    buffer_range_m: tuple[float, float]
    motorbike_graph: Path
    drive_graph: Path
    gadm_units: tuple[str, ...] = ()
    elevation_graph: Path | None = None
    map_center: tuple[float, float] = (10.8118, 106.7160)
    map_zoom: int = 14

    def graph_path(self, network: str = "motorbike") -> Path:
        """Return the cache for ``motorbike`` (track G-B) or ``drive`` (G-A)."""
        if network == "motorbike":
            return self.motorbike_graph
        if network == "drive":
            return self.drive_graph
        raise ValueError(f"Unknown network {network!r}; use motorbike or drive")

    @property
    def available(self) -> bool:
        return self.motorbike_graph.exists()


HCMC_GADM_UNITS = (
    "Quận1",
    "Quận2",
    "Quận3",
    "Quận4",
    "Quận5",
    "Quận6",
    "Quận7",
    "Quận8",
    "Quận9",
    "Quận10",
    "Quận11",
    "Quận12",
    "BìnhThạnh",
    "GòVấp",
    "PhúNhuận",
    "TânBình",
    "TânPhú",
    "BìnhTân",
    "ThủĐức",
)

AREAS: dict[str, AreaSpec] = {
    "binh_thanh": AreaSpec(
        area_id="binh_thanh",
        label="Quận Bình Thạnh (pilot)",
        boundary_path=GRAPHS / "binh_thanh_boundary.geojson",
        area_km2_range=(18.0, 23.0),
        centroid=(10.81, 106.71),
        centroid_tolerance_m=1500.0,
        buffer_range_m=(300.0, 500.0),
        motorbike_graph=GRAPHS / "binh_thanh.graphml.gz",
        drive_graph=GRAPHS / "binh_thanh_drive.graphml.gz",
        gadm_units=("BìnhThạnh",),
        elevation_graph=GRAPHS / "elevation/binh_thanh.graphml.gz",
        map_center=(10.8118, 106.7160),
        map_zoom=14,
    ),
    "hcmc": AreaSpec(
        area_id="hcmc",
        label="TP.HCM nội thành + TP Thủ Đức",
        boundary_path=GRAPHS / "hcmc_boundary.geojson",
        # GADM 4.1 union of the 19 units is 494.1 km² (EPSG:32648).
        area_km2_range=(450.0, 540.0),
        centroid=(10.8038, 106.7152),
        centroid_tolerance_m=3000.0,
        buffer_range_m=(300.0, 500.0),
        motorbike_graph=GRAPHS / "hcmc.graphml.gz",
        drive_graph=GRAPHS / "hcmc_drive.graphml.gz",
        gadm_units=HCMC_GADM_UNITS,
        elevation_graph=None,  # FABDEM tile only covers the Bình Thạnh pilot.
        map_center=(10.7900, 106.7000),
        map_zoom=12,
    ),
}


def get_area(area_id: str | None = None) -> AreaSpec:
    """Return a registered area; ``None`` means the configured default."""
    key = (area_id or default_area_id()).strip().lower()
    try:
        return AREAS[key]
    except KeyError:
        raise ValueError(
            f"Unknown routing area {key!r}; known: {', '.join(sorted(AREAS))}"
        ) from None


def _cgroup_memory_limit(root: Path, membership: Path) -> int | None:
    """Smallest finite Linux v1/v2 memory limit on the process's cgroup ancestry."""
    paths = {(root, "memory.max"), (root / "memory", "memory.limit_in_bytes")}
    try:
        groups = membership.read_text(encoding="utf-8").splitlines()
    except OSError:
        groups = []
    for line in groups:
        fields = line.split(":", 2)
        if len(fields) != 3:
            continue
        _, controllers, name = fields
        if controllers and "memory" not in controllers.split(","):
            continue
        base, filename = (
            (root / "memory", "memory.limit_in_bytes")
            if controllers
            else (root, "memory.max")
        )
        relative = Path(os.path.normpath("/" + name.lstrip("/"))).relative_to("/")
        for parent in (relative, *relative.parents):
            paths.add((base / parent, filename))
    limits = []
    for directory, filename in paths:
        try:
            limit = int((directory / filename).read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
        if 0 < limit < 2**60:  # cgroup v1 commonly represents unlimited with LONG_MAX.
            limits.append(limit)
    return min(limits, default=None)


@lru_cache(maxsize=1)
def _system_memory_limit() -> int | None:
    if sys.platform == "win32":
        # GlobalMemoryStatusEx uses a fixed-width layout on both Windows ABIs.
        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_uint32),
                ("memory_load", ctypes.c_uint32),
                ("total_phys", ctypes.c_uint64),
                ("available_phys", ctypes.c_uint64),
                ("total_page_file", ctypes.c_uint64),
                ("available_page_file", ctypes.c_uint64),
                ("total_virtual", ctypes.c_uint64),
                ("available_virtual", ctypes.c_uint64),
                ("available_extended_virtual", ctypes.c_uint64),
            ]

        status = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.total_phys or None
        return None

    limits = []
    if sys.platform.startswith("linux"):
        limit = _cgroup_memory_limit(Path("/sys/fs/cgroup"), Path("/proc/self/cgroup"))
        if limit is not None:
            limits.append(limit)
    try:
        physical = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        if physical > 0:
            limits.append(physical)
    except (AttributeError, OSError, ValueError):
        pass
    return min(limits, default=None)


@lru_cache(maxsize=8)
def _log_memory_fallback(requested: str, budget_mib: int) -> None:
    logging.getLogger(__name__).warning(
        "Switching %s routing to binh_thanh: %d MiB available to the process, city requires %d MiB",
        requested or "default",
        budget_mib,
        CITY_MIN_MEMORY_MIB,
    )


def _positive_int_env(name: str) -> int | None:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return None
    if not raw.isascii() or not raw.isdecimal() or int(raw) <= 0:
        raise ValueError(f"{name} must be a positive integer in MiB")
    return int(raw)


def pilot_min_memory_mib() -> int:
    """Minimum process memory budget in MiB required to start binh_thanh."""
    configured = _positive_int_env(PILOT_MIN_MEMORY_ENV_VAR)
    return configured if configured is not None else PILOT_MIN_MEMORY_MIB


def default_area_id() -> str:
    """Resolve the serving area before allocating its graph; explicit builds use get_area(id)."""
    requested = os.environ.get(ENV_VAR, "").strip().lower()
    if requested and requested not in AREAS:
        raise ValueError(f"{ENV_VAR}={requested!r} is not a known routing area")
    selected = requested or ("hcmc" if AREAS["hcmc"].available else "binh_thanh")
    pilot_min_mib = pilot_min_memory_mib()
    limit = _system_memory_limit()
    override = _positive_int_env(MEMORY_LIMIT_ENV_VAR)
    if override is not None:
        declared = override * 2**20
        limit = min(limit, declared) if limit is not None else declared
    if limit is None:
        return selected
    budget_mib = limit // 2**20
    if budget_mib < pilot_min_mib:
        raise RuntimeError(
            f"Routing budget is {budget_mib} MiB; binh_thanh requires at least "
            f"{pilot_min_mib} MiB and hcmc requires {CITY_MIN_MEMORY_MIB} MiB"
        )
    if selected == "hcmc" and budget_mib < CITY_MIN_MEMORY_MIB:
        if not AREAS["binh_thanh"].available:
            raise RuntimeError(
                "City graph exceeds memory budget and binh_thanh graph is missing"
            )
        _log_memory_fallback(requested, budget_mib)
        return "binh_thanh"
    return selected

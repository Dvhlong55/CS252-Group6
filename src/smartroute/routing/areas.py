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

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GRAPHS = ROOT / "data/graphs"
ENV_VAR = "SMARTROUTE_ROUTING_AREA"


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
    "Quận1", "Quận2", "Quận3", "Quận4", "Quận5", "Quận6", "Quận7", "Quận8",
    "Quận9", "Quận10", "Quận11", "Quận12", "BìnhThạnh", "GòVấp", "PhúNhuận",
    "TânBình", "TânPhú", "BìnhTân", "ThủĐức",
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


def default_area_id() -> str:
    """Environment override, else the city graph when built, else the pilot."""
    configured = os.environ.get(ENV_VAR, "").strip().lower()
    if configured:
        if configured not in AREAS:
            raise ValueError(f"{ENV_VAR}={configured!r} is not a known routing area")
        return configured
    return "hcmc" if AREAS["hcmc"].available else "binh_thanh"

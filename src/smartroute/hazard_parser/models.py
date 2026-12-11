"""Domain models and schema definitions for Hazard Ingestion & Delta Overlay.

Defines contracts between:
- LLM Parser (Phuc) -> Intermediate Object (Duy's probability filter)
- In-Memory Delta Overlay (Phuc) -> Shortest Path Router (Bao / Long)
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


@dataclass(frozen=True)
class GeoPoint:
    """Geographic coordinate pair in decimal degrees."""

    latitude: float
    longitude: float

    def to_tuple(self) -> tuple[float, float]:
        """Return (latitude, longitude) tuple."""
        return self.latitude, self.longitude


class HazardType(str, Enum):
    """Categorized urban road incidents."""

    FLOOD = "FLOOD"
    POTHOLE = "POTHOLE"
    CONSTRUCTION = "CONSTRUCTION"
    ACCIDENT = "ACCIDENT"
    ROAD_DAMAGE = "ROAD_DAMAGE"
    OTHER = "OTHER"

    @classmethod
    def from_string(cls, value: str) -> HazardType:
        """Parse raw string or Vietnamese keyword into canonical HazardType."""
        raw_norm = (value or "").strip().upper()
        norm = raw_norm.replace(" ", "_")
        mapping = {
            "FLOOD": cls.FLOOD,
            "NGAP": cls.FLOOD,
            "TRIEU_CUONG": cls.FLOOD,
            "NGAP_NUOC": cls.FLOOD,
            "POTHOLE": cls.POTHOLE,
            "O_GA": cls.POTHOLE,
            "O_VOI": cls.POTHOLE,
            "SUT_LUN": cls.POTHOLE,
            "CONSTRUCTION": cls.CONSTRUCTION,
            "LO_COT": cls.CONSTRUCTION,
            "RAO_CHAN": cls.CONSTRUCTION,
            "THI_CONG": cls.CONSTRUCTION,
            "ACCIDENT": cls.ACCIDENT,
            "TAI_NAN": cls.ACCIDENT,
            "VA_CHAM": cls.ACCIDENT,
            "ROAD_DAMAGE": cls.ROAD_DAMAGE,
            "HU_HONG": cls.ROAD_DAMAGE,
        }
        for k, v in mapping.items():
            if k in norm:
                return v
        return cls.OTHER


class SeverityLevel(str, Enum):
    """Hazard severity classification."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

    @classmethod
    def from_string(cls, value: str) -> SeverityLevel:
        """Parse raw string or Vietnamese keyword into canonical SeverityLevel."""
        raw_norm = (value or "").strip().upper()
        norm = raw_norm.replace(" ", "_")
        for member in cls:
            if member.value == raw_norm or member.value == norm:
                return member
        if any(w in norm for w in ("NANG", "NGUY_HIEM", "CHET_MAY", "CRITICAL", "LUT")):
            return cls.CRITICAL
        if any(w in norm for w in ("CAO", "SAU", "HIGH", "KHO_DI")):
            return cls.HIGH
        if any(w in norm for w in ("TRUNG_BINH", "VUA", "MEDIUM")):
            return cls.MEDIUM
        return cls.LOW


class LLMExtractionResult(BaseModel):
    """Pydantic validation schema for raw LLM JSON outputs."""

    street_name: str = Field(
        description="Normalized or raw street name mentioned in report"
    )
    hazard_type: str = Field(
        default="FLOOD",
        description="FLOOD, POTHOLE, CONSTRUCTION, ACCIDENT",
    )
    depth_m: float = Field(
        default=0.0,
        description="Estimated water depth in metres",
    )
    severity: str = Field(
        default="MEDIUM",
        description="LOW, MEDIUM, HIGH, CRITICAL",
    )
    location_desc: str = Field(
        default="",
        description="Specific landmarks, cross-streets, ward",
    )
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)

    @field_validator("depth_m", mode="before")
    @classmethod
    def parse_depth(cls, v: Any) -> float:
        """Sanitize water depth input to bounded non-negative float in metres [0.0, 2.0]."""
        if v is None:
            return 0.0
        try:
            val = float(v)
            if val != val:  # NaN guard
                return 0.0
            return min(2.0, max(0.0, val))
        except (ValueError, TypeError):
            return 0.0


@dataclass
class ParsedHazardReport:
    """Standardized Intermediate Object Contract (Phuc -> Duy).

    Contains structured attributes parsed by Phuc's LLM module.
    Delivered to Duy's probability consensus module for verification before
    being committed to the live Delta Overlay.
    """

    street_name: str
    hazard_type: HazardType = HazardType.FLOOD
    depth_m: float = 0.0
    severity: SeverityLevel = SeverityLevel.MEDIUM
    location_desc: str = ""
    latitude: float | None = None
    longitude: float | None = None
    timestamp: float = field(default_factory=time.time)
    confidence: float = 0.95
    raw_text: str = ""
    report_id: str = field(default_factory=lambda: f"rep_{uuid.uuid4().hex[:8]}")
    verified: bool = False
    is_official_bulletin: bool = False
    edge_ids: list[tuple[int, int, int]] = field(default_factory=list)

    source_type: str | None = None
    source_id: str | None = None
    reporter_id: str | None = None

    @property
    def geo_point(self) -> GeoPoint | None:
        """Return GeoPoint representation if coordinates are available."""
        if self.latitude is not None and self.longitude is not None:
            return GeoPoint(latitude=self.latitude, longitude=self.longitude)
        return None

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to strict JSON-compatible dictionary."""
        coords = [self.latitude, self.longitude] if self.latitude is not None else None
        result = {
            "report_id": self.report_id,
            "street_name": self.street_name,
            "hazard_type": self.hazard_type.value,
            "depth_m": round(self.depth_m, 2),
            # QĐ16 report schema {street_name, estimated_depth_cm, severity, source_type}.
            "estimated_depth_cm": round(self.depth_m * 100.0, 1),
            "severity": self.severity.value,
            "source_type": "official" if self.is_official_bulletin else (self.source_type or "crowd"),
            "location_desc": self.location_desc,
            "coordinates": coords,
            "timestamp": self.timestamp,
            "confidence": round(self.confidence, 2),
            "raw_text": self.raw_text,
            "verified": self.verified,
            "is_official_bulletin": self.is_official_bulletin,
            "edge_ids": [f"{u}:{v}:{k}" for u, v, k in self.edge_ids],
        }
        if self.source_id is not None:
            result["source_id"] = self.source_id
        if self.reporter_id is not None:
            result["reporter_id"] = self.reporter_id
        return result


@dataclass(frozen=True)
class HazardState:
    """Active Edge Hazard State.

    Adheres directly to Bao's routing interface contract:
    - depth_m: water depth in metres (used to check H_water > H_safe)
    - flags: set of flags, e.g. {'FLOOD', 'POTHOLE', 'CLOSED'}
    - t_report: epoch timestamp when hazard was reported/confirmed
    """

    depth_m: float = 0.0
    flags: frozenset[str] = frozenset()
    t_report: float = 0.0
    hazard_type: str = "FLOOD"
    severity: str = "LOW"
    street_name: str = ""
    peak_depth_m: float = 0.0
    decay_lambda: float = 0.0003
    safety_hold: bool = False

    @property
    def is_flood(self) -> bool:
        """Check whether hazard represents a water inundation incident."""
        return "FLOOD" in self.flags or self.hazard_type == "FLOOD"

    @property
    def is_closed(self) -> bool:
        """Check whether the edge is completely impassable to all traffic."""
        return "CLOSED" in self.flags

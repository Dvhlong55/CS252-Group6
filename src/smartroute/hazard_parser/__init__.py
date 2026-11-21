"""Hazard Parser and In-Memory Delta Overlay Subsystem (Modules M4 & M6).

Lead Developer: Le Quang Nguyen Phuc (MSSV: 25125070)
Group 06 - CS252 Computational Thinking
"""

from .consensus_adapter import (
    ConsensusBridge,
    ConsensusFilterAdapter,
    MockDuyConsensusFilter,
)
from .delta_overlay import (
    InMemoryDeltaOverlay,
    PhysicsFloodLoader,
    get_global_overlay,
)
from .llm_extractor import LLMHazardParser, LLMReportExtractor, parse_hazard_input
from .models import (
    GeoPoint,
    HazardState,
    HazardType,
    ParsedHazardReport,
    SeverityLevel,
)
from .osm_reverse import (
    OSMReverseGeocoder,
    ReverseGeocodedLocation,
    reverse_geocode_coords,
    teammate_forward_geocode,
)
from .spatial_matcher import (
    EdgeMatch,
    SpatialHazardMatcher,
    haversine_distance,
    point_to_segment_distance,
)
from .street_resolver import BinhThanhStreetResolver, ResolvedLocation

__all__ = [
    "HazardType",
    "SeverityLevel",
    "GeoPoint",
    "ParsedHazardReport",
    "HazardState",
    "BinhThanhStreetResolver",
    "ResolvedLocation",
    "LLMHazardParser",
    "LLMReportExtractor",
    "parse_hazard_input",
    "InMemoryDeltaOverlay",
    "PhysicsFloodLoader",
    "get_global_overlay",
    "ConsensusBridge",
    "ConsensusFilterAdapter",
    "MockDuyConsensusFilter",
    "OSMReverseGeocoder",
    "ReverseGeocodedLocation",
    "reverse_geocode_coords",
    "teammate_forward_geocode",
    "EdgeMatch",
    "SpatialHazardMatcher",
    "haversine_distance",
    "point_to_segment_distance",
]

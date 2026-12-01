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
from .query_parser import (
    UserQueryGuardrails,
    UserQueryParser,
    parse_user_query,
)
from .rss_ingestor import (
    HISTORICAL_FALLBACK_ARTICLES,
    RSS_FEEDS,
    RSSHazardIngestor,
    fetch_and_parse_news,
    matches_hazard_keywords,
    parse_unstructured_hazard,
)
from .spatial_matcher import (
    EdgeMatch,
    SpatialHazardMatcher,
    haversine_distance,
    point_to_segment_distance,
)
from .street_resolver import BinhThanhStreetResolver, HCMCStreetResolver, ResolvedLocation

__all__ = [
    "HazardType",
    "SeverityLevel",
    "GeoPoint",
    "ParsedHazardReport",
    "HazardState",
    "HCMCStreetResolver",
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
    "UserQueryGuardrails",
    "UserQueryParser",
    "parse_user_query",
    "HISTORICAL_FALLBACK_ARTICLES",
    "RSS_FEEDS",
    "RSSHazardIngestor",
    "fetch_and_parse_news",
    "matches_hazard_keywords",
    "parse_unstructured_hazard",
]

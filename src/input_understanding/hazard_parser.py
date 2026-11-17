"""Backward-compatibility re-export for the project root scaffold.

Re-exports core hazard parsing and overlay components from `smartroute.hazard_parser`.
Module: M4 Hazard Ingestion & M6 Dynamic Override
Author: Lê Quang Nguyên Phúc (feat/llm-hazard-parser)
"""

from smartroute.hazard_parser.consensus_adapter import (
    ConsensusBridge,
    ConsensusFilterAdapter,
    ConsensusOverlayBridge,
    MockDuyConsensusFilter,
)
from smartroute.hazard_parser.delta_overlay import (
    InMemoryDeltaOverlay,
    PhysicsFloodLoader,
    get_global_overlay,
)
from smartroute.hazard_parser.llm_extractor import (
    LLMHazardParser,
    LLMReportExtractor,
    parse_hazard_input,
)
from smartroute.hazard_parser.models import (
    HazardState,
    HazardType,
    LLMExtractionResult,
    ParsedHazardReport,
    SeverityLevel,
)
from smartroute.hazard_parser.street_resolver import (
    BinhThanhStreetResolver,
    find_osm_edges_for_street,
    resolve_street_to_coords,
)

__all__ = [
    "HazardType",
    "SeverityLevel",
    "LLMExtractionResult",
    "ParsedHazardReport",
    "HazardState",
    "LLMHazardParser",
    "LLMReportExtractor",
    "parse_hazard_input",
    "BinhThanhStreetResolver",
    "resolve_street_to_coords",
    "find_osm_edges_for_street",
    "InMemoryDeltaOverlay",
    "PhysicsFloodLoader",
    "get_global_overlay",
    "ConsensusBridge",
    "ConsensusOverlayBridge",
    "ConsensusFilterAdapter",
    "MockDuyConsensusFilter",
]

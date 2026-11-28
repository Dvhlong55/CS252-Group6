"""Underpass / tunnel flood-risk warning (advisory only; never changes routing costs).

Data: OpenStreetMap, either live via the Overpass API (``client``) or offline from
the OSM tags already stored in the project's graph files (``graph_source``).
"""

from __future__ import annotations

from .client import OverpassError, fetch_underpasses, read_cache, write_cache
from .graph_source import GRAPH_FILES, extract_from_graph, load_underpass_edges
from .matcher import BASIS, match_overpass_to_graph, warnings_for_route

__all__ = [
    "BASIS",
    "GRAPH_FILES",
    "OverpassError",
    "extract_from_graph",
    "fetch_underpasses",
    "load_underpass_edges",
    "match_overpass_to_graph",
    "read_cache",
    "warnings_for_route",
    "write_cache",
]

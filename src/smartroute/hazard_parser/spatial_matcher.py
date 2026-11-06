"""Spatial Hazard Matcher: Snapping Geocoded Citizen Reports to Road Network Edges.

Bridges unstructured/geocoded hazard reports (lat, lon, street_name) into
directed graph edge tuples (u, v, key) for OSMnx / NetworkX graphs in Binh Thanh District.
Includes Name-Guided Disambiguation to prevent snapping to adjacent alleys.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Optional

import networkx as nx

from smartroute.hazard_parser.models import ParsedHazardReport
from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver, remove_accents

if TYPE_CHECKING:
    from smartroute.hazard_parser.delta_overlay import InMemoryDeltaOverlay

EARTH_RADIUS_M = 6371000.0


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two geographic points in meters."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_M * c


def point_to_segment_distance(
    p_lat: float, p_lon: float,
    a_lat: float, a_lon: float,
    b_lat: float, b_lon: float,
) -> tuple[float, float]:
    """Calculate distance in meters from point P to line segment AB, and projection fraction t in [0, 1].

    Uses local equirectangular projection centered on the segment midpoint for high accuracy and speed.
    """
    mid_lat = math.radians((a_lat + b_lat + p_lat) / 3.0)
    cos_lat = math.cos(mid_lat)

    # Convert coordinates to local metric offsets (x: East, y: North)
    # 1 degree lat = ~111,139m; 1 degree lon = ~111,139m * cos(lat)
    deg_to_m = (math.pi / 180.0) * EARTH_RADIUS_M
    ax = a_lon * deg_to_m * cos_lat
    ay = a_lat * deg_to_m
    bx = b_lon * deg_to_m * cos_lat
    by = b_lat * deg_to_m
    px = p_lon * deg_to_m * cos_lat
    py = p_lat * deg_to_m

    # Segment vector V = B - A
    vx = bx - ax
    vy = by - ay
    v_len_sq = vx * vx + vy * vy

    if v_len_sq < 1e-6:
        # Segment is degenerate (points A and B are coincident)
        dist = math.hypot(px - ax, py - ay)
        return dist, 0.0

    # Project P onto AB: w = P - A; t = (w . v) / |v|^2
    wx = px - ax
    wy = py - ay
    t = (wx * vx + wy * vy) / v_len_sq
    t_clamped = max(0.0, min(1.0, t))

    # Closest point on segment
    cx = ax + t_clamped * vx
    cy = ay + t_clamped * vy
    dist = math.hypot(px - cx, py - cy)
    return dist, t_clamped


@dataclass(frozen=True)
class EdgeMatch:
    """Represents a successfully snapped road edge for a spatial hazard."""

    edge: tuple[int, int, int]
    distance_m: float
    street_name: str
    confidence: float
    matched_by_name: bool


class SpatialHazardMatcher:
    """Snaps geographic coordinate points to OSMnx / NetworkX road edges.

    Supports pure NetworkX node dictionaries (nodes with 'x'/'y' or 'lon'/'lat'),
    OSMnx geometry LineStrings, and Name-Guided Disambiguation.
    """

    def __init__(self, resolver: Optional[BinhThanhStreetResolver] = None) -> None:
        self.resolver = resolver or BinhThanhStreetResolver()

    @staticmethod
    def _get_node_coords(graph: nx.Graph, node_id: Any) -> tuple[float, float]:
        """Extract (latitude, longitude) from node attributes."""
        attrs = graph.nodes[node_id]
        lat = attrs.get("y", attrs.get("lat"))
        lon = attrs.get("x", attrs.get("lon"))
        if lat is None or lon is None:
            raise ValueError(f"Node {node_id} lacks 'y'/'lat' or 'x'/'lon' coordinates")
        return float(lat), float(lon)

    def find_nearest_edge(
        self,
        graph: nx.Graph,
        lat: float,
        lon: float,
        street_name: Optional[str] = None,
        max_radius_m: float = 150.0,
    ) -> Optional[EdgeMatch]:
        """Find the most appropriate directed edge (u, v, key) matching (lat, lon).

        If `street_name` is provided, applies Name-Guided Disambiguation: candidate
        edges whose OSM 'name' matches `street_name` receive a significant bonus,
        preventing incorrect snapping to parallel alleys or crossing overpasses.
        """
        best_match: Optional[EdgeMatch] = None
        best_effective_score = float("inf")

        norm_street = remove_accents(street_name) if street_name else ""

        # Iterate through graph edges
        for u, v, k, data in graph.edges(keys=True, data=True):
            try:
                u_lat, u_lon = self._get_node_coords(graph, u)
                v_lat, v_lon = self._get_node_coords(graph, v)
            except (KeyError, ValueError):
                continue

            # Compute perpendicular distance
            # If edge has a geometry attribute (LineString from OSMnx)
            geom = data.get("geometry")
            if geom is not None and hasattr(geom, "coords"):
                # Evaluate distance to all segments of the LineString
                coords = list(geom.coords)
                min_dist = float("inf")
                for i in range(len(coords) - 1):
                    # LineString coords are typically (lon, lat)
                    p1_lon, p1_lat = coords[i]
                    p2_lon, p2_lat = coords[i + 1]
                    seg_dist, _ = point_to_segment_distance(
                        lat, lon, p1_lat, p1_lon, p2_lat, p2_lon
                    )
                    if seg_dist < min_dist:
                        min_dist = seg_dist
                dist_m = min_dist
            else:
                dist_m, _ = point_to_segment_distance(lat, lon, u_lat, u_lon, v_lat, v_lon)

            if dist_m > max_radius_m:
                continue

            # Check street name alignment
            edge_name = data.get("name", "")
            if isinstance(edge_name, list):
                edge_name_str = " ".join(str(n) for n in edge_name)
            else:
                edge_name_str = str(edge_name) if edge_name else ""

            norm_edge_name = remove_accents(edge_name_str)
            name_bonus = 0.0
            name_matched = False

            if norm_street and norm_edge_name:
                is_alley_edge = "hem" in norm_edge_name or "ngo" in norm_edge_name
                report_wants_alley = "hem" in norm_street or "ngo" in norm_street

                if norm_street == norm_edge_name:
                    name_bonus = 60.0
                    name_matched = True
                elif not is_alley_edge and (norm_street in norm_edge_name or norm_edge_name in norm_street):
                    name_bonus = 50.0
                    name_matched = True
                elif is_alley_edge and not report_wants_alley:
                    # Road is an alley, but query asked for main street
                    name_bonus = -25.0
                elif is_alley_edge and report_wants_alley:
                    name_bonus = 50.0
                    name_matched = True
                elif norm_street in norm_edge_name or norm_edge_name in norm_street:
                    name_bonus = 30.0
                    name_matched = True

            # Scoring: smaller score is better
            effective_score = dist_m - name_bonus

            if effective_score < best_effective_score:
                best_effective_score = effective_score
                # Confidence decays with distance from 1.0 (at 0m) to 0.5 (at max_radius)
                base_conf = max(0.2, 1.0 - (dist_m / (max_radius_m * 1.5)))
                if name_matched:
                    base_conf = min(1.0, base_conf + 0.25)

                best_match = EdgeMatch(
                    edge=(u, v, k),
                    distance_m=round(dist_m, 2),
                    street_name=edge_name_str or "Unknown",
                    confidence=round(base_conf, 2),
                    matched_by_name=name_matched,
                )

        return best_match

    def snap_report(
        self,
        report: ParsedHazardReport,
        graph: nx.Graph,
        max_radius_m: float = 150.0,
    ) -> Optional[EdgeMatch]:
        """Snap a parsed hazard report to the road network using coordinates or canonical street resolver."""
        lat = report.latitude
        lon = report.longitude
        street = getattr(report, "street_name", getattr(report, "location_desc", ""))

        # If coordinates are missing, attempt lookup via BinhThanhStreetResolver
        if lat is None or lon is None:
            if street:
                resolved = self.resolver.resolve_street(street)
                if resolved:
                    lat = resolved.latitude
                    lon = resolved.longitude

        if lat is None or lon is None:
            return None

        return self.find_nearest_edge(
            graph=graph,
            lat=lat,
            lon=lon,
            street_name=street,
            max_radius_m=max_radius_m,
        )

    def inject_report_into_overlay(
        self,
        report: ParsedHazardReport,
        graph: nx.Graph,
        overlay: InMemoryDeltaOverlay,
        t_report: Optional[float] = None,
        max_radius_m: float = 150.0,
    ) -> Optional[tuple[int, int, int]]:
        """Snap report to graph and automatically insert it into the in-memory Delta Overlay."""
        match = self.snap_report(report, graph, max_radius_m=max_radius_m)
        if not match:
            return None

        # Depth in meters (strictly float, never cm)
        depth_m = report.depth_m or (0.25 if report.hazard_type.value == "FLOOD" else 0.0)

        overlay.add_hazard(
            edge=match.edge,
            hazard_type=report.hazard_type.value,
            depth_m=depth_m,
            severity=report.severity.value,
            t_report=t_report,
            decay_rate=0.018,
            confidence=match.confidence,
        )
        return match.edge

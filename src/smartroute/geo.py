"""Local road geometry in geographic degrees and metres."""

import math
from collections.abc import Sequence
from itertools import groupby

EARTH_RADIUS_M = 6371000.0


def retraces_segment(coords: Sequence[Sequence[float]]) -> bool:
    """Detect an immediate return over the same segment, ignoring duplicate leg endpoints."""
    points = [point for point, _ in groupby(coords)]
    return any(a == c for a, c in zip(points, points[2:]))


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

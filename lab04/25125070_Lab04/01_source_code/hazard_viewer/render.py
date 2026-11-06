"""Presentation and terminal formatting helpers for Hazard Viewer."""

from __future__ import annotations

from typing import Any


def format_report_summary(report: Any) -> str:
    """Format a ParsedHazardReport into a clean multi-line string."""
    street = getattr(report, "street_name", "Unknown")
    htype = getattr(report.hazard_type, "value", str(report.hazard_type))
    severity = getattr(report.severity, "value", str(report.severity))
    depth = f"{report.depth_m:.2f} m" if report.depth_m is not None else "N/A"
    coords = f"({report.latitude:.5f}, {report.longitude:.5f})" if report.latitude else "N/A"
    conf = f"{report.confidence:.2f}"

    lines = [
        f"Street Name     : {street}",
        f"Hazard Type     : {htype}",
        f"Estimated Depth : {depth}",
        f"Severity        : {severity}",
        f"Confidence      : {conf}",
        f"Coordinates     : {coords}",
    ]
    return "\n".join(lines)


def format_overlay_status(active_hazards: list[Any]) -> str:
    """Format active overlay states into a summary table string."""
    if not active_hazards:
        return "No active hazards in overlay."

    lines = [
        f"{'Street / Edge':<30} | {'Type':<12} | {'Depth (m)':<10} | {'Severity':<10} | {'Flags'}",
        "-" * 80,
    ]
    for h in active_hazards:
        name = getattr(h, "street_name", "Unknown")[:30]
        htype = getattr(h, "hazard_type", "FLOOD")
        depth = f"{h.depth_m:.2f}"
        sev = getattr(h, "severity", "MEDIUM")
        flags = ",".join(sorted(list(h.flags)))
        lines.append(f"{name:<30} | {htype:<12} | {depth:<10} | {sev:<10} | {flags}")

    return "\n".join(lines)

"""Unit tests for PhysicsFloodLoader (M5 Hydrological Snapshot Ground Truth Loader)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from smartroute.hazard_parser.delta_overlay import (
    InMemoryDeltaOverlay,
    PhysicsFloodLoader,
)


def test_load_from_m5_snapshot_populates_overlay(tmp_path: Path):
    """M5 snapshot with valid h_water_m entries gets loaded into overlay as ground truth."""
    snapshot_dir = tmp_path / "snapshot_01"
    snapshot_dir.mkdir()

    # Synthetic M5 edge_depths.json adhering to Dũng's contract
    rows = [
        {"edge_id": "e-01", "h_water_m": 0.42, "data_status": "COMPLETE"},
        {"edge_id": "e-02", "h_water_m": 0.12, "data_status": "COMPLETE"},
        {"edge_id": "e-03", "h_water_m": None, "data_status": "NO_DATA"},
        {"edge_id": "e-04", "h_water_m": 0.03, "data_status": "COMPLETE"},  # Below 0.05m cutoff
    ]
    (snapshot_dir / "edge_depths.json").write_text(json.dumps(rows), encoding="utf-8")

    graph_edge_map = {
        "e-01": (1001, 1002, 0),
        "e-02": (1002, 1003, 0),
        "e-03": (1003, 1004, 0),
        "e-04": (1004, 1005, 0),
    }

    overlay = InMemoryDeltaOverlay()
    loaded_count = PhysicsFloodLoader.load_from_m5_snapshot(
        snapshot_path=snapshot_dir,
        overlay=overlay,
        graph_edge_map=graph_edge_map,
        t_snapshot=1000.0,
    )

    # e-01 and e-02 loaded; e-03 (NO_DATA) and e-04 (<0.05m) skipped
    assert loaded_count == 2

    # Check e-01 state
    state_01 = overlay.get((1001, 1002, 0), 1000.0)
    assert state_01 is not None
    assert state_01.depth_m == pytest.approx(0.42)
    assert state_01.hazard_type == "FLOOD"
    assert state_01.severity == "HIGH"

    # Check e-02 state
    state_02 = overlay.get((1002, 1003, 0), 1000.0)
    assert state_02 is not None
    assert state_02.depth_m == pytest.approx(0.12)
    assert state_02.severity == "LOW"

    # Check e-03 and e-04 are not in overlay
    assert overlay.get((1003, 1004, 0), 1000.0) is None
    assert overlay.get((1004, 1005, 0), 1000.0) is None


def test_m5_load_coexists_with_community_patch(tmp_path: Path):
    """M5 physics base + LLM community patch coexist cleanly without collision."""
    rows = [{"edge_id": "m5-nhc", "h_water_m": 0.30, "data_status": "COMPLETE"}]
    edge_file = tmp_path / "edge_depths.json"
    edge_file.write_text(json.dumps(rows), encoding="utf-8")

    overlay = InMemoryDeltaOverlay()
    PhysicsFloodLoader.load_from_m5_snapshot(
        snapshot_path=edge_file,
        overlay=overlay,
        graph_edge_map={"m5-nhc": (2001, 2002, 0)},
        t_snapshot=1000.0,
    )

    # Community report registers a pothole on a separate street segment
    overlay.add_hazard(
        edge=(3001, 3002, 0),
        hazard_type="POTHOLE",
        depth_m=0.0,
        severity="MEDIUM",
        t_report=1050.0,
    )

    # Verify both exist simultaneously in the overlay
    s_flood = overlay.get((2001, 2002, 0), 1100.0)
    assert s_flood is not None
    assert s_flood.depth_m > 0.0
    assert s_flood.hazard_type == "FLOOD"

    s_pothole = overlay.get((3001, 3002, 0), 1100.0)
    assert s_pothole is not None
    assert s_pothole.hazard_type == "POTHOLE"


def test_missing_snapshot_file_raises_not_found(tmp_path: Path):
    """Passing a nonexistent directory raises FileNotFoundError."""
    overlay = InMemoryDeltaOverlay()
    with pytest.raises(FileNotFoundError):
        PhysicsFloodLoader.load_from_m5_snapshot(
            snapshot_path=tmp_path / "nonexistent",
            overlay=overlay,
            graph_edge_map={},
            t_snapshot=1000.0,
        )


def test_unmapped_edges_gracefully_ignored(tmp_path: Path):
    """Edges present in M5 snapshot but absent from graph_edge_map are safely skipped."""
    rows = [
        {"edge_id": "unmapped_edge_999", "h_water_m": 0.55, "data_status": "COMPLETE"}
    ]
    edge_file = tmp_path / "edge_depths.json"
    edge_file.write_text(json.dumps(rows), encoding="utf-8")

    overlay = InMemoryDeltaOverlay()
    loaded = PhysicsFloodLoader.load_from_m5_snapshot(
        snapshot_path=edge_file,
        overlay=overlay,
        graph_edge_map={"other_edge": (1, 2, 0)},
        t_snapshot=1000.0,
    )
    assert loaded == 0
    assert len(overlay) == 0

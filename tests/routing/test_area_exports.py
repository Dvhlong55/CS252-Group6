"""Area-specific exports must preserve the pilot summary shared by existing callers."""

import json
import sys

from smartroute.routing import elevation


def test_city_elevation_summary_is_scoped(tmp_path, monkeypatch):
    summary = tmp_path / "summary.json"
    summary.write_text("existing pilot summary\n")
    monkeypatch.setattr(
        elevation,
        "build_elevation_exports",
        lambda graph, out, dem: {"graph": graph.name},
    )
    monkeypatch.setattr(
        sys, "argv", ["elevation", "--area", "hcmc", "--output-dir", str(tmp_path)]
    )
    elevation.main()
    assert summary.read_text() == "existing pilot summary\n"
    assert json.loads((tmp_path / "hcmc.summary.json").read_text()) == [
        {"graph": "hcmc.graphml.gz"},
        {"graph": "hcmc_drive.graphml.gz"},
    ]

import csv
import importlib.util
from pathlib import Path


def module():
    spec = importlib.util.spec_from_file_location("kpis", "benchmarks/routing/kpis.py")
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_trip_and_edge_units():
    rows = [
        dict(status="OK", simulated_s=10, critical_encounters=0, closed_encounters=0),
        dict(status="OK", simulated_s="", critical_encounters=2, closed_encounters=0),
        dict(
            status="NO_SAFE_ROUTE",
            simulated_s="",
            critical_encounters=0,
            closed_encounters=0,
        ),
    ]
    result = module().completion_metrics(rows)
    assert result == dict(
        critical_trips=1,
        critical_edge_encounters=2,
        completion_rate=1 / 3,
        safe_completion_rate=1 / 3,
    )


def test_report_scorecard_claims_match_csv():
    root = Path("docs/routing")
    report = (root / "REPORT_graph_routing.md").read_text()
    rows = list(csv.DictReader((root / "evidence/kpi_scorecard.csv").open()))
    assert len(rows) == 4
    for row in rows:
        assert row["status"] in {"MET", "NOT MET", "NOT MEASURABLE IN SIMULATION"}
        source = list(csv.DictReader((root / "evidence" / row["source"]).open()))[
            int(row["source_row"]) - 2
        ]
        assert float(row["measured"]) == float(source[row["field"]])
        assert (
            f"| {row['kpi']} | {row['target']} | {float(row['measured']):.3f}" in report
        )
        if row["status"] == "MET":
            assert float(row["lower"]) <= float(row["measured"]) <= float(row["upper"])
        if row["status"] == "NOT MET":
            assert (
                not float(row["lower"]) <= float(row["measured"]) <= float(row["upper"])
            )

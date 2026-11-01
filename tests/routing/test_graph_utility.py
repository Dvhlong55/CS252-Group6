from graph_utility import snap_metrics


def test_snapping_metrics_on_fixture(toy_graph):
    points = [(d["y"], d["x"]) for _, d in toy_graph.nodes(data=True)]
    ids, distances, metrics = snap_metrics(toy_graph, points)
    assert len(ids) == len(points) and max(distances) == 0
    assert metrics["within_50m_pct"] == metrics["within_100m_pct"] == 100
    assert metrics["mean_snap_m"] == 0
    assert set(metrics) == {
        "points",
        "within_50m_pct",
        "within_100m_pct",
        "mean_snap_m",
    }


def test_graph_benchmark_schema():
    import csv
    from pathlib import Path

    rows = list(csv.DictReader(Path("docs/routing/evidence/graph_coverage.csv").open()))
    assert {r["track"] for r in rows} == {"G-A", "G-B"}
    required = {
        "points",
        "pairs",
        "within_50m_pct",
        "within_100m_pct",
        "mean_snap_m",
        "reachable_pct",
        "p95_ms",
        "peak_rss_mib",
        "both_succeed_n",
        "mean_common_eta_s",
        "mean_common_distance_m",
        "sample_source",
    }
    assert all(required <= set(r) for r in rows)
    assert all(int(r["points"]) >= 600 and int(r["pairs"]) >= 300 for r in rows)
    assert all(
        0 <= float(r["within_50m_pct"]) <= float(r["within_100m_pct"]) <= 100
        for r in rows
    )

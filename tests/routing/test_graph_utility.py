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


def test_independent_building_origins():
    import json
    from pathlib import Path

    from graph_utility import building_points
    from shapely.geometry import Point, shape

    from smartroute.routing.boundary import load_boundary

    root = Path("data/graphs/binh_thanh_building_origins.geojson")
    data = json.loads(root.read_text())
    assert data["metadata"]["seed"] == 42
    assert data["metadata"]["source"] == "Microsoft Global ML Building Footprints"
    assert data["metadata"]["eligible_buildings"] >= 600
    assert len(data["features"]) == 600
    polygon, _, _ = load_boundary()
    points = building_points()
    assert len(points) == 600
    for feature, point in zip(data["features"], points):
        centroid = shape(feature["geometry"]).centroid
        assert centroid.distance(Point(point[1], point[0])) < 1e-10
        assert polygon.covers(centroid)

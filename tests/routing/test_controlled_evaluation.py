from pathlib import Path

from controlled_evaluation import compare_loaders


def test_same_cache_loader_semantics():
    rows = compare_loaders(Path("tests/routing/fixtures/binh_thanh_small.graphml"))
    assert {r["loader"] for r in rows} == {"whole XML", "streaming"}
    assert rows[0]["graph_sha256"] == rows[1]["graph_sha256"]
    assert rows[0]["semantic_sha256"] == rows[1]["semantic_sha256"]
    assert rows[0]["nodes"] == rows[1]["nodes"] >= 150
    assert rows[0]["edges"] == rows[1]["edges"] > 0

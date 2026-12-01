import re
from pathlib import Path

from defense_demo import run_demo

from smartroute.routing.types import RouteStatus


def test_real_graph_demo_offline():
    result = run_demo()
    assert result["scooter"].status == result["suv"].status == RouteStatus.OK
    assert result["scooter"].max_depth_m == 0
    assert result["suv"].max_depth_m == 0.32
    assert result["snapshot_midtrip"].status == RouteStatus.OK  # verifier reroute, F-0004
    assert result["td_midtrip"].status == RouteStatus.OK


def test_defense_questions_and_evidence():
    root = Path("docs/routing")
    text = (root / "DEFENSE_QA_vi.md").read_text()
    questions = re.split(r"^### \d+\.", text, flags=re.M)[1:]
    assert len(questions) >= 25
    assert sum("[Khó]" in q.splitlines()[0] for q in questions) >= 10
    for question in questions:
        links = re.findall(r"\]\(([^)]+)\)", question)
        assert links and all((root / p).exists() for p in links if "://" not in p)
    assert "Human review pending" in text
    assert "3 phút" in text

import re
from pathlib import Path


def test_report_defense_and_declaration():
    root = Path("docs/routing")
    report = (root / "REPORT_graph_routing.md").read_text()
    assert len(re.findall(r"^## [1-8]\. ", report, re.M)) == 8
    assert report.count("```mermaid") == 2
    for name in [
        "scenario_summary.csv",
        "algorithm_summary.csv",
        "worst_cases.csv",
        "loader_before_after.csv",
    ]:
        assert name in report
    for target in re.findall(r"\]\(([^)]+)\)", report):
        if "://" not in target and not target.startswith("#"):
            assert (root / target).exists(), target
    defense = (root / "DEFENSE_QA_vi.md").read_text()
    assert len(re.findall(r"^### \d+\.", defense, re.M)) >= 15
    assert "SCOOTER_AUTO" in defense and "SUV" in defense
    declaration = Path("docs/reports/AI_Declaration.md").read_text()
    assert "M2/M8 implementation" in declaration
    assert "Human review pending" in declaration


def test_all_report_diagrams_parse():
    from doc_checks import check_mermaid

    root = Path("docs/routing")
    blocks = re.findall(
        r"```mermaid\n(.*?)```", (root / "REPORT_graph_routing.md").read_text(), re.S
    )
    assert len(blocks) == 2
    for block in blocks:
        check_mermaid(block)


def test_mermaid_checker_rejects_unbalanced_syntax():
    import pytest
    from doc_checks import check_mermaid

    with pytest.raises(ValueError):
        check_mermaid("flowchart TD\n A[unterminated")

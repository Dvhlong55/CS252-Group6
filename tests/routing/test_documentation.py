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


def test_report_prose_and_pillar_structure():
    from doc_checks import prose_metrics

    text = Path("docs/routing/REPORT_graph_routing.md").read_text()
    metrics = prose_metrics(text)
    assert metrics["prose_words"] <= 3500
    assert metrics["long_fraction"] <= 0.05
    assert metrics["longest_sentence"] <= 30
    for label in (
        "Hard problem.",
        "Initial candidates.",
        "Decision.",
        "Trade-off.",
        "Iterations.",
        "Next.",
    ):
        assert text.count("**" + label + "**") >= 4


def test_slides_outline_boundaries():
    text = Path("docs/routing/SLIDES_outline.md").read_text()
    slides = re.split(r"^## Slide \d+[^\n]*\n", text, flags=re.M)[1:]
    assert 8 <= len(slides) <= 10
    for slide in slides:
        plain = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", slide)
        assert len(plain.split()) <= 40
        links = re.findall(r"\]\(([^)]+)\)", slide)
        assert links and all((Path("docs/routing") / p).exists() for p in links)


def test_compact_pr_body_contract():
    body = Path("docs/routing/PR_BODY.md").read_text()
    assert len(body.splitlines()) <= 60
    commands = re.findall(r"```bash\n(.*?)```", body, re.S)
    assert (
        len(commands) == 1
        and len([line for line in commands[0].splitlines() if line.strip()]) <= 5
    )
    assert "Human review pending" in body
    assert "`demo`" in body and "`feat/osm-routing`" in body
    for owner in ("Long", "Dũng", "Đức Toàn", "Phúc", "Duy", "Thanh Toàn"):
        assert owner in body
    table = [line for line in body.splitlines() if line.startswith("|")]
    assert len(table) <= 10

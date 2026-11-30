"""F-0006 / QĐ5: alpha is a documented router parameter with time-only default."""

import inspect

from smartroute.routing import plan_route
from smartroute.routing.graph_builder import ROOT


def test_plan_route_alpha_defaults_to_time_only():
    assert inspect.signature(plan_route).parameters["alpha"].default == 1.0


def test_decision_documents_alpha():
    text = (ROOT / "docs/routing/DECISIONS.md").read_text(encoding="utf-8")
    assert "## F-0006 / QĐ5: risk-preference α in the router" in text
    assert "RiskPenalty is in seconds" in text

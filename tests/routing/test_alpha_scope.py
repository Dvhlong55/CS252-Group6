"""F-0006: α / RiskPenalty is a slide experiment, not a router parameter.

If α is ever wired into plan_route, update docs/routing/DECISIONS.md (F-0006)
and replace this test with multi-corridor tests of the new objective.
"""

import inspect

from smartroute.routing import plan_route

ROOT_DOC = "docs/routing/DECISIONS.md"


def test_plan_route_has_no_alpha_parameter():
    assert "alpha" not in inspect.signature(plan_route).parameters


def test_decision_documents_alpha_scope():
    from smartroute.routing.graph_builder import ROOT

    text = (ROOT / ROOT_DOC).read_text(encoding="utf-8")
    assert "## F-0006: no risk-preference α in the router" in text
    assert "slide experiment" in text

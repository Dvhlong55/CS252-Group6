"""F-0007 / F-0018 regressions for the shared signal delay formula."""

import math

import pytest

from smartroute.signals.webster import (
    signal_delay_v2,
    signal_delay_v3,
    uniform_delay_s,
    webster_uniform_term_s,
)


def test_zero_cycle_with_saturation_raises_value_error_not_zero_division():
    with pytest.raises(ValueError):
        signal_delay_v3(0, 0, saturation_x=0.5)
    with pytest.raises(ValueError):
        webster_uniform_term_s(0, 0.5, 0.5)
    for bad in (math.nan, -0.1, 1.0):
        with pytest.raises(ValueError):
            signal_delay_v3(60, 60, saturation_x=bad)


def test_uniform_term_names_and_values():
    assert uniform_delay_s(60, 60) == signal_delay_v2(60, 60) == 15.0
    # d1 = C(1-l)^2 / (2(1-l x)) equals the R^2/(2C) * 1/(1-l x) form.
    c, lam, x = 90.0, 0.35, 0.85
    expected = c * (1 - lam) ** 2 / (2 * (1 - lam * x))
    assert webster_uniform_term_s(c, lam, x) == pytest.approx(expected)
    assert webster_uniform_term_s(c, lam, 0) == pytest.approx(uniform_delay_s(c * (1 - lam), c * lam))


def test_pipeline_uses_shared_formula():
    from main import compute_webster_delay

    assert compute_webster_delay("primary", True) == round(webster_uniform_term_s(90, 0.35, 0.85), 1)
    assert compute_webster_delay("secondary", False) == round(webster_uniform_term_s(60, 0.45, 0.60), 1)

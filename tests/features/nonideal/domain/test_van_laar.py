import math

import pytest

from destilacion_playstore.core.exceptions import DegenerateEquilibriumError
from destilacion_playstore.features.nonideal.domain.van_laar import (
    activity_coefficients,
)


@pytest.mark.parametrize(
    ("x_a", "expected"),
    [(0.0, (math.exp(1.2), 1.0)), (1.0, (1.0, math.exp(0.8)))],
)
def test_activity_coefficients_have_correct_limits(
    x_a: float,
    expected: tuple[float, float],
) -> None:
    assert activity_coefficients(x_a, 1.2, 0.8) == pytest.approx(expected)


def test_activity_coefficients_match_van_laar_equations() -> None:
    gamma_a, gamma_b = activity_coefficients(0.4, 1.2, 0.8)
    denominator = 1.2 * 0.4 + 0.8 * 0.6
    assert gamma_a == pytest.approx(math.exp(1.2 * (0.8 * 0.6 / denominator) ** 2))
    assert gamma_b == pytest.approx(math.exp(0.8 * (1.2 * 0.4 / denominator) ** 2))


def test_activity_coefficients_reject_degenerate_denominator() -> None:
    with pytest.raises(DegenerateEquilibriumError, match="denominador"):
        activity_coefficients(0.5, 0.0, 0.0)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -0.1, 1.1])
def test_activity_coefficients_reject_invalid_composition(value: float) -> None:
    with pytest.raises(ValueError):
        activity_coefficients(value, 1.2, 0.8)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_activity_coefficients_reject_nonfinite_parameters(value: float) -> None:
    with pytest.raises(ValueError, match="finitos"):
        activity_coefficients(0.5, value, 0.8)

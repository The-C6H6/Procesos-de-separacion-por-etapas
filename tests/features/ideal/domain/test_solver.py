from dataclasses import FrozenInstanceError

import pytest

from destilacion_playstore.core.exceptions import (
    DegenerateEquilibriumError,
    InvalidComponentSelectionError,
)
from destilacion_playstore.domain.components.models import AntoineParameters, Component
from destilacion_playstore.features.ideal.domain.solver import solve_ideal_equilibrium


BENZENE_COMPONENT = Component(12, "benzene", "benceno", "benzene", "C6H6")
TOLUENE_COMPONENT = Component(49, "toluene", "tolueno", "toluene", "C7H8")
BENZENE = AntoineParameters(12, 13.7819, 2726.81, 217.572, 6.0, 104.0, 80.0, 30.72, False)
TOLUENE = AntoineParameters(49, 13.932, 3056.96, 217.625, 13.0, 136.0, 110.6, 33.18, False)


def solve(pressure_kpa: float = 101.325):
    return solve_ideal_equilibrium(
        BENZENE_COMPONENT,
        TOLUENE_COMPONENT,
        BENZENE,
        TOLUENE,
        pressure_kpa,
    )


def test_benzene_toluene_regression_anchor() -> None:
    result = solve()

    assert result.boiling_a_c == pytest.approx(79.9988096351, abs=1e-9)
    assert result.boiling_b_c == pytest.approx(110.5980357413, abs=1e-9)
    assert result.points[0].temperature_c == pytest.approx(result.boiling_a_c)
    assert result.points[-1].temperature_c == pytest.approx(result.boiling_b_c)
    assert (result.points[0].x_a, result.points[0].y_a) == pytest.approx((1.0, 1.0), abs=1e-8)
    assert (result.points[-1].x_a, result.points[-1].y_a) == pytest.approx((0.0, 0.0), abs=1e-8)


def test_non_multiple_endpoint_is_included_once() -> None:
    result = solve()
    temperatures = [point.temperature_c for point in result.points]

    assert temperatures.count(result.boiling_b_c) == 1
    assert len(temperatures) == 8


def test_all_points_are_physical_and_complete() -> None:
    result = solve(80.0)

    assert all(0.0 <= point.x_a <= 1.0 for point in result.points)
    assert all(0.0 <= point.y_a <= 1.0 for point in result.points)
    assert all(point.psat_a_kpa > 0 and point.psat_b_kpa > 0 for point in result.points)
    assert all(point.alpha > 0 for point in result.points)


def test_result_is_immutable() -> None:
    result = solve()

    with pytest.raises(FrozenInstanceError):
        result.pressure_kpa = 90.0


def test_repeated_components_are_rejected() -> None:
    with pytest.raises(InvalidComponentSelectionError):
        solve_ideal_equilibrium(
            BENZENE_COMPONENT,
            BENZENE_COMPONENT,
            BENZENE,
            BENZENE,
            101.325,
        )


@pytest.mark.parametrize("step", [0.0, -1.0, float("nan")])
def test_invalid_nominal_step_is_rejected(step: float) -> None:
    with pytest.raises(ValueError, match="paso"):
        solve_ideal_equilibrium(
            BENZENE_COMPONENT,
            TOLUENE_COMPONENT,
            BENZENE,
            TOLUENE,
            101.325,
            nominal_step_c=step,
        )


def test_nearly_equal_saturation_pressures_are_rejected(monkeypatch) -> None:
    monkeypatch.setattr(
        "destilacion_playstore.features.ideal.domain.solver.saturation_pressure_kpa",
        lambda *_: 100.0,
    )

    with pytest.raises(DegenerateEquilibriumError):
        solve()

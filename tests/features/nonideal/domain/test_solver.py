import math
from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import (
    ConvergenceError,
    InvalidComponentSelectionError,
    InvalidPressureError,
    RootNotBracketedError,
)
from destilacion_playstore.features.nonideal.domain import solver
from destilacion_playstore.features.nonideal.domain.solver import (
    solve_nonideal_equilibrium,
)


def test_solver_returns_eleven_closed_points(ready_nonideal_inputs) -> None:
    result = solve_nonideal_equilibrium(**ready_nonideal_inputs)

    assert tuple(point.x_a for point in result.points) == pytest.approx(
        tuple(index / 10 for index in range(11))
    )


@pytest.mark.parametrize(
    ("component_a", "component_b"),
    (
        (("ethanol", "etanol", "ethanol"), ("n_hexane", "n-hexano", "n-hexane")),
        (("1_propanol", "1-propanol", "1-propanol"), ("water", "agua", "water")),
    ),
)
def test_special_pairs_use_one_hundred_and_one_compositions(
    ready_nonideal_inputs,
    component_a,
    component_b,
) -> None:
    inputs = dict(ready_nonideal_inputs)
    inputs["component_a"] = replace(
        inputs["component_a"],
        slug=component_a[0],
        name_es=component_a[1],
        name_en=component_a[2],
    )
    inputs["component_b"] = replace(
        inputs["component_b"],
        slug=component_b[0],
        name_es=component_b[1],
        name_en=component_b[2],
    )

    result = solve_nonideal_equilibrium(**inputs)

    assert tuple(point.x_a for point in result.points) == pytest.approx(
        tuple(index / 100 for index in range(101))
    )
    assert all(
        point.y_a + point.y_b == pytest.approx(1.0, abs=1e-8)
        for point in result.points
    )
    assert all(
        abs(point.residual_kpa) <= 1e-7 for point in result.points[1:-1]
    )


def test_solver_builds_analytical_endpoints(ready_nonideal_inputs) -> None:
    result = solve_nonideal_equilibrium(**ready_nonideal_inputs)
    first, last = result.points[0], result.points[-1]

    assert (first.x_a, first.x_b, first.y_a, first.y_b, first.gamma_b) == (
        pytest.approx((0.0, 1.0, 0.0, 1.0, 1.0))
    )
    assert first.gamma_a == pytest.approx(math.exp(result.van_laar.a12))
    assert (last.x_a, last.x_b, last.y_a, last.y_b, last.gamma_a) == (
        pytest.approx((1.0, 0.0, 1.0, 0.0, 1.0))
    )
    assert last.gamma_b == pytest.approx(math.exp(result.van_laar.a21))


def test_solver_ignores_declared_antoine_temperature_ranges(
    ready_nonideal_inputs,
) -> None:
    inputs = dict(ready_nonideal_inputs)
    inputs["antoine_a"] = replace(
        inputs["antoine_a"],
        t_min_c=200.0,
        t_max_c=210.0,
    )
    inputs["antoine_b"] = replace(
        inputs["antoine_b"],
        t_min_c=300.0,
        t_max_c=310.0,
    )

    result = solve_nonideal_equilibrium(**inputs)

    assert len(result.points) == 11
    assert all(point.temperature_c < 200.0 for point in result.points)
    assert all(
        abs(point.residual_kpa) <= 1e-7 for point in result.points[1:-1]
    )


def test_missing_bracket_aborts_without_partial_result(
    monkeypatch,
    ready_nonideal_inputs,
) -> None:
    monkeypatch.setattr(solver, "_has_bracket", lambda *_: False)

    with pytest.raises(RootNotBracketedError, match="x_A=0.1"):
        solve_nonideal_equilibrium(**ready_nonideal_inputs)


def test_solver_wraps_brentq_failure(monkeypatch, ready_nonideal_inputs) -> None:
    monkeypatch.setattr(solver, "brentq", lambda *_args, **_kwargs: (_ for _ in ()).throw(ValueError("failed")))

    with pytest.raises(ConvergenceError, match="x_A=0.1"):
        solve_nonideal_equilibrium(**ready_nonideal_inputs)


@pytest.mark.parametrize("pressure", [0.0, -1.0, float("nan"), float("inf")])
def test_solver_rejects_invalid_pressure(ready_nonideal_inputs, pressure) -> None:
    invalid = dict(ready_nonideal_inputs, pressure_kpa=pressure)

    with pytest.raises(InvalidPressureError):
        solve_nonideal_equilibrium(**invalid)


def test_solver_rejects_duplicate_components(ready_nonideal_inputs) -> None:
    invalid = dict(ready_nonideal_inputs)
    invalid["component_b"] = invalid["component_a"]

    with pytest.raises(InvalidComponentSelectionError):
        solve_nonideal_equilibrium(**invalid)

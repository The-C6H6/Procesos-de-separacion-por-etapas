import math

from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import (
    ConvergenceError,
    InvalidComponentSelectionError,
    InvalidPressureError,
    RootNotBracketedError,
)
from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    VanLaarPair,
)
from destilacion_playstore.domain.thermodynamics.antoine import (
    boiling_temperature_c,
    saturation_pressure_kpa,
)

from .models import NonidealEquilibriumPoint, NonidealEquilibriumResult
from .sampling import composition_grid
from .validation import (
    physical_fraction,
    validate_closure,
    validate_residual,
)
from .van_laar import activity_coefficients


def _has_bracket(lower_value: float, upper_value: float) -> bool:
    return (
        math.isfinite(lower_value)
        and math.isfinite(upper_value)
        and (lower_value == 0.0 or upper_value == 0.0 or lower_value * upper_value < 0.0)
    )


def _temperature_search_bounds(
    *,
    pressure_kpa: float,
    antoine_a: AntoineParameters,
    antoine_b: AntoineParameters,
    van_laar: VanLaarPair,
    boiling_a_c: float,
    boiling_b_c: float,
    compositions: tuple[float, ...],
) -> tuple[float, float]:
    lower_c = max(-antoine_a.c, -antoine_b.c) + 1e-6
    upper_c = max(boiling_a_c, boiling_b_c) + 25.0

    for _ in range(32):
        missing_x_a = None
        for x_a in compositions[1:-1]:
            gamma_a, gamma_b = activity_coefficients(
                x_a,
                van_laar.a12,
                van_laar.a21,
            )

            def residual(temperature_c: float) -> float:
                return (
                    gamma_a
                    * x_a
                    * saturation_pressure_kpa(temperature_c, antoine_a)
                    + gamma_b
                    * (1.0 - x_a)
                    * saturation_pressure_kpa(temperature_c, antoine_b)
                    - pressure_kpa
                )

            if not _has_bracket(residual(lower_c), residual(upper_c)):
                missing_x_a = x_a
                break
        if missing_x_a is None:
            return lower_c, upper_c
        upper_c += max(25.0, upper_c - lower_c)

    raise RootNotBracketedError(
        f"No existe una raíz física para x_A={missing_x_a:.1f}"
    )


def _point(
    *,
    x_a: float,
    gamma_a: float,
    gamma_b: float,
    temperature_c: float,
    pressure_kpa: float,
    antoine_a: AntoineParameters,
    antoine_b: AntoineParameters,
) -> NonidealEquilibriumPoint:
    x_b = 1.0 - x_a
    psat_a_kpa = saturation_pressure_kpa(temperature_c, antoine_a)
    psat_b_kpa = saturation_pressure_kpa(temperature_c, antoine_b)
    y_a = physical_fraction(
        gamma_a * x_a * psat_a_kpa / pressure_kpa,
        name="y_A",
    )
    y_b = physical_fraction(
        gamma_b * x_b * psat_b_kpa / pressure_kpa,
        name="y_B",
    )
    residual_kpa = (
        gamma_a * x_a * psat_a_kpa
        + gamma_b * x_b * psat_b_kpa
        - pressure_kpa
    )
    validate_closure(y_a + y_b, name="la fase vapor")
    validate_residual(residual_kpa)
    return NonidealEquilibriumPoint(
        x_a=x_a,
        x_b=x_b,
        gamma_a=gamma_a,
        gamma_b=gamma_b,
        temperature_c=temperature_c,
        psat_a_kpa=psat_a_kpa,
        psat_b_kpa=psat_b_kpa,
        y_a=y_a,
        y_b=y_b,
        residual_kpa=residual_kpa,
    )


def solve_nonideal_point_at_composition(
    *,
    x_a: float,
    pressure_kpa: float,
    antoine_a: AntoineParameters,
    antoine_b: AntoineParameters,
    van_laar: VanLaarPair,
    lower_c: float,
    upper_c: float,
) -> NonidealEquilibriumPoint:
    x_a = physical_fraction(x_a, name="x_A")
    if math.isclose(x_a, 0.0, abs_tol=1e-12):
        temperature_c = boiling_temperature_c(pressure_kpa, antoine_b)
        gamma_a, gamma_b = activity_coefficients(0.0, van_laar.a12, van_laar.a21)
        return _point(
            x_a=0.0,
            gamma_a=gamma_a,
            gamma_b=gamma_b,
            temperature_c=temperature_c,
            pressure_kpa=pressure_kpa,
            antoine_a=antoine_a,
            antoine_b=antoine_b,
        )
    if math.isclose(x_a, 1.0, abs_tol=1e-12):
        temperature_c = boiling_temperature_c(pressure_kpa, antoine_a)
        gamma_a, gamma_b = activity_coefficients(1.0, van_laar.a12, van_laar.a21)
        return _point(
            x_a=1.0,
            gamma_a=gamma_a,
            gamma_b=gamma_b,
            temperature_c=temperature_c,
            pressure_kpa=pressure_kpa,
            antoine_a=antoine_a,
            antoine_b=antoine_b,
        )
    gamma_a, gamma_b = activity_coefficients(x_a, van_laar.a12, van_laar.a21)

    def residual(temperature_c: float) -> float:
        return (
            gamma_a
            * x_a
            * saturation_pressure_kpa(temperature_c, antoine_a)
            + gamma_b
            * (1.0 - x_a)
            * saturation_pressure_kpa(temperature_c, antoine_b)
            - pressure_kpa
        )

    if not _has_bracket(residual(lower_c), residual(upper_c)):
        raise RootNotBracketedError(
            f"No existe una raíz física para x_A={x_a:.1f}"
        )
    try:
        temperature_c = brentq(residual, lower_c, upper_c)
    except ValueError as error:
        raise ConvergenceError(
            f"No convergió la raíz para x_A={x_a:.1f}"
        ) from error
    return _point(
        x_a=x_a,
        gamma_a=gamma_a,
        gamma_b=gamma_b,
        temperature_c=temperature_c,
        pressure_kpa=pressure_kpa,
        antoine_a=antoine_a,
        antoine_b=antoine_b,
    )


def solve_nonideal_equilibrium(
    component_a: Component,
    component_b: Component,
    antoine_a: AntoineParameters,
    antoine_b: AntoineParameters,
    van_laar: VanLaarPair,
    pressure_kpa: float,
    *,
    selected_component_1: Component | None = None,
    selected_component_2: Component | None = None,
) -> NonidealEquilibriumResult:
    if component_a.id == component_b.id:
        raise InvalidComponentSelectionError("Selecciona dos componentes diferentes")
    if not math.isfinite(pressure_kpa) or pressure_kpa <= 0.0:
        raise InvalidPressureError("La presión debe ser finita y mayor que cero")

    boiling_a_c = boiling_temperature_c(pressure_kpa, antoine_a)
    boiling_b_c = boiling_temperature_c(pressure_kpa, antoine_b)
    compositions = composition_grid(component_a, component_b)
    common_t_min_c, common_t_max_c = _temperature_search_bounds(
        pressure_kpa=pressure_kpa,
        antoine_a=antoine_a,
        antoine_b=antoine_b,
        van_laar=van_laar,
        boiling_a_c=boiling_a_c,
        boiling_b_c=boiling_b_c,
        compositions=compositions,
    )

    gamma_a_at_zero, gamma_b_at_zero = activity_coefficients(
        0.0,
        van_laar.a12,
        van_laar.a21,
    )
    gamma_a_at_one, gamma_b_at_one = activity_coefficients(
        1.0,
        van_laar.a12,
        van_laar.a21,
    )
    points = [
        _point(
            x_a=0.0,
            gamma_a=gamma_a_at_zero,
            gamma_b=gamma_b_at_zero,
            temperature_c=boiling_b_c,
            pressure_kpa=pressure_kpa,
            antoine_a=antoine_a,
            antoine_b=antoine_b,
        )
    ]
    points.extend(
        solve_nonideal_point_at_composition(
            x_a=x_a,
            pressure_kpa=pressure_kpa,
            antoine_a=antoine_a,
            antoine_b=antoine_b,
            van_laar=van_laar,
            lower_c=common_t_min_c,
            upper_c=common_t_max_c,
        )
        for x_a in compositions[1:-1]
    )
    points.append(
        _point(
            x_a=1.0,
            gamma_a=gamma_a_at_one,
            gamma_b=gamma_b_at_one,
            temperature_c=boiling_a_c,
            pressure_kpa=pressure_kpa,
            antoine_a=antoine_a,
            antoine_b=antoine_b,
        )
    )
    return NonidealEquilibriumResult(
        selected_component_1=selected_component_1 or component_a,
        selected_component_2=selected_component_2 or component_b,
        component_a=component_a,
        component_b=component_b,
        antoine_a=antoine_a,
        antoine_b=antoine_b,
        van_laar=van_laar,
        pressure_kpa=pressure_kpa,
        common_t_min_c=common_t_min_c,
        common_t_max_c=common_t_max_c,
        points=tuple(points),
    )

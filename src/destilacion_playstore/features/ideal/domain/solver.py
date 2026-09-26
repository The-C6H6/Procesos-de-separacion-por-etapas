import math

from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import (
    DegenerateEquilibriumError,
    InvalidComponentSelectionError,
    RootNotBracketedError,
)
from destilacion_playstore.domain.components.models import AntoineParameters, Component
from destilacion_playstore.domain.thermodynamics.antoine import (
    boiling_temperature_c,
    saturation_pressure_kpa,
)

from .models import IdealEquilibriumPoint, IdealEquilibriumResult
from .validation import FLOAT_TOLERANCE, physical_fraction


def solve_ideal_point_at_composition(
    *,
    x_a: float,
    pressure_kpa: float,
    antoine_a: AntoineParameters,
    antoine_b: AntoineParameters,
) -> IdealEquilibriumPoint:
    x_a = physical_fraction(x_a, name="x_A")
    boiling_a_c = boiling_temperature_c(pressure_kpa, antoine_a)
    boiling_b_c = boiling_temperature_c(pressure_kpa, antoine_b)
    if math.isclose(x_a, 0.0, abs_tol=FLOAT_TOLERANCE):
        temperature_c = boiling_b_c
    elif math.isclose(x_a, 1.0, abs_tol=FLOAT_TOLERANCE):
        temperature_c = boiling_a_c
    else:
        lower_c = max(-antoine_a.c, -antoine_b.c) + 1e-6
        upper_c = max(boiling_a_c, boiling_b_c) + 25.0

        def residual(value_c: float) -> float:
            return (
                x_a * saturation_pressure_kpa(value_c, antoine_a)
                + (1.0 - x_a) * saturation_pressure_kpa(value_c, antoine_b)
                - pressure_kpa
            )

        for _ in range(32):
            if residual(lower_c) == 0.0 or residual(lower_c) * residual(upper_c) <= 0:
                break
            upper_c += max(25.0, upper_c - lower_c)
        else:
            raise RootNotBracketedError(
                f"No existe una raíz ideal física para x_A={x_a:.6g}"
            )
        temperature_c = brentq(residual, lower_c, upper_c)

    psat_a_kpa = saturation_pressure_kpa(temperature_c, antoine_a)
    psat_b_kpa = saturation_pressure_kpa(temperature_c, antoine_b)
    y_a = physical_fraction(x_a * psat_a_kpa / pressure_kpa, name="y_A")
    return IdealEquilibriumPoint(
        temperature_c=temperature_c,
        psat_a_kpa=psat_a_kpa,
        psat_b_kpa=psat_b_kpa,
        x_a=x_a,
        y_a=y_a,
        alpha=psat_a_kpa / psat_b_kpa,
    )


def _temperatures(start: float, end: float, step: float) -> tuple[float, ...]:
    values = [start]
    current = start
    while current + step < end - FLOAT_TOLERANCE:
        current += step
        values.append(current)
    if not math.isclose(values[-1], end, abs_tol=FLOAT_TOLERANCE):
        values.append(end)
    return tuple(values)


def solve_ideal_equilibrium(
    component_a: Component,
    component_b: Component,
    antoine_a: AntoineParameters,
    antoine_b: AntoineParameters,
    pressure_kpa: float,
    nominal_step_c: float = 5.0,
) -> IdealEquilibriumResult:
    if component_a.id == component_b.id:
        raise InvalidComponentSelectionError("Selecciona dos componentes diferentes")
    if not math.isfinite(nominal_step_c) or nominal_step_c <= 0:
        raise ValueError("El paso de temperatura debe ser finito y mayor que cero")

    boiling_a_c = boiling_temperature_c(pressure_kpa, antoine_a)
    boiling_b_c = boiling_temperature_c(pressure_kpa, antoine_b)
    start, end = sorted((boiling_a_c, boiling_b_c))
    points: list[IdealEquilibriumPoint] = []
    for temperature_c in _temperatures(start, end, nominal_step_c):
        psat_a_kpa = saturation_pressure_kpa(temperature_c, antoine_a)
        psat_b_kpa = saturation_pressure_kpa(temperature_c, antoine_b)
        denominator = psat_a_kpa - psat_b_kpa
        if math.isclose(denominator, 0.0, abs_tol=1e-12):
            raise DegenerateEquilibriumError(
                "Las presiones de saturación no permiten calcular el equilibrio"
            )
        x_a = physical_fraction(
            (pressure_kpa - psat_b_kpa) / denominator,
            name="x_A",
        )
        y_a = physical_fraction(psat_a_kpa * x_a / pressure_kpa, name="y_A")
        points.append(
            IdealEquilibriumPoint(
                temperature_c=temperature_c,
                psat_a_kpa=psat_a_kpa,
                psat_b_kpa=psat_b_kpa,
                x_a=x_a,
                y_a=y_a,
                alpha=psat_a_kpa / psat_b_kpa,
            )
        )

    return IdealEquilibriumResult(
        component_a=component_a,
        component_b=component_b,
        antoine_a=antoine_a,
        antoine_b=antoine_b,
        pressure_kpa=pressure_kpa,
        boiling_a_c=boiling_a_c,
        boiling_b_c=boiling_b_c,
        nominal_step_c=nominal_step_c,
        points=tuple(points),
    )

import math
from dataclasses import replace

from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import (
    InsufficientRefluxError,
    RootNotBracketedError,
)

from .equilibrium import BinaryEquilibriumModel
from .models import (
    McCabeInputs,
    OperatingLine,
    OperatingLines,
    RefluxMode,
    RefluxResult,
)

GENERAL_TOL = 1e-6
REFLUX_TOL = 1e-6


def build_feed_line(q: float, z_f: float) -> OperatingLine:
    if abs(q - 1.0) <= GENERAL_TOL:
        return OperatingLine("q-line", None, None, vertical_x=z_f)
    return OperatingLine(
        "q-line",
        q / (q - 1.0),
        -z_f / (q - 1.0),
    )


def _physical_roots(
    model: BinaryEquilibriumModel,
    line: OperatingLine,
    lower: float,
    upper: float,
) -> tuple[float, ...]:
    if line.vertical_x is not None:
        return (line.vertical_x,) if lower <= line.vertical_x <= upper else ()

    def residual(x_value: float) -> float:
        return model.equilibrium_y(x_value) - line.y(x_value)

    roots: list[float] = []
    grid = tuple(lower + (upper - lower) * index / 1000 for index in range(1001))
    previous_x = grid[0]
    previous_value = residual(previous_x)
    for current_x in grid[1:]:
        current_value = residual(current_x)
        if abs(previous_value) <= GENERAL_TOL:
            roots.append(previous_x)
        elif previous_value * current_value < 0.0:
            roots.append(brentq(residual, previous_x, current_x))
        previous_x = current_x
        previous_value = current_value
    if abs(previous_value) <= GENERAL_TOL:
        roots.append(upper)
    return tuple(dict.fromkeys(round(root, 12) for root in roots))


def calculate_minimum_reflux(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
) -> RefluxResult:
    roots = _physical_roots(
        model,
        feed_line,
        inputs.bottoms_x_a,
        inputs.distillate_x_a,
    )
    if not roots:
        raise RootNotBracketedError(
            "La línea de alimentación no tiene un pinch físico"
        )
    pinch_x = min(roots, key=lambda value: abs(value - inputs.feed_z_a))
    pinch_y = model.equilibrium_y(pinch_x)
    denominator = pinch_x - inputs.distillate_x_a
    if abs(denominator) <= GENERAL_TOL:
        raise RootNotBracketedError("El pinch coincide con la composición de destilado")
    slope = (pinch_y - inputs.distillate_x_a) / denominator
    intercept = inputs.distillate_x_a * (1.0 - slope)
    if intercept <= GENERAL_TOL:
        raise RootNotBracketedError("La recta de reflujo mínimo no es física")
    r_min = inputs.distillate_x_a / intercept - 1.0
    if not math.isfinite(r_min) or r_min < -GENERAL_TOL:
        raise RootNotBracketedError("La relación de reflujo mínimo no es física")
    return RefluxResult(
        pinch_x=pinch_x,
        pinch_y=pinch_y,
        minimum_line=OperatingLine("Rmin", slope, intercept),
        r_min=max(0.0, r_min),
        r_operating=math.nan,
    )


def resolve_operating_reflux(
    inputs: McCabeInputs,
    minimum: RefluxResult,
) -> RefluxResult:
    r_operating = (
        inputs.reflux_value * minimum.r_min
        if inputs.reflux_mode is RefluxMode.MULTIPLE
        else inputs.reflux_value
    )
    if r_operating < minimum.r_min - REFLUX_TOL:
        raise InsufficientRefluxError(
            "Rop debe ser mayor que Rmin para que la columna pueda operar"
        )
    if abs(r_operating - minimum.r_min) <= REFLUX_TOL:
        raise InsufficientRefluxError(
            "Rop debe ser mayor que Rmin para obtener un número finito de etapas"
        )
    return replace(minimum, r_operating=r_operating)


def build_operating_lines(
    inputs: McCabeInputs,
    q: float,
    reflux: RefluxResult,
) -> OperatingLines:
    r_operating = reflux.r_operating
    rectifying = OperatingLine(
        "LOZE",
        r_operating / (r_operating + 1.0),
        inputs.distillate_x_a / (r_operating + 1.0),
    )
    if abs(q - 1.0) <= GENERAL_TOL:
        intersection_x = inputs.feed_z_a
        intersection_y = rectifying.y(intersection_x)
    else:
        denominator = r_operating + q
        if abs(denominator) <= GENERAL_TOL:
            raise RootNotBracketedError("La intersección LA–LOZE es degenerada")
        intersection_x = (
            inputs.feed_z_a * (r_operating + 1.0)
            + inputs.distillate_x_a * (q - 1.0)
        ) / denominator
        intersection_y = (
            r_operating * inputs.feed_z_a + q * inputs.distillate_x_a
        ) / denominator
    stripping_denominator = intersection_x - inputs.bottoms_x_a
    if abs(stripping_denominator) <= GENERAL_TOL:
        raise RootNotBracketedError("La línea de agotamiento es degenerada")
    stripping_slope = (
        intersection_y - inputs.bottoms_x_a
    ) / stripping_denominator
    stripping_intercept = inputs.bottoms_x_a * (1.0 - stripping_slope)
    return OperatingLines(
        feed_line=build_feed_line(q, inputs.feed_z_a),
        rectifying=rectifying,
        stripping=OperatingLine("LOZA", stripping_slope, stripping_intercept),
        intersection_x=intersection_x,
        intersection_y=intersection_y,
    )

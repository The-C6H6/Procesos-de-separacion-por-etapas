import math

from destilacion_playstore.core.exceptions import (
    InsufficientRefluxError,
    RootNotBracketedError,
)

from .models import (
    McCabeInputs,
    MinimumRefluxResult,
    OperatingLine,
    OperatingLines,
    OperatingRefluxResult,
    RefluxMode,
)
from .tolerances import GENERAL_TOL, REFLUX_TOL


def build_feed_line(q: float, z_f: float) -> OperatingLine:
    if abs(q - 1.0) <= GENERAL_TOL:
        return OperatingLine("q-line", None, None, vertical_x=z_f)
    return OperatingLine(
        "q-line",
        q / (q - 1.0),
        -z_f / (q - 1.0),
    )


def resolve_operating_reflux(
    inputs: McCabeInputs,
    minimum: MinimumRefluxResult,
) -> OperatingRefluxResult:
    if (
        inputs.reflux_mode is RefluxMode.MULTIPLE
        and abs(minimum.r_min_effective) <= REFLUX_TOL
    ):
        raise InsufficientRefluxError(
            "El reflujo mínimo calculado es de cero. No es posible determinar "
            "Rop como múltiplo de Rmin.\n\n"
            'Selecciona "Reflujo directo" e introduce un Rop mayor que 0.'
        )
    r_operating = (
        inputs.reflux_value * minimum.r_min_effective
        if inputs.reflux_mode is RefluxMode.MULTIPLE
        else inputs.reflux_value
    )
    if not math.isfinite(r_operating):
        raise InsufficientRefluxError("Rop debe ser un valor finito")
    if r_operating < minimum.r_min_effective - REFLUX_TOL:
        raise InsufficientRefluxError(
            "Rop debe ser mayor que Rmin para que la columna pueda operar"
        )
    if abs(r_operating - minimum.r_min_effective) <= REFLUX_TOL:
        raise InsufficientRefluxError(
            "Rop debe ser mayor que Rmin para obtener un número finito de etapas"
        )
    return OperatingRefluxResult(
        r_operating=r_operating,
    )


def build_operating_lines(
    inputs: McCabeInputs,
    q: float,
    operating: OperatingRefluxResult,
) -> OperatingLines:
    r_operating = operating.r_operating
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

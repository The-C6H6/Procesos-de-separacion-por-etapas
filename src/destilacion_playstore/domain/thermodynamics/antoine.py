import math

from destilacion_playstore.core.exceptions import (
    AntoineRangeError,
    DegenerateEquilibriumError,
    InvalidPressureError,
)
from destilacion_playstore.domain.components.models import AntoineParameters


def saturation_pressure_kpa(
    temperature_c: float,
    parameters: AntoineParameters,
) -> float:
    if not math.isfinite(temperature_c):
        raise AntoineRangeError("La temperatura debe ser finita")
    if not parameters.t_min_c <= temperature_c <= parameters.t_max_c:
        raise AntoineRangeError(
            "La temperatura está fuera del intervalo de validez de Antoine"
        )
    denominator = temperature_c + parameters.c
    if math.isclose(denominator, 0.0, abs_tol=1e-12):
        raise DegenerateEquilibriumError("El denominador de Antoine es cero")
    return math.exp(parameters.a - parameters.b / denominator)


def boiling_temperature_c(
    pressure_kpa: float,
    parameters: AntoineParameters,
) -> float:
    if not math.isfinite(pressure_kpa) or pressure_kpa <= 0:
        raise InvalidPressureError("La presión debe ser finita y mayor que cero")
    denominator = parameters.a - math.log(pressure_kpa)
    if math.isclose(denominator, 0.0, abs_tol=1e-12):
        raise DegenerateEquilibriumError("El denominador de Antoine es cero")
    temperature_c = parameters.b / denominator - parameters.c
    if not parameters.t_min_c <= temperature_c <= parameters.t_max_c:
        raise AntoineRangeError(
            "La temperatura de ebullición está fuera del intervalo de Antoine"
        )
    return temperature_c

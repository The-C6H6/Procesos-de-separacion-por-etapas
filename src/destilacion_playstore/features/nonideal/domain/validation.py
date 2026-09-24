import math

from destilacion_playstore.core.exceptions import DegenerateEquilibriumError


FLOAT_TOLERANCE = 1e-9
CLOSURE_TOLERANCE = 1e-8
RESIDUAL_TOLERANCE_KPA = 1e-7


def physical_fraction(value: float, *, name: str) -> float:
    if not math.isfinite(value):
        raise DegenerateEquilibriumError(f"{name} debe ser finito")
    if value < -FLOAT_TOLERANCE or value > 1.0 + FLOAT_TOLERANCE:
        raise DegenerateEquilibriumError(f"{name} debe estar entre 0 y 1")
    return min(1.0, max(0.0, value))


def validate_closure(value: float, *, name: str) -> None:
    if not math.isfinite(value) or not math.isclose(
        value,
        1.0,
        abs_tol=CLOSURE_TOLERANCE,
    ):
        raise DegenerateEquilibriumError(f"El cierre de {name} no es válido")


def validate_residual(value_kpa: float) -> None:
    if not math.isfinite(value_kpa) or abs(value_kpa) > RESIDUAL_TOLERANCE_KPA:
        raise DegenerateEquilibriumError("El residual de equilibrio no es válido")

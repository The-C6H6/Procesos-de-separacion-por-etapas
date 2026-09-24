import math

from destilacion_playstore.core.exceptions import DegenerateEquilibriumError

from .validation import physical_fraction


def activity_coefficients(
    x_a: float,
    a12: float,
    a21: float,
) -> tuple[float, float]:
    x_a = physical_fraction(x_a, name="x_A")
    if not all(math.isfinite(value) for value in (a12, a21)):
        raise ValueError("Los parámetros de Van Laar deben ser finitos")

    x_b = 1.0 - x_a
    denominator = a12 * x_a + a21 * x_b
    if math.isclose(denominator, 0.0, abs_tol=1e-12):
        raise DegenerateEquilibriumError(
            "El denominador de Van Laar es degenerado"
        )

    gamma_a = math.exp(a12 * (a21 * x_b / denominator) ** 2)
    gamma_b = math.exp(a21 * (a12 * x_a / denominator) ** 2)
    if not all(
        math.isfinite(value) and value > 0.0
        for value in (gamma_a, gamma_b)
    ):
        raise DegenerateEquilibriumError(
            "Los coeficientes de actividad no son físicos"
        )
    return gamma_a, gamma_b

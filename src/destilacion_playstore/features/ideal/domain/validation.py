import math


FLOAT_TOLERANCE = 1e-9


def physical_fraction(value: float, *, name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} debe ser finita")
    if -FLOAT_TOLERANCE <= value <= 0.0:
        return 0.0
    if 1.0 <= value <= 1.0 + FLOAT_TOLERANCE:
        return 1.0
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} está fuera del intervalo físico [0, 1]")
    return value

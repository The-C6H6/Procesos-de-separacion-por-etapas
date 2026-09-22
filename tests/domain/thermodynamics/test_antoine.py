import math

import pytest

from destilacion_playstore.core.exceptions import AntoineRangeError, InvalidPressureError
from destilacion_playstore.domain.components.models import AntoineParameters
from destilacion_playstore.domain.thermodynamics.antoine import (
    boiling_temperature_c,
    saturation_pressure_kpa,
)


BENZENE = AntoineParameters(1, 13.7819, 2726.81, 217.572, 6.0, 104.0, 80.1, 30.72, True)


def test_saturation_pressure_uses_project_ln_convention() -> None:
    expected = math.exp(BENZENE.a - BENZENE.b / (80.0 + BENZENE.c))
    assert saturation_pressure_kpa(80.0, BENZENE) == pytest.approx(expected)


def test_boiling_temperature_inverts_antoine() -> None:
    temperature = boiling_temperature_c(101.325, BENZENE)
    assert saturation_pressure_kpa(temperature, BENZENE) == pytest.approx(101.325)


@pytest.mark.parametrize("pressure", [0.0, -1.0, float("nan"), float("inf")])
def test_boiling_temperature_rejects_invalid_pressure(pressure: float) -> None:
    with pytest.raises(InvalidPressureError):
        boiling_temperature_c(pressure, BENZENE)


def test_saturation_pressure_rejects_temperature_outside_range() -> None:
    with pytest.raises(AntoineRangeError):
        saturation_pressure_kpa(BENZENE.t_max_c + 0.01, BENZENE)

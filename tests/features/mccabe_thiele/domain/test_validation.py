from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import McCabeValidationError
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    RefluxMode,
)
from destilacion_playstore.features.mccabe_thiele.domain.validation import (
    validate_inputs,
)


@pytest.fixture
def valid_inputs() -> McCabeInputs:
    return McCabeInputs(
        component_1="benzene",
        component_2="toluene",
        equilibrium_kind=EquilibriumKind.IDEAL,
        pressure_kpa=101.325,
        feed_flow_kmol_h=100.0,
        feed_z_a=0.50,
        feed_temperature_c=92.0,
        distillate_x_a=0.95,
        bottoms_x_a=0.05,
        reflux_mode=RefluxMode.MULTIPLE,
        reflux_value=1.5,
    )


def test_validation_accepts_physical_inputs(valid_inputs) -> None:
    assert validate_inputs(valid_inputs) is valid_inputs


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("pressure_kpa", 0.0),
        ("pressure_kpa", -1.0),
        ("pressure_kpa", float("nan")),
        ("pressure_kpa", float("inf")),
        ("feed_flow_kmol_h", 0.0),
        ("feed_flow_kmol_h", -1.0),
        ("feed_flow_kmol_h", float("nan")),
        ("feed_temperature_c", float("nan")),
        ("reflux_value", float("inf")),
    ],
)
def test_validation_rejects_nonfinite_or_nonpositive_values(
    valid_inputs,
    field,
    value,
) -> None:
    with pytest.raises(McCabeValidationError):
        validate_inputs(replace(valid_inputs, **{field: value}))


def test_validation_rejects_repeated_components(valid_inputs) -> None:
    with pytest.raises(McCabeValidationError, match="diferentes"):
        validate_inputs(replace(valid_inputs, component_2="benzene"))


@pytest.mark.parametrize(
    ("x_w", "z_f", "x_d"),
    [
        (-0.01, 0.50, 0.95),
        (0.05, 0.05, 0.95),
        (0.05, 0.04, 0.95),
        (0.05, 0.95, 0.95),
        (0.05, 0.96, 0.95),
        (0.05, 0.50, 1.01),
    ],
)
def test_validation_rejects_invalid_composition_order(
    valid_inputs,
    x_w,
    z_f,
    x_d,
) -> None:
    invalid = replace(
        valid_inputs,
        bottoms_x_a=x_w,
        feed_z_a=z_f,
        distillate_x_a=x_d,
    )

    with pytest.raises(McCabeValidationError, match="xW < zF < xD"):
        validate_inputs(invalid)


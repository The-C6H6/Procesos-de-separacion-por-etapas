from dataclasses import FrozenInstanceError

import pytest

from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    RefluxMode,
    StageStep,
    ThermalState,
)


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


def test_enums_expose_persistable_values() -> None:
    assert EquilibriumKind.IDEAL.value == "ideal"
    assert EquilibriumKind.NONIDEAL.value == "nonideal"
    assert RefluxMode.DIRECT.value == "direct"
    assert RefluxMode.MULTIPLE.value == "multiple"
    assert ThermalState.TWO_PHASE.value == "two_phase"


def test_inputs_are_frozen_and_slotted() -> None:
    inputs = valid_inputs()

    with pytest.raises(FrozenInstanceError):
        inputs.pressure_kpa = 200.0

    assert not hasattr(inputs, "__dict__")


def test_stage_step_captures_auditable_geometry() -> None:
    step = StageStep(
        stage_number=3,
        start_x=0.8,
        start_y=0.8,
        equilibrium_x=0.6,
        equilibrium_y=0.8,
        operating_y=0.7,
        section="rectification",
        operating_line="LOZE",
        residual=1e-10,
        is_feed_stage=False,
        is_final=False,
        is_reboiler=False,
    )

    assert step.stage_number == 3
    assert step.equilibrium_x == pytest.approx(0.6)
    assert not hasattr(step, "__dict__")


import math
from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import TernaryValidationError
from destilacion_playstore.features.hunter_nash.domain.models import (
    ComponentKey,
    ComponentRoleMap,
    ComponentNames,
    HunterNashInputs,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
    TernarySystemInputs,
)
from destilacion_playstore.features.hunter_nash.domain.validation import (
    composition_from_percentages,
    validate_hunter_nash_inputs,
    validate_single_stage_inputs,
    validate_system_inputs,
)


@pytest.mark.parametrize("percentages", [("x", 30, 70), (-1, 30, 71), (101, 0, 0), (20, 30, 40)])
def test_nonnumeric_negative_and_over_100_capture_is_rejected(percentages):
    with pytest.raises(TernaryValidationError):
        composition_from_percentages(*percentages)


def test_percentages_convert_to_internal_fractions():
    assert composition_from_percentages(20.0, 30.0, 50.0) == TernaryComposition(0.2, 0.3, 0.5)


def test_flow_target_and_solvent_modes_reject_nonfinite_or_nonpositive_values():
    valid_composition = TernaryComposition(0.2, 0.3, 0.5)
    with pytest.raises(TernaryValidationError):
        validate_single_stage_inputs(
            SingleStageInputs(feed_flow_kg_h=math.inf, feed=valid_composition, solvent_flow_kg_h=1.0, solvent=valid_composition)
        )
    with pytest.raises(TernaryValidationError):
        validate_hunter_nash_inputs(
            HunterNashInputs(
                feed_flow_kg_h=100.0,
                feed=valid_composition,
                solvent_mode=SolventMode.DIRECT,
                solvent_value=0.0,
                solvent=valid_composition,
                target_raffinate_solute_fraction=0.5,
            )
        )


@pytest.mark.parametrize("fraction", [0.0, 0.5, 1.0])
def test_hunter_nash_accepts_a_solute_fraction_as_the_only_raffinate_target(fraction):
    composition = TernaryComposition(0.2, 0.3, 0.5)
    inputs = HunterNashInputs(
        feed_flow_kg_h=100.0,
        feed=composition,
        solvent_mode=SolventMode.DIRECT,
        solvent_value=50.0,
        solvent=composition,
        target_raffinate_solute_fraction=fraction,
    )

    validate_hunter_nash_inputs(inputs)
    assert inputs.target_raffinate_solute_fraction == fraction


@pytest.mark.parametrize(
    "fraction",
    [True, "0.5", float("nan"), float("inf"), -0.01, 1.01],
)
def test_hunter_nash_rejects_invalid_raffinate_solute_fraction(fraction):
    composition = TernaryComposition(0.2, 0.3, 0.5)
    inputs = HunterNashInputs(
        feed_flow_kg_h=100.0,
        feed=composition,
        solvent_mode=SolventMode.DIRECT,
        solvent_value=50.0,
        solvent=composition,
        target_raffinate_solute_fraction=fraction,
    )

    with pytest.raises(TernaryValidationError):
        validate_hunter_nash_inputs(inputs)


@pytest.mark.parametrize(
    ("mode", "value", "valid"),
    [
        (SolventMode.DIRECT, 0.5, True),
        (SolventMode.DIRECT, 1.0, True),
        (SolventMode.DIRECT, 1.5, True),
        (SolventMode.MINIMUM_MULTIPLE, 0.5, False),
        (SolventMode.MINIMUM_MULTIPLE, 1.0, False),
        (SolventMode.MINIMUM_MULTIPLE, 1.5, True),
    ],
)
def test_hunter_nash_solvent_value_obeys_mode_semantics(mode, value, valid):
    composition = TernaryComposition(0.2, 0.3, 0.5)
    inputs = HunterNashInputs(
        feed_flow_kg_h=100.0,
        feed=composition,
        solvent_mode=mode,
        solvent_value=value,
        solvent=composition,
        target_raffinate_solute_fraction=0.2,
    )

    if valid:
        validate_hunter_nash_inputs(inputs)
    else:
        with pytest.raises(TernaryValidationError):
            validate_hunter_nash_inputs(inputs)


def test_system_validation_rejects_invalid_runtime_role_map(smooth_ternary_inputs):
    invalid_inputs = replace(smooth_ternary_inputs, roles="not a role map")

    with pytest.raises(TernaryValidationError):
        validate_system_inputs(invalid_inputs)


def test_system_validation_does_not_reorder_declared_tie_line_endpoints(smooth_ternary_inputs):
    first = smooth_ternary_inputs.tie_lines[0]
    validate_system_inputs(smooth_ternary_inputs)
    assert smooth_ternary_inputs.tie_lines[0] is first


def test_system_inputs_require_three_solubility_points(smooth_ternary_inputs):
    inputs = replace(smooth_ternary_inputs, solubility_points=())

    with pytest.raises(TernaryValidationError, match="solubilidad"):
        validate_system_inputs(inputs)


def test_system_inputs_reject_duplicate_solubility_points(smooth_ternary_inputs):
    duplicate_points = (*smooth_ternary_inputs.solubility_points[:2], smooth_ternary_inputs.solubility_points[0])
    inputs = replace(smooth_ternary_inputs, solubility_points=duplicate_points)

    with pytest.raises(TernaryValidationError, match="distint|duplic"):
        validate_system_inputs(inputs)

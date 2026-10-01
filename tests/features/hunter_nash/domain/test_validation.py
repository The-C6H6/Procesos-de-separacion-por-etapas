import math

import pytest

from destilacion_playstore.core.exceptions import TernaryValidationError
from destilacion_playstore.features.hunter_nash.domain.models import (
    ComponentKey,
    ComponentRoleMap,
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
                raffinate_target=valid_composition,
            )
        )


def test_system_validation_does_not_reorder_declared_tie_line_endpoints(smooth_ternary_inputs):
    first = smooth_ternary_inputs.tie_lines[0]
    validate_system_inputs(smooth_ternary_inputs)
    assert smooth_ternary_inputs.tie_lines[0] is first

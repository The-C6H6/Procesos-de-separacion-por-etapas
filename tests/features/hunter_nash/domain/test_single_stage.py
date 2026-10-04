import math
from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import (
    TernaryEquilibriumError,
    TernaryGeometryError,
    TernaryValidationError,
)
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    SingleStageInputs,
    TernaryComposition,
    TieLineOrigin,
    TieLineQuery,
)


@pytest.fixture
def stage_case(smooth_ternary_inputs):
    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    parameter = 0.25
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, parameter)
    inputs = SingleStageInputs(100.0, extract, 100.0, raffinate)
    return model, inputs, extract, raffinate


def test_single_stage_mass_balances_configurable_solvent_and_phase_flows(stage_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage

    model, inputs, extract, raffinate = stage_case
    original_system = model.system
    inputs = replace(inputs, feed_flow_kg_h=120.0, solvent_flow_kg_h=80.0)
    expected_mixture = TernaryComposition(
        *(
            (120.0 * feed_fraction + 80.0 * solvent_fraction) / 200.0
            for feed_fraction, solvent_fraction in zip(
                extract.as_tuple(), raffinate.as_tuple(), strict=True
            )
        )
    )
    tie_line_through = model.tie_line_through
    tie_line_calls = []

    def observe_tie_line_call(point, query):
        tie_line_calls.append((point, query))
        return tie_line_through(point, query)

    monkeypatch.setattr(model, "tie_line_through", observe_tie_line_call)

    result = solve_single_stage(model, inputs)

    assert result.mixture.as_tuple() == pytest.approx(expected_mixture.as_tuple())
    assert tie_line_calls == [(expected_mixture, TieLineQuery.SEGMENT)]
    assert result.inputs is inputs
    assert result.system is original_system
    assert result.equilibrium_line.extract.as_tuple() == pytest.approx(extract.as_tuple())
    assert result.equilibrium_line.raffinate.as_tuple() == pytest.approx(raffinate.as_tuple())
    assert result.equilibrium_line.origin is TieLineOrigin.INTERPOLATED
    assert result.extract_flow_kg_h + result.raffinate_flow_kg_h == pytest.approx(200.0)
    assert (result.extract_flow_kg_h, result.raffinate_flow_kg_h) == pytest.approx((120.0, 80.0))
    assert result.global_balance_residual == pytest.approx(0.0, abs=1e-8)
    assert result.component_balance_residuals == pytest.approx((0.0, 0.0, 0.0), abs=1e-8)
    assert result.warnings == ()
    assert model.system is original_system


def test_single_stage_retains_extrapolated_tie_line_and_warns(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage

    lines = []
    for value in (0.6, 0.7, 1.0):
        extract = TernaryComposition(0.1 + 0.3 * value, 0.95 - 0.5 * value, 0.2 * value - 0.05)
        raffinate = TernaryComposition(0.6 - 0.1 * value, 0.075 + 0.2 * value, 0.325 - 0.1 * value)
        lines.append(replace(smooth_ternary_inputs.tie_lines[0], extract=extract, raffinate=raffinate))
    system_inputs = replace(
        smooth_ternary_inputs,
        tie_lines=tuple(lines),
        solubility_points=tuple(
            point for line in lines for point in (line.extract, line.raffinate)
        ) + (TernaryComposition(0.475, 0.325, 0.2),),
        explicit_plait_point=TernaryComposition(0.475, 0.325, 0.2),
    )
    model = TernaryEquilibriumModel(build_equilibrium_system(system_inputs))
    parameter = 1.1
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, parameter)
    mixture = TernaryComposition(*( (a + b) / 2 for a, b in zip(extract.as_tuple(), raffinate.as_tuple(), strict=True) ))
    inputs = SingleStageInputs(50.0, extract, 50.0, raffinate)

    result = solve_single_stage(model, inputs)

    assert result.mixture.as_tuple() == pytest.approx(mixture.as_tuple())
    assert result.equilibrium_line.origin is TieLineOrigin.EXTRAPOLATED
    assert result.warnings
    assert any("extrapol" in warning.casefold() for warning in result.warnings)


def test_single_stage_rejects_mixture_outside_two_phase_segment(stage_case):
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage

    model, inputs, _, _ = stage_case
    invalid = replace(inputs, feed=TernaryComposition(0.9, 0.05, 0.05), solvent_flow_kg_h=1.0)

    with pytest.raises(TernaryEquilibriumError):
        solve_single_stage(model, invalid)


def test_single_stage_propagates_ambiguous_tie_line_error(stage_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage

    model, inputs, _, _ = stage_case

    def ambiguous(*args, **kwargs):
        raise TernaryEquilibriumError("Several equilibrium tie lines pass through the requested point")

    monkeypatch.setattr(model, "tie_line_through", ambiguous)
    with pytest.raises(TernaryEquilibriumError, match="Several equilibrium tie lines"):
        solve_single_stage(model, inputs)


@pytest.mark.parametrize("flow", [-1.0, 0.0, math.inf, math.nan])
def test_single_stage_rejects_negative_zero_or_nonfinite_flows(stage_case, flow):
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage

    model, inputs, _, _ = stage_case
    invalid = replace(inputs, feed_flow_kg_h=flow)
    with pytest.raises(TernaryValidationError):
        solve_single_stage(model, invalid)


def test_single_stage_rejects_zero_total_flow(stage_case):
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage

    model, inputs, _, _ = stage_case
    invalid = replace(inputs, feed_flow_kg_h=0.0, solvent_flow_kg_h=0.0)
    with pytest.raises(TernaryValidationError):
        solve_single_stage(model, invalid)


def test_single_stage_result_captures_original_immutable_equilibrium_system(stage_case):
    from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage

    model, inputs, _, _ = stage_case
    before = model.system
    result = solve_single_stage(model, inputs)

    assert result.system is before
    assert model.system == before
    assert isinstance(result.warnings, tuple)

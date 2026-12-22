"""Academic regressions transcribed from the Phase 5 reference PDFs."""

from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import TernaryEquilibriumError
from destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash import (
    CalculateHunterNash,
)
from destilacion_playstore.features.hunter_nash.application.calculate_single_stage import (
    CalculateSingleStage,
)
from destilacion_playstore.features.hunter_nash.application.prepare_equilibrium import (
    PrepareTernaryEquilibrium,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    CandidateStatus,
    HunterNashInputs,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    BINODAL_ENDPOINT_DISTANCE_TOL,
    PROGRESS_TOL,
)


def test_part2_single_stage_published_mixture_and_interpolated_equilibrium(
    part2_academic_inputs,
):
    """Part 2 pp. 2, 4, 6: 45 kg feed + 22.75 kg water, approximate diagram."""
    model = PrepareTernaryEquilibrium().execute(part2_academic_inputs)
    assert model.system.binodal_ordering_audit is not None
    assert set(model.system.binodal_ordering_audit.ordered_points) == set(
        part2_academic_inputs.solubility_points
    )
    assert len(model.system.tie_line_projection_audit) == len(
        part2_academic_inputs.tie_lines
    )
    assert {
        projection.tie_line for projection in model.system.tie_line_projection_audit
    } == set(part2_academic_inputs.tie_lines)
    for projection in model.system.tie_line_projection_audit:
        assert projection.extract_residual <= BINODAL_ENDPOINT_DISTANCE_TOL
        assert projection.raffinate_residual <= BINODAL_ENDPOINT_DISTANCE_TOL
    result = CalculateSingleStage().execute(
        model,
        SingleStageInputs(
            feed_flow_kg_h=45.0,
            feed=TernaryComposition(0.35, 0.65, 0.0),
            solvent_flow_kg_h=22.75,
            solvent=TernaryComposition(0.0, 0.0, 1.0),
        ),
    )

    expected_mixture = (45 * 0.35 / 67.75, 45 * 0.65 / 67.75, 22.75 / 67.75)
    assert result.mixture.as_tuple() == pytest.approx(expected_mixture, abs=1e-12)
    assert result.mixture.as_tuple() == pytest.approx((0.23, 0.43, 0.34), abs=0.006)
    assert result.equilibrium_line.origin is TieLineOrigin.INTERPOLATED
    assert result.equilibrium_line.parameter == pytest.approx(0.6887536980526537, abs=1e-12)
    extract, raffinate = result.equilibrium_line.extract, result.equilibrium_line.raffinate
    assert extract.as_tuple() == pytest.approx(
        (0.11021445505256401, 0.4816178496544784, 0.4081676952929576), abs=1e-12
    )
    assert raffinate.as_tuple() == pytest.approx(
        (0.748484796040998, 0.2211914307760296, 0.030323773182972358), abs=1e-12
    )
    assert result.extract_flow_kg_h == pytest.approx(54.772786210993814, abs=1e-10)
    assert result.raffinate_flow_kg_h == pytest.approx(12.977213789006187, abs=1e-10)
    assert raffinate.a > extract.a  # declared heavy, CHCl3-rich raffinate
    assert extract.c > raffinate.c  # declared light, water-rich extract
    assert all(0.0 <= value <= 1.0 for value in (*extract.as_tuple(), *raffinate.as_tuple()))
    assert sum(extract.as_tuple()) == pytest.approx(1.0, abs=1e-12)
    assert sum(raffinate.as_tuple()) == pytest.approx(1.0, abs=1e-12)
    tolerance = max(BALANCE_ABS_TOL_KG_H, BALANCE_REL_TOL * 67.75)
    global_residual = (
        result.inputs.feed_flow_kg_h + result.inputs.solvent_flow_kg_h
        - result.extract_flow_kg_h - result.raffinate_flow_kg_h
    )
    component_residuals = tuple(
        result.inputs.feed_flow_kg_h * feed_fraction
        + result.inputs.solvent_flow_kg_h * solvent_fraction
        - result.extract_flow_kg_h * extract_fraction
        - result.raffinate_flow_kg_h * raffinate_fraction
        for feed_fraction, solvent_fraction, extract_fraction, raffinate_fraction in zip(
            result.inputs.feed.as_tuple(), result.inputs.solvent.as_tuple(),
            extract.as_tuple(), raffinate.as_tuple(), strict=True,
        )
    )
    assert abs(global_residual) <= tolerance
    assert max(map(abs, component_residuals)) <= tolerance
    for composition in (result.mixture, extract, raffinate):
        assert all(0.0 <= value <= 1.0 for value in composition.as_tuple())
        assert sum(composition.as_tuple()) == pytest.approx(1.0, abs=1e-12)


def test_part3_countercurrent_hunter_nash_academic_regression(part3_academic_inputs):
    """Part 3 pp. 2, 6, 13: target 0.10, S=1.5 Smin, integer construction."""
    model = PrepareTernaryEquilibrium().execute(part3_academic_inputs)
    assert model.system.binodal_ordering_audit is not None
    assert set(model.system.binodal_ordering_audit.ordered_points) == set(
        part3_academic_inputs.solubility_points
    )
    assert len(model.system.tie_line_projection_audit) == len(
        part3_academic_inputs.tie_lines
    )
    assert {
        projection.tie_line for projection in model.system.tie_line_projection_audit
    } == set(part3_academic_inputs.tie_lines)
    for projection in model.system.tie_line_projection_audit:
        assert projection.extract_residual <= BINODAL_ENDPOINT_DISTANCE_TOL
        assert projection.raffinate_residual <= BINODAL_ENDPOINT_DISTANCE_TOL
    inputs = HunterNashInputs(
        feed_flow_kg_h=1000.0,
        feed=TernaryComposition(0.45, 0.0, 0.55),
        solvent_mode=SolventMode.MINIMUM_MULTIPLE,
        solvent_value=1.5,
        solvent=TernaryComposition(0.0, 1.0, 0.0),
        target_raffinate_solute_fraction=0.10,
    )
    result = CalculateHunterNash().execute(model, inputs)

    expected_pairs = {
        ((0.60, 0.27, 0.13), (0.55, 0.10, 0.35)),
        ((0.50, 0.46, 0.04), (0.50, 0.07, 0.43)),
        ((0.40, 0.57, 0.03), (0.40, 0.03, 0.57)),
        ((0.30, 0.68, 0.02), (0.30, 0.02, 0.68)),
        ((0.20, 0.785, 0.015), (0.20, 0.01, 0.79)),
        ((0.10, 0.89, 0.01), (0.10, 0.005, 0.895)),
    }
    assert {
        (line.extract.as_tuple(), line.raffinate.as_tuple())
        for line in result.system.ordered_tie_lines
    } == expected_pairs
    assert result.system.inputs.roles.solute.value == "A"
    assert result.system.inputs.roles.extraction_solvent.value == "B"
    assert result.system.inputs.roles.carrier.value == "C"
    assert result.system.inputs.explicit_plait_point == TernaryComposition(0.575, 0.185, 0.24)
    assert result.system.plait_point.origin.value == "experimental"
    assert result.minimum_solvent.controlling_kg_h == pytest.approx(462.5529451168801, abs=1e-9)
    applicable_candidates = []
    for candidate in result.minimum_solvent.candidates:
        assert candidate.status is not CandidateStatus.DISCOVERED
        if candidate.status is CandidateStatus.REJECTED:
            assert candidate.rejection_reason is not None
            continue
        assert candidate.status is CandidateStatus.APPLICABLE
        assert candidate.extract is not None
        assert candidate.mixture is not None
        assert candidate.solvent_flow_kg_h is not None
        assert candidate.residual_kg_h is not None
        assert candidate.rejection_reason is None
        assert candidate.solvent_flow_kg_h > 0.0
        assert candidate.residual_kg_h <= max(
            BALANCE_ABS_TOL_KG_H,
            BALANCE_REL_TOL * (inputs.feed_flow_kg_h + candidate.solvent_flow_kg_h),
        )
        independent_solvent_flow = inputs.feed_flow_kg_h * (
            inputs.feed.a - candidate.mixture.a
        ) / (candidate.mixture.a - inputs.solvent.a)
        assert candidate.solvent_flow_kg_h == pytest.approx(
            independent_solvent_flow, abs=1e-9
        )
        independent_mixture = tuple(
            (
                inputs.feed_flow_kg_h * feed_fraction
                + candidate.solvent_flow_kg_h * solvent_fraction
            )
            / (inputs.feed_flow_kg_h + candidate.solvent_flow_kg_h)
            for feed_fraction, solvent_fraction in zip(
                inputs.feed.as_tuple(), inputs.solvent.as_tuple(), strict=True
            )
        )
        assert candidate.mixture.as_tuple() == pytest.approx(
            independent_mixture, abs=1e-12
        )
        for composition in (candidate.extract, candidate.mixture):
            assert all(0.0 <= value <= 1.0 for value in composition.as_tuple())
            assert sum(composition.as_tuple()) == pytest.approx(1.0, abs=1e-12)
        applicable_candidates.append(candidate)
    assert applicable_candidates
    selected = result.minimum_solvent.candidates[
        result.minimum_solvent.controlling_candidate_index
    ]
    assert selected in applicable_candidates
    assert result.minimum_solvent.controlling_kg_h == max(
        candidate.solvent_flow_kg_h for candidate in applicable_candidates
    )
    assert result.operating_solvent_kg_h == pytest.approx(693.8294176753202, abs=1e-9)
    assert result.stage_count == 4
    assert result.achieved_raffinate.a == pytest.approx(0.08369901158056073, abs=2e-8)
    assert result.stages[-2].raffinate.a > inputs.target_raffinate_solute_fraction
    assert len(result.stages) == result.stage_count
    assert [stage.number for stage in result.stages] == list(range(1, result.stage_count + 1))
    assert all(not stage.is_final for stage in result.stages[:-1])
    assert result.stages[-1].is_final
    assert result.stages[-1].next_extract is None
    assert result.stages[-1].operating_line_parameter is None
    assert result.stages[-1].geometric_residual is None
    assert result.stages[-1].raffinate.a <= 0.10 + PROGRESS_TOL
    assert result.stages[-1].raffinate.a <= inputs.feed.a
    tolerance = max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (inputs.feed_flow_kg_h + result.operating_solvent_kg_h),
    )
    for index, stage in enumerate(result.stages):
        for composition in (stage.extract, stage.raffinate):
            assert all(0.0 <= value <= 1.0 for value in composition.as_tuple())
            assert sum(composition.as_tuple()) == pytest.approx(1.0, abs=1e-12)
        assert stage.extract_flow_kg_h is not None and stage.raffinate_flow_kg_h is not None
        incoming_raffinate = inputs.feed if index == 0 else result.stages[index - 1].raffinate
        incoming_raffinate_flow = (
            inputs.feed_flow_kg_h
            if index == 0
            else result.stages[index - 1].raffinate_flow_kg_h
        )
        incoming_extract = (
            result.stages[index + 1].extract
            if index + 1 < len(result.stages)
            else inputs.solvent
        )
        incoming_extract_flow = (
            result.stages[index + 1].extract_flow_kg_h
            if index + 1 < len(result.stages)
            else result.operating_solvent_kg_h
        )
        assert incoming_raffinate_flow is not None and incoming_extract_flow is not None
        independent_global = (
            incoming_raffinate_flow
            + incoming_extract_flow
            - stage.extract_flow_kg_h
            - stage.raffinate_flow_kg_h
        )
        independent_components = tuple(
            incoming_raffinate_flow * r_in + incoming_extract_flow * e_in
            - stage.extract_flow_kg_h * e_out - stage.raffinate_flow_kg_h * r_out
            for r_in, e_in, e_out, r_out in zip(
                incoming_raffinate.as_tuple(), incoming_extract.as_tuple(),
                stage.extract.as_tuple(), stage.raffinate.as_tuple(), strict=True,
            )
        )
        assert abs(independent_global) <= tolerance
        assert max(map(abs, independent_components)) <= tolerance
        assert stage.equilibrium_residual <= 1e-9
        assert stage.tie_line_origin in (TieLineOrigin.INTERPOLATED, TieLineOrigin.EXTRAPOLATED)
        assert stage.tie_line_parameter is not None
        if not stage.is_final:
            assert stage.geometric_residual is not None
            assert stage.geometric_residual <= 1e-9
        else:
            assert stage.geometric_residual is None
    assert result.stage_count == len(result.stages)
    assert result.stage_count == int(result.stage_count)
    assert result.stages[-2].raffinate.a > inputs.target_raffinate_solute_fraction
    assert result.stages[-1].raffinate.a <= inputs.target_raffinate_solute_fraction
    first, last = result.stages[0], result.stages[-1]
    independent_overall_global = (
        inputs.feed_flow_kg_h + result.operating_solvent_kg_h
        - first.extract_flow_kg_h - last.raffinate_flow_kg_h
    )
    independent_overall_components = tuple(
        inputs.feed_flow_kg_h * feed_fraction + result.operating_solvent_kg_h * solvent_fraction
        - first.extract_flow_kg_h * extract_fraction - last.raffinate_flow_kg_h * raffinate_fraction
        for feed_fraction, solvent_fraction, extract_fraction, raffinate_fraction in zip(
            inputs.feed.as_tuple(), inputs.solvent.as_tuple(), first.extract.as_tuple(),
            last.raffinate.as_tuple(), strict=True,
        )
    )
    assert abs(independent_overall_global) <= tolerance
    assert max(map(abs, independent_overall_components)) <= tolerance
    assert all(
        stage.tie_line_origin is not TieLineOrigin.EXTRAPOLATED
        or "extrapolat" in " ".join(result.warnings).casefold()
        for stage in result.stages
    )


def _single_stage_physical_signature(inputs):
    model = PrepareTernaryEquilibrium().execute(inputs)
    result = CalculateSingleStage().execute(
        model,
        SingleStageInputs(
            feed_flow_kg_h=45.0,
            feed=TernaryComposition(0.35, 0.65, 0.0),
            solvent_flow_kg_h=22.75,
            solvent=TernaryComposition(0.0, 0.0, 1.0),
        ),
    )
    line = result.equilibrium_line
    numbers = (
        *result.mixture.as_tuple(),
        *line.extract.as_tuple(),
        *line.raffinate.as_tuple(),
        result.extract_flow_kg_h,
        result.raffinate_flow_kg_h,
        line.parameter,
    )
    return numbers, line.origin, line.warnings


def test_single_stage_is_invariant_to_independent_experimental_row_order(
    part2_academic_inputs,
):
    baseline = _single_stage_physical_signature(part2_academic_inputs)
    shuffled_points = replace(
        part2_academic_inputs,
        solubility_points=tuple(reversed(part2_academic_inputs.solubility_points)),
    )
    shuffled_ties = replace(
        part2_academic_inputs,
        tie_lines=tuple(reversed(part2_academic_inputs.tie_lines)),
    )

    for signature in (
        _single_stage_physical_signature(shuffled_points),
        _single_stage_physical_signature(shuffled_ties),
    ):
        assert signature[0] == pytest.approx(baseline[0], abs=1e-10)
        assert signature[1:] == baseline[1:]


def _hunter_nash_physical_signature(inputs):
    model = PrepareTernaryEquilibrium().execute(inputs)
    design = HunterNashInputs(
        feed_flow_kg_h=1000.0,
        feed=TernaryComposition(0.45, 0.0, 0.55),
        solvent_mode=SolventMode.MINIMUM_MULTIPLE,
        solvent_value=1.5,
        solvent=TernaryComposition(0.0, 1.0, 0.0),
        target_raffinate_solute_fraction=0.10,
    )
    result = CalculateHunterNash().execute(model, design)
    numbers = [
        result.minimum_solvent.controlling_kg_h,
        result.operating_solvent_kg_h,
        result.stage_count,
        result.minimum_solvent.controlling_candidate_index,
        *result.achieved_raffinate.as_tuple(),
    ]
    minimum_audit = []
    for candidate in result.minimum_solvent.candidates:
        for composition in (candidate.extract, candidate.mixture):
            numbers.extend((0.0, 0.0, 0.0) if composition is None else composition.as_tuple())
        numbers.extend(
            (
                0.0 if candidate.solvent_flow_kg_h is None else candidate.solvent_flow_kg_h,
                0.0 if candidate.residual_kg_h is None else candidate.residual_kg_h,
            )
        )
        numbers.extend(
            (0.0, 0.0)
            if candidate.external_mixture is None
            else (candidate.external_mixture.x, candidate.external_mixture.y)
        )
        minimum_audit.append(
            (
                candidate.status,
                candidate.rejection_reason,
                candidate.extract is not None,
                candidate.mixture is not None,
                candidate.solvent_flow_kg_h is not None,
                candidate.residual_kg_h is not None,
                candidate.external_mixture is not None,
            )
        )
    stage_audit = []
    for stage in result.stages:
        numbers.extend((*stage.extract.as_tuple(), *stage.raffinate.as_tuple()))
        numbers.extend((stage.tie_line_parameter, stage.equilibrium_residual))
        numbers.extend(stage.residuals_kg_h)
        numbers.extend(
            (
                stage.global_balance_residual_kg_h,
                stage.extract_flow_kg_h,
                stage.raffinate_flow_kg_h,
                0.0 if stage.operating_line_parameter is None else stage.operating_line_parameter,
                0.0 if stage.geometric_residual is None else stage.geometric_residual,
            )
        )
        numbers.extend(
            (0.0, 0.0, 0.0)
            if stage.next_extract is None
            else stage.next_extract.as_tuple()
        )
        numbers.extend(
            (0.0, 0.0)
            if stage.operating_point is None
            else (stage.operating_point.x, stage.operating_point.y)
        )
        stage_audit.append(
            (
                stage.tie_line_origin,
                stage.is_final,
                stage.next_extract is not None,
                stage.operating_point is not None,
                stage.operating_line_parameter is not None,
                stage.geometric_residual is not None,
            )
        )
    return (
        tuple(numbers),
        tuple(minimum_audit),
        tuple(stage_audit),
        result.minimum_solvent.warnings,
        result.warnings,
    )


def test_hunter_nash_is_invariant_to_independent_experimental_row_order(
    part3_academic_inputs,
):
    baseline = _hunter_nash_physical_signature(part3_academic_inputs)
    shuffled_points = replace(
        part3_academic_inputs,
        solubility_points=tuple(reversed(part3_academic_inputs.solubility_points)),
    )
    shuffled_ties = replace(
        part3_academic_inputs,
        tie_lines=tuple(reversed(part3_academic_inputs.tie_lines)),
    )

    for signature in (
        _hunter_nash_physical_signature(shuffled_points),
        _hunter_nash_physical_signature(shuffled_ties),
    ):
        assert signature[0] == pytest.approx(baseline[0], abs=1e-9)
        assert signature[1:] == baseline[1:]


def test_inconsistent_solubility_and_tie_line_datasets_fail_as_no_solution(
    part2_academic_inputs,
):
    points = tuple(
        TernaryComposition(point.c, point.b, point.a)
        for point in part2_academic_inputs.solubility_points
    )
    inconsistent = replace(part2_academic_inputs, solubility_points=points)

    with pytest.raises(TernaryEquilibriumError, match="endpoint|branch|binodal|projection"):
        PrepareTernaryEquilibrium().execute(inconsistent)

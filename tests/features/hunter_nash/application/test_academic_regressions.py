"""Academic regressions transcribed from the Phase 5 reference PDFs."""

import pytest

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
    HunterNashInputs,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    PROGRESS_TOL,
)


def test_part2_single_stage_published_mixture_and_interpolated_equilibrium(
    part2_academic_inputs,
):
    """Part 2 pp. 2, 4, 6: 45 kg feed + 22.75 kg water, approximate diagram."""
    model = PrepareTernaryEquilibrium().execute(part2_academic_inputs)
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
    assert result.equilibrium_line.parameter == pytest.approx(0.6889565012750651, abs=1e-12)
    extract, raffinate = result.equilibrium_line.extract, result.equilibrium_line.raffinate
    assert extract.as_tuple() == pytest.approx(
        (0.1101519758603467, 0.4816324470842553, 0.40821557705539807), abs=1e-12
    )
    assert raffinate.as_tuple() == pytest.approx(
        (0.748364936498095, 0.22128628711674536, 0.030348776385159648), abs=1e-12
    )
    assert result.extract_flow_kg_h == pytest.approx(54.76498692978541, abs=1e-10)
    assert result.raffinate_flow_kg_h == pytest.approx(12.985013070214588, abs=1e-10)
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


def test_part3_countercurrent_hunter_nash_academic_regression(part3_academic_inputs):
    """Part 3 pp. 2, 6, 13: target 0.10, S=1.5 Smin, integer construction."""
    model = PrepareTernaryEquilibrium().execute(part3_academic_inputs)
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
    assert result.system.inputs.explicit_plait_point is None
    assert result.system.plait_point.origin.value == "estimated"
    # The reference's Smin≈233 kg/h is a graphical reading; the exact paired
    # PCHIP model has another controlling physical infinite-line candidate.
    assert result.minimum_solvent.controlling_kg_h == pytest.approx(462.0080863923127, abs=1e-9)
    assert result.operating_solvent_kg_h == pytest.approx(693.0121295884691, abs=1e-9)
    assert result.stage_count == 4
    assert result.achieved_raffinate.a == pytest.approx(0.083883819, abs=2e-8)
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
        assert stage.extract_flow_kg_h is not None and stage.raffinate_flow_kg_h is not None
        incoming_raffinate = inputs.feed if index == 0 else result.stages[index - 1].raffinate
        incoming_raffinate_flow = inputs.feed_flow_kg_h if index == 0 else result.stages[index - 1].raffinate_flow_kg_h
        incoming_extract = result.stages[index + 1].extract if index + 1 < len(result.stages) else inputs.solvent
        incoming_extract_flow = result.stages[index + 1].extract_flow_kg_h if index + 1 < len(result.stages) else result.operating_solvent_kg_h
        assert incoming_raffinate_flow is not None and incoming_extract_flow is not None
        independent_global = incoming_raffinate_flow + incoming_extract_flow - stage.extract_flow_kg_h - stage.raffinate_flow_kg_h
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

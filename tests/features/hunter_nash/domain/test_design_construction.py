"""Regression tests keeping the graphical design and balanced cascade distinct."""

import pytest

from destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash import (
    CalculateHunterNash,
)
from destilacion_playstore.features.hunter_nash.application.prepare_equilibrium import (
    PrepareTernaryEquilibrium,
)
from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
from destilacion_playstore.features.hunter_nash.domain.models import (
    HunterNashInputs,
    SolventMode,
    TernaryComposition,
)


def test_academic_solver_preserves_target_construction_and_reports_reconciliation(
    part3_academic_inputs,
):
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
    construction = result.design_construction

    assert construction.target_raffinate.a == pytest.approx(0.10, abs=1e-12)

    target_xy = ternary_to_cartesian(construction.target_raffinate)
    mixture_xy = ternary_to_cartesian(construction.mixture)
    extract_xy = ternary_to_cartesian(construction.first_extract)
    cross = (extract_xy.x - target_xy.x) * (mixture_xy.y - target_xy.y) - (
        extract_xy.y - target_xy.y
    ) * (mixture_xy.x - target_xy.x)
    assert cross == pytest.approx(0.0, abs=1e-10)  # M, R_N, E1 are collinear

    feed_xy = ternary_to_cartesian(inputs.feed)
    solvent_xy = ternary_to_cartesian(inputs.solvent)
    p = construction.operating_point
    for start, end in ((solvent_xy, target_xy), (feed_xy, extract_xy)):
        line_residual = (p.x - start.x) * (end.y - start.y) - (
            p.y - start.y
        ) * (end.x - start.x)
        assert line_residual == pytest.approx(0.0, abs=1e-10)

    assert construction.stages[-1].raffinate.a <= 0.10 + 1e-8
    assert construction.stages[-2].raffinate.a > 0.10
    assert result.stages[-1].raffinate.a <= inputs.target_raffinate_solute_fraction
    assert result.stages[-2].raffinate.a > 0.10
    assert result.design_construction.first_extract != result.first_extract
    assert result.design_construction.operating_point != result.operating_point
    assert any("construcción inicial" in warning.casefold() and "reconcili" in warning.casefold()
               for warning in result.warnings)


def test_flow_reconstruction_alone_does_not_report_a_reconciled_construction(
    part3_academic_inputs,
):
    model = PrepareTernaryEquilibrium().execute(part3_academic_inputs)
    inputs = HunterNashInputs(
        feed_flow_kg_h=1000.0,
        feed=TernaryComposition(0.45, 0.0, 0.55),
        solvent_mode=SolventMode.MINIMUM_MULTIPLE,
        solvent_value=1.5,
        solvent=TernaryComposition(0.0, 1.0, 0.0),
        target_raffinate_solute_fraction=0.10,
    )

    first_result = CalculateHunterNash().execute(model, inputs)
    inputs_at_achieved_target = HunterNashInputs(
        feed_flow_kg_h=inputs.feed_flow_kg_h,
        feed=inputs.feed,
        solvent_mode=SolventMode.DIRECT,
        solvent_value=first_result.operating_solvent_kg_h,
        solvent=inputs.solvent,
        target_raffinate_solute_fraction=first_result.achieved_raffinate.a,
    )
    result = CalculateHunterNash().execute(model, inputs_at_achieved_target)

    assert result.design_construction is not None
    assert tuple((stage.extract, stage.raffinate) for stage in result.design_construction.stages) == tuple(
        (stage.extract, stage.raffinate) for stage in result.stages
    )
    assert all(stage.extract_flow_kg_h is None for stage in result.design_construction.stages)
    assert all(stage.extract_flow_kg_h is not None for stage in result.stages)
    assert not any("construcción inicial" in warning.casefold() for warning in result.warnings)
    assert result.overall_global_balance_residual_kg_h == pytest.approx(0.0, abs=1e-6)
    assert result.overall_component_balance_residuals_kg_h == pytest.approx((0.0, 0.0, 0.0), abs=1e-6)
    assert all(max(abs(value) for value in stage.residuals_kg_h) <= 1e-6 for stage in result.stages)

"""Tests for integer Hunter-Nash stepping and stage-flow reconstruction."""

from dataclasses import replace
from math import sqrt

import pytest

from destilacion_playstore.core.exceptions import (
    TernaryEquilibriumError,
    TernaryGeometryError,
    UnreachableRaffinateTargetError,
)
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.geometry import (
    ternary_to_cartesian,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    BranchIntersection,
    CartesianLine,
    CartesianPoint,
    ComponentRole,
    HunterNashInputs,
    HunterNashStage,
    ResolvedTieLine,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)


@pytest.fixture
def solver_case(smooth_ternary_inputs, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain import hunter_nash

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    target = TernaryComposition(0.2, 0.2, 0.6)
    monkeypatch.setattr(model, "composition_at_role_fraction", lambda branch, role, value: target)
    inputs = HunterNashInputs(
        100.0,
        TernaryComposition(0.4, 0.3, 0.3),
        SolventMode.DIRECT,
        250.0,
        TernaryComposition(0.0, 0.0, 1.0),
        0.2,
    )
    return hunter_nash, model, inputs, target


def test_target_uses_role_normalized_solute_on_raffinate_branch(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    calls = []

    def resolve(branch, role, fraction):
        calls.append((branch, role, fraction))
        return target

    monkeypatch.setattr(model, "composition_at_role_fraction", resolve)

    assert module.locate_target_raffinate(model, inputs) == target
    assert calls == [(BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.2)]


def test_target_lookup_reports_missing_or_multiple_physical_targets(solver_case, monkeypatch):
    module, model, inputs, _ = solver_case
    monkeypatch.setattr(
        model,
        "composition_at_role_fraction",
        lambda *args: (_ for _ in ()).throw(TernaryEquilibriumError("does not intersect")),
    )
    with pytest.raises(UnreachableRaffinateTargetError, match="does not intersect"):
        module.locate_target_raffinate(model, inputs)

    monkeypatch.setattr(
        model,
        "composition_at_role_fraction",
        lambda *args: (_ for _ in ()).throw(TernaryEquilibriumError("multiple branch intersections")),
    )
    with pytest.raises(TernaryEquilibriumError, match="multiple"):
        module.locate_target_raffinate(model, inputs)


def test_target_at_branch_endpoint_is_valid(solver_case, monkeypatch):
    module, model, inputs, _ = solver_case
    endpoint = model.system.ordered_tie_lines[0].raffinate
    monkeypatch.setattr(model, "composition_at_role_fraction", lambda *args: endpoint)
    assert module.locate_target_raffinate(model, replace(inputs, target_raffinate_solute_fraction=endpoint.a)) == endpoint


def test_target_that_does_not_improve_feed_solute_is_rejected(solver_case):
    module, model, inputs, _ = solver_case
    with pytest.raises(UnreachableRaffinateTargetError, match="reduce the solute"):
        module.locate_target_raffinate(
            model,
            replace(inputs, target_raffinate_solute_fraction=inputs.feed.a),
        )


def test_initial_construction_computes_mass_mixture_first_extract_and_cartesian_point(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    e1 = TernaryComposition(0.05, 0.03, 0.92)
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda line, branch, infinite: (BranchIntersection(branch, e1, 0.0, 0.25, TieLineOrigin.INTERPOLATED),),
    )
    monkeypatch.setattr(module, "calculate_minimum_solvent", lambda model, inputs, rn: object())
    monkeypatch.setattr(module, "resolve_operating_solvent", lambda inputs, minimum: 250.0)

    construction = module._build_initial_construction(model, inputs, target)

    assert construction.mixture.as_tuple() == pytest.approx((0.1142857143, 0.0857142857, 0.8))
    assert construction.first_extract == e1
    assert construction.operating_point.x == pytest.approx(1.05625)
    assert construction.operating_point.y == pytest.approx(-0.0324759526)


def test_absent_e1_branch_intersection_raises_controlled_geometry_error(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    monkeypatch.setattr(module, "calculate_minimum_solvent", lambda *args: object())
    monkeypatch.setattr(module, "resolve_operating_solvent", lambda *args: 250.0)
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda *args, **kwargs: (_ for _ in ()).throw(TernaryEquilibriumError("branch intersection missing")),
    )
    with pytest.raises(TernaryGeometryError):
        module._build_initial_construction(model, inputs, target)


def test_nearly_parallel_operating_lines_raise_controlled_geometry_error(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    e1 = TernaryComposition(0.05, 0.03, 0.92)
    monkeypatch.setattr(module, "calculate_minimum_solvent", lambda *args: object())
    monkeypatch.setattr(module, "resolve_operating_solvent", lambda *args: 250.0)
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda line, branch, infinite: (BranchIntersection(branch, e1, 0.0, 0.25, TieLineOrigin.INTERPOLATED),),
    )
    monkeypatch.setattr(
        module,
        "line_intersection",
        lambda *args: (_ for _ in ()).throw(TernaryGeometryError("parallel within tolerance")),
    )
    with pytest.raises(TernaryGeometryError, match="parallel or degenerate"):
        module._build_initial_construction(model, inputs, target)


def test_stepping_selects_forward_intersection_and_stops_after_integer_crossing(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    r1 = TernaryComposition(0.35, 0.2, 0.45)
    e2 = TernaryComposition(0.25, 0.2, 0.55)
    ties = [
        ResolvedTieLine(r1, TernaryComposition(0.45, 0.2, 0.35), TieLineOrigin.EXPERIMENTAL, parameter=0.5),
        ResolvedTieLine(TernaryComposition(0.3, 0.2, 0.5), TernaryComposition(0.15, 0.2, 0.65), TieLineOrigin.EXTRAPOLATED, parameter=1.1),
    ]
    monkeypatch.setattr(model, "tie_line_through", lambda *args: ties.pop(0))
    intersections = [
        BranchIntersection(BinodalBranch.EXTRACT, TernaryComposition(0.5, 0.2, 0.3), 0.0, 0.2, TieLineOrigin.EXPERIMENTAL),
        BranchIntersection(BinodalBranch.EXTRACT, e2, 0.0, 0.8, TieLineOrigin.EXTRAPOLATED),
    ]
    monkeypatch.setattr(model, "branch_intersections", lambda *args, **kwargs: tuple(reversed(intersections)))

    r1_xy = ternary_to_cartesian(ties[0].raffinate)
    e2_xy = ternary_to_cartesian(e2)
    operating = CartesianPoint((r1_xy.x + e2_xy.x) / 2, (r1_xy.y + e2_xy.y) / 2)
    stages = module._step_stages(model, e1, target, operating)

    assert len(stages) == 2
    assert stages[-1].raffinate.a < target.a
    assert stages[-1].raffinate.a == pytest.approx(0.15)
    assert stages[-1].raffinate != target
    assert stages[-1].extract == e2
    assert stages[0].tie_line_origin is TieLineOrigin.EXPERIMENTAL
    assert stages[1].tie_line_origin is TieLineOrigin.EXTRAPOLATED
    assert stages[1].tie_line_parameter == pytest.approx(1.1)
    assert all(isinstance(stage.number, int) for stage in stages)


def test_exact_target_stops_without_adding_a_fractional_stage(solver_case, monkeypatch):
    module, model, _, target = solver_case
    extract = TernaryComposition(0.6, 0.2, 0.2)
    monkeypatch.setattr(
        model,
        "tie_line_through",
        lambda *args: ResolvedTieLine(extract, target, TieLineOrigin.EXPERIMENTAL, parameter=0.5),
    )
    stages = module._step_stages(model, extract, target, CartesianPoint(0.5, 0.0))
    assert len(stages) == 1
    assert stages[0].number == 1
    assert stages[0].raffinate == target


def test_stage_count_safeguard_is_enforced(solver_case, monkeypatch):
    module, model, _, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    tie = ResolvedTieLine(e1, TernaryComposition(0.4, 0.2, 0.4), TieLineOrigin.EXPERIMENTAL)
    monkeypatch.setattr(model, "tie_line_through", lambda *args: tie)
    xy1 = ternary_to_cartesian(tie.raffinate)
    xy2 = ternary_to_cartesian(TernaryComposition(0.2, 0.2, 0.6))
    operating = CartesianPoint((xy1.x + xy2.x) / 2, (xy1.y + xy2.y) / 2)
    next_extract = BranchIntersection(
        BinodalBranch.EXTRACT,
        TernaryComposition(0.2, 0.2, 0.6),
        0.0,
        2.0,
        TieLineOrigin.INTERPOLATED,
    )
    monkeypatch.setattr(model, "branch_intersections", lambda *args, **kwargs: (next_extract,))
    monkeypatch.setattr(module, "MAX_HUNTER_NASH_STAGES", 1)
    with pytest.raises(module.HunterNashStageLimitError):
        module._step_stages(model, e1, target, operating)


def test_stepping_rejects_progress_loss_and_missing_forward_intersection(solver_case, monkeypatch):
    module, model, _, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    same_solute = ResolvedTieLine(e1, TernaryComposition(0.6, 0.1, 0.3), TieLineOrigin.INTERPOLATED)
    monkeypatch.setattr(model, "tie_line_through", lambda *args: same_solute)
    with pytest.raises(UnreachableRaffinateTargetError, match="lost extraction progress"):
        module._step_stages(model, e1, target, CartesianPoint(0.5, 0.0))

    progressing = ResolvedTieLine(e1, TernaryComposition(0.4, 0.2, 0.4), TieLineOrigin.INTERPOLATED)
    monkeypatch.setattr(model, "tie_line_through", lambda *args: progressing)
    monkeypatch.setattr(model, "branch_intersections", lambda *args, **kwargs: ())
    with pytest.raises(UnreachableRaffinateTargetError, match="no physically forward"):
        module._step_stages(model, e1, target, CartesianPoint(0.5, 0.0))


def test_stepping_cycle_is_rejected(solver_case, monkeypatch):
    module, model, _, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    r1 = TernaryComposition(0.4, 0.2, 0.4)
    tie = ResolvedTieLine(e1, r1, TieLineOrigin.EXPERIMENTAL)
    monkeypatch.setattr(model, "tie_line_through", lambda *args: tie)
    xy = ternary_to_cartesian(e1)
    rxy = ternary_to_cartesian(r1)
    operating = CartesianPoint((xy.x + rxy.x) / 2, (xy.y + rxy.y) / 2)
    repeated = BranchIntersection(BinodalBranch.EXTRACT, e1, 0.0, 1.5, TieLineOrigin.EXPERIMENTAL)
    monkeypatch.setattr(model, "branch_intersections", lambda *args, **kwargs: (repeated,))
    with pytest.raises(UnreachableRaffinateTargetError, match="repeated"):
        module._step_stages(model, e1, target, operating)


def test_flow_reconstruction_hand_calculated_two_stage_case():
    from destilacion_playstore.features.hunter_nash.domain.hunter_nash import reconstruct_stage_flows

    feed = TernaryComposition(0.5, 0.3, 0.2)
    solvent = TernaryComposition(0.0, 0.0, 1.0)
    r1 = TernaryComposition(0.4, 0.3, 0.3)
    e1 = TernaryComposition(0.2, 0.3, 0.5)
    r2 = TernaryComposition(0.3, 0.0, 0.7)
    e2 = TernaryComposition(0.1, 0.3, 0.6)
    inputs = HunterNashInputs(100.0, feed, SolventMode.DIRECT, 100.0, solvent, 0.2)
    stages = (
        HunterNashStage(1, e1, r1),
        HunterNashStage(2, e2, r2),
    )

    solved = reconstruct_stage_flows(inputs, 100.0, stages)

    # Hand solution: E1=100, R1=100, E2=100, R2=100 for these component states.
    assert solved[0].extract_flow_kg_h == pytest.approx(100.0)
    assert solved[0].raffinate_flow_kg_h == pytest.approx(100.0)
    assert solved[1].extract_flow_kg_h == pytest.approx(100.0)
    assert solved[1].raffinate_flow_kg_h == pytest.approx(100.0)
    assert all(max(map(abs, stage.residuals_kg_h)) < 1e-7 for stage in solved)
    assert all(abs(stage.global_balance_residual_kg_h) < 1e-7 for stage in solved)


def test_flow_reconstruction_rejects_singular_and_nonphysical_stage_systems():
    from destilacion_playstore.features.hunter_nash.domain.hunter_nash import reconstruct_stage_flows

    inputs = HunterNashInputs(
        100.0,
        TernaryComposition(0.5, 0.3, 0.2),
        SolventMode.DIRECT,
        100.0,
        TernaryComposition(0.0, 0.0, 1.0),
        0.2,
    )
    degenerate = TernaryComposition(0.2, 0.3, 0.5)
    singular_stages = (HunterNashStage(1, degenerate, degenerate),)
    with pytest.raises(TernaryGeometryError, match="singular"):
        reconstruct_stage_flows(inputs, 100.0, singular_stages)

    nonphysical = (
        HunterNashStage(
            1,
            TernaryComposition(0.25, 0.25, 0.5),
            TernaryComposition(0.1, 0.2, 0.7),
        ),
        HunterNashStage(
            2,
            TernaryComposition(0.6, 0.3, 0.1),
            TernaryComposition(0.25, 0.05, 0.7),
        ),
    )
    with pytest.raises(TernaryGeometryError, match="negative phase flow"):
        reconstruct_stage_flows(inputs, 100.0, nonphysical)

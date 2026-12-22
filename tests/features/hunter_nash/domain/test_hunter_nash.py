"""Tests for integer Hunter-Nash stepping and stage-flow reconstruction."""

from dataclasses import replace
import pytest

from destilacion_playstore.core.exceptions import (
    TernaryEquilibriumError,
    TernaryGeometryError,
    TernaryValidationError,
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
    CartesianPoint,
    ComponentRole,
    ComponentKey,
    ComponentRoleMap,
    HunterNashInputs,
    HunterNashStage,
    ResolvedTieLine,
    CandidateStatus,
    MinimumSolventCandidate,
    MinimumSolventResult,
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


@pytest.mark.parametrize(
    "solute,roles,target",
    [
        (ComponentKey.B, ComponentRoleMap(ComponentKey.B, ComponentKey.A, ComponentKey.C), TernaryComposition(0.4, 0.2, 0.4)),
        (ComponentKey.C, ComponentRoleMap(ComponentKey.C, ComponentKey.A, ComponentKey.B), TernaryComposition(0.4, 0.4, 0.2)),
    ],
)
def test_target_lookup_and_progress_use_declared_solute_role(solver_case, monkeypatch, solute, roles, target):
    module, model, inputs, _ = solver_case
    model.system = replace(model.system, inputs=replace(model.system.inputs, roles=roles))
    calls = []
    monkeypatch.setattr(
        model,
        "composition_at_role_fraction",
        lambda branch, role, fraction: calls.append((branch, role, fraction)) or target,
    )
    value = target.as_tuple()[{"A": 0, "B": 1, "C": 2}[solute.value]]
    resolved = module.locate_target_raffinate(
        model,
        replace(inputs, target_raffinate_solute_fraction=value),
    )
    assert resolved == target
    assert calls == [(BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, value)]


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


def test_e1_at_mixture_point_is_not_a_physical_feed_side_construction(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    mixture = TernaryComposition(0.11428571428571428, 0.08571428571428572, 0.8)
    monkeypatch.setattr(module, "calculate_minimum_solvent", lambda *args: object())
    monkeypatch.setattr(module, "resolve_operating_solvent", lambda *args: 250.0)
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda line, branch, infinite: (
            BranchIntersection(branch, mixture, 0.0, 0.5, TieLineOrigin.INTERPOLATED),
        ),
    )
    with pytest.raises(TernaryGeometryError, match="no extract-branch intersection"):
        module._build_initial_construction(model, inputs, target)


def test_e1_multiple_physical_intersections_in_constructed_direction_are_rejected(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    first = TernaryComposition(0.10571428571428572, 0.07428571428571429, 0.82)
    second = TernaryComposition(0.08857142857142857, 0.05142857142857143, 0.86)
    monkeypatch.setattr(module, "calculate_minimum_solvent", lambda *args: object())
    monkeypatch.setattr(module, "resolve_operating_solvent", lambda *args: 250.0)
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda line, branch, infinite: (
            BranchIntersection(branch, second, 0.0, 0.2, TieLineOrigin.INTERPOLATED),
            BranchIntersection(branch, first, 0.0, 0.1, TieLineOrigin.EXPERIMENTAL),
        ),
    )
    with pytest.raises(TernaryGeometryError, match="multiple extract-branch"):
        module._build_initial_construction(model, inputs, target)


def test_e1_roots_only_in_wrong_direction_are_rejected(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    wrong_direction = TernaryComposition(0.12285714285714286, 0.09714285714285714, 0.78)
    monkeypatch.setattr(module, "calculate_minimum_solvent", lambda *args: object())
    monkeypatch.setattr(module, "resolve_operating_solvent", lambda *args: 250.0)
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda line, branch, infinite: (
            BranchIntersection(branch, wrong_direction, 0.0, 0.3, TieLineOrigin.INTERPOLATED),
        ),
    )
    with pytest.raises(TernaryGeometryError, match="no extract-branch intersection"):
        module._build_initial_construction(model, inputs, target)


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
        ResolvedTieLine(e1, TernaryComposition(0.35, 0.2, 0.45), TieLineOrigin.EXPERIMENTAL, parameter=0.5),
        ResolvedTieLine(e2, TernaryComposition(0.15, 0.2, 0.65), TieLineOrigin.EXTRAPOLATED, parameter=1.1),
    ]
    monkeypatch.setattr(model, "tie_line_through", lambda *args: ties.pop(0))
    intersections = [
        BranchIntersection(BinodalBranch.EXTRACT, e2, 0.0, 0.8, TieLineOrigin.EXTRAPOLATED),
    ]
    monkeypatch.setattr(model, "branch_intersections", lambda *args, **kwargs: tuple(intersections))

    r1_xy = ternary_to_cartesian(ties[0].raffinate)
    e2_xy = ternary_to_cartesian(e2)
    operating = CartesianPoint(
        r1_xy.x + 2.0 * (e2_xy.x - r1_xy.x),
        r1_xy.y + 2.0 * (e2_xy.y - r1_xy.y),
    )
    stages = module._step_stages(model, inputs.feed, e1, target, operating)

    assert len(stages) == 2
    assert stages[-1].raffinate.a < target.a
    assert stages[-1].raffinate.a == pytest.approx(0.15)
    assert stages[-1].raffinate != target
    assert stages[-1].extract == e2
    assert stages[0].tie_line_origin is TieLineOrigin.EXPERIMENTAL
    assert stages[0].is_final is False
    assert stages[0].operating_point == operating
    assert stages[0].next_extract == e2
    assert stages[0].operating_line_parameter == pytest.approx(0.5)
    assert stages[0].geometric_residual == pytest.approx(0.0)
    assert stages[0].equilibrium_residual == pytest.approx(0.0)
    assert stages[1].tie_line_origin is TieLineOrigin.EXTRAPOLATED
    assert stages[1].is_final is True
    assert stages[1].next_extract is None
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
    stages = module._step_stages(model, TernaryComposition(0.4, 0.3, 0.3), extract, target, CartesianPoint(0.5, 0.0))
    assert len(stages) == 1
    assert stages[0].number == 1
    assert stages[0].raffinate == target


def test_stage_count_safeguard_is_enforced(solver_case, monkeypatch):
    module, model, _, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    tie = ResolvedTieLine(e1, TernaryComposition(0.4, 0.2, 0.4), TieLineOrigin.EXPERIMENTAL, parameter=0.5)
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
        module._step_stages(model, TernaryComposition(0.5, 0.3, 0.2), e1, target, operating)


def test_stepping_rejects_missing_forward_intersection(solver_case, monkeypatch):
    module, model, _, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    same_solute = ResolvedTieLine(e1, TernaryComposition(0.6, 0.1, 0.3), TieLineOrigin.INTERPOLATED)
    monkeypatch.setattr(model, "tie_line_through", lambda *args: same_solute)
    monkeypatch.setattr(model, "branch_intersections", lambda *args, **kwargs: ())
    with pytest.raises(UnreachableRaffinateTargetError, match="no physically forward"):
        module._step_stages(model, TernaryComposition(0.5, 0.3, 0.2), e1, target, CartesianPoint(0.5, 0.0))


def test_progress_loss_after_first_stage_is_still_rejected(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    e2 = TernaryComposition(0.58, 0.22, 0.2)
    ties = iter((
        ResolvedTieLine(e1, TernaryComposition(0.45, 0.2, 0.35), TieLineOrigin.EXPERIMENTAL, parameter=0.3),
        ResolvedTieLine(e2, TernaryComposition(0.46, 0.2, 0.34), TieLineOrigin.EXPERIMENTAL, parameter=0.4),
    ))
    calls = []
    monkeypatch.setattr(model, "tie_line_through", lambda *args: calls.append(args) or next(ties))
    xy_r1 = ternary_to_cartesian(TernaryComposition(0.45, 0.2, 0.35))
    xy_e2 = ternary_to_cartesian(e2)
    operating = CartesianPoint(xy_r1.x + 2 * (xy_e2.x - xy_r1.x), xy_r1.y + 2 * (xy_e2.y - xy_r1.y))
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda *args, **kwargs: (
            BranchIntersection(BinodalBranch.EXTRACT, e2, 0.0, 0.5, TieLineOrigin.EXPERIMENTAL),
        ),
    )
    with pytest.raises(UnreachableRaffinateTargetError, match="lost extraction progress"):
        module._step_stages(model, inputs.feed, e1, target, operating)
    assert len(calls) == 2


def test_tie_line_extract_must_match_current_stage_extract(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    e1 = TernaryComposition(0.6, 0.2, 0.2)
    wrong_tie = ResolvedTieLine(
        TernaryComposition(0.55, 0.2, 0.25),
        TernaryComposition(0.3, 0.2, 0.5),
        TieLineOrigin.EXPERIMENTAL,
        parameter=0.5,
    )
    monkeypatch.setattr(model, "tie_line_through", lambda *args: wrong_tie)
    with pytest.raises(TernaryEquilibriumError, match="does not contain"):
        module._step_stages(model, inputs.feed, e1, target, CartesianPoint(0.5, 0.0))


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
        module._step_stages(model, TernaryComposition(0.5, 0.3, 0.2), e1, target, operating)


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
        HunterNashStage(
            1,
            e1,
            r1,
            TieLineOrigin.EXPERIMENTAL,
            0.2,
            is_final=False,
            next_extract=e2,
            operating_point=CartesianPoint(0.4, 0.5),
            operating_line_parameter=2.0,
            geometric_residual=0.0,
            equilibrium_residual=0.0,
        ),
        HunterNashStage(2, e2, r2, TieLineOrigin.EXPERIMENTAL, 0.8, equilibrium_residual=0.0),
    )

    solved = reconstruct_stage_flows(inputs, 100.0, stages)

    # Hand solution: E1=100, R1=100, E2=100, R2=100 for these component states.
    assert solved[0].extract_flow_kg_h == pytest.approx(100.0)
    assert solved[0].raffinate_flow_kg_h == pytest.approx(100.0)
    assert solved[1].extract_flow_kg_h == pytest.approx(100.0)
    assert solved[1].raffinate_flow_kg_h == pytest.approx(100.0)
    assert all(max(map(abs, stage.residuals_kg_h)) < 1e-7 for stage in solved)
    assert all(abs(stage.global_balance_residual_kg_h) < 1e-7 for stage in solved)


def test_part3_integer_cascade_is_reconciled_before_flow_reconstruction(part3_academic_inputs, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain import hunter_nash as solver
    from destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash import CalculateHunterNash
    from destilacion_playstore.features.hunter_nash.application.prepare_equilibrium import PrepareTernaryEquilibrium

    model = PrepareTernaryEquilibrium().execute(part3_academic_inputs)
    inputs = HunterNashInputs(
        1000.0,
        TernaryComposition(0.45, 0.0, 0.55),
        SolventMode.MINIMUM_MULTIPLE,
        1.5,
        TernaryComposition(0.0, 1.0, 0.0),
        0.10,
    )
    original_build = solver._build_initial_construction
    build_calls = 0

    def counted_build(*args, **kwargs):
        nonlocal build_calls
        build_calls += 1
        return original_build(*args, **kwargs)

    monkeypatch.setattr(solver, "_build_initial_construction", counted_build)
    result = CalculateHunterNash().execute(model, inputs)

    assert result.target_raffinate.a == pytest.approx(0.10)
    assert result.achieved_raffinate == result.stages[-1].raffinate
    assert result.achieved_raffinate != result.target_raffinate
    assert result.minimum_solvent.controlling_kg_h == pytest.approx(462.5529451168801, abs=1e-5)
    assert result.operating_solvent_kg_h == pytest.approx(
        1.5 * result.minimum_solvent.controlling_kg_h, abs=1e-8
    )
    assert result.stage_count == 4
    assert build_calls <= 65
    assert result.stages[-1].raffinate.a < result.target_raffinate.a
    assert result.stages[-2].raffinate.a > result.target_raffinate.a
    assert result.first_extract == result.stages[0].extract
    assert result.operating_point == result.stages[0].operating_point
    tolerance = 1e-7
    for stage in result.stages:
        assert max(map(abs, stage.residuals_kg_h)) < tolerance
        assert abs(stage.global_balance_residual_kg_h) < tolerance
    assert abs(result.overall_global_balance_residual_kg_h) < tolerance
    assert max(map(abs, result.overall_component_balance_residuals_kg_h)) < tolerance
    with pytest.raises(ValueError, match="at least one stage"):
        replace(result, stages=())


@pytest.mark.parametrize(
    "function, expected",
    [
        (lambda x: (x - 0.17321) ** 2, (0.17321,)),
        (lambda x: (x - 0.123) * (x - 0.127), (0.123, 0.127)),
    ],
    ids=("tangent-root", "two-roots-in-one-initial-bracket"),
)
def test_shooting_root_discovery_finds_tangencies_and_close_roots(function, expected):
    from destilacion_playstore.features.hunter_nash.domain.hunter_nash import (
        _bracketed_shooting_roots,
    )

    roots, evaluations = _bracketed_shooting_roots(function, 0.0, 1.0)

    assert roots == pytest.approx(expected, abs=1e-7)
    assert evaluations <= 256


def test_shooting_root_discovery_returns_empty_for_rootless_function():
    from destilacion_playstore.features.hunter_nash.domain.hunter_nash import (
        _bracketed_shooting_roots,
    )

    roots, evaluations = _bracketed_shooting_roots(lambda value: value * value + 1.0, 0.0, 1.0)

    assert roots == ()
    assert evaluations <= 256


def test_invalid_initial_reconciliation_does_not_fall_back_when_lower_count_has_no_solution(
    solver_case, monkeypatch
):
    module, model, inputs, target = solver_case
    initial = module._InitialConstruction(
        object(), 250.0, TernaryComposition(0.3, 0.3, 0.4),
        TernaryComposition(0.2, 0.3, 0.5), CartesianPoint(0.5, 0.0),
    )
    overstepped = TernaryComposition(0.05, 0.2, 0.75)
    crossed_penultimate = TernaryComposition(0.08, 0.2, 0.72)
    initial_stages = (
        HunterNashStage(1, initial.first_extract, crossed_penultimate, TieLineOrigin.EXPERIMENTAL, 0.2,
                        equilibrium_residual=0.0, is_final=False, next_extract=initial.first_extract,
                        operating_point=initial.operating_point, operating_line_parameter=0.5,
                        geometric_residual=0.0),
        HunterNashStage(2, initial.first_extract, overstepped, TieLineOrigin.EXPERIMENTAL, 0.3,
                        equilibrium_residual=0.0, is_final=True),
    )
    monkeypatch.setattr(module, "locate_target_raffinate", lambda *args: target)
    monkeypatch.setattr(module, "_build_initial_construction", lambda *args: initial)
    monkeypatch.setattr(model, "composition_at_role_fraction", lambda branch, role, fraction: overstepped)
    calls = []

    def cascade(model, feed, extract, candidate, operating, fixed_stage_count=None):
        calls.append(fixed_stage_count)
        if fixed_stage_count is None:
            return initial_stages
        if fixed_stage_count == 2:
            return initial_stages
        return ()

    monkeypatch.setattr(module, "_step_stages", cascade)
    root_calls = []

    def roots(residual, lower, upper):
        root_calls.append(None)
        return ((0.05,), 1) if len(root_calls) == 1 else ((), 1)

    monkeypatch.setattr(module, "_bracketed_shooting_roots", roots)
    with pytest.raises(UnreachableRaffinateTargetError, match="no lower integer-stage solution"):
        module.solve_hunter_nash(model, inputs)
    assert calls == [None, 2]


def test_shooting_global_evaluation_budget_is_controlled(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    initial = module._InitialConstruction(
        object(), 250.0, TernaryComposition(0.3, 0.3, 0.4),
        TernaryComposition(0.2, 0.3, 0.5), CartesianPoint(0.5, 0.0),
    )
    stage = HunterNashStage(
        1, initial.first_extract, TernaryComposition(0.05, 0.2, 0.75),
        TieLineOrigin.EXPERIMENTAL, 0.3, equilibrium_residual=0.0, is_final=True,
    )
    monkeypatch.setattr(module, "locate_target_raffinate", lambda *args: target)
    monkeypatch.setattr(module, "_build_initial_construction", lambda *args: initial)
    monkeypatch.setattr(module, "_step_stages", lambda *args: (stage,))
    monkeypatch.setattr(model, "composition_at_role_fraction", lambda branch, role, fraction: target)
    monkeypatch.setattr(module, "_SHOOTING_MAX_TOTAL_EVALUATIONS", 0, raising=False)

    with pytest.raises(UnreachableRaffinateTargetError, match="global shooting evaluation budget"):
        module.solve_hunter_nash(model, inputs)


def test_shooting_reports_no_physical_integer_cascade(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    initial = module._InitialConstruction(
        object(), 250.0, TernaryComposition(0.3, 0.3, 0.4),
        TernaryComposition(0.2, 0.3, 0.5), CartesianPoint(0.5, 0.0),
    )
    stage = HunterNashStage(
        1, initial.first_extract, TernaryComposition(0.05, 0.2, 0.75),
        TieLineOrigin.EXPERIMENTAL, 0.3, equilibrium_residual=0.0, is_final=True,
    )
    monkeypatch.setattr(module, "locate_target_raffinate", lambda *args: target)
    monkeypatch.setattr(module, "_build_initial_construction", lambda *args: initial)
    monkeypatch.setattr(module, "_step_stages", lambda *args: (stage,))
    monkeypatch.setattr(module, "_bracketed_shooting_roots", lambda *args: ((), 0))
    monkeypatch.setattr(module, "MAX_HUNTER_NASH_STAGES", 1)

    with pytest.raises(UnreachableRaffinateTargetError, match="No physical self-consistent integer-stage cascade"):
        module.solve_hunter_nash(model, inputs)


def test_stepping_rejects_materially_distinct_extract_intersections(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    extract = TernaryComposition(0.6, 0.2, 0.2)
    tie = ResolvedTieLine(extract, TernaryComposition(0.35, 0.2, 0.45), TieLineOrigin.EXPERIMENTAL, parameter=0.5)
    monkeypatch.setattr(model, "tie_line_through", lambda *args: tie)
    one = TernaryComposition(0.3, 0.2, 0.5)
    two = TernaryComposition(0.25, 0.2, 0.55)
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda *args, **kwargs: (
            BranchIntersection(BinodalBranch.EXTRACT, one, 0.0, 0.2, TieLineOrigin.EXPERIMENTAL),
            BranchIntersection(BinodalBranch.EXTRACT, two, 0.0, 0.4, TieLineOrigin.INTERPOLATED),
        ),
    )
    with pytest.raises(UnreachableRaffinateTargetError, match="multiple distinct extract-branch"):
        module._step_stages(model, inputs.feed, extract, target, CartesianPoint(0.5, 0.0))


def test_shooting_rejects_multiple_physical_roots(solver_case, monkeypatch):
    module, model, inputs, target = solver_case
    initial_raffinate = TernaryComposition(0.3, 0.2, 0.5)
    initial = module._InitialConstruction(
        object(), 250.0, TernaryComposition(0.3, 0.3, 0.4),
        TernaryComposition(0.2, 0.3, 0.5), CartesianPoint(0.5, 0.0),
    )
    monkeypatch.setattr(module, "locate_target_raffinate", lambda *args: target)
    monkeypatch.setattr(module, "_build_initial_construction", lambda *args: initial)
    monkeypatch.setattr(
        model,
        "composition_at_role_fraction",
        lambda branch, role, fraction: TernaryComposition(fraction, 0.2, 0.8 - fraction),
    )

    def cascade(model, feed, extract, target_raffinate, operating_point, fixed_stage_count=None):
        raffinate = initial_raffinate if fixed_stage_count is None else target_raffinate
        return (HunterNashStage(
            1, extract, raffinate, TieLineOrigin.EXPERIMENTAL, 0.5,
            equilibrium_residual=0.0, is_final=True,
        ),)

    monkeypatch.setattr(module, "_step_stages", cascade)
    with pytest.raises(UnreachableRaffinateTargetError, match="Multiple physical self-consistent cascades"):
        module.solve_hunter_nash(model, inputs)


def test_flow_reconstruction_validates_stage_sequence_and_next_extract_chain():
    from destilacion_playstore.features.hunter_nash.domain.hunter_nash import reconstruct_stage_flows

    feed = TernaryComposition(0.5, 0.3, 0.2)
    solvent = TernaryComposition(0.0, 0.0, 1.0)
    inputs = HunterNashInputs(100.0, feed, SolventMode.DIRECT, 100.0, solvent, 0.2)
    e1 = TernaryComposition(0.2, 0.3, 0.5)
    r1 = TernaryComposition(0.4, 0.3, 0.3)
    e2 = TernaryComposition(0.1, 0.3, 0.6)
    r2 = TernaryComposition(0.3, 0.0, 0.7)
    stage1 = HunterNashStage(
        1, e1, r1, TieLineOrigin.EXPERIMENTAL, 0.2,
        is_final=False, next_extract=e2, operating_point=CartesianPoint(0.4, 0.5),
        operating_line_parameter=2.0, geometric_residual=0.0, equilibrium_residual=0.0,
    )
    stage2 = HunterNashStage(2, e2, r2, TieLineOrigin.EXPERIMENTAL, 0.8, equilibrium_residual=0.0)

    with pytest.raises(TernaryValidationError, match="sequential"):
        reconstruct_stage_flows(inputs, 100.0, (stage1, replace(stage2, number=3)))
    with pytest.raises(TernaryEquilibriumError, match="next-extract audit"):
        reconstruct_stage_flows(inputs, 100.0, (replace(stage1, next_extract=r2), stage2))


def test_flow_reconstruction_rejects_a_moving_operating_point():
    from destilacion_playstore.features.hunter_nash.domain.hunter_nash import reconstruct_stage_flows

    inputs = HunterNashInputs(
        100.0,
        TernaryComposition(0.5, 0.3, 0.2),
        SolventMode.DIRECT,
        100.0,
        TernaryComposition(0.0, 0.0, 1.0),
        0.2,
    )
    extracts = (
        TernaryComposition(0.2, 0.3, 0.5),
        TernaryComposition(0.1, 0.3, 0.6),
        TernaryComposition(0.0, 0.3, 0.7),
    )
    raffinate = TernaryComposition(0.4, 0.3, 0.3)
    p1 = CartesianPoint(0.4, 0.5)
    stages = (
        HunterNashStage(
            1, extracts[0], raffinate, TieLineOrigin.EXPERIMENTAL, 0.2,
            is_final=False, next_extract=extracts[1], operating_point=p1,
            operating_line_parameter=2.0, geometric_residual=0.0, equilibrium_residual=0.0,
        ),
        HunterNashStage(
            2, extracts[1], raffinate, TieLineOrigin.INTERPOLATED, 0.5,
            is_final=False, next_extract=extracts[2], operating_point=CartesianPoint(0.41, 0.5),
            operating_line_parameter=2.0, geometric_residual=0.0, equilibrium_residual=0.0,
        ),
        HunterNashStage(3, extracts[2], raffinate, TieLineOrigin.EXPERIMENTAL, 0.8, equilibrium_residual=0.0),
    )
    with pytest.raises(TernaryGeometryError, match="must remain fixed"):
        reconstruct_stage_flows(inputs, 100.0, stages)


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
    singular_stages = (
        HunterNashStage(1, degenerate, degenerate, TieLineOrigin.EXPERIMENTAL, 0.5, equilibrium_residual=0.0),
    )
    with pytest.raises(TernaryGeometryError, match="singular"):
        reconstruct_stage_flows(inputs, 100.0, singular_stages)

    nonphysical = (
        HunterNashStage(
            1,
            TernaryComposition(0.25, 0.25, 0.5),
            TernaryComposition(0.1, 0.2, 0.7),
            TieLineOrigin.EXPERIMENTAL,
            0.2,
            is_final=False,
            next_extract=TernaryComposition(0.6, 0.3, 0.1),
            operating_point=CartesianPoint(0.3, 0.4),
            operating_line_parameter=2.0,
            geometric_residual=0.0,
            equilibrium_residual=0.0,
        ),
        HunterNashStage(
            2,
            TernaryComposition(0.6, 0.3, 0.1),
            TernaryComposition(0.25, 0.05, 0.7),
            TieLineOrigin.EXPERIMENTAL,
            0.8,
            equilibrium_residual=0.0,
        ),
    )
    with pytest.raises(TernaryGeometryError, match="negative phase flow"):
        reconstruct_stage_flows(inputs, 100.0, nonphysical)


def test_public_solve_orchestrates_target_minimum_construction_stages_and_balances(
    solver_case, monkeypatch
):
    module, model, inputs, target = solver_case
    roles = ComponentRoleMap(ComponentKey.B, ComponentKey.A, ComponentKey.C)
    model.system = replace(model.system, inputs=replace(model.system.inputs, roles=roles))
    target = TernaryComposition(0.45, 0.2, 0.35)
    operating_solvent = 250.0
    total = inputs.feed_flow_kg_h + operating_solvent
    mixture = TernaryComposition(*(
        (inputs.feed_flow_kg_h * f + operating_solvent * s) / total
        for f, s in zip(inputs.feed.as_tuple(), inputs.solvent.as_tuple(), strict=True)
    ))
    first_extract = TernaryComposition(*(
        m - 0.2 * (r - m)
        for m, r in zip(mixture.as_tuple(), target.as_tuple(), strict=True)
    ))
    target_calls = []
    monkeypatch.setattr(
        model,
        "composition_at_role_fraction",
        lambda branch, role, fraction: target_calls.append((branch, role, fraction)) or target,
    )
    monkeypatch.setattr(
        model,
        "branch_intersections",
        lambda line, branch, infinite: (
            BranchIntersection(branch, first_extract, 0.0, 0.3, TieLineOrigin.INTERPOLATED),
        ),
    )
    monkeypatch.setattr(
        model,
        "tie_line_through",
        lambda point, query: ResolvedTieLine(
            first_extract, target, TieLineOrigin.EXPERIMENTAL, parameter=0.4
        ),
    )
    minimum = MinimumSolventResult(
        (
            MinimumSolventCandidate(
                CandidateStatus.APPLICABLE,
                first_extract,
                mixture,
                50.0,
                0.0,
            ),
        ),
        50.0,
        0,
    )
    minimum_calls = []

    def audited_minimum(received_model, received_inputs, received_target):
        minimum_calls.append((received_model, received_inputs, received_target))
        return minimum

    monkeypatch.setattr(module, "calculate_minimum_solvent", audited_minimum)
    monkeypatch.setattr(module, "resolve_operating_solvent", lambda received_inputs, result: operating_solvent)

    result = module.solve_hunter_nash(model, inputs)

    assert result.system is model.system
    assert result.target_raffinate == target
    assert result.mixture == mixture
    assert result.first_extract == first_extract
    assert result.operating_solvent_kg_h == operating_solvent
    assert result.stage_count == 1
    assert result.stages[0].is_final
    assert result.stages[0].next_extract is None
    assert result.stages[0].operating_point is None
    assert result.stages[0].equilibrium_residual == pytest.approx(0.0)
    assert minimum_calls == [(model, inputs, target)]
    assert target_calls == [(BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.2)]
    assert abs(result.overall_global_balance_residual_kg_h) < 1e-7
    assert max(map(abs, result.overall_component_balance_residuals_kg_h)) < 1e-7


@pytest.mark.parametrize("missing_flow", ["extract_flow_kg_h", "raffinate_flow_kg_h"])
def test_public_solver_reports_missing_reconstructed_boundary_flow(solver_case, monkeypatch, missing_flow):
    module, model, inputs, target = solver_case
    mixture = TernaryComposition(0.3, 0.3, 0.4)
    extract = TernaryComposition(0.2, 0.3, 0.5)
    raffinate = TernaryComposition(0.4, 0.3, 0.3)
    initial = module._InitialConstruction(
        minimum_solvent=object(),
        operating_solvent_kg_h=250.0,
        mixture=mixture,
        first_extract=extract,
        operating_point=CartesianPoint(0.5, 0.0),
    )
    stage = HunterNashStage(
        1,
        extract,
        target,
        TieLineOrigin.EXPERIMENTAL,
        0.5,
        equilibrium_residual=0.0,
        extract_flow_kg_h=100.0,
        raffinate_flow_kg_h=100.0,
    )
    monkeypatch.setattr(module, "locate_target_raffinate", lambda *args: target)
    monkeypatch.setattr(module, "_build_initial_construction", lambda *args: initial)
    monkeypatch.setattr(module, "_step_stages", lambda *args: (stage,))
    monkeypatch.setattr(
        module,
        "reconstruct_stage_flows",
        lambda *args: (replace(stage, **{missing_flow: None}),),
    )
    with pytest.raises(TernaryGeometryError, match="missing reconstructed boundary flow"):
        module.solve_hunter_nash(model, inputs)

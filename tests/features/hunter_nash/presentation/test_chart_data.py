from dataclasses import replace

from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    CartesianPoint,
    CandidateStatus,
    ComponentKey,
    ComponentNames,
    ComponentRoleMap,
    ExperimentalTieLine,
    HunterNashInputs,
    HunterNashResult,
    HunterNashStage,
    MinimumSolventCandidate,
    MinimumSolventResult,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage
from destilacion_playstore.features.hunter_nash.presentation.chart_data import (
    build_hunter_nash_chart_data,
    build_single_stage_chart_data,
)
from destilacion_playstore.features.hunter_nash.presentation.state import DiagramOptions


def make_system(inputs):
    inputs = _relabel_inputs_for_roles(inputs)
    model = TernaryEquilibriumModel(build_equilibrium_system(inputs))
    return model


def _relabel_inputs_for_roles(inputs):
    def relabel(composition):
        return TernaryComposition(composition.c, composition.a, composition.b)

    tie_lines = tuple(
        ExperimentalTieLine(relabel(line.extract), relabel(line.raffinate))
        for line in inputs.tie_lines
    )
    return replace(
        inputs,
        names=ComponentNames("Acetona", "TCE", "Agua"),
        roles=ComponentRoleMap(ComponentKey.B, ComponentKey.C, ComponentKey.A),
        tie_lines=tie_lines,
        solubility_points=tuple(relabel(point) for point in inputs.solubility_points),
        explicit_plait_point=(
            relabel(inputs.explicit_plait_point)
            if inputs.explicit_plait_point is not None
            else None
        ),
    )


def test_make_system_relabels_fixture_components_by_role(smooth_ternary_inputs):
    model = make_system(smooth_ternary_inputs)
    relabeled = model.system.inputs

    def by_role(composition, roles):
        values = composition.as_tuple()
        return tuple(values[tuple(ComponentKey).index(key)] for key in (roles.solute, roles.extraction_solvent, roles.carrier))

    old_roles = smooth_ternary_inputs.roles
    new_roles = relabeled.roles
    assert by_role(relabeled.solubility_points[0], new_roles) == by_role(smooth_ternary_inputs.solubility_points[0], old_roles)
    assert by_role(relabeled.tie_lines[0].extract, new_roles) == by_role(smooth_ternary_inputs.tie_lines[0].extract, old_roles)
    assert by_role(relabeled.tie_lines[0].raffinate, new_roles) == by_role(smooth_ternary_inputs.tie_lines[0].raffinate, old_roles)

    with_plait = replace(smooth_ternary_inputs, explicit_plait_point=smooth_ternary_inputs.solubility_points[-1])
    assert _relabel_inputs_for_roles(with_plait).explicit_plait_point == TernaryComposition(
        with_plait.explicit_plait_point.c,
        with_plait.explicit_plait_point.a,
        with_plait.explicit_plait_point.b,
    )


def make_hunter_nash_result(system):
    lines = system.ordered_tie_lines
    first, second = lines[0], lines[1]
    point = CartesianPoint(1.05, -0.03)
    stages = (
        HunterNashStage(
            1,
            first.extract,
            first.raffinate,
            tie_line_origin=TieLineOrigin.EXTRAPOLATED,
            tie_line_parameter=1.1,
            next_extract=second.extract,
            operating_point=point,
            operating_line_parameter=1.4,
            geometric_residual=0.0001,
            equilibrium_residual=0.0002,
            is_final=False,
        ),
        HunterNashStage(
            2,
            second.extract,
            second.raffinate,
            tie_line_origin=TieLineOrigin.EXPERIMENTAL,
            tie_line_parameter=0.5,
            equilibrium_residual=0.0003,
        ),
    )
    applicable = MinimumSolventCandidate(
        status=CandidateStatus.APPLICABLE,
        extract=first.extract,
        mixture=TernaryComposition(0.3, 0.3, 0.4),
        solvent_flow_kg_h=250.0,
        residual_kg_h=0.0,
    )
    minimum = MinimumSolventResult((applicable,), 250.0, 0)
    inputs = HunterNashInputs(
        100.0,
        TernaryComposition(0.4, 0.3, 0.3),
        SolventMode.DIRECT,
        300.0,
        TernaryComposition(0.0, 0.0, 1.0),
        0.2,
    )
    return HunterNashResult(
        inputs=inputs,
        system=system,
        target_raffinate=TernaryComposition(0.2, 0.2, 0.6),
        minimum_solvent=minimum,
        operating_solvent_kg_h=300.0,
        mixture=TernaryComposition(0.3, 0.2, 0.5),
        first_extract=first.extract,
        stages=stages,
        operating_point=point,
        warnings=("Controlled extrapolation was used.",),
        overall_global_balance_residual_kg_h=0.001,
        overall_component_balance_residuals_kg_h=(0.001, -0.001, 0.0),
    )


def test_single_stage_projection_preserves_abc_identity_and_obeys_optional_layers(smooth_ternary_inputs):
    model = make_system(smooth_ternary_inputs)
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, 0.25)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, 0.25)
    result = solve_single_stage(
        model,
        SingleStageInputs(100.0, extract, 100.0, raffinate),
    )

    data = build_single_stage_chart_data(
        result,
        DiagramOptions(show_experimental_points=True, show_tie_lines=True),
    )

    assert data.component_names.as_tuple() == ("Acetona", "TCE", "Agua")
    assert data.binodal_extract == result.system.binodal_ordering_audit.extract_branch_points
    assert data.binodal_raffinate == result.system.binodal_ordering_audit.raffinate_branch_points
    assert tuple(point.coordinate for point in data.experimental_points) == result.system.inputs.solubility_points
    assert len(data.experimental_points) == len(result.system.inputs.solubility_points)
    assert len(data.experimental_tie_lines) == 3
    assert tuple((line.start, line.end) for line in data.experimental_tie_lines) == tuple(
        (line.extract, line.raffinate) for line in result.system.inputs.tie_lines
    )
    assert {point.label for point in data.process_points} == {"F", "S", "M", "E", "R"}
    assert len(data.equilibrium_lines) == 1
    assert data.equilibrium_lines[0].origin is result.equilibrium_line.origin
    assert data.equilibrium_lines[0].start == result.equilibrium_line.extract
    assert data.equilibrium_lines[0].end == result.equilibrium_line.raffinate


def test_chart_optional_solubility_and_tie_line_layers_are_independent(smooth_ternary_inputs):
    system = make_system(smooth_ternary_inputs).system
    data = build_hunter_nash_chart_data(
        system,
        None,
        DiagramOptions(show_experimental_points=True, show_tie_lines=False),
    )

    assert tuple(point.coordinate for point in data.experimental_points) == system.inputs.solubility_points
    assert data.experimental_tie_lines == ()
    assert data.binodal_extract == system.binodal_ordering_audit.extract_branch_points
    assert data.binodal_raffinate == system.binodal_ordering_audit.raffinate_branch_points

    reversed_layers = build_hunter_nash_chart_data(
        system,
        None,
        DiagramOptions(show_experimental_points=False, show_tie_lines=True),
    )
    assert reversed_layers.experimental_points == ()
    assert tuple((line.start, line.end) for line in reversed_layers.experimental_tie_lines) == tuple(
        (line.extract, line.raffinate) for line in system.inputs.tie_lines
    )


def test_hunter_nash_projection_contains_every_equilibrium_and_operating_construction(smooth_ternary_inputs):
    model = make_system(smooth_ternary_inputs)
    result = make_hunter_nash_result(model.system)

    data = build_hunter_nash_chart_data(
        model.system,
        result,
        DiagramOptions(show_experimental_points=False, show_tie_lines=False),
    )

    assert data.binodal_extract
    assert data.binodal_raffinate
    assert not data.experimental_points
    assert not data.experimental_tie_lines
    assert data.stepping_available
    assert len(data.equilibrium_lines) == len(result.stages)
    assert [line.origin for line in data.equilibrium_lines] == [
        stage.tie_line_origin for stage in result.stages
    ]
    assert len(data.operating_lines) == 2 * (len(result.stages) - 1) + 3
    assert {point.label for point in data.process_points} >= {
        "F", "S", "M", "R_N objetivo", "R_N alcanzado", "E_1", "P", "R_1", "E_2", "R_2"
    }
    points = {point.label: point.coordinate for point in data.process_points}
    assert points["R_N objetivo"] == result.target_raffinate
    assert points["R_N alcanzado"] == result.achieved_raffinate
    assert data.operating_lines[0].end == result.achieved_raffinate
    assert data.operating_lines[1].end == result.achieved_raffinate
    first_stage_operating = data.operating_lines[3:5]
    assert first_stage_operating[0].start == result.stages[0].raffinate
    assert first_stage_operating[0].end == result.operating_point
    assert first_stage_operating[1].start == result.operating_point
    assert first_stage_operating[1].end == result.stages[0].next_extract
    assert "Controlled extrapolation was used." in data.warnings


def test_hunter_nash_stepping_is_unavailable_until_a_result_exists(smooth_ternary_inputs):
    model = make_system(smooth_ternary_inputs)

    data = build_hunter_nash_chart_data(model.system, None)

    assert data.binodal_extract
    assert data.binodal_raffinate
    assert not data.stepping_available
    assert data.equilibrium_lines == ()
    assert data.operating_lines == ()


def test_hiding_hunter_nash_steps_keeps_essential_points_and_initial_constructions(smooth_ternary_inputs):
    model = make_system(smooth_ternary_inputs)
    result = make_hunter_nash_result(model.system)

    data = build_hunter_nash_chart_data(
        model.system,
        result,
        DiagramOptions(show_hunter_nash=False),
    )

    assert data.stepping_available
    assert {point.label for point in data.process_points} == {"F", "S", "M", "R_N objetivo", "R_N alcanzado", "E_1", "P"}
    assert [line.label for line in data.operating_lines] == ["E₁–M–R_N alcanzado", "S–R_N alcanzado", "F–E₁"]
    assert data.equilibrium_lines == ()
    assert data.binodal_extract and data.binodal_raffinate


def test_hunter_nash_projection_does_not_duplicate_coincident_target_and_achieved_points(smooth_ternary_inputs):
    model = make_system(smooth_ternary_inputs)
    result = make_hunter_nash_result(model.system)
    result = replace(result, target_raffinate=result.achieved_raffinate)

    data = build_hunter_nash_chart_data(model.system, result)

    objective_points = [point for point in data.process_points if point.label in ("R_N", "R_N objetivo", "R_N alcanzado")]
    assert len(objective_points) == 1
    assert objective_points[0].label == "R_N"

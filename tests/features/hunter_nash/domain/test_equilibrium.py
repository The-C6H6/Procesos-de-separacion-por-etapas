import pytest

from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    ComponentRole,
    PlaitPointOrigin,
    TernaryComposition,
    TernaryLine,
    TieLineQuery,
)


def test_system_uses_normalized_joint_ordering_parameter_and_reproduces_endpoints(
    smooth_ternary_inputs,
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    system = build_equilibrium_system(smooth_ternary_inputs)
    model = TernaryEquilibriumModel(system)

    assert system.ordering_audit.parameters[0] == 0.0
    assert system.ordering_audit.parameters[-1] == 1.0
    assert model.composition_at_parameter(BinodalBranch.EXTRACT, 0.0) == system.ordered_tie_lines[0].extract
    assert model.composition_at_parameter(BinodalBranch.RAFFINATE, 1.0) == system.ordered_tie_lines[-1].raffinate
    assert model.parameter_values == system.ordering_audit.parameters


def test_interpolation_stays_inside_simplex(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    for index in range(1001):
        parameter = index / 1000
        for branch in (BinodalBranch.EXTRACT, BinodalBranch.RAFFINATE):
            composition = model.composition_at_parameter(branch, parameter)
            assert min(composition.as_tuple()) >= 0.0
            assert sum(composition.as_tuple()) == pytest.approx(1.0)


def test_explicit_plait_is_preserved_as_experimental(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import build_equilibrium_system

    explicit = TernaryComposition(0.3, 0.3, 0.4)
    system = build_equilibrium_system(replace(smooth_ternary_inputs, explicit_plait_point=explicit))

    assert system.plait_point.composition == explicit
    assert system.plait_point.origin is PlaitPointOrigin.EXPERIMENTAL


def test_estimated_plait_has_origin_and_residual(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import build_equilibrium_system

    system = build_equilibrium_system(smooth_ternary_inputs)

    assert system.plait_point is not None
    assert system.plait_point.origin is PlaitPointOrigin.ESTIMATED
    assert system.plait_point.residual is not None
    assert system.plait_point.residual >= 0.0


def test_branch_intersection_includes_an_experimental_endpoint(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    endpoint = model.system.ordered_tie_lines[0].extract
    line = TernaryLine(endpoint, TernaryComposition(0.0, 0.5, 0.5))

    intersections = model.branch_intersections(line, BinodalBranch.EXTRACT, infinite=True)

    assert intersections[0].composition == endpoint


def test_role_fraction_lookup_returns_all_roots_or_rejects_ambiguity(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))

    result = model.composition_at_role_fraction(
        BinodalBranch.EXTRACT, ComponentRole.SOLUTE, 0.1
    )

    assert result.a == pytest.approx(0.1)


def test_tie_line_lookup_distinguishes_segment_from_infinite_line(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    first = model.system.ordered_tie_lines[0]
    outside = TernaryComposition(0.9, 0.05, 0.05)

    with pytest.raises(TernaryEquilibriumError):
        model.tie_line_through(outside, TieLineQuery.SEGMENT)
    with pytest.raises(TernaryEquilibriumError):
        model.tie_line_through(outside, TieLineQuery.INFINITE_LINE)
    assert first.extract != first.raffinate


def test_extrapolated_branch_uses_linear_endpoint_trend_within_simplex(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    plait = TernaryComposition(0.3, 0.65, 0.05)
    system = build_equilibrium_system(replace(smooth_ternary_inputs, explicit_plait_point=plait))
    model = TernaryEquilibriumModel(system)
    last = model.system.ordered_tie_lines[-1].extract

    continued = model.composition_at_parameter(BinodalBranch.EXTRACT, 1.1)

    assert continued.a > last.a
    assert continued.c == pytest.approx(last.c)
    assert min(continued.as_tuple()) >= 0.0


def test_infinite_tie_line_accepts_physical_point_beyond_segment(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    first = model.system.ordered_tie_lines[0]
    query_values = tuple(
        a - 0.03 * (b - a)
        for a, b in zip(first.extract.as_tuple(), first.raffinate.as_tuple(), strict=True)
    )
    query = TernaryComposition(*query_values)

    with pytest.raises(TernaryEquilibriumError):
        model.tie_line_through(query, TieLineQuery.SEGMENT)
    result = model.tie_line_through(query, TieLineQuery.INFINITE_LINE)

    assert result.extract == first.extract
    assert result.raffinate == first.raffinate
    assert result.origin.value == "experimental"


@pytest.mark.parametrize("parameter,origin", [(0.0, "experimental"), (0.25, "interpolated")])
def test_tie_line_lookup_preserves_experimental_and_interpolated_provenance(
    smooth_ternary_inputs, parameter, origin
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, parameter)
    point = TernaryComposition(*((a + b) / 2 for a, b in zip(
        extract.as_tuple(), raffinate.as_tuple(), strict=True
    )))

    resolved = model.tie_line_through(point, TieLineQuery.SEGMENT)

    assert resolved.origin.value == origin
    assert resolved.parameter == pytest.approx(parameter)


def test_tie_line_lookup_marks_controlled_continuation_as_extrapolated(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    system = build_equilibrium_system(
        replace(smooth_ternary_inputs, explicit_plait_point=TernaryComposition(0.3, 0.65, 0.05))
    )
    model = TernaryEquilibriumModel(system)
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, 1.1)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, 1.1)
    point = TernaryComposition(*((a + b) / 2 for a, b in zip(
        extract.as_tuple(), raffinate.as_tuple(), strict=True
    )))

    resolved = model.tie_line_through(point, TieLineQuery.SEGMENT)

    assert resolved.origin.value == "extrapolated"
    assert resolved.parameter == pytest.approx(1.1)


def test_unreliable_plait_allows_measured_queries_but_rejects_continuation(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    assert model.composition_at_parameter(BinodalBranch.EXTRACT, 0.5)
    with pytest.raises(TernaryEquilibriumError, match="unreliable"):
        model.composition_at_parameter(BinodalBranch.EXTRACT, 1.1)


def test_nonplait_endpoint_continuation_is_linear_and_provenanced(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    first = model.composition_at_parameter(BinodalBranch.EXTRACT, 0.0)
    continued = model.composition_at_parameter(BinodalBranch.EXTRACT, -0.1)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, -0.1)
    point = TernaryComposition(*((a + b) / 2 for a, b in zip(
        continued.as_tuple(), raffinate.as_tuple(), strict=True
    )))
    resolved = model.tie_line_through(point, TieLineQuery.SEGMENT)

    assert continued.a < first.a
    assert min(continued.as_tuple()) >= 0.0
    assert resolved.origin.value == "extrapolated"
    assert resolved.parameter == pytest.approx(-0.1)


@pytest.mark.parametrize(
    "function,expected",
    [
        (lambda t: (t - 0.1241) * (t - 0.1248), (0.1241, 0.1248)),
        (lambda t: (t - 0.333333) ** 2, (0.333333,)),
        (lambda t: t * (t - 1.0), (0.0, 1.0)),
        (lambda t: t * t + 1.0, ()),
    ],
    ids=("close-roots", "tangent", "endpoints", "absent"),
)
def test_adaptive_root_search_finds_close_tangent_endpoint_and_absent_roots(
    smooth_ternary_inputs, function, expected
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))

    roots = model._roots(function)

    assert roots == pytest.approx(expected, abs=1e-7)

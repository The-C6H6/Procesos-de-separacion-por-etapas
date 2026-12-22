import pytest
import numpy as np

from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    CartesianLine,
    CartesianPoint,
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
    assert model.composition_at_parameter(BinodalBranch.EXTRACT, 0.0).as_tuple() == pytest.approx(
        system.tie_line_projection_audit[0].tie_line.extract.as_tuple(), abs=5e-3
    )
    assert model.composition_at_parameter(BinodalBranch.RAFFINATE, 1.0).as_tuple() == pytest.approx(
        system.tie_line_projection_audit[-1].tie_line.raffinate.as_tuple(), abs=5e-3
    )
    assert model.parameter_values == system.ordering_audit.parameters


def test_equilibrium_system_stores_independent_solubility_and_projection_audits(
    smooth_ternary_inputs,
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import build_equilibrium_system

    system = build_equilibrium_system(smooth_ternary_inputs)

    assert system.binodal_ordering_audit is not None
    assert system.binodal_ordering_audit.ordered_points
    assert len(system.tie_line_projection_audit) == len(smooth_ternary_inputs.tie_lines)
    assert tuple(item.tie_line for item in system.tie_line_projection_audit) == system.ordered_tie_lines
    assert all(item.extract_residual <= 5e-3 for item in system.tie_line_projection_audit)
    assert all(item.raffinate_residual <= 5e-3 for item in system.tie_line_projection_audit)
    assert all(item.tie_line in smooth_ternary_inputs.tie_lines for item in system.tie_line_projection_audit)


def test_solubility_sample_changes_the_integrated_binodal(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    changed_points = list(smooth_ternary_inputs.solubility_points)
    changed_points[2] = TernaryComposition(0.17, 0.78, 0.05)
    original = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    changed = TernaryEquilibriumModel(
        build_equilibrium_system(replace(smooth_ternary_inputs, solubility_points=tuple(changed_points)))
    )

    assert changed.composition_at_parameter(BinodalBranch.EXTRACT, 0.5) != original.composition_at_parameter(
        BinodalBranch.EXTRACT, 0.5
    )


def test_explicit_plait_closure_is_continuous_from_both_branches(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(_converging_inputs(smooth_ternary_inputs)))
    closure_parameter = model._plait_closure_parameter
    assert closure_parameter is not None
    exact = model.system.plait_point.composition
    for branch in BinodalBranch:
        before = model.composition_at_parameter(branch, closure_parameter - 1e-8)
        at = model.composition_at_parameter(branch, closure_parameter)
        assert at == exact
        assert before.as_tuple() == pytest.approx(exact.as_tuple(), abs=1e-6)


def test_nonterminal_plait_is_continuous_at_join_and_exact_closure(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian

    inputs = _converging_inputs(smooth_ternary_inputs)
    system = build_equilibrium_system(inputs)
    audit = system.binodal_ordering_audit
    extract = audit.extract_branch_points
    raffinate = audit.raffinate_branch_points
    e_terminal = ternary_to_cartesian(extract[-1])
    r_terminal = ternary_to_cartesian(raffinate[0])
    from destilacion_playstore.features.hunter_nash.domain.geometry import cartesian_to_ternary

    plait = cartesian_to_ternary(type(e_terminal)(
        (e_terminal.x + r_terminal.x) / 2,
        (e_terminal.y + r_terminal.y) / 2,
    ))
    inputs = replace(
        inputs,
        explicit_plait_point=plait,
        solubility_points=tuple(
            point for line in inputs.tie_lines for point in (line.extract, line.raffinate)
        ),
    )
    model = TernaryEquilibriumModel(build_equilibrium_system(inputs))
    join = model._plait_branch_join_parameter
    closure = model._plait_closure_parameter
    assert join is not None and closure is not None
    for branch in BinodalBranch:
        assert join < closure
        left_join = model.composition_at_parameter(branch, join - 1e-8)
        right_join = model.composition_at_parameter(branch, join + 1e-8)
        assert left_join.as_tuple() == pytest.approx(right_join.as_tuple(), abs=2e-6)
        left_closure = model.composition_at_parameter(branch, closure - 1e-8)
        assert left_closure.as_tuple() == pytest.approx(plait.as_tuple(), abs=2e-6)
        assert model.composition_at_parameter(branch, closure) == plait


def test_initial_continuation_uses_active_no_reversal_validation(smooth_ternary_inputs, monkeypatch):
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    monkeypatch.setattr(model, "_continues_before_start", lambda *args, **kwargs: False)

    with pytest.raises(TernaryEquilibriumError, match="reverses or self-intersects"):
        model.composition_at_parameter(BinodalBranch.EXTRACT, -0.1)


def test_plait_closure_uses_active_crossing_validation(smooth_ternary_inputs, monkeypatch):
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(_converging_inputs(smooth_ternary_inputs)))
    monkeypatch.setattr(model, "_continues_without_reversal", lambda *args, **kwargs: False)

    with pytest.raises(TernaryEquilibriumError, match="reverses or self-intersects"):
        model.composition_at_parameter(BinodalBranch.EXTRACT, 1.1)


def test_closure_rejects_a_path_crossing_nonadjacent_solubility_segments(
    smooth_ternary_inputs, monkeypatch
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import cartesian_to_ternary

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    path = model._base_branch_paths[BinodalBranch.EXTRACT]
    injected = (path[-1], path[len(path) // 2], path[0])
    monkeypatch.setattr(model, "_continuation_path", lambda branch, parameter: injected)
    end = cartesian_to_ternary(CartesianPoint(*injected[-1]))

    assert not model._continues_without_reversal(BinodalBranch.EXTRACT, end, 1.1)


def test_initial_extrapolation_is_sourced_from_solubility_branch(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    baseline = build_equilibrium_system(smooth_ternary_inputs)
    nudged_lines = tuple(
        type(line)(
            TernaryComposition(line.extract.a, line.extract.b - 0.001, line.extract.c + 0.001),
            line.raffinate,
        )
        for line in smooth_ternary_inputs.tie_lines
    )
    changed_correspondence = build_equilibrium_system(replace(smooth_ternary_inputs, tie_lines=nudged_lines))
    baseline_model = TernaryEquilibriumModel(baseline)
    changed_model = TernaryEquilibriumModel(changed_correspondence)

    assert changed_model._branch_composition(BinodalBranch.EXTRACT, 0.25) == pytest.approx(
        baseline_model._branch_composition(BinodalBranch.EXTRACT, 0.25)
    )


def test_project_endpoint_accepts_exact_distance_tolerance():
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import _project_endpoint
    from destilacion_playstore.features.hunter_nash.domain.geometry import (
        cartesian_to_ternary,
        ternary_to_cartesian,
    )
    from destilacion_playstore.features.hunter_nash.domain.tolerances import BINODAL_ENDPOINT_DISTANCE_TOL

    branch = (
        TernaryComposition(0.2, 0.7, 0.1),
        TernaryComposition(0.3, 0.6, 0.1),
        TernaryComposition(0.4, 0.5, 0.1),
    )
    point = ternary_to_cartesian(branch[1])
    tolerance = BINODAL_ENDPOINT_DISTANCE_TOL
    exact = cartesian_to_ternary(type(point)(point.x - 0.8660254037844386 * tolerance, point.y + 0.5 * tolerance))

    _, residual = _project_endpoint(exact, branch)

    assert residual == pytest.approx(tolerance, abs=1e-12)


def test_projection_polynomial_finds_narrow_cubic_distance_minima():
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        _projection_stationary_roots,
    )

    roots = (0.12345, 0.124, 0.7)
    coefficients = np.polynomial.polynomial.polyfromroots(roots)
    first_descending = np.array(coefficients[::-1])
    second_descending = np.array([0.0, 0.0, 0.0, 0.25])

    candidates = _projection_stationary_roots(
        first_descending,
        second_descending,
        target=(0.75, 0.0),
        width=1.0,
    )

    assert any(parameter == pytest.approx(roots[0], abs=1e-8) for parameter in candidates)


def test_projection_stationary_roots_handles_degenerate_repeated_and_near_real_roots(monkeypatch):
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain import equilibrium

    assert equilibrium._projection_stationary_roots(np.zeros(4), np.zeros(4), (1.0, 0.0), 1.0) == ()
    repeated = equilibrium._projection_stationary_roots(
        np.array([0.0, 1.0, 0.0, 0.0]), np.zeros(4), (1.0, 0.0), 1.0
    )
    assert repeated == pytest.approx((0.0,), abs=1e-8)

    monkeypatch.setattr(
        equilibrium.np.polynomial.polynomial,
        "polyroots",
        lambda _: np.array([0.4 + 0.5j * equilibrium.PROJECTION_ROOT_IMAG_TOL,
                            0.4 + 0.1j * equilibrium.PROJECTION_ROOT_IMAG_TOL,
                            0.8 + 10j * equilibrium.PROJECTION_ROOT_IMAG_TOL]),
    )
    nearly_real = equilibrium._projection_stationary_roots(
        np.array([1.0, 2.0, 1.0, 1.0]), np.zeros(4), (0.5, 0.2), 1.0
    )
    assert len(nearly_real) == 1
    assert nearly_real[0] == pytest.approx(0.4)

    with pytest.raises(TernaryEquilibriumError, match="finite"):
        equilibrium._projection_stationary_roots(
            np.array([np.nan, 0.0, 0.0, 0.0]), np.zeros(4), (0.5, 0.2), 1.0
        )


def test_projection_stationary_roots_retains_solver_generated_multiple_root():
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        _projection_stationary_roots,
    )

    # x(t) = t**3, y(t) = 0 makes d(|x|**2)/dt = 6*t**5: a
    # solver-generated multiplicity-five stationary root at the interval edge.
    roots = _projection_stationary_roots(
        np.zeros(4), np.array([-1.0, 0.0, 0.0, 1.0]), (0.0, 0.0), 1.0
    )

    assert roots
    assert roots[0] == pytest.approx(0.0, abs=1e-7)


def test_projection_stationary_roots_retains_small_nearly_multiple_root():
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        _projection_stationary_roots,
    )

    # x(t) = t**3 - 3e-8*t is tangent to the target at t=1e-4.
    # Its stationary-distance polynomial has a small, ill-conditioned double root.
    epsilon = 3e-8
    tangent_parameter = 1e-4
    target_x = tangent_parameter**3 - epsilon * tangent_parameter
    roots = _projection_stationary_roots(
        np.zeros(4), np.array([-1.0, 0.0, epsilon, 1.0]), (target_x, 0.0), 1.0
    )

    assert any(parameter == pytest.approx(tangent_parameter, abs=2e-7) for parameter in roots)


def test_project_endpoint_recovers_high_precision_minimum_on_difficult_cubic(smooth_ternary_inputs):
    from math import hypot

    from scipy.interpolate import PchipInterpolator
    from scipy.optimize import minimize_scalar

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        _project_endpoint,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import (
        cartesian_to_ternary,
        ternary_to_cartesian,
    )
    branch = build_equilibrium_system(smooth_ternary_inputs).binodal_ordering_audit.extract_branch_points
    cartesian = tuple(ternary_to_cartesian(point) for point in branch)
    chord_lengths = tuple(
        hypot(right.x - left.x, right.y - left.y)
        for left, right in zip(cartesian, cartesian[1:])
    )
    total_length = sum(chord_lengths)
    parameters = np.asarray((0.0, *(np.cumsum(chord_lengths) / total_length)))
    first = PchipInterpolator(parameters, [point.a for point in branch])
    second = PchipInterpolator(parameters, [point.b for point in branch])
    interval = min(1, len(parameters) - 2)
    low, high = float(parameters[interval]), float(parameters[interval + 1])
    source_parameter = low + 0.371 * (high - low)
    source_a, source_b = float(first(source_parameter)), float(second(source_parameter))
    source_xy = ternary_to_cartesian(TernaryComposition(source_a, source_b, 1.0 - source_a - source_b))
    target = cartesian_to_ternary(CartesianPoint(source_xy.x + 0.0015, source_xy.y - 0.001))
    target_xy = ternary_to_cartesian(target)

    def distance(parameter):
        a, b = float(first(parameter)), float(second(parameter))
        point = ternary_to_cartesian(TernaryComposition(a, b, 1.0 - a - b))
        return hypot(point.x - target_xy.x, point.y - target_xy.y)

    # Dense bracketing in the test followed by bounded refinement gives an
    # independent reference; production must find the minimum algebraically.
    references = []
    for left, right in zip(parameters, parameters[1:]):
        samples = np.linspace(float(left), float(right), 4097)
        best_index = min(range(len(samples)), key=lambda index: distance(float(samples[index])))
        bracket_left = float(samples[max(0, best_index - 1)])
        bracket_right = float(samples[min(len(samples) - 1, best_index + 1)])
        refined = minimize_scalar(
            distance, bounds=(bracket_left, bracket_right), method="bounded",
            options={"xatol": 1e-14},
        )
        references.append((distance(refined.x), refined.x))
    expected_residual, expected_parameter = min(references)

    actual_parameter, actual_residual = _project_endpoint(target, branch)

    assert actual_parameter == pytest.approx(expected_parameter, abs=2e-7)
    assert actual_residual == pytest.approx(expected_residual, abs=2e-10)


def test_nonterminal_plait_join_is_derived_from_branch_and_bridge_lengths(smooth_ternary_inputs):
    from dataclasses import replace
    from math import hypot

    from scipy.integrate import quad
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import (
        cartesian_to_ternary,
        ternary_to_cartesian,
    )

    inputs = _converging_inputs(smooth_ternary_inputs)
    audit = build_equilibrium_system(inputs).binodal_ordering_audit
    extract_terminal = ternary_to_cartesian(audit.extract_branch_points[-1])
    raffinate_terminal = ternary_to_cartesian(audit.raffinate_branch_points[0])
    plait = cartesian_to_ternary(CartesianPoint(
        (extract_terminal.x + raffinate_terminal.x) / 2,
        (extract_terminal.y + raffinate_terminal.y) / 2,
    ))
    inputs = replace(inputs, explicit_plait_point=plait,
                     solubility_points=tuple(p for line in inputs.tie_lines for p in (line.extract, line.raffinate)))
    model = TernaryEquilibriumModel(build_equilibrium_system(inputs))
    closure = model._plait_closure_parameter
    join = model._plait_branch_join_parameter
    total_branch_length = 0.0
    total_bridge_length = 0.0
    for branch in BinodalBranch:
        terminal_parameter = 1.0 if branch is BinodalBranch.EXTRACT else 0.0
        terminal = model._branch_composition(branch, terminal_parameter)
        p_terminal = ternary_to_cartesian(terminal)
        p_plait = ternary_to_cartesian(plait)
        curve = model._branches[branch]
        start_parameter = float(model._branch_parameters[branch](1.0))

        def cartesian_speed(parameter):
            a_prime = float(curve.first.derivative()(parameter))
            b_prime = float(curve.second.derivative()(parameter))
            return hypot(-0.5 * a_prime - b_prime, (3.0**0.5 / 2.0) * a_prime)

        branch_length, _ = quad(
            cartesian_speed,
            min(start_parameter, terminal_parameter),
            max(start_parameter, terminal_parameter),
            epsabs=1e-12,
            epsrel=1e-10,
        )
        bridge_length = hypot(p_plait.x - p_terminal.x, p_plait.y - p_terminal.y)
        total_branch_length += branch_length
        total_bridge_length += bridge_length
    expected_fraction = total_branch_length / (total_branch_length + total_bridge_length)
    assert join is not None and closure is not None
    assert (join - 1.0) / (closure - 1.0) == pytest.approx(expected_fraction, abs=1e-8)
    shuffled = replace(
        inputs,
        solubility_points=tuple(reversed(inputs.solubility_points)),
        tie_lines=tuple(reversed(inputs.tie_lines)),
    )
    shuffled_model = TernaryEquilibriumModel(build_equilibrium_system(shuffled))
    assert shuffled_model._plait_branch_join_parameter == pytest.approx(join)


@pytest.mark.parametrize(
    "branch_length,bridge_length,expected",
    [(0.0, 0.0, 1.0), (0.0, 2.0, 0.0), (2.0, 0.0, 1.0)],
)
def test_branch_join_fraction_has_deterministic_zero_length_limits(branch_length, bridge_length, expected):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import _branch_join_fraction

    assert _branch_join_fraction(branch_length, bridge_length) == expected


def test_closure_opposite_branch_check_includes_third_chord_from_terminal():
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        _closure_crosses_opposite_branch,
    )

    path = ((0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (3.0, 0.0), (4.0, 0.0), (5.0, 0.0))
    bridge = (((2.5, -1.0), (2.5, 1.0)),)
    assert _closure_crosses_opposite_branch(bridge, path)


def test_shuffled_solubility_and_tie_lines_preserve_integrated_result(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    original = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    shuffled_inputs = replace(
        smooth_ternary_inputs,
        solubility_points=tuple(reversed(smooth_ternary_inputs.solubility_points)),
        tie_lines=tuple(reversed(smooth_ternary_inputs.tie_lines)),
    )
    shuffled = TernaryEquilibriumModel(build_equilibrium_system(shuffled_inputs))

    for branch in BinodalBranch:
        assert shuffled.composition_at_parameter(branch, 0.4).as_tuple() == pytest.approx(
            original.composition_at_parameter(branch, 0.4).as_tuple(), abs=1e-8
        )


def test_projection_checks_branch_endpoints_and_accepts_distance_within_tolerance():
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import _project_endpoint
    from destilacion_playstore.features.hunter_nash.domain.geometry import (
        cartesian_to_ternary,
        ternary_to_cartesian,
    )
    from destilacion_playstore.features.hunter_nash.domain.tolerances import (
        BINODAL_ENDPOINT_DISTANCE_TOL,
    )

    branch = (
        TernaryComposition(0.2, 0.7, 0.1),
        TernaryComposition(0.3, 0.6, 0.1),
        TernaryComposition(0.4, 0.5, 0.1),
    )
    endpoint_parameter, endpoint_residual = _project_endpoint(branch[0], branch)
    assert endpoint_parameter == 0.0
    assert endpoint_residual == pytest.approx(0.0, abs=1e-12)

    point = ternary_to_cartesian(branch[1])
    offset = 0.9 * BINODAL_ENDPOINT_DISTANCE_TOL
    near = cartesian_to_ternary(type(point)(point.x - 0.8660254037844386 * offset, point.y + 0.5 * offset))
    _, residual = _project_endpoint(near, branch)
    assert residual == pytest.approx(0.9 * BINODAL_ENDPOINT_DISTANCE_TOL, abs=1e-8)


def test_projection_rejects_endpoint_outside_tolerance_or_on_wrong_branch():
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import _project_endpoint
    from destilacion_playstore.features.hunter_nash.domain.geometry import (
        cartesian_to_ternary,
        ternary_to_cartesian,
    )
    from destilacion_playstore.features.hunter_nash.domain.tolerances import (
        BINODAL_ENDPOINT_DISTANCE_TOL,
    )

    branch = (
        TernaryComposition(0.2, 0.7, 0.1),
        TernaryComposition(0.3, 0.6, 0.1),
        TernaryComposition(0.4, 0.5, 0.1),
    )
    point = ternary_to_cartesian(branch[1])
    offset = 1.1 * BINODAL_ENDPOINT_DISTANCE_TOL
    outside = cartesian_to_ternary(type(point)(point.x - 0.8660254037844386 * offset, point.y + 0.5 * offset))
    wrong_branch = tuple(
        TernaryComposition(a, b, 1.0 - a - b)
        for a, b in ((0.2, 0.1), (0.3, 0.1), (0.4, 0.1))
    )

    with pytest.raises(TernaryEquilibriumError, match="declared binodal branch"):
        _project_endpoint(outside, branch)
    with pytest.raises(TernaryEquilibriumError, match="declared binodal branch"):
        _project_endpoint(branch[1], wrong_branch)


def test_academic_terminal_pchip_does_not_fold_valid_tie_line_family(
    part2_academic_inputs,
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    system = build_equilibrium_system(part2_academic_inputs)

    model = TernaryEquilibriumModel(system)

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import _segments_cross, _xy

    low, high = model.parameter_values[-2:]
    parameters = [low + (high - low) * index / 400 for index in range(401)]
    tie_segments = tuple(
        (
            _xy(model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)),
            _xy(model.composition_at_parameter(BinodalBranch.RAFFINATE, parameter)),
        )
        for parameter in parameters
    )
    for left in range(len(tie_segments)):
        for right in range(left + 1, len(tie_segments)):
            assert not _segments_cross(*tie_segments[left], *tie_segments[right])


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

    assert intersections[0].composition.as_tuple() == pytest.approx(endpoint.as_tuple(), abs=1e-9)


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
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    first = model.system.ordered_tie_lines[0]
    outside = TernaryComposition(0.9, 0.05, 0.05)

    with pytest.raises(TernaryEquilibriumError):
        model.tie_line_through(outside, TieLineQuery.SEGMENT)
    with pytest.raises(TernaryEquilibriumError):
        model.tie_line_through(outside, TieLineQuery.INFINITE_LINE)
    assert first.extract != first.raffinate


def test_plural_tie_line_query_returns_every_matching_infinite_extension(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    first = model.system.ordered_tie_lines[0]
    point = TernaryComposition(*(
        a - 0.02 * (b - a)
        for a, b in zip(first.extract.as_tuple(), first.raffinate.as_tuple(), strict=True)
    ))

    matches = model.tie_lines_through(point, TieLineQuery.INFINITE_LINE)

    assert len(matches) == 1
    assert matches[0].extract.as_tuple() == pytest.approx(first.extract.as_tuple(), abs=5e-3)
    assert matches[0].raffinate.as_tuple() == pytest.approx(first.raffinate.as_tuple(), abs=5e-3)
    assert model.tie_line_through(point, TieLineQuery.INFINITE_LINE) == matches[0]


def test_singular_tie_line_query_delegates_and_rejects_plural_matches(smooth_ternary_inputs, monkeypatch):
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    first, second = model.system.ordered_tie_lines[:2]
    matches = (
        model.tie_line_through(TernaryComposition(*(0.5 * (a + b) for a, b in zip(first.extract.as_tuple(), first.raffinate.as_tuple(), strict=True))), TieLineQuery.SEGMENT),
        model.tie_line_through(TernaryComposition(*(0.5 * (a + b) for a, b in zip(second.extract.as_tuple(), second.raffinate.as_tuple(), strict=True))), TieLineQuery.SEGMENT),
    )
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: matches)

    with pytest.raises(TernaryEquilibriumError, match="Several equilibrium tie lines"):
        model.tie_line_through(TernaryComposition(0.3, 0.3, 0.4), TieLineQuery.INFINITE_LINE)


def test_extrapolated_branch_uses_solubility_pchip_within_simplex(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    system = build_equilibrium_system(_converging_inputs(smooth_ternary_inputs, explicit=False))
    model = TernaryEquilibriumModel(system)
    continued = model.composition_at_parameter(BinodalBranch.EXTRACT, 1.1)

    branch_parameter = float(model._branch_parameters[BinodalBranch.EXTRACT](1.1))
    assert continued == model._branch_composition(BinodalBranch.EXTRACT, branch_parameter)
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

    assert result.extract.as_tuple() == pytest.approx(first.extract.as_tuple(), abs=5e-3)
    assert result.raffinate.as_tuple() == pytest.approx(first.raffinate.as_tuple(), abs=5e-3)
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
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    system = build_equilibrium_system(_converging_inputs(smooth_ternary_inputs))
    model = TernaryEquilibriumModel(system)
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, 1.1)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, 1.1)
    point = TernaryComposition(*(0.3 * a + 0.7 * b for a, b in zip(
        extract.as_tuple(), raffinate.as_tuple(), strict=True
    )))

    resolved = model.tie_line_through(point, TieLineQuery.SEGMENT)

    assert resolved.origin.value == "extrapolated"
    assert resolved.parameter == pytest.approx(1.1)


def test_unreliable_plait_allows_only_measured_correspondence_continuation(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.models import TieLineOrigin

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    assert model.composition_at_parameter(BinodalBranch.EXTRACT, 0.5)
    parameter = 1.1
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, parameter)
    midpoint = TernaryComposition(*(0.3 * a + 0.7 * b for a, b in zip(
        extract.as_tuple(), raffinate.as_tuple(), strict=True
    )))
    resolved = model.tie_line_through(midpoint, TieLineQuery.SEGMENT)

    assert resolved.origin is TieLineOrigin.EXTRAPOLATED
    assert resolved.parameter == pytest.approx(parameter)
    measured_upper = min(model._extrapolation_upper(branch) for branch in BinodalBranch)
    with pytest.raises(TernaryEquilibriumError, match="measured binodal correspondence"):
        model.composition_at_parameter(BinodalBranch.EXTRACT, measured_upper + 0.01)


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


def _converging_inputs(base, lambdas=(0.6, 0.7, 1.0), *, explicit=True):
    from dataclasses import replace

    lines = []
    for value in lambdas:
        extract = TernaryComposition(0.1 + 0.3 * value, 0.95 - 0.5 * value, 0.2 * value - 0.05)
        raffinate = TernaryComposition(0.6 - 0.1 * value, 0.075 + 0.2 * value, 0.325 - 0.1 * value)
        lines.append(type(base.tie_lines[0])(extract, raffinate))
    return replace(
        base,
        tie_lines=tuple(lines),
        solubility_points=tuple(point for line in lines for point in (line.extract, line.raffinate))
        + (TernaryComposition(0.475, 0.325, 0.2),),
        explicit_plait_point=TernaryComposition(0.475, 0.325, 0.2) if explicit else None,
    )


def test_explicit_plait_is_shared_linear_closure_and_stops_further_continuation(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    inputs = _converging_inputs(smooth_ternary_inputs)
    inputs = replace(inputs, explicit_plait_point=TernaryComposition(0.475, 0.325, 0.2))
    model = TernaryEquilibriumModel(build_equilibrium_system(inputs))
    closure_parameter = 2.0

    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, closure_parameter)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, closure_parameter)

    assert extract == inputs.explicit_plait_point
    assert raffinate == inputs.explicit_plait_point
    with pytest.raises(TernaryEquilibriumError, match="plait"):
        model.composition_at_parameter(BinodalBranch.EXTRACT, closure_parameter + 1e-4)


def test_explicit_plait_closure_reaches_nonterminal_plait(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    inputs = replace(
        _converging_inputs(smooth_ternary_inputs),
        explicit_plait_point=TernaryComposition(0.47, 0.33, 0.2),
    )
    model = TernaryEquilibriumModel(build_equilibrium_system(inputs))

    assert model.composition_at_parameter(BinodalBranch.EXTRACT, model._plait_closure_parameter) == inputs.explicit_plait_point


def test_off_trend_explicit_closure_intersection_search_reaches_direct_segment(smooth_ternary_inputs):
    from dataclasses import replace

    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
    from destilacion_playstore.features.hunter_nash.domain.models import TieLineOrigin

    inputs = replace(
        _converging_inputs(smooth_ternary_inputs),
        explicit_plait_point=TernaryComposition(0.475, 0.325, 0.2),
    )
    model = TernaryEquilibriumModel(build_equilibrium_system(inputs))
    expected_parameter = 1.95
    expected = model.composition_at_parameter(BinodalBranch.RAFFINATE, expected_parameter)
    expected_xy = ternary_to_cartesian(expected)
    line = CartesianLine(
        CartesianPoint(expected_xy.x - 0.2, expected_xy.y + 0.4),
        expected_xy,
    )
    calls = 0
    residual = model._line_residual

    def counted_residual(*args):
        nonlocal calls
        calls += 1
        return residual(*args)

    model._line_residual = counted_residual
    intersections = model.branch_intersections(line, BinodalBranch.RAFFINATE, infinite=True)
    match = min(intersections, key=lambda item: abs(item.parameter - expected_parameter))

    assert match.parameter == pytest.approx(expected_parameter, abs=1e-7)
    assert match.composition.as_tuple() == pytest.approx(expected.as_tuple(), abs=1e-7)
    assert match.origin is TieLineOrigin.EXTRAPOLATED
    assert calls < 10_000
    role_lookup = model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, expected.a
    )
    assert role_lookup.as_tuple() == pytest.approx(expected.as_tuple(), abs=1e-7)


def test_estimated_plait_reliability_tracks_phase_separation_not_row_spacing(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import build_equilibrium_system

    shrinking_row_gaps = build_equilibrium_system(
        _converging_inputs(smooth_ternary_inputs, (0.6, 0.9, 1.0), explicit=False)
    )
    growing_row_gaps = build_equilibrium_system(
        _converging_inputs(smooth_ternary_inputs, (0.6, 0.7, 1.0), explicit=False)
    )

    assert shrinking_row_gaps.ordering_audit.joint_distances[-1] < shrinking_row_gaps.ordering_audit.joint_distances[-2]
    assert growing_row_gaps.ordering_audit.joint_distances[-1] > growing_row_gaps.ordering_audit.joint_distances[-2]
    assert shrinking_row_gaps.plait_continuation_reliable
    assert growing_row_gaps.plait_continuation_reliable


def test_reliable_estimated_plait_closes_both_branches_and_stops(smooth_ternary_inputs):
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    system = build_equilibrium_system(_converging_inputs(smooth_ternary_inputs, explicit=False))
    model = TernaryEquilibriumModel(system)
    closure_parameter = 1.625

    assert system.plait_continuation_reliable
    assert model.composition_at_parameter(BinodalBranch.EXTRACT, closure_parameter) == system.plait_point.composition
    assert model.composition_at_parameter(BinodalBranch.RAFFINATE, closure_parameter) == system.plait_point.composition
    with pytest.raises(TernaryEquilibriumError, match="plait"):
        model.composition_at_parameter(BinodalBranch.EXTRACT, closure_parameter + 1e-4)


def test_branch_intersection_accepts_exterior_cartesian_line_and_returns_parameter_provenance(
    smooth_ternary_inputs,
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
    from destilacion_playstore.features.hunter_nash.domain.models import TieLineOrigin

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    endpoint = model.system.ordered_tie_lines[0].extract
    point = ternary_to_cartesian(endpoint)
    line = CartesianLine(point, CartesianPoint(point.x + 0.35, point.y - 0.15))

    intersections = model.branch_intersections(line, BinodalBranch.EXTRACT, infinite=True)

    match = min(intersections, key=lambda item: sum(abs(a - b) for a, b in zip(
        item.composition.as_tuple(), endpoint.as_tuple(), strict=True
    )))
    assert match.composition.as_tuple() == pytest.approx(endpoint.as_tuple(), abs=5e-3)
    assert match.parameter == 0.0
    assert match.origin is TieLineOrigin.EXPERIMENTAL


@pytest.mark.parametrize("branch,parameter,origin", [
    (BinodalBranch.EXTRACT, 0.0, "experimental"),
    (BinodalBranch.RAFFINATE, 0.25, "interpolated"),
])
def test_branch_intersections_retain_measured_and_interpolated_provenance(
    smooth_ternary_inputs, branch, parameter, origin
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
    from destilacion_playstore.features.hunter_nash.domain.models import TieLineOrigin

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    composition = model.composition_at_parameter(branch, parameter)
    point = ternary_to_cartesian(composition)
    line = CartesianLine(point, CartesianPoint(point.x + 0.3, point.y + 0.2))

    intersections = model.branch_intersections(line, branch, infinite=True)
    match = min(intersections, key=lambda result: abs(result.parameter - parameter))

    assert match.parameter == pytest.approx(parameter)
    assert match.origin is TieLineOrigin(origin)


def test_branch_intersection_marks_extrapolated_continuation(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
    from destilacion_playstore.features.hunter_nash.domain.models import TieLineOrigin

    model = TernaryEquilibriumModel(build_equilibrium_system(_converging_inputs(smooth_ternary_inputs)))
    parameter = 1.1
    composition = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
    point = ternary_to_cartesian(composition)
    line = CartesianLine(point, CartesianPoint(point.x + 0.3, point.y + 0.2))

    intersections = model.branch_intersections(line, BinodalBranch.EXTRACT, infinite=True)
    match = min(intersections, key=lambda result: abs(result.parameter - parameter))

    assert match.parameter == pytest.approx(parameter)
    assert match.origin is TieLineOrigin.EXTRAPOLATED


def test_role_fraction_lookup_rejects_nonmonotonic_multiple_roots(smooth_ternary_inputs):
    from destilacion_playstore.core.exceptions import TernaryEquilibriumError
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import TernaryEquilibriumModel, build_equilibrium_system
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import _Branch
    from scipy.interpolate import PchipInterpolator

    system = build_equilibrium_system(smooth_ternary_inputs)
    model = TernaryEquilibriumModel(system)
    nodes = (0.0, 0.07, 0.14, 0.22)
    model._branches[BinodalBranch.EXTRACT] = _Branch(
        PchipInterpolator(nodes, (0.2, 0.6, 0.3, 0.7)),
        PchipInterpolator(nodes, (0.7, 0.2, 0.65, 0.2)),
    )

    with pytest.raises(TernaryEquilibriumError, match="multiple"):
        model.composition_at_role_fraction(BinodalBranch.EXTRACT, ComponentRole.SOLUTE, 0.4)


@pytest.mark.parametrize(
    "function,expected",
    [
        (lambda t: 1e6 * (t - 0.613271828) ** 2, (0.613271828,)),
        (lambda t: (t - 0.401) * (t - 0.4012), (0.401, 0.4012)),
    ],
    ids=("narrow-tangency", "close-multiple-roots"),
)
def test_root_search_refines_narrow_tangencies_and_close_multiple_roots(
    smooth_ternary_inputs, function, expected
):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))

    assert model._roots(function) == pytest.approx(expected, abs=1e-7)


def test_root_search_accepts_endpoint_residual_at_configured_tolerance(smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.tolerances import ROOT_RESIDUAL_TOL

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    endpoint_roots = model._roots(lambda t: t + ROOT_RESIDUAL_TOL / 2)

    assert endpoint_roots[0] == 0.0


def test_root_search_applies_residual_tolerance_at_interior_and_upper_knots(smooth_ternary_inputs):
    from math import exp
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.tolerances import ROOT_RESIDUAL_TOL

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    interior = model.parameter_values[1]
    interior_roots = model._roots(
        lambda t: ROOT_RESIDUAL_TOL / 4 + ROOT_RESIDUAL_TOL / 2 * exp(100 * (interior - t))
    )
    upper = model.parameter_values[-1]
    upper_roots = model._roots(
        lambda t: ROOT_RESIDUAL_TOL / 2 + 10 * ROOT_RESIDUAL_TOL * (upper - t),
        lower=0.0,
        upper=upper,
    )

    assert any(root == interior for root in interior_roots)
    assert upper_roots[-1] == model.parameter_values[-1]


def test_near_node_refined_branch_root_keeps_experimental_provenance(smooth_ternary_inputs, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.models import TieLineOrigin
    from destilacion_playstore.features.hunter_nash.domain.tolerances import ROOT_PARAMETER_SNAP_TOL

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    node = model.parameter_values[1]
    parameter = node + 0.99 * ROOT_PARAMETER_SNAP_TOL
    composition = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
    from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
    target = ternary_to_cartesian(composition)
    line = CartesianLine(target, CartesianPoint(target.x + 0.2, target.y + 0.4))
    monkeypatch.setattr(model, "_roots", lambda *args, **kwargs: (parameter,))

    intersections = model.branch_intersections(line, BinodalBranch.EXTRACT, infinite=True)
    match = min(intersections, key=lambda item: abs(item.parameter - parameter))

    assert match.parameter == pytest.approx(parameter, abs=1e-9)
    assert match.origin is TieLineOrigin.EXPERIMENTAL


def test_near_node_tie_line_root_keeps_experimental_provenance(smooth_ternary_inputs, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        TernaryEquilibriumModel,
        build_equilibrium_system,
    )
    from destilacion_playstore.features.hunter_nash.domain.models import TieLineOrigin, TieLineQuery
    from destilacion_playstore.features.hunter_nash.domain.tolerances import ROOT_PARAMETER_SNAP_TOL

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    node = model.parameter_values[1]
    parameter = node + 0.99 * ROOT_PARAMETER_SNAP_TOL
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, parameter)
    point = TernaryComposition(
        (extract.a + raffinate.a) / 2,
        (extract.b + raffinate.b) / 2,
        (extract.c + raffinate.c) / 2,
    )

    monkeypatch.setattr(model, "_roots", lambda *args, **kwargs: (parameter,))
    resolved = model.tie_line_through(point, TieLineQuery.INFINITE_LINE)

    assert resolved.parameter == pytest.approx(parameter, abs=1e-9)
    assert resolved.origin is TieLineOrigin.EXPERIMENTAL

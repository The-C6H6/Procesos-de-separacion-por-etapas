"""Regression tests for minimum-solvent candidate auditing."""

from dataclasses import replace
from math import hypot, inf, nan

import pytest

from destilacion_playstore.core.exceptions import (
    InsufficientSolventError,
    NoPhysicalMinimumSolventError,
    TernaryEquilibriumError,
    TernaryGeometryError,
    TernaryValidationError,
)
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    CandidateRejectionReason,
    CandidateStatus,
    CartesianLine,
    CartesianPoint,
    HunterNashInputs,
    MinimumSolventCandidate,
    MinimumSolventResult,
    ResolvedTieLine,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
    TieLineQuery,
)


@pytest.fixture
def minimum_case(smooth_ternary_inputs, monkeypatch):
    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    feed = TernaryComposition(0.4, 0.3, 0.3)
    solvent = TernaryComposition(0.0, 0.0, 1.0)
    target = TernaryComposition(0.2, 0.2, 0.6)
    emax = TernaryComposition(0.7, 0.2, 0.1)
    inputs = HunterNashInputs(100.0, feed, SolventMode.DIRECT, 250.0, solvent, 0.2)
    monkeypatch.setattr(
        model,
        "composition_at_role_fraction",
        lambda branch, role, value: target,
    )
    tie_line = ResolvedTieLine(emax, target, TieLineOrigin.EXPERIMENTAL)
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: (tie_line,))
    return model, inputs, target, emax


def test_calculates_audited_physical_minimum_from_shared_infinite_tie_query(minimum_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, target, emax = minimum_case
    real_query = model.tie_lines_through
    calls = []

    def observe(point, query):
        calls.append((point, query))
        return real_query(point, query)

    monkeypatch.setattr(model, "tie_lines_through", observe)
    result = calculate_minimum_solvent(model, inputs, target)

    assert calls == [(inputs.feed, TieLineQuery.INFINITE_LINE)]
    assert result.controlling_kg_h > 0
    assert result.controlling_kg_h == pytest.approx(50.0, abs=1e-7)
    assert result.candidates[result.controlling_candidate_index].status is CandidateStatus.APPLICABLE
    assert result.candidates[result.controlling_candidate_index].extract == emax
    assert result.candidates[result.controlling_candidate_index].mixture is not None
    assert result.candidates[result.controlling_candidate_index].mixture.as_tuple() == pytest.approx(
        (0.2666666666667, 0.2, 0.5333333333333), abs=1e-9
    )
    assert result.candidates[result.controlling_candidate_index].residual_kg_h == pytest.approx(0.0, abs=1e-7)


def test_all_candidates_are_terminal_and_greatest_applicable_minimum_controls(minimum_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, target, _ = minimum_case
    emaxes = (
        TernaryComposition(0.7, 0.2, 0.1),
        TernaryComposition(0.6, 0.3, 0.1),
    )
    ties = tuple(ResolvedTieLine(point, target, TieLineOrigin.INTERPOLATED) for point in emaxes)
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: ties)

    result = calculate_minimum_solvent(model, inputs, target)

    applicable = [candidate for candidate in result.candidates if candidate.status is CandidateStatus.APPLICABLE]
    assert all(candidate.status is not CandidateStatus.DISCOVERED for candidate in result.candidates)
    assert all(candidate.rejection_reason is None for candidate in applicable)
    assert result.controlling_kg_h == pytest.approx(max(candidate.solvent_flow_kg_h for candidate in applicable))
    assert result.controlling_kg_h == max(candidate.solvent_flow_kg_h for candidate in applicable)
    assert result.candidates[result.controlling_candidate_index].solvent_flow_kg_h == result.controlling_kg_h


def test_duplicate_geometric_candidates_are_deduplicated_before_controller_indexing(minimum_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, target, emax = minimum_case
    duplicate = ResolvedTieLine(emax, target, TieLineOrigin.INTERPOLATED)
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: (duplicate, duplicate))

    result = calculate_minimum_solvent(model, inputs, target)

    assert len(result.candidates) == 1
    assert result.controlling_candidate_index == 0
    greatest = max(
        candidate.solvent_flow_kg_h
        for candidate in result.candidates
        if candidate.status is CandidateStatus.APPLICABLE
    )
    assert result.controlling_kg_h == greatest


@pytest.mark.parametrize(
    "case,reason",
    [
        ("wrong_direction", CandidateRejectionReason.WRONG_EXTENSION_DIRECTION),
        ("parallel", CandidateRejectionReason.PARALLEL_LINES),
        ("negative_flow", CandidateRejectionReason.NONPOSITIVE_LEVER_FLOW),
        ("outside_simplex", CandidateRejectionReason.OUT_OF_DOMAIN),
    ],
)
def test_invalid_candidate_geometry_is_retained_with_specific_reason(minimum_case, case, reason, monkeypatch):
    import destilacion_playstore.features.hunter_nash.domain.minimum_solvent as solver

    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, target, valid_emax = minimum_case
    feed_xy = ternary_to_cartesian(inputs.feed)
    emax = TernaryComposition(0.1, 0.8, 0.1)
    if case == "outside_simplex":
        emax = TernaryComposition(0.0, 0.1, 0.9)
        target = TernaryComposition(0.1, 0.3, 0.6)
        valid_emax = TernaryComposition(0.05, 0.0, 0.95)
    good_tie = ResolvedTieLine(valid_emax, target, TieLineOrigin.INTERPOLATED)
    bad_tie = ResolvedTieLine(emax, target, TieLineOrigin.EXTRAPOLATED)
    monkeypatch.setattr(
        model,
        "tie_lines_through",
        lambda point, query: (bad_tie, good_tie),
    )
    real_intersection = solver.line_intersection
    real_parameter = solver._line_parameter
    bad_xy = ternary_to_cartesian(emax)
    bad_calls = 0

    def intersection(first, second):
        if case != "outside_simplex" and hypot(first.start.x - bad_xy.x, first.start.y - bad_xy.y) <= 1e-12:
            if case == "parallel":
                raise TernaryGeometryError("Lines are parallel or coincident within tolerance")
        return real_intersection(first, second)

    def parameter(point, line):
        nonlocal bad_calls
        if hypot(line.start.x - bad_xy.x, line.start.y - bad_xy.y) <= 1e-12:
            bad_calls += 1
            if case == "wrong_direction":
                return 1.2
            if case == "negative_flow":
                return 0.5
        if (
            case == "negative_flow"
            and bad_calls == 1
            and hypot(line.start.x - feed_xy.x, line.start.y - feed_xy.y) <= 1e-12
        ):
            bad_calls += 1
            return -0.2
        return real_parameter(point, line)

    monkeypatch.setattr(solver, "line_intersection", intersection)
    monkeypatch.setattr(solver, "_line_parameter", parameter)

    result = calculate_minimum_solvent(model, inputs, target)
    rejected = next(candidate for candidate in result.candidates if candidate.extract == emax)
    assert rejected.status is CandidateStatus.REJECTED
    assert rejected.rejection_reason is reason
    if case == "outside_simplex":
        assert rejected.mixture is None
        assert isinstance(rejected.external_mixture, CartesianPoint)


def test_no_tie_line_candidate_is_a_controlled_equilibrium_error(minimum_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, target, _ = minimum_case
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: ())

    with pytest.raises(NoPhysicalMinimumSolventError, match="candidato") as error:
        calculate_minimum_solvent(model, inputs, target)
    assert error.value.candidates == ()


def test_coincident_emax_target_and_feed_solvent_lines_are_rejected(minimum_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, _, _ = minimum_case
    emax = TernaryComposition(0.36, 0.27, 0.37)
    target = TernaryComposition(0.04, 0.03, 0.93)
    monkeypatch.setattr(
        model,
        "tie_lines_through",
        lambda point, query: (ResolvedTieLine(emax, target, TieLineOrigin.EXTRAPOLATED),),
    )

    with pytest.raises(NoPhysicalMinimumSolventError, match="physically applicable") as error:
        calculate_minimum_solvent(model, inputs, target)
    assert len(error.value.candidates) == 1
    assert error.value.candidates[0].rejection_reason is CandidateRejectionReason.PARALLEL_LINES


def test_no_physical_minimum_error_copies_a_terminal_immutable_candidate_tuple():
    from destilacion_playstore.core.exceptions import NoPhysicalMinimumSolventError

    candidate = MinimumSolventCandidate(
        CandidateStatus.REJECTED,
        extract=TernaryComposition(0.7, 0.2, 0.1),
        rejection_reason=CandidateRejectionReason.PARALLEL_LINES,
    )
    source = [candidate]
    error = NoPhysicalMinimumSolventError("No applicable minimum", source)

    source.clear()
    assert error.candidates == (candidate,)
    assert isinstance(error.candidates, tuple)
    assert isinstance(error, TernaryEquilibriumError)
    with pytest.raises(AttributeError):
        error.candidates = ()
    with pytest.raises(ValueError, match="terminal|discovered"):
        NoPhysicalMinimumSolventError(
            "Incomplete candidate audit",
            (MinimumSolventCandidate(CandidateStatus.DISCOVERED),),
        )


@pytest.mark.parametrize("endpoint", ["emax", "raffinate"])
def test_zero_phase_flow_endpoint_is_rejected(minimum_case, endpoint, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, target, valid_emax = minimum_case
    feed_on_solvent_line = TernaryComposition(0.2, 0.15, 0.65)
    if endpoint == "emax":
        endpoint_emax, endpoint_target = feed_on_solvent_line, target
        candidates = (
            ResolvedTieLine(endpoint_emax, endpoint_target, TieLineOrigin.EXTRAPOLATED),
            ResolvedTieLine(valid_emax, endpoint_target, TieLineOrigin.INTERPOLATED),
        )
    else:
        endpoint_emax, endpoint_target = valid_emax, feed_on_solvent_line
        candidates = (ResolvedTieLine(endpoint_emax, endpoint_target, TieLineOrigin.EXTRAPOLATED),)
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: candidates)

    if endpoint == "raffinate":
        with pytest.raises(NoPhysicalMinimumSolventError, match="physically applicable") as error:
            calculate_minimum_solvent(model, inputs, endpoint_target)
        assert len(error.value.candidates) == 1
        assert error.value.candidates[0].status is CandidateStatus.REJECTED
        assert error.value.candidates[0].rejection_reason is CandidateRejectionReason.INFEASIBLE_BALANCE
        return

    result = calculate_minimum_solvent(model, inputs, endpoint_target)
    endpoint_candidate = next(
        candidate for candidate in result.candidates if candidate.extract == endpoint_emax
    )
    assert endpoint_candidate.status is CandidateStatus.REJECTED
    assert endpoint_candidate.rejection_reason is CandidateRejectionReason.INFEASIBLE_BALANCE


def test_real_near_parallel_candidate_is_rejected_without_geometry_mocking(minimum_case, monkeypatch):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import calculate_minimum_solvent

    model, inputs, _, _ = minimum_case
    emax = TernaryComposition(0.6, 0.2, 0.2)
    target = TernaryComposition(0.52000000001, 0.14, 0.33999999999)
    monkeypatch.setattr(
        model,
        "tie_lines_through",
        lambda point, query: (ResolvedTieLine(emax, target, TieLineOrigin.EXTRAPOLATED),),
    )

    with pytest.raises(NoPhysicalMinimumSolventError, match="physically applicable") as error:
        calculate_minimum_solvent(model, inputs, target)
    assert len(error.value.candidates) == 1
    assert error.value.candidates[0].rejection_reason is CandidateRejectionReason.PARALLEL_LINES


@pytest.mark.parametrize("mode,value", [(SolventMode.DIRECT, 1.0), (SolventMode.DIRECT, 10.0), (SolventMode.MINIMUM_MULTIPLE, 1.0), (SolventMode.MINIMUM_MULTIPLE, 0.9), (SolventMode.DIRECT, inf), (SolventMode.DIRECT, nan)])
def test_operating_solvent_rejects_boundary_and_nonfinite_values(minimum_case, mode, value):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import resolve_operating_solvent

    _, inputs, _, _ = minimum_case
    candidate = MinimumSolventCandidate(
        CandidateStatus.APPLICABLE,
        TernaryComposition(0.7, 0.2, 0.1),
        TernaryComposition(0.4, 0.3, 0.3),
        10.0,
        0.0,
    )
    minimum = MinimumSolventResult((candidate,), 10.0, 0)
    invalid = replace(inputs, solvent_mode=mode, solvent_value=value)
    with pytest.raises((TernaryValidationError, InsufficientSolventError)):
        resolve_operating_solvent(invalid, minimum)


@pytest.mark.parametrize("mode,value,expected", [(SolventMode.DIRECT, 10.0001, 10.0001), (SolventMode.MINIMUM_MULTIPLE, 1.5, 15.0)])
def test_operating_solvent_returns_exact_requested_or_factor_value(minimum_case, mode, value, expected):
    from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import resolve_operating_solvent

    _, inputs, _, _ = minimum_case
    candidate = MinimumSolventCandidate(
        CandidateStatus.APPLICABLE,
        TernaryComposition(0.7, 0.2, 0.1),
        TernaryComposition(0.4, 0.3, 0.3),
        10.0,
        0.0,
    )
    minimum = MinimumSolventResult((candidate,), 10.0, 0)

    assert resolve_operating_solvent(replace(inputs, solvent_mode=mode, solvent_value=value), minimum) == pytest.approx(expected)


def test_candidate_and_result_dataclasses_enforce_auditable_controller_invariants():
    with pytest.raises(ValueError, match="Applicable"):
        MinimumSolventCandidate(CandidateStatus.APPLICABLE)
    with pytest.raises(ValueError, match="rejection"):
        MinimumSolventCandidate(
            CandidateStatus.REJECTED,
            extract=TernaryComposition(0.7, 0.2, 0.1),
        )
    first = MinimumSolventCandidate(
        CandidateStatus.APPLICABLE,
        TernaryComposition(0.7, 0.2, 0.1),
        TernaryComposition(0.4, 0.3, 0.3),
        5.0,
        0.0,
    )
    tied = replace(first, extract=TernaryComposition(0.6, 0.3, 0.1))
    with pytest.raises(ValueError, match="first deduplicated"):
        MinimumSolventResult((first, tied), 5.0, 1)


def test_controller_flow_and_near_ties_use_central_flow_tolerance():
    first = MinimumSolventCandidate(
        CandidateStatus.APPLICABLE,
        TernaryComposition(0.7, 0.2, 0.1),
        TernaryComposition(0.4, 0.3, 0.3),
        10.0,
        0.0,
    )
    near_greatest = replace(first, extract=TernaryComposition(0.6, 0.3, 0.1), solvent_flow_kg_h=10.0 + 5e-8)

    result = MinimumSolventResult((first, near_greatest), 10.0 + 5e-8, 0)

    assert result.controlling_candidate_index == 0
    assert result.controlling_kg_h == near_greatest.solvent_flow_kg_h
    with pytest.raises(ValueError, match="greatest"):
        MinimumSolventResult((first, near_greatest), first.solvent_flow_kg_h, 0)
    with pytest.raises(ValueError, match="first deduplicated"):
        MinimumSolventResult((first, near_greatest), 10.0 + 5e-8, 1)
    with pytest.raises(ValueError, match="(?i)controller|greatest|controlling"):
        MinimumSolventResult((first, near_greatest), 9.99, 0)


def test_solver_keeps_first_deduplicated_candidate_for_a_near_tie(minimum_case, monkeypatch):
    import destilacion_playstore.features.hunter_nash.domain.minimum_solvent as solver

    model, inputs, target, _ = minimum_case

    def mixture_at_solvent_flow(flow):
        solvent_fraction = flow / (inputs.feed_flow_kg_h + flow)
        return TernaryComposition(
            *( (1.0 - solvent_fraction) * feed + solvent_fraction * solvent
               for feed, solvent in zip(inputs.feed.as_tuple(), inputs.solvent.as_tuple(), strict=True) )
        )

    mixture_1 = mixture_at_solvent_flow(50.0)
    mixture_2 = mixture_at_solvent_flow(50.0 + 5e-8)

    def emax_beyond_mixture(mixture, multiple):
        return TernaryComposition(
            *(m + multiple * (m - r)
              for m, r in zip(mixture.as_tuple(), target.as_tuple(), strict=True))
        )

    emax_1 = emax_beyond_mixture(mixture_1, 4.0)
    emax_2 = emax_beyond_mixture(mixture_2, 6.0)
    ties = (
        ResolvedTieLine(emax_1, target, TieLineOrigin.INTERPOLATED),
        ResolvedTieLine(emax_2, target, TieLineOrigin.INTERPOLATED),
    )
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: ties)
    real_intersection = solver.line_intersection

    def intersection(first, second):
        start = solver.cartesian_to_ternary(first.start)
        if start == emax_1:
            return solver.ternary_to_cartesian(mixture_1)
        if start == emax_2:
            return solver.ternary_to_cartesian(mixture_2)
        return real_intersection(first, second)

    monkeypatch.setattr(solver, "line_intersection", intersection)

    result = solver.calculate_minimum_solvent(model, inputs, target)

    assert len(result.candidates) == 2
    assert result.candidates[0].solvent_flow_kg_h == pytest.approx(50.0, abs=1e-7)
    assert result.candidates[1].solvent_flow_kg_h == pytest.approx(50.0 + 5e-8, abs=1e-7)
    assert result.controlling_candidate_index == 0
    assert result.controlling_kg_h == result.candidates[1].solvent_flow_kg_h


def test_minimum_solvent_result_cannot_be_empty():
    with pytest.raises(ValueError, match="candidate|controller"):
        MinimumSolventResult((), 10.0, 0)

from collections.abc import Callable
import math

import pytest

from destilacion_playstore.core.exceptions import (
    McCabeValidationError,
    NoPhysicalSeparationError,
)
from destilacion_playstore.features.mccabe_thiele.domain.minimum_reflux import (
    _classify_candidate,
    _search_global_geometry_boundary,
    _select_provisional_bound,
    calculate_minimum_reflux,
    calculate_internal_flows,
    calculate_reflux_flow_limits,
    evaluate_operating_geometry,
    find_feed_pinch_candidates,
    find_tangency_candidates,
)
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    CandidateRejectionReason,
    EquilibriumKind,
    McCabeInputs,
    MinimumRefluxCandidate,
    MinimumRefluxCandidateKind,
    MinimumRefluxCandidateStatus,
    MinimumRefluxConstraint,
    OperatingGeometryAssessment,
    OperatingLine,
    RefluxMode,
)


class FunctionalEquilibrium:
    def __init__(self, function: Callable[[float], float]) -> None:
        self._function = function

    def equilibrium_y(self, x_a: float) -> float:
        return self._function(x_a)


@pytest.fixture
def inputs() -> McCabeInputs:
    return McCabeInputs(
        "a",
        "b",
        EquilibriumKind.NONIDEAL,
        101.325,
        100.0,
        0.5,
        90.0,
        0.9,
        0.1,
        RefluxMode.MULTIPLE,
        1.5,
    )


def test_feed_root_below_bottoms_is_discovered(inputs) -> None:
    line = OperatingLine("LA", 0.0, 0.5)
    model = FunctionalEquilibrium(lambda x: 0.5 + x - 0.05)

    candidates = find_feed_pinch_candidates(model, line, inputs)

    assert tuple(candidate.x for candidate in candidates) == pytest.approx((0.05,))


def test_multiple_close_nonmonotonic_feed_roots_are_unique_and_ordered(
    inputs,
) -> None:
    line = OperatingLine("LA", 0.0, 0.5)
    roots = (0.2, 0.205, 0.8)
    model = FunctionalEquilibrium(
        lambda x: 0.5 + 2.0 * (x - roots[0]) * (x - roots[1]) * (x - roots[2])
    )

    candidates = find_feed_pinch_candidates(model, line, inputs)

    assert tuple(candidate.x for candidate in candidates) == pytest.approx(
        roots,
        abs=1e-7,
    )
    assert all(
        candidate.status is MinimumRefluxCandidateStatus.DISCOVERED
        for candidate in candidates
    )


def test_feed_discovery_finds_two_roots_inside_one_initial_interval(inputs) -> None:
    line = OperatingLine("LA", 0.0, 0.5)
    center = 100.5 / 512.0
    roots = (center - 0.0005, center + 0.0005)
    model = FunctionalEquilibrium(
        lambda x: 0.5 + (x - center) ** 2 - 0.0005**2
    )

    candidates = find_feed_pinch_candidates(model, line, inputs)

    assert tuple(candidate.x for candidate in candidates) == pytest.approx(
        roots,
        abs=1e-7,
    )


def test_feed_roots_include_both_domain_endpoints(inputs) -> None:
    line = OperatingLine("LA", 0.0, 0.5)
    model = FunctionalEquilibrium(lambda x: 0.5 + x * (x - 1.0))

    candidates = find_feed_pinch_candidates(model, line, inputs)

    assert tuple(candidate.x for candidate in candidates) == pytest.approx((0.0, 1.0))


def test_tangential_feed_root_without_sign_change_is_discovered(inputs) -> None:
    line = OperatingLine("LA", 0.0, 0.5)
    model = FunctionalEquilibrium(lambda x: 0.5 + (x - 0.37) ** 2)

    candidates = find_feed_pinch_candidates(model, line, inputs)

    assert tuple(candidate.x for candidate in candidates) == pytest.approx(
        (0.37,),
        abs=1e-6,
    )


def test_feed_discovery_returns_empty_when_no_root_exists(inputs) -> None:
    line = OperatingLine("LA", 0.0, 0.5)
    model = FunctionalEquilibrium(lambda x: 0.7 + 0.1 * x)

    assert find_feed_pinch_candidates(model, line, inputs) == ()


def test_vertical_feed_line_uses_feed_composition(inputs) -> None:
    line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.7 * x)

    candidates = find_feed_pinch_candidates(model, line, inputs)

    assert len(candidates) == 1
    assert candidates[0].x == pytest.approx(inputs.feed_z_a)
    assert candidates[0].y == pytest.approx(0.55)


def test_rectifying_tangency_is_discovered_with_implied_reflux(inputs) -> None:
    x_d = inputs.distillate_x_a
    x_tangent = 0.6
    model = FunctionalEquilibrium(
        lambda x: x_d
        + 0.5 * (x - x_d)
        + (x - x_tangent) ** 2 * (x - x_d)
    )
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)

    candidates = find_tangency_candidates(model, feed_line, inputs)
    rectifying = [
        candidate
        for candidate in candidates
        if candidate.kind is MinimumRefluxCandidateKind.RECTIFYING_TANGENCY
    ]

    assert any(candidate.x == pytest.approx(x_tangent, abs=1e-5) for candidate in rectifying)
    candidate = min(rectifying, key=lambda item: abs(item.x - x_tangent))
    assert candidate.r_value == pytest.approx(1.0, abs=1e-4)
    assert candidate.status is MinimumRefluxCandidateStatus.DISCOVERED


def test_stripping_tangency_is_discovered(inputs) -> None:
    x_w = inputs.bottoms_x_a
    x_tangent = 0.3
    model = FunctionalEquilibrium(
        lambda x: x_w
        + 1.2 * (x - x_w)
        + (x - x_tangent) ** 2 * (x - x_w)
    )
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)

    candidates = find_tangency_candidates(model, feed_line, inputs)
    stripping = [
        candidate
        for candidate in candidates
        if candidate.kind is MinimumRefluxCandidateKind.STRIPPING_TANGENCY
    ]

    assert any(candidate.x == pytest.approx(x_tangent, abs=1e-5) for candidate in stripping)
    assert all(
        candidate.status is MinimumRefluxCandidateStatus.DISCOVERED
        for candidate in stripping
    )


def test_tangency_discovery_returns_empty_for_linear_equilibrium(inputs) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.6 * x)
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)

    assert find_tangency_candidates(model, feed_line, inputs) == ()


def test_internal_flows_match_diagnosed_two_propanol_values() -> None:
    flows = calculate_internal_flows(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=60.0,
        q=-0.0043457066,
        reflux=0.5662409030,
    )

    assert flows.liquid_rectifying_kmol_h == pytest.approx(33.97445418)
    assert flows.vapor_rectifying_kmol_h == pytest.approx(93.97445418)
    assert flows.liquid_stripping_kmol_h == pytest.approx(33.53988352)
    assert flows.vapor_stripping_kmol_h == pytest.approx(-6.46011648)


def test_flow_limits_match_diagnosed_stripping_vapor_bound() -> None:
    limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=60.0,
        q=-0.0043457066,
    )

    assert limits.r_liquid_rectifying == pytest.approx(0.0)
    assert limits.r_vapor_rectifying == pytest.approx(-1.0)
    assert limits.r_liquid_stripping == pytest.approx(0.0072428443)
    assert limits.r_vapor_stripping == pytest.approx(0.6739095110)
    assert limits.r_min_flow == pytest.approx(0.6739095110)
    assert limits.controlling_constraint is (
        MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW
    )


@pytest.mark.parametrize(
    ("q", "expected_constraint", "expected_minimum"),
    [
        (0.0, MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW, 2 / 3),
        (-0.2, MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW, 1.0),
        (1.2, MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW, 0.0),
    ],
)
def test_flow_limits_cover_vapor_and_subcooled_feeds(
    q,
    expected_constraint,
    expected_minimum,
) -> None:
    limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=60.0,
        q=q,
    )

    assert limits.r_min_flow == pytest.approx(expected_minimum)
    assert limits.controlling_constraint is expected_constraint


@pytest.mark.parametrize(
    ("distillate", "q"),
    [(0.0, 0.5), (-1.0, 0.5), (60.0, float("nan")), (60.0, float("inf"))],
)
def test_flow_limits_reject_invalid_balance_or_feed_quality(
    distillate,
    q,
) -> None:
    with pytest.raises(McCabeValidationError):
        calculate_reflux_flow_limits(
            feed_flow_kmol_h=100.0,
            distillate_flow_kmol_h=distillate,
            q=q,
        )


def test_candidate_with_negative_stripping_vapor_is_rejected(inputs) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.8 * x)
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)
    discovered = find_feed_pinch_candidates(model, feed_line, inputs)[0]
    candidate = type(discovered)(
        kind=discovered.kind,
        section=discovered.section,
        r_value=0.5,
        x=discovered.x,
        y=discovered.y,
        status=discovered.status,
    )

    classified = _classify_candidate(
        candidate,
        model,
        inputs,
        feed_line,
        distillate_flow_kmol_h=60.0,
        q=-0.2,
        flow_limits=calculate_reflux_flow_limits(
            feed_flow_kmol_h=100.0,
            distillate_flow_kmol_h=60.0,
            q=-0.2,
        ),
    )

    assert classified.status is MinimumRefluxCandidateStatus.REJECTED
    assert classified.rejection_reason.value == "negative_stripping_vapor_flow"


def test_valid_feed_candidate_progresses_to_applicable(inputs) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.8 * x)
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)
    candidate = find_feed_pinch_candidates(model, feed_line, inputs)[0]
    flow_limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=50.0,
        q=1.0,
    )

    classified = _classify_candidate(
        candidate,
        model,
        inputs,
        feed_line,
        distillate_flow_kmol_h=50.0,
        q=1.0,
        flow_limits=flow_limits,
    )

    assert classified.status is MinimumRefluxCandidateStatus.APPLICABLE
    assert classified.rejection_reason is None


def test_zero_flow_geometric_candidate_is_owned_by_flow_constraint(inputs) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.8 * x)
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)
    discovered = find_feed_pinch_candidates(model, feed_line, inputs)[0]
    zero_flow_candidate = type(discovered)(
        kind=discovered.kind,
        section=discovered.section,
        r_value=1.0,
        x=discovered.x,
        y=discovered.y,
        status=discovered.status,
    )
    flow_limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=50.0,
        q=0.0,
    )

    classified = _classify_candidate(
        zero_flow_candidate,
        model,
        inputs,
        feed_line,
        distillate_flow_kmol_h=50.0,
        q=0.0,
        flow_limits=flow_limits,
    )

    assert flow_limits.r_min_flow == pytest.approx(1.0)
    assert classified.status is MinimumRefluxCandidateStatus.REJECTED
    assert classified.rejection_reason.value == "negative_stripping_vapor_flow"


def test_calculate_minimum_reflux_uses_supplied_q_without_reconstructing_it(
    inputs,
) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.8 * x)
    unrelated_vertical_line = OperatingLine(
        "LA",
        None,
        None,
        vertical_x=inputs.feed_z_a,
    )

    result = calculate_minimum_reflux(
        model,
        inputs,
        unrelated_vertical_line,
        distillate_flow_kmol_h=60.0,
        q=0.2,
    )

    assert result.flow_limits.r_vapor_stripping == pytest.approx(1 / 3)
    assert result.controlling_constraint is MinimumRefluxConstraint.FEED_PINCH


def test_flow_bound_controls_when_it_exceeds_geometric_candidates(inputs) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.8 * x)
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)

    result = calculate_minimum_reflux(
        model,
        inputs,
        feed_line,
        distillate_flow_kmol_h=60.0,
        q=-2.0,
    )

    assert result.r_min_flow == pytest.approx(4.0)
    assert result.controlling_constraint is (
        MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW
    )


def test_provisional_selector_uses_applicable_tangency_and_ignores_rejected() -> None:
    flow_limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=60.0,
        q=0.2,
    )
    candidates = (
        MinimumRefluxCandidate(
            MinimumRefluxCandidateKind.RECTIFYING_TANGENCY,
            "rectification",
            2.0,
            0.7,
            0.8,
            MinimumRefluxCandidateStatus.APPLICABLE,
        ),
        MinimumRefluxCandidate(
            MinimumRefluxCandidateKind.FEED_PINCH,
            "feed",
            3.0,
            0.4,
            0.6,
            MinimumRefluxCandidateStatus.REJECTED,
            CandidateRejectionReason.INVALID_FEED_INTERSECTION,
        ),
    )

    reflux, constraint = _select_provisional_bound(candidates, flow_limits)

    assert reflux == pytest.approx(2.0)
    assert constraint is MinimumRefluxConstraint.RECTIFYING_TANGENCY


def test_wrong_section_tangency_is_rejected(inputs) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.8 * x)
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)
    candidate = MinimumRefluxCandidate(
        MinimumRefluxCandidateKind.RECTIFYING_TANGENCY,
        "rectification",
        3.0,
        0.2,
        0.36,
        MinimumRefluxCandidateStatus.DISCOVERED,
    )
    flow_limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=50.0,
        q=1.0,
    )

    classified = _classify_candidate(
        candidate,
        model,
        inputs,
        feed_line,
        distillate_flow_kmol_h=50.0,
        q=1.0,
        flow_limits=flow_limits,
    )

    assert classified.status is MinimumRefluxCandidateStatus.REJECTED
    assert classified.rejection_reason is CandidateRejectionReason.WRONG_SECTION


def test_flow_limit_ties_use_deterministic_priority() -> None:
    limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=100.0,
        distillate_flow_kmol_h=60.0,
        q=0.4,
    )

    assert limits.r_vapor_stripping == pytest.approx(0.0)
    assert limits.r_liquid_rectifying == pytest.approx(0.0)
    assert limits.controlling_constraint is (
        MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW
    )


def test_operating_geometry_accepts_lines_below_equilibrium(inputs) -> None:
    model = FunctionalEquilibrium(lambda x: 0.2 + 0.8 * x)
    feed_line = OperatingLine("LA", None, None, vertical_x=inputs.feed_z_a)

    assessment = evaluate_operating_geometry(model, inputs, feed_line, 3.0)

    assert assessment.is_feasible
    assert assessment.minimum_rectifying_margin >= -1e-8
    assert assessment.minimum_stripping_margin >= -1e-8


def test_operating_geometry_detects_narrow_rectifying_violation(inputs) -> None:
    center = 0.70313
    width = 0.0002

    def equilibrium(x_value: float) -> float:
        if x_value < 0.5:
            return 0.2 + 0.8 * x_value
        rectifying = 0.75 * x_value + 0.225
        return rectifying + 0.01 - 0.02 * math.exp(
            -((x_value - center) / width) ** 2
        )

    assessment = evaluate_operating_geometry(
        FunctionalEquilibrium(equilibrium),
        inputs,
        OperatingLine("LA", None, None, vertical_x=0.5),
        3.0,
    )

    assert not assessment.is_feasible
    assert assessment.minimum_rectifying_margin == pytest.approx(-0.01, abs=1e-5)
    assert assessment.failure_reason == "invalid_rectifying_geometry"


@pytest.mark.parametrize(
    ("section", "expected_reason"),
    [
        ("rectifying", CandidateRejectionReason.INVALID_RECTIFYING_GEOMETRY),
        ("stripping", CandidateRejectionReason.INVALID_STRIPPING_GEOMETRY),
    ],
)
def test_candidate_geometry_rejection_identifies_failing_section(
    inputs,
    section,
    expected_reason,
) -> None:
    center = 0.7 if section == "rectifying" else 0.3
    width = 0.0002

    def equilibrium(x_value: float) -> float:
        if x_value >= 0.5:
            line_y = 0.75 * x_value + 0.225
            margin = 0.01
            if section == "rectifying":
                margin -= 0.02 * math.exp(-((x_value - center) / width) ** 2)
            return line_y + margin
        line_y = 1.25 * x_value - 0.025
        margin = 0.01
        if section == "stripping":
            margin -= 0.02 * math.exp(-((x_value - center) / width) ** 2)
        return line_y + margin

    model = FunctionalEquilibrium(equilibrium)
    feed_line = OperatingLine("LA", None, None, vertical_x=0.5)
    candidate = MinimumRefluxCandidate(
        MinimumRefluxCandidateKind.FEED_PINCH,
        "feed",
        3.0,
        0.5,
        0.6,
        MinimumRefluxCandidateStatus.DISCOVERED,
    )

    classified = _classify_candidate(
        candidate,
        model,
        inputs,
        feed_line,
        distillate_flow_kmol_h=50.0,
        q=1.0,
        flow_limits=calculate_reflux_flow_limits(
            feed_flow_kmol_h=100.0,
            distillate_flow_kmol_h=50.0,
            q=1.0,
        ),
    )

    assert classified.status is MinimumRefluxCandidateStatus.REJECTED
    assert classified.rejection_reason is expected_reason


def _geometry_assessment(feasible: bool, margin: float) -> OperatingGeometryAssessment:
    return OperatingGeometryAssessment(
        is_feasible=feasible,
        feed_intersection_x=0.5,
        feed_intersection_y=0.5,
        minimum_rectifying_margin=margin,
        minimum_stripping_margin=margin,
        failure_reason=None if feasible else "synthetic",
    )


def test_global_geometry_search_converges_near_total_reflux_in_u() -> None:
    threshold = 0.999

    boundary = _search_global_geometry_boundary(
        0.0,
        lambda u: _geometry_assessment(u >= threshold, u - threshold),
    )

    assert boundary / (boundary + 1.0) == pytest.approx(threshold, abs=2e-8)


def test_global_geometry_search_stops_at_u_or_margin_tolerance() -> None:
    threshold = 0.73
    evaluations = 0

    def evaluator(u: float) -> OperatingGeometryAssessment:
        nonlocal evaluations
        evaluations += 1
        return _geometry_assessment(u >= threshold, u - threshold)

    boundary = _search_global_geometry_boundary(0.0, evaluator)

    assert boundary / (boundary + 1.0) == pytest.approx(threshold, abs=2e-8)
    assert evaluations < 200


def test_global_geometry_rejects_infeasible_total_reflux_limit() -> None:
    with pytest.raises(NoPhysicalSeparationError):
        _search_global_geometry_boundary(
            0.0,
            lambda u: _geometry_assessment(False, -1.0),
        )


def test_global_geometry_rejects_total_reflux_only_solution() -> None:
    with pytest.raises(NoPhysicalSeparationError):
        _search_global_geometry_boundary(
            0.0,
            lambda u: _geometry_assessment(u == 1.0, u - 1.0),
        )

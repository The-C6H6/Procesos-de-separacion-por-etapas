import math
from collections.abc import Callable
from dataclasses import replace

from scipy.optimize import brentq, minimize_scalar

from destilacion_playstore.core.exceptions import (
    McCabeValidationError,
    NoPhysicalSeparationError,
)

from .equilibrium import BinaryEquilibriumModel
from .models import (
    InternalFlows,
    McCabeInputs,
    MinimumRefluxCandidate,
    MinimumRefluxCandidateKind,
    MinimumRefluxCandidateStatus,
    MinimumRefluxConstraint,
    MinimumRefluxResult,
    OperatingGeometryAssessment,
    OperatingLine,
    RefluxFlowLimits,
)
from .tolerances import (
    ADAPTIVE_INITIAL_INTERVALS,
    ADAPTIVE_MAX_DEPTH,
    COORDINATE_TOL,
    DERIVATIVE_STEP,
    FLOW_TOL_KMOL_H,
    GEOMETRY_MARGIN_TOL,
    GEOMETRY_U_PROBE_RELATIVE,
    GEOMETRY_U_TOL,
    GENERAL_TOL,
    REFLUX_TOL,
    ROOT_RESIDUAL_TOL,
    TANGENCY_RESIDUAL_TOL,
)

def _validate_flow_inputs(
    feed_flow_kmol_h: float,
    distillate_flow_kmol_h: float,
    q: float,
) -> None:
    if not all(
        math.isfinite(value)
        for value in (feed_flow_kmol_h, distillate_flow_kmol_h, q)
    ):
        raise McCabeValidationError("Los datos de flujo y q deben ser finitos")
    if feed_flow_kmol_h <= 0.0:
        raise McCabeValidationError("F debe ser mayor que cero")
    if distillate_flow_kmol_h <= 0.0:
        raise McCabeValidationError("D debe ser mayor que cero")


def calculate_internal_flows(
    *,
    feed_flow_kmol_h: float,
    distillate_flow_kmol_h: float,
    q: float,
    reflux: float,
) -> InternalFlows:
    _validate_flow_inputs(feed_flow_kmol_h, distillate_flow_kmol_h, q)
    if not math.isfinite(reflux):
        raise McCabeValidationError("R debe ser finito")
    liquid_rectifying = reflux * distillate_flow_kmol_h
    vapor_rectifying = (reflux + 1.0) * distillate_flow_kmol_h
    return InternalFlows(
        liquid_rectifying_kmol_h=liquid_rectifying,
        vapor_rectifying_kmol_h=vapor_rectifying,
        liquid_stripping_kmol_h=liquid_rectifying + q * feed_flow_kmol_h,
        vapor_stripping_kmol_h=(
            vapor_rectifying - (1.0 - q) * feed_flow_kmol_h
        ),
    )


def calculate_reflux_flow_limits(
    *,
    feed_flow_kmol_h: float,
    distillate_flow_kmol_h: float,
    q: float,
) -> RefluxFlowLimits:
    _validate_flow_inputs(feed_flow_kmol_h, distillate_flow_kmol_h, q)
    limits = (
        (
            (1.0 - q) * feed_flow_kmol_h / distillate_flow_kmol_h - 1.0,
            MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW,
        ),
        (
            -q * feed_flow_kmol_h / distillate_flow_kmol_h,
            MinimumRefluxConstraint.INTERNAL_STRIPPING_LIQUID_FLOW,
        ),
        (0.0, MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW),
        (-1.0, MinimumRefluxConstraint.INTERNAL_RECTIFYING_VAPOR_FLOW),
    )
    r_min_flow = max(0.0, *(value for value, _ in limits))
    controlling = next(
        constraint
        for value, constraint in limits
        if math.isclose(value, r_min_flow, abs_tol=1e-12)
    )
    return RefluxFlowLimits(
        r_liquid_rectifying=0.0,
        r_vapor_rectifying=-1.0,
        r_liquid_stripping=-q * feed_flow_kmol_h / distillate_flow_kmol_h,
        r_vapor_stripping=(
            (1.0 - q) * feed_flow_kmol_h / distillate_flow_kmol_h - 1.0
        ),
        r_min_flow=r_min_flow,
        controlling_constraint=controlling,
    )


def _operating_geometry_at_u(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    u_value: float,
) -> OperatingGeometryAssessment:
    x_d = inputs.distillate_x_a
    x_w = inputs.bottoms_x_a
    rectifying_intercept = x_d * (1.0 - u_value)
    if feed_line.vertical_x is not None:
        intersection_x = feed_line.vertical_x
        intersection_y = u_value * intersection_x + rectifying_intercept
    else:
        denominator = u_value - feed_line.slope
        if not math.isfinite(denominator) or abs(denominator) <= GENERAL_TOL:
            return OperatingGeometryAssessment(
                False, None, None, None, None, "invalid_feed_intersection"
            )
        intersection_x = (
            feed_line.intercept - rectifying_intercept
        ) / denominator
        intersection_y = u_value * intersection_x + rectifying_intercept
    if not all(math.isfinite(value) for value in (intersection_x, intersection_y)):
        return OperatingGeometryAssessment(
            False, None, None, None, None, "invalid_feed_intersection"
        )
    if not (
        x_w + COORDINATE_TOL
        < intersection_x
        < x_d - COORDINATE_TOL
        and -COORDINATE_TOL <= intersection_y <= 1.0 + COORDINATE_TOL
    ):
        return OperatingGeometryAssessment(
            False,
            intersection_x,
            intersection_y,
            None,
            None,
            "invalid_feed_intersection",
        )
    stripping_denominator = intersection_x - x_w
    if abs(stripping_denominator) <= COORDINATE_TOL:
        return OperatingGeometryAssessment(
            False,
            intersection_x,
            intersection_y,
            None,
            None,
            "invalid_stripping_geometry",
        )
    stripping_slope = (intersection_y - x_w) / stripping_denominator
    stripping_intercept = x_w * (1.0 - stripping_slope)

    def minimum_margin(
        lower: float,
        upper: float,
        slope: float,
        intercept: float,
    ) -> float:
        def margin(x_value: float) -> float:
            return model.equilibrium_y(x_value) - (
                slope * x_value + intercept
            )

        coordinates = tuple(
            lower + (upper - lower) * index / ADAPTIVE_INITIAL_INTERVALS
            for index in range(ADAPTIVE_INITIAL_INTERVALS + 1)
        )
        values = [margin(x_value) for x_value in coordinates]
        for left_x, right_x in zip(coordinates, coordinates[1:]):
            result = minimize_scalar(
                margin,
                bounds=(left_x, right_x),
                method="bounded",
                options={"xatol": COORDINATE_TOL, "maxiter": 64},
            )
            if result.success and math.isfinite(result.fun):
                values.append(float(result.fun))
        return min(values)

    rectifying_margin = minimum_margin(
        intersection_x,
        x_d,
        u_value,
        rectifying_intercept,
    )
    stripping_margin = minimum_margin(
        x_w,
        intersection_x,
        stripping_slope,
        stripping_intercept,
    )
    if not math.isfinite(rectifying_margin) or not math.isfinite(stripping_margin):
        return OperatingGeometryAssessment(
            False,
            intersection_x,
            intersection_y,
            rectifying_margin,
            stripping_margin,
            "nonfinite_geometry",
        )
    is_feasible = (
        rectifying_margin >= -GEOMETRY_MARGIN_TOL
        and stripping_margin >= -GEOMETRY_MARGIN_TOL
    )
    failure_reason: str | None = None
    if not is_feasible:
        failure_reason = (
            "invalid_rectifying_geometry"
            if rectifying_margin < stripping_margin
            else "invalid_stripping_geometry"
        )
    return OperatingGeometryAssessment(
        is_feasible=is_feasible,
        feed_intersection_x=intersection_x,
        feed_intersection_y=intersection_y,
        minimum_rectifying_margin=rectifying_margin,
        minimum_stripping_margin=stripping_margin,
        failure_reason=failure_reason,
    )


def evaluate_operating_geometry(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    reflux: float,
) -> OperatingGeometryAssessment:
    if not math.isfinite(reflux) or reflux < 0.0:
        return OperatingGeometryAssessment(
            False, None, None, None, None, "invalid_reflux"
        )
    return _operating_geometry_at_u(
        model,
        inputs,
        feed_line,
        reflux / (reflux + 1.0),
    )


def _minimum_assessment_margin(assessment: OperatingGeometryAssessment) -> float:
    margins = tuple(
        value
        for value in (
            assessment.minimum_rectifying_margin,
            assessment.minimum_stripping_margin,
        )
        if value is not None and math.isfinite(value)
    )
    return min(margins, default=-math.inf)


def _search_global_geometry_boundary(
    provisional_reflux: float,
    evaluator: Callable[[float], OperatingGeometryAssessment],
) -> float:
    u_bound = provisional_reflux / (provisional_reflux + 1.0)
    u_probe = min(
        1.0 - GEOMETRY_U_TOL,
        u_bound
        + max(
            GEOMETRY_U_TOL,
            GEOMETRY_U_PROBE_RELATIVE * (1.0 - u_bound),
        ),
    )
    if u_probe > u_bound:
        probe_assessment = evaluator(u_probe)
        if probe_assessment.is_feasible:
            return provisional_reflux
        lower_u = u_probe
    else:
        lower_u = u_bound

    upper_u: float | None = None
    while 1.0 - lower_u > GEOMETRY_U_TOL:
        trial_u = lower_u + (1.0 - lower_u) / 2.0
        assessment = evaluator(trial_u)
        if assessment.is_feasible:
            upper_u = trial_u
            break
        lower_u = trial_u

    if upper_u is None:
        total_reflux = evaluator(1.0)
        raise NoPhysicalSeparationError(
            "La separación no tiene una geometría operativa factible a reflujo finito"
            if total_reflux.is_feasible
            else "La separación no es factible ni siquiera a reflujo total"
        )

    while upper_u - lower_u > GEOMETRY_U_TOL:
        midpoint = (lower_u + upper_u) / 2.0
        assessment = evaluator(midpoint)
        if assessment.is_feasible:
            upper_u = midpoint
        else:
            lower_u = midpoint
        if (
            assessment.is_feasible
            and abs(_minimum_assessment_margin(assessment)) <= GEOMETRY_MARGIN_TOL
        ):
            upper_u = midpoint
            break
    if upper_u >= 1.0:
        raise NoPhysicalSeparationError(
            "La separación solo sería factible en el límite de reflujo total"
        )
    return upper_u / (1.0 - upper_u)


def _reject(
    candidate: MinimumRefluxCandidate,
    reason,
) -> MinimumRefluxCandidate:
    return replace(
        candidate,
        status=MinimumRefluxCandidateStatus.REJECTED,
        rejection_reason=reason,
    )


def _classify_candidate(
    candidate: MinimumRefluxCandidate,
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    *,
    distillate_flow_kmol_h: float,
    q: float,
    flow_limits: RefluxFlowLimits,
) -> MinimumRefluxCandidate:
    from .models import CandidateRejectionReason

    values = (candidate.r_value, candidate.x, candidate.y)
    if any(value is None or not math.isfinite(value) for value in values):
        return _reject(candidate, CandidateRejectionReason.NONFINITE_VALUE)
    if not all(-COORDINATE_TOL <= value <= 1.0 + COORDINATE_TOL for value in (candidate.x, candidate.y)):
        return _reject(candidate, CandidateRejectionReason.COORDINATE_OUT_OF_DOMAIN)
    if candidate.r_value < -REFLUX_TOL:
        return _reject(candidate, CandidateRejectionReason.NEGATIVE_REFLUX)
    flows = calculate_internal_flows(
        feed_flow_kmol_h=inputs.feed_flow_kmol_h,
        distillate_flow_kmol_h=distillate_flow_kmol_h,
        q=q,
        reflux=max(0.0, candidate.r_value),
    )
    flow_checks = (
        (
            flows.vapor_stripping_kmol_h,
            CandidateRejectionReason.NEGATIVE_STRIPPING_VAPOR_FLOW,
            flow_limits.r_vapor_stripping,
        ),
        (
            flows.liquid_stripping_kmol_h,
            CandidateRejectionReason.NEGATIVE_STRIPPING_LIQUID_FLOW,
            flow_limits.r_liquid_stripping,
        ),
        (
            flows.liquid_rectifying_kmol_h,
            CandidateRejectionReason.NEGATIVE_RECTIFYING_LIQUID_FLOW,
            flow_limits.r_liquid_rectifying,
        ),
        (
            flows.vapor_rectifying_kmol_h,
            CandidateRejectionReason.NEGATIVE_RECTIFYING_VAPOR_FLOW,
            flow_limits.r_vapor_rectifying,
        ),
    )
    for flow, reason, limit in flow_checks:
        if flow < -FLOW_TOL_KMOL_H or (
            flow <= FLOW_TOL_KMOL_H
            and abs(candidate.r_value - limit) <= REFLUX_TOL
        ):
            return _reject(candidate, reason)

    assessment = evaluate_operating_geometry(
        model,
        inputs,
        feed_line,
        max(0.0, candidate.r_value),
    )
    if not assessment.is_feasible:
        rejection_by_failure = {
            "invalid_feed_intersection": (
                CandidateRejectionReason.INVALID_FEED_INTERSECTION
            ),
            "invalid_rectifying_geometry": (
                CandidateRejectionReason.INVALID_RECTIFYING_GEOMETRY
            ),
            "invalid_stripping_geometry": (
                CandidateRejectionReason.INVALID_STRIPPING_GEOMETRY
            ),
        }
        return _reject(
            candidate,
            rejection_by_failure.get(
                assessment.failure_reason,
                CandidateRejectionReason.NONFINITE_VALUE,
            ),
        )
    if (
        candidate.kind is MinimumRefluxCandidateKind.RECTIFYING_TANGENCY
        and candidate.x < assessment.feed_intersection_x - COORDINATE_TOL
    ) or (
        candidate.kind is MinimumRefluxCandidateKind.STRIPPING_TANGENCY
        and candidate.x > assessment.feed_intersection_x + COORDINATE_TOL
    ):
        return _reject(candidate, CandidateRejectionReason.WRONG_SECTION)
    return replace(
        candidate,
        status=MinimumRefluxCandidateStatus.APPLICABLE,
        rejection_reason=None,
    )


def _finite_difference(function: Callable[[float], float], x_value: float) -> float:
    step = min(DERIVATIVE_STEP, 0.25)
    if x_value <= step:
        return (
            -3.0 * function(x_value)
            + 4.0 * function(x_value + step)
            - function(x_value + 2.0 * step)
        ) / (2.0 * step)
    if x_value >= 1.0 - step:
        return (
            3.0 * function(x_value)
            - 4.0 * function(x_value - step)
            + function(x_value - 2.0 * step)
        ) / (2.0 * step)
    return (function(x_value + step) - function(x_value - step)) / (2.0 * step)


def _deduplicate(values: list[float]) -> tuple[float, ...]:
    unique: list[float] = []
    for value in sorted(values):
        if not unique or abs(value - unique[-1]) > COORDINATE_TOL:
            unique.append(value)
    return tuple(unique)


def _find_roots(
    function: Callable[[float], float],
    *,
    residual_tolerance: float,
    lower: float = 0.0,
    upper: float = 1.0,
) -> tuple[float, ...]:
    coordinates = {
        lower + (upper - lower) * index / ADAPTIVE_INITIAL_INTERVALS
        for index in range(ADAPTIVE_INITIAL_INTERVALS + 1)
    }

    for _ in range(ADAPTIVE_MAX_DEPTH):
        ordered = sorted(coordinates)
        additions: set[float] = set()
        for left_x, right_x in zip(ordered, ordered[1:]):
            midpoint = (left_x + right_x) / 2.0
            left_value = function(left_x)
            midpoint_value = function(midpoint)
            right_value = function(right_x)
            if not all(
                math.isfinite(value)
                for value in (left_value, midpoint_value, right_value)
            ):
                continue
            left_slope = (midpoint_value - left_value) / (midpoint - left_x)
            right_slope = (right_value - midpoint_value) / (right_x - midpoint)
            curvature = abs(
                midpoint_value - (left_value + right_value) / 2.0
            )
            scale = max(
                abs(left_value),
                abs(midpoint_value),
                abs(right_value),
                residual_tolerance,
            )
            needs_refinement = (
                left_value * midpoint_value <= 0.0
                or midpoint_value * right_value <= 0.0
                or left_slope * right_slope <= 0.0
                or abs(midpoint_value)
                < 0.5 * min(abs(left_value), abs(right_value))
                or curvature > max(residual_tolerance, 0.05 * scale)
            )
            if needs_refinement:
                additions.add(midpoint)
        if not additions:
            break
        coordinates.update(additions)

    ordered = sorted(coordinates)
    stationary_points: list[float] = []
    derivative_values = tuple(
        _finite_difference(function, x_value) for x_value in ordered
    )
    for left_x, right_x, left_value, right_value in zip(
        ordered,
        ordered[1:],
        derivative_values,
        derivative_values[1:],
    ):
        if not math.isfinite(left_value) or not math.isfinite(right_value):
            continue
        if abs(left_value) <= 1e-14:
            stationary_points.append(left_x)
        elif left_value * right_value < 0.0:
            stationary_points.append(
                brentq(
                    lambda value: _finite_difference(function, value),
                    left_x,
                    right_x,
                )
            )

    search_points = sorted({*ordered, *stationary_points})
    roots: list[float] = []
    for x_value in (lower, upper, *stationary_points):
        value = function(x_value)
        if math.isfinite(value) and abs(value) <= residual_tolerance:
            roots.append(x_value)
    for left_x, right_x in zip(search_points, search_points[1:]):
        left_value = function(left_x)
        right_value = function(right_x)
        if not math.isfinite(left_value) or not math.isfinite(right_value):
            continue
        if left_value * right_value < 0.0:
            roots.append(brentq(function, left_x, right_x))

    return _deduplicate(roots)


def _implied_reflux(
    x_value: float,
    y_value: float,
    distillate_x: float,
) -> float:
    coordinate_denominator = x_value - distillate_x
    if abs(coordinate_denominator) <= COORDINATE_TOL:
        return math.nan
    slope = (y_value - distillate_x) / coordinate_denominator
    reflux_denominator = 1.0 - slope
    if abs(reflux_denominator) <= COORDINATE_TOL:
        return math.nan
    return slope / reflux_denominator


def find_feed_pinch_candidates(
    model: BinaryEquilibriumModel,
    feed_line: OperatingLine,
    inputs: McCabeInputs,
) -> tuple[MinimumRefluxCandidate, ...]:
    if feed_line.vertical_x is not None:
        roots = (feed_line.vertical_x,)
    else:
        roots = _find_roots(
            lambda x_value: model.equilibrium_y(x_value) - feed_line.y(x_value),
            residual_tolerance=ROOT_RESIDUAL_TOL,
        )
    candidates = []
    for x_value in roots:
        y_value = model.equilibrium_y(x_value)
        candidates.append(
            MinimumRefluxCandidate(
                kind=MinimumRefluxCandidateKind.FEED_PINCH,
                section="feed",
                r_value=_implied_reflux(
                    x_value,
                    y_value,
                    inputs.distillate_x_a,
                ),
                x=x_value,
                y=y_value,
                status=MinimumRefluxCandidateStatus.DISCOVERED,
            )
        )
    return tuple(candidates)


def _rectifying_tangency_candidates(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
) -> tuple[MinimumRefluxCandidate, ...]:
    x_d = inputs.distillate_x_a

    def residual(x_value: float) -> float:
        if abs(x_value - x_d) <= COORDINATE_TOL:
            return math.nan
        y_value = model.equilibrium_y(x_value)
        return _finite_difference(model.equilibrium_y, x_value) - (
            (y_value - x_d) / (x_value - x_d)
        )

    exclusion = 2.0 * DERIVATIVE_STEP
    roots = _deduplicate(
        [
            *_find_roots(
                residual,
                residual_tolerance=TANGENCY_RESIDUAL_TOL,
                lower=0.0,
                upper=max(0.0, x_d - exclusion),
            ),
            *_find_roots(
                residual,
                residual_tolerance=TANGENCY_RESIDUAL_TOL,
                lower=min(1.0, x_d + exclusion),
                upper=1.0,
            ),
        ]
    )
    return tuple(
        MinimumRefluxCandidate(
            kind=MinimumRefluxCandidateKind.RECTIFYING_TANGENCY,
            section="rectification",
            r_value=_implied_reflux(
                x_value,
                model.equilibrium_y(x_value),
                x_d,
            ),
            x=x_value,
            y=model.equilibrium_y(x_value),
            status=MinimumRefluxCandidateStatus.DISCOVERED,
        )
        for x_value in roots
        if abs(x_value - x_d) > COORDINATE_TOL
    )


def _stripping_tangency_candidates(
    model: BinaryEquilibriumModel,
    feed_line: OperatingLine,
    inputs: McCabeInputs,
) -> tuple[MinimumRefluxCandidate, ...]:
    x_w = inputs.bottoms_x_a

    def residual(x_value: float) -> float:
        if abs(x_value - x_w) <= COORDINATE_TOL:
            return math.nan
        y_value = model.equilibrium_y(x_value)
        return _finite_difference(model.equilibrium_y, x_value) - (
            (y_value - x_w) / (x_value - x_w)
        )

    exclusion = 2.0 * DERIVATIVE_STEP
    roots = _deduplicate(
        [
            *_find_roots(
                residual,
                residual_tolerance=TANGENCY_RESIDUAL_TOL,
                lower=0.0,
                upper=max(0.0, x_w - exclusion),
            ),
            *_find_roots(
                residual,
                residual_tolerance=TANGENCY_RESIDUAL_TOL,
                lower=min(1.0, x_w + exclusion),
                upper=1.0,
            ),
        ]
    )
    candidates: list[MinimumRefluxCandidate] = []
    for x_value in roots:
        if abs(x_value - x_w) <= COORDINATE_TOL:
            continue
        y_value = model.equilibrium_y(x_value)
        tangent_slope = _finite_difference(model.equilibrium_y, x_value)
        tangent_intercept = y_value - tangent_slope * x_value
        if feed_line.vertical_x is not None:
            intersection_x = feed_line.vertical_x
            intersection_y = tangent_slope * intersection_x + tangent_intercept
        else:
            denominator = tangent_slope - feed_line.slope
            if abs(denominator) <= COORDINATE_TOL:
                intersection_x = math.nan
                intersection_y = math.nan
            else:
                intersection_x = (
                    feed_line.intercept - tangent_intercept
                ) / denominator
                intersection_y = feed_line.y(intersection_x)
        candidates.append(
            MinimumRefluxCandidate(
                kind=MinimumRefluxCandidateKind.STRIPPING_TANGENCY,
                section="stripping",
                r_value=_implied_reflux(
                    intersection_x,
                    intersection_y,
                    inputs.distillate_x_a,
                ),
                x=x_value,
                y=y_value,
                status=MinimumRefluxCandidateStatus.DISCOVERED,
            )
        )
    return tuple(candidates)


def find_tangency_candidates(
    model: BinaryEquilibriumModel,
    feed_line: OperatingLine,
    inputs: McCabeInputs,
) -> tuple[MinimumRefluxCandidate, ...]:
    return tuple(
        sorted(
            (
                *_rectifying_tangency_candidates(model, inputs),
                *_stripping_tangency_candidates(model, feed_line, inputs),
            ),
            key=lambda candidate: (candidate.kind.value, candidate.x),
        )
    )


def _select_provisional_bound(
    candidates: tuple[MinimumRefluxCandidate, ...],
    flow_limits: RefluxFlowLimits,
) -> tuple[float, MinimumRefluxConstraint]:
    constraint_by_kind = {
        MinimumRefluxCandidateKind.FEED_PINCH: MinimumRefluxConstraint.FEED_PINCH,
        MinimumRefluxCandidateKind.RECTIFYING_TANGENCY: (
            MinimumRefluxConstraint.RECTIFYING_TANGENCY
        ),
        MinimumRefluxCandidateKind.STRIPPING_TANGENCY: (
            MinimumRefluxConstraint.STRIPPING_TANGENCY
        ),
    }
    provisional_reflux = flow_limits.r_min_flow
    controlling_constraint = flow_limits.controlling_constraint
    for candidate in candidates:
        if (
            candidate.status is MinimumRefluxCandidateStatus.APPLICABLE
            and candidate.r_value > provisional_reflux + REFLUX_TOL
        ):
            provisional_reflux = candidate.r_value
            controlling_constraint = constraint_by_kind[candidate.kind]
    return provisional_reflux, controlling_constraint


def calculate_minimum_reflux(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    *,
    distillate_flow_kmol_h: float,
    q: float,
) -> MinimumRefluxResult:
    flow_limits = calculate_reflux_flow_limits(
        feed_flow_kmol_h=inputs.feed_flow_kmol_h,
        distillate_flow_kmol_h=distillate_flow_kmol_h,
        q=q,
    )
    discovered = (
        *find_feed_pinch_candidates(model, feed_line, inputs),
        *find_tangency_candidates(model, feed_line, inputs),
    )
    candidates = tuple(
        _classify_candidate(
            candidate,
            model,
            inputs,
            feed_line,
            distillate_flow_kmol_h=distillate_flow_kmol_h,
            q=q,
            flow_limits=flow_limits,
        )
        for candidate in discovered
    )
    provisional_reflux, controlling_constraint = _select_provisional_bound(
        candidates,
        flow_limits,
    )

    effective_reflux = _search_global_geometry_boundary(
        provisional_reflux,
        lambda u_value: _operating_geometry_at_u(
            model,
            inputs,
            feed_line,
            u_value,
        ),
    )
    if effective_reflux > provisional_reflux + REFLUX_TOL:
        controlling_constraint = MinimumRefluxConstraint.GLOBAL_OPERATING_GEOMETRY

    pinch_values = tuple(
        candidate.r_value
        for candidate in candidates
        if candidate.kind is MinimumRefluxCandidateKind.FEED_PINCH
        and math.isfinite(candidate.r_value)
    )
    tangency_values = tuple(
        candidate.r_value
        for candidate in candidates
        if candidate.kind
        in {
            MinimumRefluxCandidateKind.RECTIFYING_TANGENCY,
            MinimumRefluxCandidateKind.STRIPPING_TANGENCY,
        }
        and math.isfinite(candidate.r_value)
    )
    slope = effective_reflux / (effective_reflux + 1.0)
    intercept = inputs.distillate_x_a / (effective_reflux + 1.0)
    return MinimumRefluxResult(
        candidates=candidates,
        r_min_pinch=max(pinch_values, default=None),
        r_min_tangency=max(tangency_values, default=None),
        r_min_flow=flow_limits.r_min_flow,
        r_min_effective=effective_reflux,
        controlling_constraint=controlling_constraint,
        minimum_line=OperatingLine("Rmin", slope, intercept),
        flow_limits=flow_limits,
    )

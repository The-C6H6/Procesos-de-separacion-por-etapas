"""Sufficient exact-polynomial evidence for a fixed-pinch ray obstruction.

This module assesses geometry only. It has no phase flows and does not select a
global minimum or reject a physical design; those checks belong downstream.
"""

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from math import comb, hypot, isfinite
from numbers import Real

from .models import CartesianPoint
from .polynomial_geometry import CartesianPolynomialSpan
from .tolerances import GEOMETRIC_RESIDUAL_TOL, ROOT_ADAPTIVE_MAX_DEPTH, ROOT_PARAMETER_WIDTH_TOL


class BarrierStatus(StrEnum):
    NUMERICALLY_SUPPORTED = "numerically_supported"
    OUTSIDE_DESIGN_INTERVAL = "outside_design_interval"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True, slots=True)
class FixedRayBarrierAssessment:
    status: BarrierStatus
    reason: str
    inspected_parameter_ranges: tuple[tuple[str, float, float], ...]
    candidate_enclosure: tuple[float, float]
    maximum_normalized_near_ray_residual: float | None


_MAX_NODES = 65536


def _q(value) -> Fraction:
    return value if isinstance(value, Fraction) else Fraction.from_float(float(value))


def _polynomial_value(span, parameter, coordinates):
    offset = (Fraction.from_float(float(parameter)) - Fraction.from_float(span.lower)) / (
        Fraction.from_float(span.upper) - Fraction.from_float(span.lower)
    )
    coefficients = span.x_coefficients if coordinates == "x" else span.y_coefficients
    return _compose(coefficients, offset, Fraction(0))[0]


def _finite(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def _validate_spans(spans, name: str) -> tuple[CartesianPolynomialSpan, ...]:
    try:
        result = tuple(spans)
    except TypeError as exc:
        raise ValueError(f"{name} must be a sequence of polynomial spans") from exc
    if any(not isinstance(span, CartesianPolynomialSpan) for span in result):
        raise ValueError(f"{name} must contain polynomial spans")
    return result


def _covering(spans, lower: float, upper: float) -> tuple[CartesianPolynomialSpan, ...] | None:
    if lower > upper:
        return ()
    selected = tuple(s for s in spans if s.upper >= lower and s.lower <= upper)
    if not selected or selected[0].lower > lower or selected[-1].upper < upper:
        return None
    cursor = lower
    for span in selected:
        if span.lower > cursor:
            return None
        cursor = max(cursor, span.upper)
    return selected if cursor >= upper else None


def _compose(coefficients, offset: Fraction, scale: Fraction):
    result = [Fraction(0)] * len(coefficients)
    for power, raw in enumerate(coefficients):
        coefficient = Fraction.from_float(float(raw))
        for out_power in range(power + 1):
            result[out_power] += coefficient * comb(power, out_power) * offset ** (power - out_power) * scale ** out_power
    return tuple(result)


def _linear_polynomial(span, lower, upper, dx, dy, px, py, *, cross):
    dx, dy, px, py = _q(dx), _q(dy), _q(px), _q(py)
    old_width = Fraction.from_float(span.upper) - Fraction.from_float(span.lower)
    width = Fraction.from_float(upper) - Fraction.from_float(lower)
    offset = (Fraction.from_float(lower) - Fraction.from_float(span.lower)) / old_width
    scale = width / old_width
    x = _compose(span.x_coefficients, offset, scale)
    y = _compose(span.y_coefficients, offset, scale)
    degree = max(len(x), len(y))
    x += (Fraction(0),) * (degree - len(x))
    y += (Fraction(0),) * (degree - len(y))
    x = (x[0] - px, *x[1:])
    y = (y[0] - py, *y[1:])
    if cross:
        return tuple(dx * yi - dy * xi for xi, yi in zip(x, y))
    return tuple(dx * xi + dy * yi for xi, yi in zip(x, y))


def _bernstein(power):
    degree = len(power) - 1
    return tuple(
        sum(power[i] * Fraction(comb(k, i), comb(degree, i)) for i in range(k + 1))
        for k in range(degree + 1)
    )


def _split_bernstein(values):
    rows = [tuple(values)]
    while len(rows[-1]) > 1:
        row = rows[-1]
        rows.append(tuple((a + b) / 2 for a, b in zip(row, row[1:])))
    left = tuple(row[0] for row in rows)
    right = tuple(row[-1] for row in reversed(rows))
    return left, right


def _certify(values, sign: int, *, allow_left_zero=False, allow_right_zero=False):
    """Prove strict sign on an interval, allowing exact zeros only at ends."""
    budget = [_MAX_NODES]

    def visit(coefficients, depth, left_edge, right_edge):
        budget[0] -= 1
        if budget[0] < 0 or depth > ROOT_ADAPTIVE_MAX_DEPTH:
            return False
        scaled = tuple(sign * value for value in coefficients)
        if all(value > 0 for value in scaled):
            return True
        # Endpoint Bernstein values are actual polynomial values. Interior
        # coefficients only bound the range, so mixed hulls must be subdivided.
        if scaled[0] < 0 or scaled[-1] < 0:
            return False
        # A convex-hull endpoint coefficient can be zero without an interior
        # zero only when the polynomial evaluates exactly to zero at that end.
        if all(value >= 0 for value in scaled):
            left_ok = left_edge and allow_left_zero and scaled[0] == 0
            right_ok = right_edge and allow_right_zero and scaled[-1] == 0
            interior = scaled[1:-1]
            if all(value > 0 for value in interior) and (left_ok or scaled[0] > 0) and (right_ok or scaled[-1] > 0):
                return True
        if depth == ROOT_ADAPTIVE_MAX_DEPTH:
            return False
        left, right = _split_bernstein(coefficients)
        return visit(left, depth + 1, left_edge, False) and visit(right, depth + 1, False, right_edge)

    return visit(_bernstein(values), 0, True, True)


def _range(spans, lower, upper, dx, dy, px, py, is_cross, sign, *, allow_start_zero=False, allow_end_zero=False):
    if upper < lower:
        return False
    if upper == lower:
        for span in spans:
            if span.lower <= lower <= span.upper:
                old_width = Fraction.from_float(span.upper) - Fraction.from_float(span.lower)
                offset = (Fraction.from_float(lower) - Fraction.from_float(span.lower)) / old_width
                x = _compose(span.x_coefficients, offset, Fraction(0))[0] - _q(px)
                y = _compose(span.y_coefficients, offset, Fraction(0))[0] - _q(py)
                if is_cross:
                    value = _q(dx) * y - _q(dy) * x
                else:
                    value = _q(dx) * x + _q(dy) * y
                if sign * value <= 0:
                    return False
        return any(span.lower <= lower <= span.upper for span in spans)
    for span in spans:
        a, b = max(lower, span.lower), min(upper, span.upper)
        if b <= a:
            continue
        coefficients = _linear_polynomial(span, a, b, dx, dy, px, py, cross=is_cross)
        if not _certify(
            coefficients,
            sign,
            allow_left_zero=allow_start_zero and a == lower,
            allow_right_zero=allow_end_zero and b == upper,
        ):
            return False
    return True


def _residual(spans, lower, upper, dx, dy, px, py):
    scale = Fraction.from_float(hypot(dx, dy))
    if scale == 0:
        return float("inf")
    dx_q, dy_q = _q(dx), _q(dy)
    px_q, py_q = _q(px), _q(py)
    maximum = Fraction(0)
    for span in spans:
        a, b = max(lower, span.lower), min(upper, span.upper)
        if b < a:
            continue
        if a == b:
            old_width = Fraction.from_float(span.upper) - Fraction.from_float(span.lower)
            offset = (Fraction.from_float(a) - Fraction.from_float(span.lower)) / old_width
            x = _compose(span.x_coefficients, offset, Fraction(0))[0] - px_q
            y = _compose(span.y_coefficients, offset, Fraction(0))[0] - py_q
            value = dx_q * y - dy_q * x
            maximum = max(maximum, abs(value))
            continue
        coefficients = _linear_polynomial(span, a, b, dx, dy, px, py, cross=True)
        hull = _bernstein(coefficients)
        maximum = max(maximum, max(abs(value) for value in hull))
    return float(maximum / scale)


def assess_fixed_ray_barrier(
    extract_spans,
    raffinate_spans,
    *,
    operating_point: CartesianPoint,
    pinch_parameter: float,
    pinch_parameter_interval: tuple[float, float],
    target_parameter: float,
    first_extract_parameter: float,
) -> FixedRayBarrierAssessment:
    """Assess whole supported branch sides for a sufficient fixed-ray barrier."""
    extract = _validate_spans(extract_spans, "extract_spans")
    raffinate = _validate_spans(raffinate_spans, "raffinate_spans")
    if not isinstance(operating_point, CartesianPoint):
        raise ValueError("operating_point must be a CartesianPoint")
    t = _finite(pinch_parameter, "pinch_parameter")
    target = _finite(target_parameter, "target_parameter")
    start = _finite(first_extract_parameter, "first_extract_parameter")
    try:
        if len(pinch_parameter_interval) != 2:
            raise ValueError
        lo, hi = (_finite(value, "pinch_parameter_interval") for value in pinch_parameter_interval)
    except (TypeError, ValueError) as exc:
        raise ValueError("pinch_parameter_interval must be a finite ordered pair") from exc
    if lo > hi or hi - lo > ROOT_PARAMETER_WIDTH_TOL or not lo <= t <= hi:
        raise ValueError("pinch enclosure must contain the estimate and meet the root width tolerance")
    enclosure = (lo, hi)
    inspected = tuple(
        (name, spans[0].lower, spans[-1].upper)
        for name, spans in (("extract", extract), ("raffinate", raffinate))
        if spans
    )
    if not extract or not raffinate:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "A branch has no polynomial support", inspected, enclosure, None)
    if any(current.lower != previous.upper for spans in (extract, raffinate) for previous, current in zip(spans, spans[1:])):
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Branch support contains a gap or overlap", inspected, enclosure, None)
    if target >= start:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Only downward parameter progression is supported", inspected, enclosure, None)
    if t < extract[0].lower or t > extract[-1].upper:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Pinch lies outside extract support", inspected, enclosure, None)
    if t < raffinate[0].lower or t > raffinate[-1].upper:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Pinch lies outside raffinate support", inspected, enclosure, None)
    if not extract[0].lower <= start <= extract[-1].upper or not raffinate[0].lower <= target <= raffinate[-1].upper:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Design endpoint lies outside its branch support", inspected, enclosure, None)
    if t <= target or t >= start:
        if hi <= target or lo >= start:
            return FixedRayBarrierAssessment(BarrierStatus.OUTSIDE_DESIGN_INTERVAL, "Pinch enclosure is outside this target-to-first-extract interval", inspected, enclosure, None)
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Pinch estimate is outside the design interval but its enclosure overlaps it", inspected, enclosure, None)
    if hi <= target or lo >= start:
        return FixedRayBarrierAssessment(BarrierStatus.OUTSIDE_DESIGN_INTERVAL, "Pinch enclosure is outside this target-to-first-extract interval", inspected, enclosure, None)
    if lo <= target or hi >= start:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Pinch enclosure is not strictly inside the design interval", inspected, enclosure, None)
    if _covering(extract, extract[0].lower, lo) is None or _covering(raffinate, hi, raffinate[-1].upper) is None:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Branch support is missing on a required complete side", inspected, enclosure, None)
    if _covering(extract, lo, hi) is None or _covering(raffinate, lo, hi) is None:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Candidate enclosure is not covered by both branches", inspected, enclosure, None)
    pinch_span = extract[next(i for i, span in enumerate(extract) if span.lower <= t <= span.upper)]
    dx = _polynomial_value(pinch_span, t, "x") - Fraction.from_float(operating_point.x)
    dy = _polynomial_value(pinch_span, t, "y") - Fraction.from_float(operating_point.y)
    ray_length = hypot(float(dx), float(dy))
    if not isfinite(ray_length) or ray_length == 0:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Operating point and pinch extract are degenerate", inspected, enclosure, None)
    # Orient the extract side from its far endpoint; an ambiguous endpoint is
    # deliberately unresolved instead of selecting an arbitrary orientation.
    far_span = extract[0]
    far_x = _polynomial_value(far_span, far_span.lower, "x") - Fraction.from_float(operating_point.x)
    far_y = _polynomial_value(far_span, far_span.lower, "y") - Fraction.from_float(operating_point.y)
    far_cross = dx * far_y - dy * far_x
    if far_cross == 0:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Far extract endpoint does not determine ray orientation", inspected, enclosure, None)
    extract_sign = 1 if far_cross > 0 else -1
    cross_e = lambda spans, a, b, sign, startzero=False, endzero=False: _range(
        spans, a, b, dx, dy, operating_point.x, operating_point.y, True, sign,
        allow_start_zero=startzero, allow_end_zero=endzero,
    )
    dot_e = lambda spans, a, b: _range(spans, a, b, dx, dy, operating_point.x, operating_point.y, False, 1)
    candidates = []
    for spans in (extract, raffinate):
        candidates.extend(span for span in spans if span.upper >= lo and span.lower <= hi)
    residual = _residual(tuple(candidates), lo, hi, dx, dy, operating_point.x, operating_point.y)
    if not isfinite(residual) or residual > GEOMETRIC_RESIDUAL_TOL:
        return FixedRayBarrierAssessment(BarrierStatus.UNRESOLVED, "Candidate enclosure ray residual exceeds tolerance", inspected, enclosure, residual)
    supported = (
        cross_e(extract, extract[0].lower, lo, extract_sign, endzero=True)
        and cross_e(raffinate, hi, raffinate[-1].upper, -extract_sign, startzero=True)
        and dot_e(extract, extract[0].lower, lo)
        and dot_e(raffinate, hi, raffinate[-1].upper)
        and dot_e(extract, lo, hi)
        and dot_e(raffinate, lo, hi)
    )
    status = BarrierStatus.NUMERICALLY_SUPPORTED if supported else BarrierStatus.UNRESOLVED
    reason = "Whole supported branch sides satisfy opposite-side and open-halfplane signs" if supported else "A whole-interval sign could not be certified within bounded subdivision"
    return FixedRayBarrierAssessment(status, reason, inspected, enclosure, residual)

from dataclasses import FrozenInstanceError
from math import nextafter
import numpy as np
import pytest
from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import TernaryGeometryError
from destilacion_playstore.features.hunter_nash.domain.equilibrium import BinodalBranch
from destilacion_playstore.features.hunter_nash.domain.geometry import (
    cartesian_to_ternary,
    line_intersection,
    lever_rule_flows,
    ternary_to_cartesian,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    CartesianLine,
    CartesianPoint,
    ComponentRole,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.polynomial_geometry import CartesianPolynomialSpan
from destilacion_playstore.features.hunter_nash.domain.pinch_envelope import (
    PinchEnvelopeSpan,
    build_pinch_envelope_spans,
    isolate_pinch_envelope_roots,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    COORDINATE_TOL,
    GEOMETRIC_RESIDUAL_TOL,
)


class PolynomialModel:
    def __init__(self, extract, raffinate):
        self.extract = tuple(extract)
        self.raffinate = tuple(raffinate)

    def cartesian_polynomial_spans(self, branch):
        return self.extract if branch is BinodalBranch.EXTRACT else self.raffinate


def _span(lower, upper, x, y=(0.0,), origin=TieLineOrigin.INTERPOLATED):
    return CartesianPolynomialSpan(lower, upper, tuple(x), tuple(y), origin)


def _poly_value(coefficients, z):
    return sum(value * z**power for power, value in enumerate(coefficients))


def _det(first, second):
    return first[0] * second[1] - first[1] * second[0]


def test_pairs_differently_partitioned_spans_and_rebases_both_curves():
    extract = (
        _span(0.0, 0.4, (1.0, 2.0), (2.0, -1.0), TieLineOrigin.EXPERIMENTAL),
        _span(0.4, 1.0, (3.0, 1.2), (1.0, -0.6), TieLineOrigin.EXTRAPOLATED),
    )
    raffinate = (
        _span(0.0, 0.25, (0.0, 4.0), (1.0, 0.0), TieLineOrigin.INTERPOLATED),
        _span(0.25, 0.7, (4.0, 2.0), (1.0, 0.0), TieLineOrigin.EXPERIMENTAL),
        _span(0.7, 1.0, (6.0, 1.0), (1.0, 0.0), TieLineOrigin.EXTRAPOLATED),
    )
    result = build_pinch_envelope_spans(
        PolynomialModel(extract, raffinate), CartesianPoint(0.0, 2.0), CartesianPoint(3.0, 0.0)
    )

    assert [(span.lower, span.upper) for span in result] == pytest.approx(
        [(0.0, 0.25), (0.25, 0.4), (0.4, 0.7), (0.7, 1.0)]
    )
    for span in result:
        assert span.extract.lower == span.raffinate.lower == span.lower
        assert span.extract.upper == span.raffinate.upper == span.upper
        assert span.extract.origin == next(s.origin for s in extract if s.lower <= span.lower and span.upper <= s.upper)
        assert span.raffinate.origin == next(s.origin for s in raffinate if s.lower <= span.lower and span.upper <= s.upper)
        for z in (0.0, 0.31, 0.5, 1.0):
            t = span.lower + z * (span.upper - span.lower)
            for original, rebased in ((extract, span.extract), (raffinate, span.raffinate)):
                source = next(s for s in original if s.lower <= t <= s.upper)
                old_z = (t - source.lower) / (source.upper - source.lower)
                assert (_poly_value(rebased.x_coefficients, z), _poly_value(rebased.y_coefficients, z)) == pytest.approx(
                    (_poly_value(source.x_coefficients, old_z), _poly_value(source.y_coefficients, old_z)),
                    abs=1e-12,
                )
    assert all(a.upper == b.lower for a, b in zip(result, result[1:]))


def test_adjacent_float_partition_is_preserved_without_a_width_cutoff():
    cut = 0.5
    prior = nextafter(cut, 0.0)
    extract = (_span(0.0, 1.0, (0.0, 1.0)),)
    raffinate = (
        _span(0.0, prior, (0.0, 1.0)),
        _span(prior, cut, (prior, 0.0), origin=TieLineOrigin.EXPERIMENTAL),
        _span(cut, 1.0, (cut, 0.0), origin=TieLineOrigin.EXTRAPOLATED),
    )
    result = build_pinch_envelope_spans(
        PolynomialModel(extract, raffinate), CartesianPoint(0.0, 0.0), CartesianPoint(1.0, 1.0)
    )
    assert len(result) == 3
    assert result[1].lower == prior and result[1].upper == cut
    assert result[1].raffinate.origin is TieLineOrigin.EXPERIMENTAL
    assert result[2].raffinate.origin is TieLineOrigin.EXTRAPOLATED


def test_output_covers_only_the_shared_branch_domain():
    model = PolynomialModel(
        (_span(0.2, 0.8, (1.0,)),),
        (_span(0.0, 0.6, (2.0,)),),
    )
    spans = build_pinch_envelope_spans(model, CartesianPoint(0, 0), CartesianPoint(1, 1))
    assert [(span.lower, span.upper) for span in spans] == [(0.2, 0.6)]


def test_numerator_denominator_and_stationary_residual_use_local_z_and_correct_width():
    e = _span(2.0, 5.0, (0.5, 1.0, 0.25), (1.0, -0.5))
    r = _span(2.0, 5.0, (2.0, -0.25), (-1.0, 0.75, 0.1))
    solvent = CartesianPoint(-0.3, 0.4)
    target = CartesianPoint(1.2, -0.2)
    (span,) = build_pinch_envelope_spans(PolynomialModel((e,), (r,)), solvent, target)

    for z in (0.0, 0.37, 1.0):
        ev = (_poly_value(span.extract.x_coefficients, z), _poly_value(span.extract.y_coefficients, z))
        rv = (_poly_value(span.raffinate.x_coefficients, z), _poly_value(span.raffinate.y_coefficients, z))
        v = (target.x - solvent.x, target.y - solvent.y)
        w = (rv[0] - ev[0], rv[1] - ev[1])
        assert _poly_value(span.numerator_coefficients, z) == pytest.approx(_det((ev[0]-solvent.x, ev[1]-solvent.y), w))
        assert _poly_value(span.denominator_coefficients, z) == pytest.approx(_det(v, w))
        n_prime = sum(i * c * z ** (i - 1) for i, c in enumerate(span.numerator_coefficients) if i)
        d_prime = sum(i * c * z ** (i - 1) for i, c in enumerate(span.denominator_coefficients) if i)
        h_value = _poly_value(span.stationary_coefficients, z)
        assert h_value == pytest.approx(n_prime * _poly_value(span.denominator_coefficients, z) - _poly_value(span.numerator_coefficients, z) * d_prime)
        # d(N/D)/dt = H / (D^2 * interval width).
        ratio_t_derivative = h_value / (_poly_value(span.denominator_coefficients, z) ** 2 * 3.0)
        assert ratio_t_derivative == pytest.approx(h_value / (_poly_value(span.denominator_coefficients, z) ** 2 * (span.upper-span.lower)))
    z = 0.37
    step = 1e-6

    def independent_ratio(local):
        extract_xy = tuple(_poly_value(coeffs, local) for coeffs in (span.extract.x_coefficients, span.extract.y_coefficients))
        raffinate_xy = tuple(_poly_value(coeffs, local) for coeffs in (span.raffinate.x_coefficients, span.raffinate.y_coefficients))
        w = (raffinate_xy[0]-extract_xy[0], raffinate_xy[1]-extract_xy[1])
        return _det((extract_xy[0]-solvent.x, extract_xy[1]-solvent.y), w) / _det((target.x-solvent.x, target.y-solvent.y), w)

    numeric_global_derivative = (independent_ratio(z+step)-independent_ratio(z-step)) / (2*step*(span.upper-span.lower))
    algebra_global_derivative = _poly_value(span.stationary_coefficients, z) / (
        _poly_value(span.denominator_coefficients, z) ** 2 * (span.upper-span.lower)
    )
    assert algebra_global_derivative == pytest.approx(numeric_global_derivative, rel=2e-7)


def test_singular_denominator_and_identically_zero_stationary_polynomial_are_retained():
    # E-S and R-E are parallel, making D identically zero while N remains inspectable.
    e = _span(0.0, 1.0, (1.0,), (0.0,))
    r = _span(0.0, 1.0, (1.0,), (1.0,))
    (pole,) = build_pinch_envelope_spans(
        PolynomialModel((e,), (r,)), CartesianPoint(0.0, 0.0), CartesianPoint(0.0, 2.0)
    )
    assert pole.denominator_coefficients == pytest.approx((0.0,))
    assert pole.numerator_coefficients != (0.0,)
    assert pole.stationary_coefficients == pytest.approx((0.0,))

    # Parallel fixed v/w gives a constant N/D ratio and H=0 without a division.
    (constant,) = build_pinch_envelope_spans(
        PolynomialModel((_span(0, 1, (0,), (0,)),), (_span(0, 1, (0,), (1,)),)),
        CartesianPoint(0, 0), CartesianPoint(2, 0),
    )
    assert constant.denominator_coefficients == pytest.approx((2.0,))
    assert constant.stationary_coefficients == pytest.approx((0.0,))


def test_root_isolation_retains_academic_stationary_event_and_denominator_per_span(measured_part3_model):
    solvent = ternary_to_cartesian(TernaryComposition(0.0, 1.0, 0.0))
    target_composition = measured_part3_model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1
    )
    target = ternary_to_cartesian(target_composition)
    spans = build_pinch_envelope_spans(measured_part3_model, solvent, target)
    events = isolate_pinch_envelope_roots(spans)
    assert tuple(event.span for event in events) == spans
    candidates = [
        (event.span.lower + root.estimate * (event.span.upper - event.span.lower), event.span, root)
        for event in events for root in event.stationary.intervals
    ]
    t, span, root = min(candidates, key=lambda item: abs(item[0] - 0.8773355547135315))
    assert t == pytest.approx(0.8773355547135315, abs=2e-7)
    z = (t - span.lower) / (span.upper - span.lower)
    assert abs(_poly_value(span.stationary_coefficients, z)) < 1e-9
    assert span.lower + root.lower * (span.upper - span.lower) <= t
    assert t <= span.lower + root.upper * (span.upper - span.lower)


def test_root_events_keep_common_endpoint_provenance_and_identically_zero_flags():
    extract_a = _span(0.0, 0.5, (1.0,))
    raffinate_a = _span(0.0, 0.5, (2.0,))
    extract_b = _span(0.5, 1.0, (1.0,))
    raffinate_b = _span(0.5, 1.0, (2.0,))
    span_a = PinchEnvelopeSpan(0.0, 0.5, (0.0,), (1.0,), (-1.0, 1.0), extract_a, raffinate_a)
    span_b = PinchEnvelopeSpan(0.5, 1.0, (0.0,), (1.0,), (0.0, 1.0), extract_b, raffinate_b)
    span_zero = PinchEnvelopeSpan(0.5, 1.0, (0.0,), (1.0,), (0.0,), extract_b, raffinate_b)
    events = isolate_pinch_envelope_roots((span_a, span_b, span_zero))
    assert len(events) == 3
    assert events[0].span is span_a and events[1].span is span_b
    assert events[2].stationary.identically_zero
    assert events[0].stationary.intervals[0].estimate == 1.0
    assert events[1].stationary.intervals[0].estimate == 0.0
    assert events[0].span.upper == events[1].span.lower


def test_root_isolation_caps_local_tolerance_for_subnormal_span_width():
    upper = nextafter(0.0, 1.0)
    extract = _span(0.0, upper, (0.0,))
    raffinate = _span(0.0, upper, (1.0,))
    span = PinchEnvelopeSpan(0.0, upper, (0.0,), (1.0,), (-0.5, 1.0), extract, raffinate)
    (events,) = isolate_pinch_envelope_roots((span,))
    assert events.span is span
    assert events.stationary.intervals[0].estimate == pytest.approx(0.5)


def test_envelope_records_are_immutable_and_invalid_or_empty_domains_are_rejected():
    model = PolynomialModel((_span(0, 1, (0,)),), (_span(0, 1, (1,)),))
    span, = build_pinch_envelope_spans(model, CartesianPoint(0, 0), CartesianPoint(1, 1))
    with pytest.raises(FrozenInstanceError):
        span.lower = 1.0
    assert isinstance(span.numerator_coefficients, tuple)
    with pytest.raises(ValueError, match="finite"):
        PinchEnvelopeSpan(0, 1, (float("nan"),), (1,), (0,), span.extract, span.raffinate)
    with pytest.raises(ValueError, match="finite and increasing"):
        PinchEnvelopeSpan(1, 1, (0,), (1,), (0,), span.extract, span.raffinate)
    with pytest.raises(TernaryGeometryError, match="shared domain"):
        build_pinch_envelope_spans(
            PolynomialModel((_span(0, 0.4, (0,)),), (_span(0.5, 1, (1,)),)),
            CartesianPoint(0, 0), CartesianPoint(1, 1),
        )


def test_corrected_part3_retains_and_reconstructs_narrow_stationary_candidate(measured_part3_model):
    model = measured_part3_model
    solvent = ternary_to_cartesian(TernaryComposition(0.0, 1.0, 0.0))
    target_composition = model.composition_at_role_fraction(BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1)
    target = ternary_to_cartesian(target_composition)
    spans = build_pinch_envelope_spans(model, solvent, target)

    def h_of_t(t):
        span = next(item for item in spans if item.lower <= t <= item.upper)
        z = (t - span.lower) / (span.upper - span.lower)
        return _poly_value(span.stationary_coefficients, z)

    t = brentq(h_of_t, 0.87733, 0.87734, xtol=5e-15)
    assert t == pytest.approx(0.8773355547135315, rel=0.0, abs=2e-7)
    span = next(item for item in spans if item.lower <= t <= item.upper)
    z = (t - span.lower) / (span.upper - span.lower)
    E = CartesianPoint(_poly_value(span.extract.x_coefficients, z), _poly_value(span.extract.y_coefficients, z))
    R = CartesianPoint(_poly_value(span.raffinate.x_coefficients, z), _poly_value(span.raffinate.y_coefficients, z))
    assert (E.x, E.y) == pytest.approx(
        tuple(ternary_to_cartesian(model.composition_at_parameter(BinodalBranch.EXTRACT, t)).__getattribute__(axis) for axis in ("x", "y")),
        rel=0.0,
        abs=COORDINATE_TOL,
    )
    assert (R.x, R.y) == pytest.approx(
        tuple(ternary_to_cartesian(model.composition_at_parameter(BinodalBranch.RAFFINATE, t)).__getattribute__(axis) for axis in ("x", "y")),
        rel=0.0,
        abs=COORDINATE_TOL,
    )

    v, w = (target.x-solvent.x, target.y-solvent.y), (R.x-E.x, R.y-E.y)
    n = _det((E.x-solvent.x, E.y-solvent.y), w)
    d = _det(v, w)
    ratio = n/d
    P = CartesianPoint(solvent.x + ratio*v[0], solvent.y + ratio*v[1])
    pinch_length = np.hypot(R.x-E.x, R.y-E.y)
    geometric_residual = abs(_det((P.x-E.x, P.y-E.y), (R.x-E.x, R.y-E.y))) / pinch_length
    assert geometric_residual <= GEOMETRIC_RESIDUAL_TOL
    assert P.x == pytest.approx(1.641922986405328, rel=0.0, abs=2e-6)
    assert P.y == pytest.approx(0.15047058383964268, rel=0.0, abs=2e-6)

    feed = TernaryComposition(0.45, 0.0, 0.55)
    feed_point = ternary_to_cartesian(feed)
    target_t = model.composition_at_role_fraction(BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1)
    target_point = ternary_to_cartesian(target_t)
    e1_matches = model.branch_intersections(CartesianLine(feed_point, P), BinodalBranch.EXTRACT, infinite=True)
    assert len(e1_matches) == 1, e1_matches
    e1 = e1_matches[0].composition
    e1_point = ternary_to_cartesian(e1)
    mixture = line_intersection(
        CartesianLine(e1_point, target_point),
        CartesianLine(feed_point, solvent),
    )
    feed_to_mixture = np.hypot(mixture.x-feed_point.x, mixture.y-feed_point.y)
    mixture_to_solvent = np.hypot(solvent.x-mixture.x, solvent.y-mixture.y)
    solvent_to_feed = feed_to_mixture / mixture_to_solvent
    solvent_flow = 1000.0 * solvent_to_feed
    assert solvent_flow == pytest.approx(234.27492678669776, rel=0.0, abs=2e-4)
    assert solvent_flow > 216.98288377299153

    extract_flow, raffinate_flow = lever_rule_flows(1000.0 + solvent_flow, cartesian_to_ternary(mixture), e1, target_t)
    assert extract_flow > 0.0 and raffinate_flow > 0.0
    exit_balance_tolerance = max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (1000.0 + solvent_flow),
    )
    for component in ("a", "b", "c"):
        input_flow = 1000.0 * getattr(feed, component) + solvent_flow * getattr(TernaryComposition(0.0, 1.0, 0.0), component)
        output_flow = extract_flow * getattr(e1, component) + raffinate_flow * getattr(target_t, component)
        assert abs(input_flow-output_flow) <= exit_balance_tolerance

    pinch_raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, t)
    pinch_extract = model.composition_at_parameter(BinodalBranch.EXTRACT, t)
    matrix = np.column_stack((np.asarray(pinch_raffinate.as_tuple()), -np.asarray(pinch_extract.as_tuple())))
    rhs = raffinate_flow * np.asarray(target_t.as_tuple()) - solvent_flow * np.asarray(TernaryComposition(0.0, 1.0, 0.0).as_tuple())
    pinch_raffinate_flow, pinch_extract_flow = np.linalg.lstsq(matrix, rhs, rcond=None)[0]
    assert pinch_raffinate_flow > 0.0 and pinch_extract_flow > 0.0
    pinch_balance_residual = matrix @ np.array((pinch_raffinate_flow, pinch_extract_flow)) - rhs
    pinch_balance_tolerance = max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (pinch_raffinate_flow + pinch_extract_flow + raffinate_flow + solvent_flow),
    )
    assert np.max(np.abs(pinch_balance_residual)) <= pinch_balance_tolerance

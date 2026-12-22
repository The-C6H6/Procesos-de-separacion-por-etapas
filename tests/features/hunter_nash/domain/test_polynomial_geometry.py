from dataclasses import FrozenInstanceError, replace

import numpy as np
import pytest
from numpy.polynomial import Polynomial
from scipy.interpolate import PchipInterpolator

from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    CartesianPoint,
    TieLineOrigin,
    TernaryComposition,
)
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.geometry import (
    cartesian_to_ternary,
    ternary_to_cartesian,
)
from destilacion_playstore.features.hunter_nash.domain.polynomial_geometry import (
    CartesianPolynomialSpan,
    compose_local_polynomials,
    polynomial_preimages,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import COORDINATE_TOL


def test_local_polynomial_composition_keeps_nonzero_origin():
    # q(z)=2+z and f(q)=q^2+3, represented directly in local powers.
    result = compose_local_polynomials((3.0, 0.0, 1.0), (2.0, 1.0))

    assert result == pytest.approx((7.0, 4.0, 1.0))


def test_polynomial_preimages_finds_multiple_roots_in_one_cubic_piece():
    # q(z)=0.5 + 1.5z - 1.5z^2 crosses q=0.8 twice.
    roots = polynomial_preimages((0.5, 1.5, -1.5), 0.8, 0.0, 1.0)

    assert roots == pytest.approx((0.276393202250021, 0.723606797749979))


def test_polynomial_preimages_keeps_near_boundary_root():
    root = 1e-10

    assert polynomial_preimages((-root, 1.0), 0.0, 0.0, 1.0) == pytest.approx((root,))


def test_polynomial_preimages_finds_three_real_preimages():
    assert polynomial_preimages((-0.08, 0.66, -1.5, 1.0), 0.0, 0.0, 1.0) == pytest.approx(
        (0.2, 0.5, 0.8)
    )


def test_polynomial_preimages_finds_repeated_real_root_of_cubic():
    assert polynomial_preimages((-0.072, 0.57, -1.4, 1.0), 0.0, 0.0, 1.0) == pytest.approx(
        (0.3, 0.8), rel=0.0, abs=COORDINATE_TOL
    )


def test_polynomial_preimages_retains_nearby_distinct_roots():
    coefficients = tuple(Polynomial.fromroots((0.3, 0.3001, 0.8)).coef)

    assert polynomial_preimages(coefficients, 0.0, 0.0, 1.0) == pytest.approx(
        (0.3, 0.3001, 0.8), rel=0.0, abs=COORDINATE_TOL
    )


def test_polynomial_preimages_returns_one_root_for_exact_dyadic_triple_root():
    coefficients = tuple(Polynomial.fromroots((0.5, 0.5, 0.5)).coef)

    assert polynomial_preimages(coefficients, 0.0, 0.0, 1.0) == pytest.approx(
        (0.5,), rel=0.0, abs=COORDINATE_TOL
    )


def test_polynomial_preimages_does_not_add_stationary_point_between_close_roots():
    coefficients = tuple(Polynomial.fromroots((0.3, 0.3000001, 0.8)).coef)

    assert polynomial_preimages(coefficients, 0.0, 0.0, 1.0) == pytest.approx(
        (0.3, 0.3000001, 0.8), rel=0.0, abs=COORDINATE_TOL
    )


def test_polynomial_preimages_treats_rounded_double_root_as_one_uncertain_root():
    coefficients = tuple(Polynomial.fromroots((0.1, 0.1, 0.8)).coef)

    assert polynomial_preimages(coefficients, 0.0, 0.0, 1.0) == pytest.approx(
        (0.1, 0.8), rel=0.0, abs=COORDINATE_TOL
    )


def test_spans_expose_exact_existing_interpolants_and_continuations(measured_part3_model):
    model = measured_part3_model
    for branch in BinodalBranch:
        spans = model.cartesian_polynomial_spans(branch)
        assert spans[0].lower == pytest.approx(model._extrapolation_lower(branch))
        assert spans[-1].upper == pytest.approx(model._extrapolation_upper(branch))
        assert all(left.upper == pytest.approx(right.lower) for left, right in zip(spans, spans[1:]))
        assert all(np.isfinite(span.x_coefficients + span.y_coefficients).all() for span in spans)
        for span in spans:
            for parameter in np.linspace(span.lower, span.upper, 5):
                actual = span.evaluate(float(parameter))
                expected = model.composition_at_parameter(branch, float(parameter))
                expected_xy = (0.5 * expected.a + expected.c, np.sqrt(3) / 2 * expected.a)
                assert (actual.x, actual.y) == pytest.approx(
                    expected_xy, rel=0.0, abs=COORDINATE_TOL
                )
        assert any(span.origin is TieLineOrigin.EXTRAPOLATED for span in spans if span.upper > 1.0)


def _converging_plait_model(base_inputs):
    lines = []
    for value in (0.6, 0.7, 1.0):
        extract = TernaryComposition(0.1 + 0.3 * value, 0.95 - 0.5 * value, 0.2 * value - 0.05)
        raffinate = TernaryComposition(0.6 - 0.1 * value, 0.075 + 0.2 * value, 0.325 - 0.1 * value)
        lines.append(type(base_inputs.tie_lines[0])(extract, raffinate))
    terminal_seed = TernaryComposition(0.475, 0.325, 0.2)
    inputs = replace(
        base_inputs,
        tie_lines=tuple(lines),
        solubility_points=tuple(point for line in lines for point in (line.extract, line.raffinate))
        + (terminal_seed,),
        explicit_plait_point=terminal_seed,
    )
    ordered = build_equilibrium_system(inputs).binodal_ordering_audit
    extract = ternary_to_cartesian(ordered.extract_branch_points[-1])
    raffinate = ternary_to_cartesian(ordered.raffinate_branch_points[0])
    plait = cartesian_to_ternary(CartesianPoint((extract.x + raffinate.x) / 2, (extract.y + raffinate.y) / 2))
    inputs = replace(
        inputs,
        solubility_points=tuple(point for line in lines for point in (line.extract, line.raffinate)),
        explicit_plait_point=plait,
    )
    return TernaryEquilibriumModel(build_equilibrium_system(inputs))


def _assert_span_matches_query(model, branch, spans, parameter):
    span = next(item for item in spans if item.lower <= parameter <= item.upper)
    actual = span.evaluate(parameter)
    expected = model.composition_at_parameter(branch, parameter)
    expected_xy = (0.5 * expected.a + expected.c, np.sqrt(3) / 2 * expected.a)
    assert (actual.x, actual.y) == pytest.approx(expected_xy, rel=0.0, abs=COORDINATE_TOL)


def test_explicit_plait_bridge_splits_every_binodal_knot_preimage(smooth_ternary_inputs):
    model = _converging_plait_model(smooth_ternary_inputs)
    branch = BinodalBranch.EXTRACT
    original_curve = model._branches[branch]
    extra_knots = (0.78, 0.86, 0.94)
    knot_values = sorted(set(original_curve.first.x) | set(extra_knots))
    model._branches[branch] = type(original_curve)(
        PchipInterpolator(knot_values, original_curve.first(knot_values), extrapolate=True),
        PchipInterpolator(knot_values, original_curve.second(knot_values), extrapolate=True),
    )
    join = model._plait_branch_join_parameter
    assert join is not None
    spans = model.cartesian_polynomial_spans(branch)
    q_start = float(model._branch_parameters[branch](1.0))
    q_end = 1.0
    knots = set(model._branches[branch].first.x) | set(model._branches[branch].second.x)
    internal = sorted(knot for knot in knots if min(q_start, q_end) < knot < max(q_start, q_end))
    assert len(internal) >= 2, f"q_start={q_start}, knots={sorted(knots)}"
    expected_cuts = tuple(1.0 + (knot - q_start) / (q_end - q_start) * (join - 1.0) for knot in internal)
    actual_cuts = {span.upper for span in spans if 1.0 < span.upper < join}
    assert all(any(cut == pytest.approx(actual, rel=0.0, abs=COORDINATE_TOL) for actual in actual_cuts) for cut in expected_cuts)
    for span in spans:
        if span.lower >= 1.0 and span.upper <= join:
            _assert_span_matches_query(model, branch, spans, (span.lower + span.upper) / 2.0)


def test_explicit_plait_spans_match_full_and_partial_closure(smooth_ternary_inputs, monkeypatch):
    model = _converging_plait_model(smooth_ternary_inputs)
    closure = model._plait_closure_parameter
    join = model._plait_branch_join_parameter
    assert closure is not None and join is not None
    assert 1.0 < join < closure

    for branch in BinodalBranch:
        partial_upper = model._extrapolation_upper(branch)
        assert join < partial_upper < closure
        partial_spans = model.cartesian_polynomial_spans(branch)
        assert partial_spans[-1].upper == pytest.approx(partial_upper)
        _assert_span_matches_query(model, branch, partial_spans, partial_upper)

    monkeypatch.setattr(model, "_extrapolation_upper", lambda _branch: closure)
    for branch in BinodalBranch:
        full_spans = model.cartesian_polynomial_spans(branch)
        _assert_span_matches_query(model, branch, full_spans, closure)
        plait = model.system.plait_point.composition
        closure_point = full_spans[-1].evaluate(closure)
        assert (closure_point.x, closure_point.y) == pytest.approx(
            (0.5 * plait.a + plait.c, np.sqrt(3) / 2 * plait.a), rel=0.0, abs=COORDINATE_TOL
        )


def test_span_is_immutable_and_rejects_out_of_bounds_evaluation():
    span = CartesianPolynomialSpan(1.0, 2.0, (0.0, 1.0), (1.0,), TieLineOrigin.INTERPOLATED)

    with pytest.raises(FrozenInstanceError):
        span.lower = 0.0
    with pytest.raises(ValueError, match="within span bounds"):
        span.evaluate(2.1)
    with pytest.raises(ValueError, match="finite"):
        span.evaluate(float("nan"))
    assert span.evaluate(1.5) == CartesianPoint(0.5, 1.0)

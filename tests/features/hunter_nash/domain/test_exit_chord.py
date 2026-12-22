from dataclasses import FrozenInstanceError

import pytest

from destilacion_playstore.core.exceptions import ConvergenceError
from destilacion_playstore.features.hunter_nash.domain.exit_chord import (
    ExitChordSpan,
    build_exit_chord_spans,
    isolate_exit_chord_events,
)
from destilacion_playstore.features.hunter_nash.domain.models import CartesianPoint, TieLineOrigin
from destilacion_playstore.features.hunter_nash.domain.models import BinodalBranch
from destilacion_playstore.features.hunter_nash.domain.polynomial_geometry import CartesianPolynomialSpan


def span(x, y, *, lower=0.0, upper=1.0, origin=TieLineOrigin.EXPERIMENTAL):
    return CartesianPolynomialSpan(lower, upper, tuple(x), tuple(y), origin)


def test_absent_api_contract_imports():
    assert callable(build_exit_chord_spans)
    assert callable(isolate_exit_chord_events)


@pytest.mark.parametrize("u", (0.0, 0.2, 0.7, 1.0))
def test_coefficients_match_independent_line_intersection_at_arbitrary_points(u):
    curve = span((0.2, 0.5, -0.1), (-0.3, 0.4, 0.2))
    feed, solvent, target = CartesianPoint(1.7, -0.4), CartesianPoint(-0.2, 1.3), CartesianPoint(0.8, 2.1)
    built, = build_exit_chord_spans((curve,), feed=feed, solvent=solvent, target_raffinate=target)
    c = curve.evaluate(u)
    cross = lambda a, b: a[0] * b[1] - a[1] * b[0]
    sub = lambda a, b: (a[0] - b[0], a[1] - b[1])
    L = cross(sub((c.x, c.y), (feed.x, feed.y)), sub((target.x, target.y), (c.x, c.y)))
    Q = cross(sub((solvent.x, solvent.y), (feed.x, feed.y)), sub((target.x, target.y), (c.x, c.y)))
    eval_poly = lambda cs: sum(coef * ((u - curve.lower) / (curve.upper - curve.lower))**i for i, coef in enumerate(cs))
    l, q = eval_poly(built.numerator_coefficients), eval_poly(built.denominator_coefficients)
    assert l == pytest.approx(L)
    assert q == pytest.approx(Q)
    if abs(Q) > 1e-9:
        lam = L / Q
        mix = (feed.x + lam * (solvent.x - feed.x), feed.y + lam * (solvent.y - feed.y))
        assert cross(sub(mix, (c.x, c.y)), sub((target.x, target.y), (c.x, c.y))) == pytest.approx(0, abs=1e-12)


def test_two_stationary_events_are_isolated_without_physical_selection():
    curve = span((0.25,), (0.25, 0.5625, -1.5, 1.0))
    built, = build_exit_chord_spans((curve,), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    isolated, = isolate_exit_chord_events((built,))
    roots = [root.estimate for root in isolated.stationary.intervals]
    assert roots == pytest.approx([0.25, 0.75])


def test_pole_boundaries_shared_roots_and_continuum_flags_are_preserved():
    curve = span((0.25,), (0.5, 1.0))
    built, = build_exit_chord_spans((curve,), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    isolated, = isolate_exit_chord_events((built,))
    assert [r.estimate for r in isolated.mixture_pole.intervals] == pytest.approx([0.5])
    assert not isolated.stationary.identically_zero
    assert not isolated.stationary.intervals

    shared, = build_exit_chord_spans((span((0.0, 1.0), (1.0, -0.5)),), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    shared_roots, = isolate_exit_chord_events((shared,))
    assert shared_roots.mixture_pole.intervals[0].estimate == pytest.approx(0.0)
    assert shared_roots.zero_solvent.intervals[0].estimate == pytest.approx(0.0)

    flat, = build_exit_chord_spans((span((0.0,), (0.0,)),), feed=CartesianPoint(0, 0), solvent=CartesianPoint(0, 0), target_raffinate=CartesianPoint(0, 1))
    flat_roots, = isolate_exit_chord_events((flat,))
    assert all(result.identically_zero for result in (flat_roots.stationary, flat_roots.mixture_pole, flat_roots.zero_solvent, flat_roots.infinite_solvent))


def test_boundaries_include_endpoint_roots_and_infinite_solvent_boundary():
    # C=(u,0): L=0 at u=0; Q-L=0 at u=1 for this geometry.
    curve = span((0.0, 1.0), (0.0,))
    built, = build_exit_chord_spans((curve,), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    isolated, = isolate_exit_chord_events((built,))
    assert isolated.zero_solvent.intervals[0].estimate == pytest.approx(0.0)
    assert isolated.infinite_solvent.intervals[-1].estimate == pytest.approx(1.0)


def test_degree_nine_coefficients_are_not_truncated_and_stationary_derivative_is_independent():
    x = (0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.125)
    y = (0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.125)
    curve = span(x, y)
    built, = build_exit_chord_spans((curve,), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    assert len(built.numerator_coefficients) == 10
    assert len(built.denominator_coefficients) == 9
    assert len(built.stationary_coefficients) == 17
    expected_stationary = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.25, 0.84375, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -0.015625)
    assert built.stationary_coefficients == pytest.approx(expected_stationary)
    roots, = isolate_exit_chord_events((built,))
    assert roots.stationary.intervals[0].estimate == pytest.approx(0.0)
    assert roots.stationary.intervals[0].multiplicity == 7
    for z in (0.13, 0.41, 0.82):
        value = lambda coeff: sum(c * z**i for i, c in enumerate(coeff))
        derivative = lambda coeff: sum(i*c*z**(i-1) for i,c in enumerate(coeff) if i)
        assert value(built.stationary_coefficients) == pytest.approx(derivative(built.numerator_coefficients)*value(built.denominator_coefficients)-value(built.numerator_coefficients)*derivative(built.denominator_coefficients), abs=1e-12)


def test_nonunit_and_adjacent_spans_retain_local_provenance():
    first = span((0.2, 0.1), (0.2, 0.1), lower=4, upper=6)
    second = span((0.4, -0.1), (0.4, -0.1), lower=6, upper=9, origin=TieLineOrigin.INTERPOLATED)
    built = build_exit_chord_spans((first, second), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    assert tuple(item.extract for item in built) == (first, second)
    isolated = isolate_exit_chord_events(built)
    assert tuple(item.span for item in isolated) == built
    assert all(item.span.extract.origin is source.origin for item, source in zip(isolated, (first, second)))


def test_corrected_measured_part3_spans_match_original_exit_chord_equations(measured_part3_model):
    sources = measured_part3_model.cartesian_polynomial_spans(BinodalBranch.EXTRACT)
    feed, solvent, target = CartesianPoint(0.12, 0.18), CartesianPoint(0.8, 0.1), CartesianPoint(0.3, 0.4)
    built = build_exit_chord_spans(sources, feed=feed, solvent=solvent, target_raffinate=target)
    cross = lambda a, b: a[0] * b[1] - a[1] * b[0]
    for item in built:
        source = item.extract
        for z in (0.19, 0.53, 0.86):
            parameter = source.lower + z * (source.upper - source.lower)
            c = source.evaluate(parameter)
            l_expected = cross((c.x-feed.x, c.y-feed.y), (target.x-c.x, target.y-c.y))
            q_expected = cross((solvent.x-feed.x, solvent.y-feed.y), (target.x-c.x, target.y-c.y))
            l_actual = sum(value*z**power for power, value in enumerate(item.numerator_coefficients))
            q_actual = sum(value*z**power for power, value in enumerate(item.denominator_coefficients))
            assert l_actual == pytest.approx(l_expected, abs=1e-11)
            assert q_actual == pytest.approx(q_expected, abs=1e-11)


@pytest.mark.parametrize("bad", [(), (span((1,), (1,), lower=0, upper=1), span((1,), (1,), lower=1.1, upper=2)), (span((1,), (1,), lower=0, upper=2), span((1,), (1,), lower=1, upper=3))])
def test_empty_gapped_or_overlapping_source_spans_are_rejected(bad):
    with pytest.raises(ValueError):
        build_exit_chord_spans(bad, feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))


@pytest.mark.parametrize("bad", [(float("nan"),), (float("inf"),), (True,), ()])
def test_exit_span_rejects_invalid_coefficient_records(bad):
    source = span((0,), (0,))
    with pytest.raises(ValueError):
        ExitChordSpan(source, bad, (1,), (1,), (1,))


def test_exit_span_is_immutable_and_invalid_source_rejected():
    with pytest.raises(ValueError):
        ExitChordSpan(object(), (1,), (1,), (1,), (1,))
    item, = build_exit_chord_spans((span((0,), (0,)),), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    with pytest.raises((FrozenInstanceError, AttributeError)):
        item.numerator_coefficients = (2,)


def test_isolator_propagates_original_convergence_error(monkeypatch):
    import destilacion_playstore.features.hunter_nash.domain.exit_chord as module

    expected = ConvergenceError("controlled")
    def fail(*args, **kwargs):
        raise expected
    monkeypatch.setattr(module, "isolate_unit_polynomial_roots", fail)
    item, = build_exit_chord_spans((span((0,), (0,)),), feed=CartesianPoint(0, 0), solvent=CartesianPoint(1, 0), target_raffinate=CartesianPoint(0, 1))
    with pytest.raises(ConvergenceError) as caught:
        isolate_exit_chord_events((item,))
    assert caught.value is expected

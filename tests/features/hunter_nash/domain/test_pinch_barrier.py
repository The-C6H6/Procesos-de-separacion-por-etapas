"""Tests for sufficient whole-branch fixed-ray barrier evidence."""

import pytest
from math import nextafter

from destilacion_playstore.features.hunter_nash.domain.equilibrium import BinodalBranch
from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian
from destilacion_playstore.features.hunter_nash.domain.models import CartesianPoint, TieLineOrigin
from destilacion_playstore.features.hunter_nash.domain.pinch_construction import construct_pinch_exits
from destilacion_playstore.features.hunter_nash.domain.pinch_envelope import build_pinch_envelope_spans, isolate_pinch_envelope_roots
from destilacion_playstore.features.hunter_nash.domain.polynomial_geometry import CartesianPolynomialSpan
from destilacion_playstore.features.hunter_nash.domain.models import ComponentRole, HunterNashInputs, SolventMode, TernaryComposition
from destilacion_playstore.features.hunter_nash.domain.pinch_barrier import (
    BarrierStatus,
    assess_fixed_ray_barrier,
)


def test_absent_api_red():
    assert callable(assess_fixed_ray_barrier)
    assert BarrierStatus.NUMERICALLY_SUPPORTED.value == "numerically_supported"


def _span(lower, upper, x=(1.0,), y=(0.0,)):
    return CartesianPolynomialSpan(lower, upper, x, y, TieLineOrigin.INTERPOLATED)


def _assessment(extract, raffinate, *, point=CartesianPoint(0, 0), pinch=0.5,
                enclosure=(0.5 - 2e-11, 0.5 + 2e-11), target=0.1, start=0.9):
    return assess_fixed_ray_barrier(
        extract, raffinate, operating_point=point, pinch_parameter=pinch,
        pinch_parameter_interval=enclosure, target_parameter=target,
        first_extract_parameter=start,
    )


@pytest.mark.parametrize("orientation", [1.0, -1.0])
def test_certifies_sufficient_barrier_in_both_orientations(orientation):
    extract = (_span(0, 1, y=(orientation * 0.5, -orientation)),)
    raffinate = (_span(0, 1, y=(orientation * 0.5, -orientation)),)
    result = _assessment(extract, raffinate)
    assert result.status is BarrierStatus.NUMERICALLY_SUPPORTED
    assert result.maximum_normalized_near_ray_residual <= 1e-9


def test_remote_extract_pocket_below_target_is_not_hidden_by_local_interval():
    # y=(t-.1)(t-.2)(.5-t) has a negative pocket wholly below target=.3,
    # while its near-candidate cross is within the supplied root enclosure.
    extract = (_span(0, 1, x=(1,), y=(0.01, -0.17, 0.8, -1.0)),)
    result = _assessment(
        extract, (_span(0, 1, y=(0.5, -1)),),
        enclosure=(.5, .5 + 2e-11), target=.3,
    )
    assert result.maximum_normalized_near_ray_residual <= 1e-9
    assert result.status is BarrierStatus.UNRESOLVED


def test_remote_extract_tangency_is_not_mistaken_for_strict_side_sign():
    extract = (_span(0, 1, y=(.03125, -.3125, 1, -1)),)
    raffinate = (_span(0, 1, y=(.5, -1)),)
    result = _assessment(extract, raffinate, enclosure=(.5, .5 + 2e-11))
    assert result.maximum_normalized_near_ray_residual <= 1e-9
    assert result.status is BarrierStatus.UNRESOLVED


def test_remote_raffinate_crossing_above_first_extract_is_checked_to_full_support():
    # y=-(t-.5)(t-.6)(t-.8): candidate t=.5 and the local slice to start=.55
    # have the desired sign, while the supported branch has a remote pocket.
    extract = (_span(0, 1, y=(.5, -1)),)
    raffinate = (_span(0, 1, y=(.24, -1.18, 1.9, -1)),)
    result = _assessment(extract, raffinate, enclosure=(.5, .5 + 2e-11), start=.55)
    assert result.maximum_normalized_near_ray_residual <= 1e-9
    assert result.status is BarrierStatus.UNRESOLVED


def test_halfplane_loss_and_degenerate_ray_are_unresolved():
    result = _assessment((_span(0, 1, x=(-1, 8, -8), y=(.5, -1)),), (_span(0, 1, y=(.5, -1)),))
    assert result.status is BarrierStatus.UNRESOLVED
    degenerate = _assessment((_span(0, 1, x=(0,), y=(.5, -1)),), (_span(0, 1, y=(.5, -1)),))
    assert degenerate.status is BarrierStatus.UNRESOLVED


def test_gaps_overlaps_wrong_direction_and_outside_design_interval():
    assert _assessment((), (_span(0, 1),)).status is BarrierStatus.UNRESOLVED
    assert _assessment((_span(0, .4), _span(.45, .5)), (_span(.5, 1),)).status is BarrierStatus.UNRESOLVED
    assert _assessment((_span(0, .6), _span(.5, 1)), (_span(0, 1),)).status is BarrierStatus.UNRESOLVED
    assert _assessment((_span(0, .5),), (_span(.5, 1),), target=.9, start=.1).status is BarrierStatus.UNRESOLVED
    outside = _assessment((_span(0, 1),), (_span(0, 1),), pinch=.95, enclosure=(.95, .95), target=.1, start=.9)
    assert outside.status is BarrierStatus.OUTSIDE_DESIGN_INTERVAL
    unsupported = _assessment((_span(0, .5),), (_span(0, 1),), target=.8)
    assert unsupported.status is BarrierStatus.UNRESOLVED


@pytest.mark.parametrize(
    ("pinch", "enclosure"),
    [
        (.1, (.099999999, .100000002)),
        (.9, (.899999999, .900000002)),
        (.0999999995, (.099999999, .100000002)),
        (.9000000005, (.899999999, .900000002)),
    ],
)
def test_estimate_at_or_outside_boundary_with_overlapping_enclosure_is_unresolved(pinch, enclosure):
    result = _assessment(
        (_span(0, 1),), (_span(0, 1),), pinch=pinch,
        enclosure=enclosure, target=.1, start=.9,
    )
    assert result.status is BarrierStatus.UNRESOLVED


def test_invalid_bounds_and_nonfinite_inputs_raise_value_error():
    with pytest.raises(ValueError):
        _assessment((_span(0, .5),), (_span(.5, 1),), enclosure=(.4, .41))
    with pytest.raises(ValueError):
        _assessment((_span(0, .5),), (_span(.5, 1),), pinch=float("nan"))
    with pytest.raises(ValueError):
        _assessment((_span(0, 1),), (_span(0, 1),), target=float("inf"))
    with pytest.raises(ValueError):
        CartesianPoint(float("nan"), 0)


def test_assessment_is_frozen():
    from dataclasses import FrozenInstanceError
    result = _assessment((_span(0, .5, y=(.5, -1)),), (_span(.5, 1, y=(0, -.5)),))
    with pytest.raises(FrozenInstanceError):
        result.reason = "changed"


def test_exact_endpoint_zero_is_allowed_but_enlarged_candidate_neighborhood_is_not():
    supported = _assessment(
        (_span(0, 1, y=(.5, -1)),), (_span(0, 1, y=(.5, -1)),),
        pinch=.5, enclosure=(.5, .5 + 2e-11),
    )
    assert supported.status is BarrierStatus.NUMERICALLY_SUPPORTED
    widened = _assessment(
        (_span(0, 1, y=(.5, -1)),), (_span(0, 1, y=(.5, -1)),),
        pinch=.5, enclosure=(.5 - 4e-9, .5 + 4e-9),
    )
    assert widened.status is BarrierStatus.UNRESOLVED
    assert widened.maximum_normalized_near_ray_residual > 1e-9


def test_exact_point_enclosure_still_requires_strict_dot_positivity():
    result = _assessment(
        (_span(0, 1, y=(.5, -1)),),
        (_span(0, 1, x=(-1,), y=(.5, -1)),),
        pinch=.5, enclosure=(.5, .5),
    )
    assert result.status is BarrierStatus.UNRESOLVED


def test_mixed_bernstein_hull_is_subdivided_for_positive_polynomial():
    from fractions import Fraction
    import destilacion_playstore.features.hunter_nash.domain.pinch_barrier as barrier

    # Power coefficients describe (u - 1/4)^2 + 1/100 > 0; its initial
    # Bernstein hull has a negative middle coefficient.
    assert barrier._certify((Fraction(29, 400), Fraction(-1, 2), Fraction(1)), 1)


def test_near_ray_residual_is_stable_when_ray_length_changes():
    ordinary = _assessment((_span(0, 1, y=(.5, -1)),), (_span(0, 1, y=(.5, -1)),))
    longer = _assessment(
        (_span(0, 1, y=(.5, -1)),), (_span(0, 1, y=(.5, -1)),),
        point=CartesianPoint(-1, 0),
    )
    assert longer.maximum_normalized_near_ray_residual == pytest.approx(
        ordinary.maximum_normalized_near_ray_residual, abs=1e-25
    )


def test_explicit_subdivision_budget_exhaustion_is_unresolved(monkeypatch):
    import destilacion_playstore.features.hunter_nash.domain.pinch_barrier as barrier

    # Positive polynomial with a mixed initial hull needs subdivision to pass.
    extract = (_span(0, 1, x=(1,), y=(.03625, -.3225, 1, -1)),)
    raffinate = (_span(0, 1, x=(1,), y=(.5, -1)),)
    supported = _assessment(extract, raffinate)
    assert supported.status is BarrierStatus.NUMERICALLY_SUPPORTED
    monkeypatch.setattr(barrier, "ROOT_ADAPTIVE_MAX_DEPTH", 0)
    result = _assessment(extract, raffinate)
    assert result.maximum_normalized_near_ray_residual <= 1e-9
    assert result.status is BarrierStatus.UNRESOLVED


def test_corrected_measured_part3_barrier_and_second_root_outside_design(measured_part3_model):
    model = measured_part3_model
    target = model.composition_at_role_fraction(BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, .1)
    target_roots = model._roots(
        lambda value: model.composition_at_parameter(BinodalBranch.RAFFINATE, value).a - target.a,
        lower=model._extrapolation_lower(BinodalBranch.RAFFINATE),
        upper=model._extrapolation_upper(BinodalBranch.RAFFINATE),
    )
    assert len(target_roots) == 1
    target_parameter = target_roots[0]
    solvent = TernaryComposition(0, 1, 0)
    envelope = build_pinch_envelope_spans(model, ternary_to_cartesian(solvent), ternary_to_cartesian(target))
    roots = [
        (event, root)
        for event in isolate_pinch_envelope_roots(envelope)
        for root in event.stationary.intervals
    ]
    first_event, first_root = min(roots, key=lambda item: abs((item[0].span.lower + item[1].estimate * (item[0].span.upper-item[0].span.lower)) - .87733557))
    width = first_event.span.upper - first_event.span.lower
    parameter = first_event.span.lower + first_root.estimate * width
    enclosure = (
        nextafter(first_event.span.lower + first_root.lower * width, float("-inf")),
        nextafter(first_event.span.lower + first_root.upper * width, float("inf")),
    )
    construction = construct_pinch_exits(
        model,
        HunterNashInputs(1000, TernaryComposition(.45, 0, .55), SolventMode.DIRECT, 1, solvent, .1),
        target,
        parameter,
    )
    exit_audit, = construction.exits
    extract_spans = tuple(model.cartesian_polynomial_spans(BinodalBranch.EXTRACT))
    raffinate_spans = tuple(model.cartesian_polynomial_spans(BinodalBranch.RAFFINATE))
    first = _assessment(
        extract_spans,
        raffinate_spans,
        point=construction.operating_point,
        pinch=parameter,
        enclosure=enclosure,
        target=target_parameter,
        start=exit_audit.family_parameter,
    )
    assert parameter == pytest.approx(.87733557, abs=1e-7)
    assert exit_audit.family_parameter == pytest.approx(1.0716493243, abs=2e-7)
    assert first.status is BarrierStatus.NUMERICALLY_SUPPORTED, first.reason

    second_event, second_root = min(roots, key=lambda item: abs((item[0].span.lower + item[1].estimate * (item[0].span.upper-item[0].span.lower)) - 1.17380830))
    second_width = second_event.span.upper - second_event.span.lower
    second_parameter = second_event.span.lower + second_root.estimate * second_width
    second_enclosure = (
        nextafter(second_event.span.lower + second_root.lower * second_width, float("-inf")),
        nextafter(second_event.span.lower + second_root.upper * second_width, float("inf")),
    )
    second_construction = construct_pinch_exits(
        model,
        HunterNashInputs(1000, TernaryComposition(.45, 0, .55), SolventMode.DIRECT, 1, solvent, .1),
        target,
        second_parameter,
    )
    second = _assessment(
        extract_spans, raffinate_spans, point=second_construction.operating_point,
        pinch=second_parameter, enclosure=second_enclosure, target=target_parameter,
        start=second_construction.exits[0].family_parameter,
    )
    assert second.status is BarrierStatus.OUTSIDE_DESIGN_INTERVAL

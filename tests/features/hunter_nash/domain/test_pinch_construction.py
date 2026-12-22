"""Audited construction of fixed-pinch exits."""

import numpy as np
import pytest
from dataclasses import replace

from destilacion_playstore.features.hunter_nash.domain.equilibrium import BinodalBranch
from destilacion_playstore.features.hunter_nash.domain.geometry import cartesian_to_ternary, ternary_to_cartesian
from destilacion_playstore.features.hunter_nash.domain.models import (
    CartesianPoint,
    ComponentRole,
    HunterNashInputs,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.core.exceptions import TernaryValidationError
from destilacion_playstore.features.hunter_nash.domain.polynomial_geometry import CartesianPolynomialSpan
from destilacion_playstore.features.hunter_nash.domain.pinch_envelope import (
    build_pinch_envelope_spans,
    isolate_pinch_envelope_roots,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
)
from destilacion_playstore.core.exceptions import ConvergenceError
from destilacion_playstore.features.hunter_nash.domain import pinch_construction


def _inputs():
    return HunterNashInputs(
        1000.0,
        TernaryComposition(0.45, 0.0, 0.55),
        SolventMode.DIRECT,
        1.0,
        TernaryComposition(0.0, 1.0, 0.0),
        0.1,
    )


class _PolynomialConstructionModel:
    """Small exact curve stub whose branch compositions follow its polynomial span."""

    def __init__(self, spans, pinch_extract=None, pinch_raffinate=None):
        self.spans = tuple(spans)
        self.pinch_extract = pinch_extract or cartesian_to_ternary(CartesianPoint(0.55, 0.1))
        self.pinch_raffinate = pinch_raffinate or cartesian_to_ternary(CartesianPoint(0.7, 0.4))

    def composition_at_parameter(self, branch, parameter):
        if parameter == 10.0:
            return self.pinch_extract if branch is BinodalBranch.EXTRACT else self.pinch_raffinate
        span = next(item for item in self.spans if item.lower <= parameter <= item.upper)
        return cartesian_to_ternary(span.evaluate(parameter))

    def cartesian_polynomial_spans(self, branch):
        return self.spans if branch is BinodalBranch.EXTRACT else self.spans


def _span(lower, upper, x_coefficients, y_coefficients=(0.0,)):
    return CartesianPolynomialSpan(
        lower, upper, tuple(x_coefficients), tuple(y_coefficients), TieLineOrigin.INTERPOLATED
    )


def _line_case(spans, pinch_extract=None, pinch_raffinate=None):
    if pinch_extract is None and pinch_raffinate is None:
        first = spans[0].evaluate(spans[0].lower)
        operating = CartesianPoint(1.25, 0.25)
        midpoint = CartesianPoint((first.x + operating.x) / 2.0, (first.y + operating.y) / 2.0)
        pinch_extract = cartesian_to_ternary(first)
        pinch_raffinate = cartesian_to_ternary(midpoint)
    model = _PolynomialConstructionModel(spans, pinch_extract, pinch_raffinate)
    inputs = HunterNashInputs(
        100.0, cartesian_to_ternary(CartesianPoint(0.5, 0.25)), SolventMode.DIRECT, 1.0,
        TernaryComposition(0.0, 1.0, 0.0), 0.0,
    )
    target = cartesian_to_ternary(CartesianPoint(0.625, 0.125))
    return model, inputs, target


def _stationary_parameter(model, inputs):
    target = model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1
    )
    solvent = ternary_to_cartesian(inputs.solvent)
    target_xy = ternary_to_cartesian(target)
    spans = build_pinch_envelope_spans(model, solvent, target_xy)
    events = isolate_pinch_envelope_roots(spans)
    candidates = [
        (event.span.lower + root.estimate * (event.span.upper - event.span.lower))
        for event in events
        for root in event.stationary.intervals
    ]
    return min(candidates, key=lambda value: abs(value - 0.8773355547135315))


def test_corrected_part3_constructs_audited_fixed_pinch_exits(measured_part3_model):
    model = measured_part3_model
    inputs = _inputs()
    t = _stationary_parameter(model, inputs)

    audit = pinch_construction.construct_pinch_exits(
        model, inputs, model.composition_at_role_fraction(
            BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1
        ), t,
    )

    assert t == pytest.approx(0.8773355547135315, abs=2e-7)
    assert audit.pinch_parameter == pytest.approx(t)
    assert audit.operating_point.x == pytest.approx(1.6419229864, abs=2e-6)
    assert audit.operating_point.y == pytest.approx(0.1504705838, abs=2e-6)
    assert len(audit.exits) == 1
    exit_audit, = audit.exits
    assert exit_audit.family_parameter == pytest.approx(1.0716493243315817, rel=0.0, abs=2e-7)
    assert exit_audit.required_solvent_flow_kg_h == pytest.approx(234.2749267867, abs=2e-4)
    assert exit_audit.status.value == "unclassified"
    assert exit_audit.rejection_reason is None
    assert exit_audit.extract_flow_kg_h > 0
    assert exit_audit.raffinate_flow_kg_h > 0
    assert exit_audit.pinch_extract_flow_kg_h > 0
    assert exit_audit.pinch_raffinate_flow_kg_h > 0
    assert exit_audit.maximum_component_balance_residual_kg_h <= max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (inputs.feed_flow_kg_h + exit_audit.required_solvent_flow_kg_h),
    )

    feed = np.asarray(inputs.feed.as_tuple())
    solvent = np.asarray(inputs.solvent.as_tuple())
    e1 = np.asarray(exit_audit.first_extract.as_tuple())
    rn = np.asarray(audit.target_raffinate.as_tuple())
    residual = (
        inputs.feed_flow_kg_h * feed
        + exit_audit.required_solvent_flow_kg_h * solvent
        - exit_audit.extract_flow_kg_h * e1
        - exit_audit.raffinate_flow_kg_h * rn
    )
    assert max(abs(value) for value in residual) <= max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (inputs.feed_flow_kg_h + exit_audit.required_solvent_flow_kg_h),
    )
    pinch_balance = (
        exit_audit.pinch_raffinate_flow_kg_h * np.asarray(audit.pinch_raffinate.as_tuple())
        - exit_audit.pinch_extract_flow_kg_h * np.asarray(audit.pinch_extract.as_tuple())
        - exit_audit.raffinate_flow_kg_h * rn
        + exit_audit.required_solvent_flow_kg_h * solvent
    )
    assert max(abs(value) for value in pinch_balance) <= max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (
            exit_audit.pinch_raffinate_flow_kg_h + exit_audit.pinch_extract_flow_kg_h
            + exit_audit.raffinate_flow_kg_h + exit_audit.required_solvent_flow_kg_h
        ),
    )


def test_second_stationary_root_remains_unclassified_even_outside_first_exit_domain(
    measured_part3_model,
):
    model = measured_part3_model
    inputs = _inputs()
    target = model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1
    )
    solvent_xy = ternary_to_cartesian(inputs.solvent)
    spans = build_pinch_envelope_spans(model, solvent_xy, ternary_to_cartesian(target))
    roots = [
        event.span.lower + root.estimate * (event.span.upper - event.span.lower)
        for event in isolate_pinch_envelope_roots(spans)
        for root in event.stationary.intervals
    ]
    parameter = min(roots, key=lambda value: abs(value - 1.17380830))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, parameter)
    assert parameter == pytest.approx(1.17380830, abs=2e-7)
    assert audit.exits
    assert any(item.status.value == "unclassified" for item in audit.exits)
    assert all(item.rejection_reason is None for item in audit.exits if item.status.value == "unclassified")


def test_all_distinct_polynomial_branch_roots_are_retained():
    model, inputs, target = _line_case((_span(0, 1, (0.25, 0.125), (0.26171875, -0.0625, 0.0625)),))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert len(audit.exits) == 2
    assert tuple(item.family_parameter for item in audit.exits) == pytest.approx((0.25, 0.75))
    assert all(item.status.value == "unclassified" for item in audit.exits)
    assert all(item.extract_flow_kg_h > 0 and item.raffinate_flow_kg_h > 0 for item in audit.exits)
    assert all(item.pinch_extract_flow_kg_h > 0 and item.pinch_raffinate_flow_kg_h > 0 for item in audit.exits)


def test_shared_knot_root_merges_but_keeps_both_span_provenances():
    model, inputs, target = _line_case((
        _span(0, 0.5, (0.25, 0.0625), (0.265625, -0.015625)),
        _span(0.5, 1.0, (0.3125, 0.0625), (0.25, 0.015625)),
    ))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert len(audit.exits) == 1
    assert len(audit.exits[0].provenance) == 2


def test_shared_knot_with_opposite_sign_bounds_uses_canonical_endpoint():
    model, inputs, target = _line_case((
        _span(-1.0, 0.1, (0.25, 0.1), (0.3, -0.05)),
        _span(0.1, 1.1, (0.35, 0.1), (0.25, 0.05)),
    ))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert len(audit.exits) == 1
    assert audit.exits[0].family_parameter == 0.1


def test_interior_root_rounded_past_opposite_sign_upper_bound_stays_in_span():
    span = _span(-1.0, 0.1, (0.35,), (2.0**-54, 0.0, 0.0, 0.0, 0.0, 0.25))
    model, inputs, target = _line_case((span,))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    exit_audit, = audit.exits
    assert exit_audit.family_parameter < span.upper
    assert exit_audit.family_parameter >= span.lower


def test_close_interior_root_is_not_merged_with_shared_knot_root():
    model, inputs, target = _line_case((
        _span(0, 0.5, (0.25, 0.0625), (0.265625, -0.015625)),
        _span(0.5, 1.0, (0.3125, 0.0625), (0.25 - 2e-8, 0.5)),
    ))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert len(audit.exits) == 2
    assert audit.exits[0].family_parameter == 0.5
    assert audit.exits[1].family_parameter == pytest.approx(0.50000002, abs=1e-9)


def test_distinct_interior_roots_within_coordinate_tolerance_are_preserved():
    first, second = 0.25, 0.2500000074505806
    scale = float(2**32)
    span = _span(
        0, 1, (0.25, 0.125),
        (0.25 + scale * first * second, -scale * (first + second), scale),
    )
    pinch_e = cartesian_to_ternary(CartesianPoint(0.25, 0.25))
    pinch_r = cartesian_to_ternary(CartesianPoint(0.75, 0.25))
    model, inputs, target = _line_case((span,), pinch_e, pinch_r)
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert len(audit.exits) == 2
    assert tuple(item.family_parameter for item in audit.exits) == pytest.approx(
        (first, second), rel=0.0, abs=1e-9
    )


def test_distinct_nonshared_span_endpoint_roots_within_snap_tolerance_are_preserved():
    knot_a, knot_b = 0.5, 0.500000005
    model, inputs, target = _line_case((
        _span(0, knot_a, (0.25, 0.125), (0.265625, -0.015625)),
        _span(knot_b, 1.0, (0.375000000625, 0.062499999375), (0.25, 0.015625)),
    ))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert len(audit.exits) == 2
    assert tuple(item.family_parameter for item in audit.exits) == pytest.approx(
        (knot_a, knot_b), rel=0.0, abs=1e-9
    )


def test_interior_root_estimate_rounded_to_shared_boundary_is_not_merged():
    # The first span has an interior root of u**5 - (1 - 2**-52), whose
    # certified interval ends at 1 and whose estimate rounds to 1. The next
    # span has a separate exact root at the shared boundary.
    model, inputs, target = _line_case((
        _span(0.0, 1.0, (0.35,), (2.0**-54, 0.0, 0.0, 0.0, 0.0, 0.25)),
        _span(1.0, 2.0, (0.35,), (0.25, 0.015625)),
    ))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert len(audit.exits) == 2
    assert audit.exits[0].family_parameter < 1.0
    assert audit.exits[1].family_parameter == 1.0
    interior_root, exact_endpoint = (item.provenance[0] for item in audit.exits)
    assert interior_root.local_parameter == 1.0
    assert interior_root.root_lower < interior_root.root_upper
    assert exact_endpoint.root_lower == exact_endpoint.root_upper == 0.0


def test_tangent_root_retains_multiplicity_and_no_root_returns_empty_audit():
    tangent, inputs, target = _line_case((_span(0, 1, (0.25, 0.125), (0.265625, -0.0625, 0.0625)),))
    audit = pinch_construction.construct_pinch_exits(tangent, inputs, target, 10.0)
    assert len(audit.exits) == 1
    assert audit.exits[0].provenance[0].multiplicity == 2
    absent, inputs, target = _line_case((_span(0, 1, (0.25, 0.125), (0.3, 0.0, 0.0)),))
    assert pinch_construction.construct_pinch_exits(absent, inputs, target, 10.0).exits == ()


def test_collinear_extract_continuum_is_reported_as_unresolved_geometry():
    model, inputs, target = _line_case((_span(0, 1, (0.25, 0.125), (0.25,)),))
    from destilacion_playstore.core.exceptions import TernaryGeometryError
    with pytest.raises(TernaryGeometryError, match="continuum"):
        pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)


def test_parallel_pinch_difference_and_target_lines_are_retained_as_rejected_audit():
    model, inputs, target = _line_case(
        (_span(0, 1, (0.25, 0.125), (0.25,)),),
        cartesian_to_ternary(CartesianPoint(0.4, 0.2)),
        cartesian_to_ternary(CartesianPoint(0.6, 0.24)),
    )
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert audit.operating_point is None
    assert audit.exits == ()
    assert audit.rejection_reason


def test_positive_overall_flows_with_negative_pinch_flow_are_rejected_and_retained():
    model, inputs, target = _line_case((
        _span(0, 1, (0.25, 0.125), (0.26171875, -0.0625, 0.0625)),
    ))
    # This raffinate endpoint lies beyond E(0), away from P, so the pinch balance
    # needs a negative phase flow even though both overall exit flows are positive.
    model.pinch_raffinate = cartesian_to_ternary(CartesianPoint(0.1875, 0.262451171875))
    audit = pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    exit_audit = min(audit.exits, key=lambda item: abs(item.family_parameter - 0.25))
    assert exit_audit.extract_flow_kg_h > 0
    assert exit_audit.raffinate_flow_kg_h > 0
    assert exit_audit.status.value == "rejected"
    assert exit_audit.rejection_reason
    assert exit_audit.pinch_extract_flow_kg_h is not None
    assert exit_audit.pinch_raffinate_flow_kg_h is not None
    assert min(exit_audit.pinch_extract_flow_kg_h, exit_audit.pinch_raffinate_flow_kg_h) < 0


def test_root_isolation_uncertainty_is_not_relabelled_as_physical_rejection(
    measured_part3_model, monkeypatch
):
    inputs = _inputs()
    target = measured_part3_model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1
    )
    def fail(*args, **kwargs):
        raise ConvergenceError("forced isolation uncertainty")
    monkeypatch.setattr(pinch_construction, "isolate_unit_polynomial_roots", fail)
    with pytest.raises(ConvergenceError, match="forced isolation uncertainty"):
        pinch_construction.construct_pinch_exits(measured_part3_model, inputs, target, 0.8773355547)


def test_construction_rejects_nonfinite_input_and_audit_is_immutable(measured_part3_model):
    from dataclasses import FrozenInstanceError

    inputs = _inputs()
    target = measured_part3_model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1
    )
    with pytest.raises(ValueError, match="finite"):
        pinch_construction.construct_pinch_exits(measured_part3_model, inputs, target, float("nan"))
    audit = pinch_construction.construct_pinch_exits(
        measured_part3_model, inputs, target, _stationary_parameter(measured_part3_model, inputs)
    )
    with pytest.raises(FrozenInstanceError):
        audit.pinch_parameter = 0.0
    assert isinstance(audit.exits, tuple)


def test_nonfinite_feed_flow_is_rejected_by_input_validation(measured_part3_model):
    inputs = replace(_inputs(), feed_flow_kg_h=float("nan"))
    target = measured_part3_model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1
    )
    with pytest.raises(TernaryValidationError):
        pinch_construction.construct_pinch_exits(measured_part3_model, inputs, target, 0.8773355547)


def test_lstsq_numerical_failure_is_not_a_physical_rejection(monkeypatch):
    model, inputs, target = _line_case((
        _span(0, 1, (0.25, 0.125), (0.26171875, -0.0625, 0.0625)),
    ))
    def fail(*args, **kwargs):
        raise np.linalg.LinAlgError("injected least-squares failure")
    monkeypatch.setattr(pinch_construction.np.linalg, "lstsq", fail)
    with pytest.raises(ConvergenceError, match="least squares") as error:
        pinch_construction.construct_pinch_exits(model, inputs, target, 10.0)
    assert isinstance(error.value.__cause__, np.linalg.LinAlgError)


def test_construction_api_has_no_plotting_or_eager_sympy_imports():
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import destilacion_playstore.features.hunter_nash.domain.pinch_construction; "
            "assert 'sympy' not in sys.modules; assert 'matplotlib.pyplot' not in sys.modules",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr

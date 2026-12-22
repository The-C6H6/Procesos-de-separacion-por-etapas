"""Continuation within measured binodal branches beyond the final tie-line match."""

import pytest
import numpy as np
from scipy.interpolate import PchipInterpolator, PPoly
from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import ConvergenceError, TernaryEquilibriumError
from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import (
    calculate_minimum_solvent,
)
from destilacion_playstore.features.hunter_nash.domain.hunter_nash import solve_hunter_nash
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    PROGRESS_TOL,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    ComponentRole,
    HunterNashInputs,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
    TieLineQuery,
)


def test_minimum_solvent_discovers_physical_candidate_with_measured_continuation(
    measured_part3_model,
):
    model = measured_part3_model
    inputs = HunterNashInputs(
        1000.0,
        TernaryComposition(0.45, 0.0, 0.55),
        SolventMode.DIRECT,
        1000.0,
        TernaryComposition(0.0, 1.0, 0.0),
        0.10,
    )
    target = model.composition_at_role_fraction(
        BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.10
    )
    result = calculate_minimum_solvent(model, inputs, target)

    assert result.controlling_kg_h > 0.0
    assert model._extrapolation_upper(BinodalBranch.EXTRACT) > 1.0
    assert model._extrapolation_upper(BinodalBranch.RAFFINATE) > 1.0
    candidate = result.candidates[result.controlling_candidate_index]
    assert candidate.status.value == "applicable"
    assert candidate.extract is not None
    assert candidate.residual_kg_h == pytest.approx(0.0, abs=1e-6)
    assert any(
        tie_line.origin is TieLineOrigin.EXTRAPOLATED
        for tie_line in model.tie_lines_through(inputs.feed, TieLineQuery.INFINITE_LINE)
    )


def test_real_countercurrent_cascade_allows_first_raffinate_above_feed(measured_part3_model):
    model = measured_part3_model
    inputs = HunterNashInputs(
        feed_flow_kg_h=1000.0,
        feed=TernaryComposition(0.45, 0.0, 0.55),
        solvent_mode=SolventMode.DIRECT,
        solvent_value=240.0,
        solvent=TernaryComposition(0.0, 1.0, 0.0),
        target_raffinate_solute_fraction=0.0998796391221,
    )

    result = solve_hunter_nash(model, inputs)

    assert len(result.stages) == 28
    raffinate_solute = [stage.raffinate.a for stage in result.stages]
    assert raffinate_solute[0] > inputs.feed.a
    assert all(later < earlier for earlier, later in zip(raffinate_solute, raffinate_solute[1:]))
    assert raffinate_solute[-1] <= inputs.target_raffinate_solute_fraction + PROGRESS_TOL
    assert all(
        stage.extract_flow_kg_h is not None
        and stage.raffinate_flow_kg_h is not None
        and stage.extract_flow_kg_h > 0.0
        and stage.raffinate_flow_kg_h > 0.0
        for stage in result.stages
    )

    tolerance = max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (inputs.feed_flow_kg_h + result.operating_solvent_kg_h),
    )
    for index, stage in enumerate(result.stages):
        incoming_raffinate = inputs.feed if index == 0 else result.stages[index - 1].raffinate
        incoming_raffinate_flow = (
            inputs.feed_flow_kg_h
            if index == 0
            else result.stages[index - 1].raffinate_flow_kg_h
        )
        incoming_extract = result.stages[index + 1].extract if index + 1 < len(result.stages) else inputs.solvent
        incoming_extract_flow = (
            result.stages[index + 1].extract_flow_kg_h
            if index + 1 < len(result.stages)
            else result.operating_solvent_kg_h
        )
        residuals = tuple(
            incoming_raffinate_flow * raffinate_in
            + incoming_extract_flow * extract_in
            - stage.extract_flow_kg_h * extract_out
            - stage.raffinate_flow_kg_h * raffinate_out
            for raffinate_in, extract_in, extract_out, raffinate_out in zip(
                incoming_raffinate.as_tuple(),
                incoming_extract.as_tuple(),
                stage.extract.as_tuple(),
                stage.raffinate.as_tuple(),
                strict=True,
            )
        )
        assert max(abs(residual) for residual in residuals) <= tolerance


def test_unreliable_plait_still_rejects_continuation_beyond_measured_binodal(
    measured_part3_model,
):
    model = measured_part3_model
    branch = min(
        BinodalBranch,
        key=lambda item: model._extrapolation_upper(item),
    )
    boundary = model._extrapolation_upper(branch)

    assert model.composition_at_parameter(branch, boundary)
    with pytest.raises(TernaryEquilibriumError):
        model.composition_at_parameter(branch, np.nextafter(boundary, np.inf))


def test_measured_mapping_rejects_interior_derivative_reversal_in_real_ppoly(
    measured_part3_model,
):
    model = measured_part3_model
    polynomial = PPoly(
        np.array(
            [
                [0.0, 1.0 / 3.0],
                [0.0, -0.75],
                [0.0, 0.5225],
                [0.0, 0.0],
            ]
        ),
        np.array([0.0, 0.5, 1.0]),
        extrapolate=True,
    )
    derivative = polynomial.derivative()
    assert polynomial.x[-2] == 0.5
    assert derivative(1.0) > 0.0
    assert derivative(1.25) < 0.0
    assert derivative(1.5) > 0.0
    model._branch_parameters[BinodalBranch.EXTRACT] = polynomial

    assert not model._measured_correspondence_is_valid(1.5)


def test_adaptive_subdivision_detects_a_narrow_crossing_missed_by_33_samples():
    from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
        _adaptive_parameter_samples,
        _segments_cross,
    )

    tie_curve = PchipInterpolator(
        [0.0, 0.5001, 0.5002, 0.5003, 1.0],
        [0.1, 0.1, -0.1, 0.1, 0.1],
    )
    fixed_curve = lambda parameter: (parameter, 0.0)
    moving_curve = lambda parameter: (parameter, float(tie_curve(parameter)))
    uniform = tuple(np.linspace(0.0, 1.0, 33))
    adaptive = _adaptive_parameter_samples(
        (fixed_curve, moving_curve),
        tuple(tie_curve.x),
        tolerance=1e-6,
        max_nodes=4096,
        max_depth=24,
    )

    def paths_cross(parameters):
        first = tuple(fixed_curve(parameter) for parameter in parameters)
        second = tuple(moving_curve(parameter) for parameter in parameters)
        return any(
            _segments_cross(*first_segment, *second_segment)
            for first_segment in zip(first, first[1:])
            for second_segment in zip(second, second[1:])
        )

    assert not paths_cross(uniform)
    assert paths_cross(adaptive)


def test_measured_validation_seeds_preimages_of_binodal_knots(
    measured_part3_model, monkeypatch
):
    import destilacion_playstore.features.hunter_nash.domain.equilibrium as equilibrium

    model = measured_part3_model
    original = equilibrium._adaptive_parameter_samples
    received_seeds = []

    def recording_subdivision(curves, seed_parameters, **kwargs):
        received_seeds.append(tuple(seed_parameters))
        return original(curves, seed_parameters, **kwargs)

    monkeypatch.setattr(equilibrium, "_adaptive_parameter_samples", recording_subdivision)
    boundary = model._measured_correspondence_upper()
    model._measured_correspondence_is_valid(boundary)

    assert received_seeds
    expected_preimages = []
    for branch in BinodalBranch:
        mapping = model._branch_parameters[branch]
        mapped_start, mapped_end = float(mapping(1.0)), float(mapping(boundary))
        branch_curve = model._branches[branch]
        for node in set(branch_curve.first.x) | set(branch_curve.second.x):
            if min(mapped_start, mapped_end) < node < max(mapped_start, mapped_end):
                expected_preimages.append(
                    brentq(lambda value: float(mapping(value)) - float(node), 1.0, boundary)
                )
    assert expected_preimages
    assert all(
        any(abs(seed - expected) <= 1e-10 for seed in received_seeds[-1])
        for expected in expected_preimages
    )


def test_unresolved_geometry_budget_raises_convergence_error_not_no_candidate(
    measured_part3_model, monkeypatch
):
    import destilacion_playstore.features.hunter_nash.domain.equilibrium as equilibrium

    monkeypatch.setattr(equilibrium, "_MEASURED_GEOMETRY_MAX_NODES", 0)
    with pytest.raises(ConvergenceError, match="could not validate measured continuation"):
        measured_part3_model._extrapolation_upper(BinodalBranch.EXTRACT)


@pytest.mark.parametrize(
    "first,second",
    [
        (((0.0, 0.0), (2.0, 2.0)), ((0.0, 2.0), (2.0, 0.0))),
        (((0.0, 0.0), (1.0, 0.0)), ((1.0, 0.0), (1.0, 1.0))),
        (((0.0, 0.0), (2.0, 0.0)), ((1.0, 0.0), (3.0, 0.0))),
        (((0.0, 0.0), (1.0, 0.0)), ((2.0, 2.0), (3.0, 3.0))),
        (((0.0, 0.0), (1.0, 0.0)), ((1.0 + 5e-9, 0.0), (1.0 + 5e-9, 1.0))),
    ],
    ids=("crossing", "contact", "collinear-overlap", "disjoint", "near-tolerance"),
)
def test_bounded_segment_pair_check_matches_scalar_geometry(first, second):
    import destilacion_playstore.features.hunter_nash.domain.equilibrium as equilibrium

    scalar = equilibrium._segments_cross(*first, *second)
    assert equilibrium._segments_cross_filtered((first,), (second,)) is scalar


def test_bounded_segment_pair_check_skips_scalar_for_disjoint_boxes(monkeypatch):
    import destilacion_playstore.features.hunter_nash.domain.equilibrium as equilibrium

    def unexpected_scalar_call(*_segments):
        raise AssertionError("disjoint bounding boxes must skip exact segment geometry")

    monkeypatch.setattr(equilibrium, "_segments_cross", unexpected_scalar_call)
    assert not equilibrium._segments_cross_filtered(
        (((0.0, 0.0), (1.0, 1.0)),),
        (((3.0, 3.0), (4.0, 4.0)),),
    )

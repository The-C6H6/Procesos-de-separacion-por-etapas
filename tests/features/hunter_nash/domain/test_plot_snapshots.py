from dataclasses import FrozenInstanceError

import pytest

from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    BinodalBranch,
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    CandidateRejectionReason,
    CandidateStatus,
    ComponentRole,
    HunterNashInputs,
    ResolvedTieLine,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
    TieLineQuery,
)
from destilacion_playstore.features.hunter_nash.domain.minimum_solvent import (
    calculate_minimum_solvent,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    GEOMETRIC_RESIDUAL_TOL,
    INTERPOLATION_VALIDATION_SAMPLES,
)
from destilacion_playstore.features.hunter_nash.domain.geometry import ternary_to_cartesian


def test_measured_branch_snapshots_cover_full_branches_and_are_immutable(measured_part3_model):
    model = measured_part3_model
    system = model.system
    original_inputs = system.inputs
    original_audit = system.binodal_ordering_audit
    assert original_audit is not None

    for branch, field, points in (
        (BinodalBranch.EXTRACT, "binodal_extract_samples", original_audit.extract_branch_points),
        (BinodalBranch.RAFFINATE, "binodal_raffinate_samples", original_audit.raffinate_branch_points),
    ):
        samples = getattr(system, field)
        assert isinstance(samples, tuple)
        assert len(samples) > len(points)
        assert samples[0] == points[0]
        assert samples[-1] == points[-1]
        native = model._branches[branch]
        import numpy as np

        expected = tuple(
            model._branch_composition(branch, float(parameter))
            for parameter in np.linspace(0.0, 1.0, INTERPOLATION_VALIDATION_SAMPLES)
        )
        assert all(
            any(sample.as_tuple() == pytest.approx(point.as_tuple(), abs=1e-12) for sample in samples)
            for point in expected
        )
        for knot in (*native.first.x, *native.second.x):
            knot_comp = model._branch_composition(branch, float(knot))
            assert any(
                sample.as_tuple() == pytest.approx(knot_comp.as_tuple(), abs=GEOMETRIC_RESIDUAL_TOL)
                for sample in samples
            )

    assert system.inputs is original_inputs
    assert system.binodal_ordering_audit is original_audit
    with pytest.raises(FrozenInstanceError):
        system.binodal_extract_samples = ()


def test_minimum_solvent_candidate_retains_exact_feed_tie_line(smooth_ternary_inputs, monkeypatch):
    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    feed = TernaryComposition(0.4, 0.3, 0.3)
    solvent = TernaryComposition(0.0, 0.0, 1.0)
    target = TernaryComposition(0.2, 0.2, 0.6)
    emax = TernaryComposition(0.7, 0.2, 0.1)
    inputs = HunterNashInputs(100.0, feed, SolventMode.DIRECT, 250.0, solvent, 0.2)
    tie = ResolvedTieLine(
        emax, TernaryComposition(0.1, 0.4, 0.5), TieLineOrigin.EXPERIMENTAL
    )
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: (tie,))
    ties = model.tie_lines_through(inputs.feed, TieLineQuery.INFINITE_LINE)
    result = calculate_minimum_solvent(model, inputs, target)
    candidates = [candidate for candidate in result.candidates if candidate.status is CandidateStatus.APPLICABLE]
    assert candidates
    candidate = candidates[0]
    assert ties == (tie,)
    assert candidate.feed_tie_line is tie
    assert candidate.feed_tie_line.extract == candidate.extract
    assert candidate.feed_tie_line.raffinate is not None
    assert candidate.solvent_flow_kg_h is not None
    feed_xy = ternary_to_cartesian(feed)
    extract_xy = ternary_to_cartesian(candidate.feed_tie_line.extract)
    raffinate_xy = ternary_to_cartesian(candidate.feed_tie_line.raffinate)
    cross = (feed_xy.x - extract_xy.x) * (raffinate_xy.y - extract_xy.y) - (
        feed_xy.y - extract_xy.y
    ) * (raffinate_xy.x - extract_xy.x)
    length = ((raffinate_xy.x - extract_xy.x) ** 2 + (raffinate_xy.y - extract_xy.y) ** 2) ** 0.5
    assert abs(cross) / length <= GEOMETRIC_RESIDUAL_TOL


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("coincident_emax_target", CandidateRejectionReason.INVALID_GEOMETRY),
        ("coincident_feed_solvent", CandidateRejectionReason.INVALID_GEOMETRY),
        ("parallel_lines", CandidateRejectionReason.PARALLEL_LINES),
    ],
)
def test_rejected_minimum_candidates_retain_feed_tie_line(
    smooth_ternary_inputs, monkeypatch, case, reason
):
    from destilacion_playstore.core.exceptions import NoPhysicalMinimumSolventError, TernaryGeometryError
    import destilacion_playstore.features.hunter_nash.domain.minimum_solvent as solver

    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    feed = TernaryComposition(0.4, 0.3, 0.3)
    solvent = TernaryComposition(0.0, 0.0, 1.0)
    emax = TernaryComposition(0.7, 0.2, 0.1)
    target = TernaryComposition(0.2, 0.2, 0.6)
    if case == "coincident_emax_target":
        target = emax
    elif case == "coincident_feed_solvent":
        solvent = feed
    tie = ResolvedTieLine(emax, TernaryComposition(0.1, 0.4, 0.5), TieLineOrigin.EXPERIMENTAL)
    inputs = HunterNashInputs(100.0, feed, SolventMode.DIRECT, 250.0, solvent, 0.2)
    monkeypatch.setattr(model, "tie_lines_through", lambda point, query: (tie,))
    if case == "parallel_lines":
        monkeypatch.setattr(
            solver,
            "line_intersection",
            lambda *_args: (_ for _ in ()).throw(TernaryGeometryError("parallel lines")),
        )

    with pytest.raises(NoPhysicalMinimumSolventError) as error:
        calculate_minimum_solvent(model, inputs, target)

    assert len(error.value.candidates) == 1
    candidate = error.value.candidates[0]
    assert candidate.status is CandidateStatus.REJECTED
    assert candidate.rejection_reason is reason
    assert candidate.feed_tie_line is tie


def test_corrected_feed_minimum_candidate_value_remains_available(measured_part3_model):
    model = measured_part3_model
    feed = TernaryComposition(0.45, 0.0, 0.55)
    target = model.composition_at_role_fraction(BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, 0.1)
    inputs = HunterNashInputs(
        1000.0, feed, SolventMode.MINIMUM_MULTIPLE, 1.5, TernaryComposition(0.0, 1.0, 0.0), 0.1
    )
    result = calculate_minimum_solvent(model, inputs, target)
    assert result.controlling_kg_h == pytest.approx(216.98288377, abs=2e-5)


def test_empty_snapshots_remain_available_for_legacy_system_construction(smooth_ternary_inputs):
    system = build_equilibrium_system(smooth_ternary_inputs)
    assert system.binodal_extract_samples == ()
    assert system.binodal_raffinate_samples == ()

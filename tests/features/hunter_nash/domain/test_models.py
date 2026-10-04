import pytest

from destilacion_playstore.features.hunter_nash.domain.models import (
    CandidateRejectionReason,
    CandidateStatus,
    BinodalOrderingAudit,
    CartesianPoint,
    ComponentKey,
    ComponentNames,
    ComponentRole,
    ComponentRoleMap,
    ExperimentalTieLine,
    HunterNashInputs,
    HunterNashResult,
    HunterNashStage,
    MinimumSolventCandidate,
    MinimumSolventResult,
    PlaitPoint,
    PlaitPointOrigin,
    ResolvedTieLine,
    SingleStageInputs,
    SingleStageResult,
    SolventMode,
    TernaryComposition,
    TernaryEquilibriumSystem,
    TernarySystemInputs,
    TieLineOrigin,
    TieLineOrderingAudit,
)


@pytest.mark.parametrize(
    "values",
    [(float("nan"), 0.5, 0.5), (float("inf"), 0.0, 0.0), (-0.1, 0.5, 0.6), (0.2, 0.2, 0.2)],
)
def test_composition_requires_finite_nonnegative_fractions_summing_to_one(values):
    with pytest.raises(ValueError):
        TernaryComposition(*values)


def test_role_map_is_one_to_one_and_round_trips_abc_order():
    roles = ComponentRoleMap(ComponentKey.C, ComponentKey.A, ComponentKey.B)

    assert roles.key_for(ComponentRole.SOLUTE) is ComponentKey.C
    assert roles.role_for(ComponentKey.A) is ComponentRole.EXTRACTION_SOLVENT
    assert roles.to_abc((10.0, 20.0, 70.0)) == (20.0, 70.0, 10.0)
    assert roles.from_abc((20.0, 70.0, 10.0)) == (10.0, 20.0, 70.0)
    with pytest.raises(ValueError):
        ComponentRoleMap(ComponentKey.A, ComponentKey.A, ComponentKey.C)


def test_declared_extract_and_raffinate_endpoints_are_never_swapped():
    extract = TernaryComposition(0.2, 0.7, 0.1)
    raffinate = TernaryComposition(0.1, 0.1, 0.8)
    tie_line = ExperimentalTieLine(extract=extract, raffinate=raffinate)

    assert tie_line.extract is extract
    assert tie_line.raffinate is raffinate


def test_candidate_status_and_rejection_reason_are_consistent():
    with pytest.raises(ValueError):
        MinimumSolventCandidate(status=CandidateStatus.REJECTED)
    with pytest.raises(ValueError):
        MinimumSolventCandidate(
            status=CandidateStatus.APPLICABLE,
            rejection_reason=CandidateRejectionReason.NONFINITE_VALUE,
        )
    candidate = MinimumSolventCandidate(
        status=CandidateStatus.REJECTED,
        rejection_reason=CandidateRejectionReason.NONFINITE_VALUE,
    )
    assert candidate.rejection_reason is CandidateRejectionReason.NONFINITE_VALUE


def test_single_stage_and_hunter_nash_results_are_distinct_immutable_types(
    shuffled_ternary_system,
):
    composition = TernaryComposition(0.2, 0.3, 0.5)
    candidate_extract = TernaryComposition(0.6, 0.25, 0.15)
    candidate_raffinate = TernaryComposition(0.2, 0.35, 0.45)
    candidate_mixture = TernaryComposition(
        *((extract + raffinate) / 2 for extract, raffinate in zip(
            candidate_extract.as_tuple(), candidate_raffinate.as_tuple(), strict=True
        ))
    )
    single_inputs = SingleStageInputs(100.0, composition, 50.0, composition)
    hunter_inputs = HunterNashInputs(
        100.0,
        composition,
        SolventMode.DIRECT,
        50.0,
        composition,
        0.2,
    )
    single_result = SingleStageResult(
        single_inputs,
        shuffled_ternary_system,
        composition,
        ResolvedTieLine(composition, composition, TieLineOrigin.EXPERIMENTAL),
        90.0,
        60.0,
        0.0,
        (0.0, 0.0, 0.0),
    )
    hn_result = HunterNashResult(
        hunter_inputs,
        shuffled_ternary_system,
        composition,
        MinimumSolventResult(
            (
                MinimumSolventCandidate(
                    CandidateStatus.APPLICABLE,
                    candidate_extract,
                    candidate_mixture,
                    10.0,
                    0.0,
                ),
            ),
            10.0,
            0,
        ),
        50.0,
        composition,
        composition,
        (HunterNashStage(
            1,
            candidate_extract,
            candidate_raffinate,
            TieLineOrigin.EXPERIMENTAL,
            0.5,
            equilibrium_residual=0.0,
        ),),
        CartesianPoint(-0.1, -(3**0.5) / 10),
    )

    assert SingleStageResult.__dataclass_params__.frozen
    assert HunterNashResult.__dataclass_params__.frozen
    assert SingleStageResult is not HunterNashResult
    assert single_result.warnings == ()
    assert hn_result.stage_count == 1
    assert hn_result.achieved_raffinate == candidate_raffinate
    candidate = hn_result.minimum_solvent.candidates[0]
    assert candidate.mixture == candidate_mixture
    assert candidate.mixture != candidate.extract
    assert not hasattr(single_result, "__dict__")
    with pytest.raises(AttributeError):
        single_result.extract_flow_kg_h = 10.0


def test_three_complete_tie_lines_are_the_minimum():
    incomplete = tuple(
        ExperimentalTieLine(
            extract=TernaryComposition(0.1, 0.8, 0.1),
            raffinate=TernaryComposition(0.2, 0.1, 0.7),
        )
        for _ in range(2)
    )
    from destilacion_playstore.core.exceptions import TernaryValidationError
    from destilacion_playstore.features.hunter_nash.domain.models import TernarySystemInputs
    from destilacion_playstore.features.hunter_nash.domain.validation import validate_system_inputs

    with pytest.raises(TernaryValidationError):
        validate_system_inputs(TernarySystemInputs(
            names=ComponentNames("A", "B", "C"),
            roles=ComponentRoleMap(ComponentKey.A, ComponentKey.B, ComponentKey.C),
            solubility_points=(
                TernaryComposition(0.1, 0.8, 0.1),
                TernaryComposition(0.2, 0.7, 0.1),
                TernaryComposition(0.3, 0.6, 0.1),
            ),
            tie_lines=incomplete,
        ))


def test_equilibrium_system_retains_raw_and_ordered_solubility_audit():
    raw_points = tuple(TernaryComposition(x, 0.5 - x / 2, 0.5 - x / 2) for x in (0.1, 0.2, 0.3))
    ordered_points = tuple(reversed(raw_points))
    inputs = TernarySystemInputs(
        names=ComponentNames("A", "B", "C"),
        roles=ComponentRoleMap(ComponentKey.A, ComponentKey.B, ComponentKey.C),
        solubility_points=raw_points,
        tie_lines=(),
    )
    audit = BinodalOrderingAudit(
        original_to_ordered_indices=(2, 1, 0),
        ordered_points=ordered_points,
        extract_branch_points=ordered_points,
        raffinate_branch_points=ordered_points,
        split_index=1,
        direction="reverse",
        source_row_indices=(2, 1, 0),
    )
    system = TernaryEquilibriumSystem(
        inputs=inputs,
        ordered_tie_lines=(),
        ordering_audit=TieLineOrderingAudit((), ()),
        plait_point=None,
        binodal_ordering_audit=audit,
    )

    assert system.inputs.solubility_points is raw_points
    assert system.binodal_ordering_audit is audit


def test_plait_point_preserves_estimation_origin_and_residual():
    point = PlaitPoint(
        TernaryComposition(0.2, 0.3, 0.5),
        origin=PlaitPointOrigin.ESTIMATED,
        residual=2.5e-10,
    )

    assert point.origin is PlaitPointOrigin.ESTIMATED
    assert point.residual == pytest.approx(2.5e-10)


@pytest.mark.parametrize("residual", [-1.0, float("nan"), float("inf")])
def test_plait_point_rejects_invalid_estimation_residual(residual):
    with pytest.raises(ValueError):
        PlaitPoint(TernaryComposition(0.2, 0.3, 0.5), residual=residual)

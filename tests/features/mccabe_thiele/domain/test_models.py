from dataclasses import FrozenInstanceError

import pytest

from destilacion_playstore.features.mccabe_thiele.domain.models import (
    CandidateRejectionReason,
    EquilibriumKind,
    InternalFlows,
    McCabeInputs,
    MinimumRefluxCandidate,
    MinimumRefluxCandidateKind,
    MinimumRefluxCandidateStatus,
    MinimumRefluxConstraint,
    MinimumRefluxResult,
    OperatingGeometryAssessment,
    OperatingLine,
    OperatingRefluxResult,
    RefluxFlowLimits,
    RefluxMode,
    StageStep,
    ThermalState,
)


def valid_inputs() -> McCabeInputs:
    return McCabeInputs(
        component_1="benzene",
        component_2="toluene",
        equilibrium_kind=EquilibriumKind.IDEAL,
        pressure_kpa=101.325,
        feed_flow_kmol_h=100.0,
        feed_z_a=0.50,
        feed_temperature_c=92.0,
        distillate_x_a=0.95,
        bottoms_x_a=0.05,
        reflux_mode=RefluxMode.MULTIPLE,
        reflux_value=1.5,
    )


def test_enums_expose_persistable_values() -> None:
    assert EquilibriumKind.IDEAL.value == "ideal"
    assert EquilibriumKind.NONIDEAL.value == "nonideal"
    assert RefluxMode.DIRECT.value == "direct"
    assert RefluxMode.MULTIPLE.value == "multiple"
    assert ThermalState.TWO_PHASE.value == "two_phase"


def test_inputs_are_frozen_and_slotted() -> None:
    inputs = valid_inputs()

    with pytest.raises(FrozenInstanceError):
        inputs.pressure_kpa = 200.0

    assert not hasattr(inputs, "__dict__")


def test_stage_step_captures_auditable_geometry() -> None:
    step = StageStep(
        stage_number=3,
        start_x=0.8,
        start_y=0.8,
        equilibrium_x=0.6,
        equilibrium_y=0.8,
        operating_y=0.7,
        section="rectification",
        operating_line="LOZE",
        residual=1e-10,
        is_feed_stage=False,
        is_final=False,
        is_reboiler=False,
    )

    assert step.stage_number == 3
    assert step.equilibrium_x == pytest.approx(0.6)
    assert not hasattr(step, "__dict__")


def test_minimum_reflux_candidate_lifecycle_is_explicit() -> None:
    discovered = MinimumRefluxCandidate(
        kind=MinimumRefluxCandidateKind.FEED_PINCH,
        section="feed",
        r_value=1.2,
        x=0.4,
        y=0.6,
        status=MinimumRefluxCandidateStatus.DISCOVERED,
    )
    applicable = MinimumRefluxCandidate(
        kind=MinimumRefluxCandidateKind.RECTIFYING_TANGENCY,
        section="rectification",
        r_value=1.4,
        x=0.7,
        y=0.8,
        status=MinimumRefluxCandidateStatus.APPLICABLE,
    )
    rejected = MinimumRefluxCandidate(
        kind=MinimumRefluxCandidateKind.STRIPPING_TANGENCY,
        section="stripping",
        r_value=0.8,
        x=0.2,
        y=0.3,
        status=MinimumRefluxCandidateStatus.REJECTED,
        rejection_reason=CandidateRejectionReason.NEGATIVE_STRIPPING_VAPOR_FLOW,
    )

    assert discovered.rejection_reason is None
    assert applicable.rejection_reason is None
    assert rejected.rejection_reason is CandidateRejectionReason.NEGATIVE_STRIPPING_VAPOR_FLOW
    assert not hasattr(discovered, "__dict__")


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        (
            MinimumRefluxCandidateStatus.DISCOVERED,
            CandidateRejectionReason.NONFINITE_VALUE,
        ),
        (
            MinimumRefluxCandidateStatus.APPLICABLE,
            CandidateRejectionReason.WRONG_SECTION,
        ),
        (MinimumRefluxCandidateStatus.REJECTED, None),
    ],
)
def test_minimum_reflux_candidate_rejects_contradictory_state(
    status,
    reason,
) -> None:
    with pytest.raises(ValueError):
        MinimumRefluxCandidate(
            kind=MinimumRefluxCandidateKind.FEED_PINCH,
            section="feed",
            r_value=1.0,
            x=0.4,
            y=0.6,
            status=status,
            rejection_reason=reason,
        )


def test_minimum_and_operating_reflux_are_separate_immutable_types() -> None:
    flow_limits = RefluxFlowLimits(
        r_liquid_rectifying=0.0,
        r_vapor_rectifying=-1.0,
        r_liquid_stripping=-0.2,
        r_vapor_stripping=0.4,
        r_min_flow=0.4,
        controlling_constraint=MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW,
    )
    minimum = MinimumRefluxResult(
        candidates=(),
        r_min_pinch=None,
        r_min_tangency=None,
        r_min_flow=0.4,
        r_min_effective=0.4,
        controlling_constraint=MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW,
        minimum_line=OperatingLine("Rmin", 2.0 / 7.0, 0.5),
        flow_limits=flow_limits,
    )
    operating = OperatingRefluxResult(r_operating=0.8)
    flows = InternalFlows(48.0, 108.0, 28.0, 88.0)
    geometry = OperatingGeometryAssessment(
        is_feasible=True,
        feed_intersection_x=0.4,
        feed_intersection_y=0.5,
        minimum_rectifying_margin=0.1,
        minimum_stripping_margin=0.1,
        failure_reason=None,
    )

    assert minimum.r_min_effective == pytest.approx(0.4)
    assert operating.r_operating == pytest.approx(0.8)
    assert flows.vapor_stripping_kmol_h == pytest.approx(88.0)
    assert geometry.is_feasible
    assert type(minimum) is not type(operating)


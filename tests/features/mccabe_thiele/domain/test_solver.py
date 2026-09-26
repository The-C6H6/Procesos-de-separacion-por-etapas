from dataclasses import replace
import math

import pytest

from destilacion_playstore.core.exceptions import (
    AzeotropicBarrierError,
    StageLimitError,
)
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    OperatingLine,
    OperatingLines,
    RefluxMode,
)
from destilacion_playstore.features.mccabe_thiele.domain.solver import step_stages


class SmoothEquilibrium:
    @staticmethod
    def equilibrium_y(x_a: float) -> float:
        return math.sqrt(x_a)

    @staticmethod
    def crosses_diagonal(lower_x: float, upper_x: float) -> bool:
        del lower_x, upper_x
        return False


@pytest.fixture
def inputs() -> McCabeInputs:
    return McCabeInputs(
        "a", "b", EquilibriumKind.IDEAL, 101.325, 100.0, 0.5, 90.0,
        0.90, 0.10, RefluxMode.MULTIPLE, 1.5,
    )


@pytest.fixture
def lines() -> OperatingLines:
    rectifying = OperatingLine("LOZE", 0.75, 0.225)
    intersection_x = 0.5
    intersection_y = rectifying.y(intersection_x)
    stripping_slope = (intersection_y - 0.1) / (intersection_x - 0.1)
    return OperatingLines(
        feed_line=OperatingLine("q-line", None, None, vertical_x=0.5),
        rectifying=rectifying,
        stripping=OperatingLine(
            "LOZA",
            stripping_slope,
            0.1 * (1.0 - stripping_slope),
        ),
        intersection_x=intersection_x,
        intersection_y=intersection_y,
    )


def test_steps_are_geometrically_auditable(inputs, lines) -> None:
    steps = step_stages(SmoothEquilibrium(), inputs, lines)

    assert tuple(step.stage_number for step in steps) == tuple(
        range(1, len(steps) + 1)
    )
    assert all(
        SmoothEquilibrium.equilibrium_y(step.equilibrium_x)
        == pytest.approx(step.equilibrium_y)
        for step in steps
    )
    assert all(abs(step.residual) <= 1e-6 for step in steps)
    assert steps[-1].equilibrium_x <= inputs.bottoms_x_a + 1e-6
    assert steps[-1].is_final
    assert steps[-1].is_reboiler


def test_feed_stage_is_first_stripping_stage(inputs, lines) -> None:
    steps = step_stages(SmoothEquilibrium(), inputs, lines)
    feed_steps = [step for step in steps if step.is_feed_stage]

    assert len(feed_steps) == 1
    feed = feed_steps[0]
    assert feed.section == "feed_transition"
    assert feed.operating_line == "LOZA"
    assert all(
        step.operating_line == "LOZE"
        for step in steps
        if step.stage_number < feed.stage_number
    )


def test_net_npt_convention_follows_reboiler(inputs, lines) -> None:
    steps = step_stages(SmoothEquilibrium(), inputs, lines)

    net = len(steps)
    npt = net - 1

    assert net >= 1
    assert npt >= 0
    assert sum(step.is_reboiler for step in steps) == 1


def test_azeotropic_barrier_is_rejected(inputs, lines) -> None:
    class Azeotropic(SmoothEquilibrium):
        @staticmethod
        def crosses_diagonal(lower_x: float, upper_x: float) -> bool:
            return lower_x < 0.4 < upper_x

    with pytest.raises(AzeotropicBarrierError):
        step_stages(Azeotropic(), inputs, lines)


def test_nonfinite_equilibrium_is_rejected(inputs, lines) -> None:
    class Nonfinite(SmoothEquilibrium):
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            del x_a
            return float("nan")

    with pytest.raises(StageLimitError, match="finito"):
        step_stages(Nonfinite(), inputs, lines)


def test_repeated_state_is_rejected(inputs) -> None:
    class DiagonalEquilibrium(SmoothEquilibrium):
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a

    lines = OperatingLines(
        feed_line=OperatingLine("q-line", None, None, vertical_x=0.5),
        rectifying=OperatingLine("LOZE", 1.0, 0.0),
        stripping=OperatingLine("LOZA", 1.0, 0.0),
        intersection_x=0.5,
        intersection_y=0.5,
    )

    with pytest.raises(StageLimitError, match="avanzar"):
        step_stages(DiagonalEquilibrium(), inputs, lines)


def test_maximum_stage_guard_is_enforced(inputs, lines) -> None:
    with pytest.raises(StageLimitError, match="2"):
        step_stages(SmoothEquilibrium(), inputs, lines, max_stages=2)


def test_final_stage_is_counted_once_when_landing_on_xw(inputs, lines) -> None:
    adjusted = replace(inputs, bottoms_x_a=0.09)
    steps = step_stages(SmoothEquilibrium(), adjusted, lines)

    assert sum(step.is_final for step in steps) == 1
    assert steps[-1].stage_number == len(steps)

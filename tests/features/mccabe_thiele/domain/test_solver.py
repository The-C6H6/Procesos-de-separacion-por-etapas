from dataclasses import replace
import math
from types import SimpleNamespace

import pytest

from destilacion_playstore.core.exceptions import (
    AzeotropicBarrierError,
    InvalidInternalFlowError,
    NoPhysicalSeparationError,
    StageLimitError,
)
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    InternalFlows,
    McCabeInputs,
    MinimumRefluxConstraint,
    MinimumRefluxResult,
    OperatingLine,
    OperatingLines,
    OperatingRefluxResult,
    RefluxFlowLimits,
    RefluxMode,
)
from destilacion_playstore.features.mccabe_thiele.domain import solver
from destilacion_playstore.features.mccabe_thiele.domain.solver import (
    solve_mccabe_thiele,
    step_stages,
)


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


def _minimum_result() -> MinimumRefluxResult:
    return MinimumRefluxResult(
        candidates=(),
        r_min_pinch=1.0,
        r_min_tangency=None,
        r_min_flow=0.0,
        r_min_effective=1.0,
        controlling_constraint=MinimumRefluxConstraint.FEED_PINCH,
        minimum_line=OperatingLine("Rmin", 0.5, 0.45),
        flow_limits=RefluxFlowLimits(
            0.0,
            -1.0,
            -0.5,
            0.0,
            0.0,
            MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW,
        ),
    )


def _solve_with_patched_dependencies(
    monkeypatch,
    inputs,
    model,
    *,
    flows=InternalFlows(75.0, 125.0, 125.0, 75.0),
    geometry_feasible=True,
):
    minimum = _minimum_result()
    operating = OperatingRefluxResult(1.5)
    operating_lines = SimpleNamespace()
    stages = (SimpleNamespace(is_feed_stage=True, is_reboiler=True),)
    monkeypatch.setattr(solver, "validate_inputs", lambda value: None)
    monkeypatch.setattr(solver, "solve_material_balance", lambda value: (50.0, 50.0))
    monkeypatch.setattr(
        solver,
        "calculate_feed_condition",
        lambda *args: SimpleNamespace(q=0.5),
    )
    monkeypatch.setattr(solver, "calculate_minimum_reflux", lambda *args, **kwargs: minimum)
    monkeypatch.setattr(solver, "resolve_operating_reflux", lambda *args: operating)
    monkeypatch.setattr(
        solver,
        "calculate_internal_flows",
        lambda **kwargs: flows,
    )
    monkeypatch.setattr(
        solver,
        "evaluate_operating_geometry",
        lambda *args: SimpleNamespace(is_feasible=geometry_feasible),
    )
    monkeypatch.setattr(solver, "build_operating_lines", lambda *args: operating_lines)
    monkeypatch.setattr(solver, "step_stages", lambda *args: stages)
    result = solve_mccabe_thiele(
        inputs=inputs,
        model=model,
        selected_component_1=None,
        selected_component_2=None,
        antoine_a=None,
        antoine_b=None,
        thermophysical_a=None,
        thermophysical_b=None,
    )
    return result, minimum, operating


def test_solver_rejects_azeotrope_before_minimum_reflux(monkeypatch, inputs) -> None:
    model = SimpleNamespace(
        crosses_diagonal=lambda lower, upper: True,
        profile=(),
        component_a=None,
        component_b=None,
    )
    monkeypatch.setattr(solver, "validate_inputs", lambda value: None)
    monkeypatch.setattr(solver, "solve_material_balance", lambda value: (50.0, 50.0))
    monkeypatch.setattr(
        solver,
        "calculate_feed_condition",
        lambda *args: SimpleNamespace(q=0.5),
    )
    monkeypatch.setattr(
        solver,
        "calculate_minimum_reflux",
        lambda *args, **kwargs: pytest.fail("minimum reflux ran before azeotrope check"),
    )

    with pytest.raises(AzeotropicBarrierError):
        solve_mccabe_thiele(
            inputs=inputs,
            model=model,
            selected_component_1=None,
            selected_component_2=None,
            antoine_a=None,
            antoine_b=None,
            thermophysical_a=None,
            thermophysical_b=None,
        )


def test_solver_stores_separated_reflux_and_flows(monkeypatch, inputs) -> None:
    model = SimpleNamespace(
        crosses_diagonal=lambda lower, upper: False,
        profile=(),
        component_a=None,
        component_b=None,
    )
    result, minimum, operating = _solve_with_patched_dependencies(
        monkeypatch, inputs, model
    )

    assert result.minimum_reflux is minimum
    assert result.operating_reflux is operating
    assert result.internal_flows_at_operating_reflux == InternalFlows(
        75.0, 125.0, 125.0, 75.0
    )


def test_solver_rejects_nonpositive_operating_flow(monkeypatch, inputs) -> None:
    model = SimpleNamespace(
        crosses_diagonal=lambda lower, upper: False,
        profile=(),
        component_a=None,
        component_b=None,
    )
    with pytest.raises(InvalidInternalFlowError):
        _solve_with_patched_dependencies(
            monkeypatch,
            inputs,
            model,
            flows=InternalFlows(75.0, 125.0, 125.0, 0.0),
        )


def test_solver_rejects_infeasible_geometry_at_operating_reflux(
    monkeypatch, inputs
) -> None:
    model = SimpleNamespace(
        crosses_diagonal=lambda lower, upper: False,
        profile=(),
        component_a=None,
        component_b=None,
    )
    with pytest.raises(NoPhysicalSeparationError):
        _solve_with_patched_dependencies(
            monkeypatch,
            inputs,
            model,
            geometry_feasible=False,
        )

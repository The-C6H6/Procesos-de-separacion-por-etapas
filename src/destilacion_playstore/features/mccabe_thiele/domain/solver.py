import math

from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import (
    AzeotropicBarrierError,
    InvalidInternalFlowError,
    NoPhysicalSeparationError,
    RootNotBracketedError,
    StageLimitError,
)
from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    ThermophysicalProperties,
    VanLaarPair,
)

from .equilibrium import BinaryEquilibriumModel
from .feed import calculate_feed_condition, solve_material_balance
from .models import (
    McCabeInputs,
    McCabeThieleResult,
    OperatingLines,
    StageStep,
)
from .minimum_reflux import (
    calculate_internal_flows,
    calculate_minimum_reflux,
    evaluate_operating_geometry,
)
from .operating_lines import (
    build_feed_line,
    build_operating_lines,
    resolve_operating_reflux,
)
from .validation import validate_inputs
from .tolerances import FLOW_TOL_KMOL_H

GENERAL_TOL = 1e-6
MAX_STAGES = 500


def _invert_equilibrium(
    model: BinaryEquilibriumModel,
    y_value: float,
    upper_x: float,
) -> float:
    def residual(x_value: float) -> float:
        equilibrium = model.equilibrium_y(x_value)
        if not math.isfinite(equilibrium):
            raise StageLimitError("El equilibrio produjo un valor no finito")
        return equilibrium - y_value

    lower_value = residual(0.0)
    upper_value = residual(min(1.0, max(upper_x, GENERAL_TOL)))
    if abs(lower_value) <= GENERAL_TOL:
        return 0.0
    if abs(upper_value) <= GENERAL_TOL:
        return min(1.0, max(upper_x, GENERAL_TOL))
    if lower_value * upper_value > 0.0:
        raise RootNotBracketedError(
            f"No existe una intersección horizontal física para y={y_value:.6g}"
        )
    return brentq(residual, 0.0, min(1.0, max(upper_x, GENERAL_TOL)))


def step_stages(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    lines: OperatingLines,
    *,
    max_stages: int = MAX_STAGES,
) -> tuple[StageStep, ...]:
    current_x = inputs.distillate_x_a
    current_y = inputs.distillate_x_a
    steps: list[StageStep] = []
    feed_assigned = False

    while len(steps) < max_stages:
        if not math.isfinite(current_x) or not math.isfinite(current_y):
            raise StageLimitError("El escalonamiento produjo un valor no finito")
        equilibrium_x = _invert_equilibrium(model, current_y, current_x)
        equilibrium_y = model.equilibrium_y(equilibrium_x)
        residual = equilibrium_y - current_y
        is_final = equilibrium_x <= inputs.bottoms_x_a + GENERAL_TOL

        if is_final:
            operating_y = current_y
            line_name = "LOZA"
            section = "stripping"
            is_feed_stage = not feed_assigned
            feed_assigned = True
        elif equilibrium_x > lines.intersection_x + GENERAL_TOL:
            operating_y = lines.rectifying.y(equilibrium_x)
            line_name = "LOZE"
            section = "rectification"
            is_feed_stage = False
        else:
            operating_y = lines.stripping.y(equilibrium_x)
            line_name = "LOZA"
            is_feed_stage = not feed_assigned
            section = "feed_transition" if is_feed_stage else "stripping"
            feed_assigned = True

        step = StageStep(
            stage_number=len(steps) + 1,
            start_x=current_x,
            start_y=current_y,
            equilibrium_x=equilibrium_x,
            equilibrium_y=equilibrium_y,
            operating_y=operating_y,
            section=section,
            operating_line=line_name,
            residual=residual,
            is_feed_stage=is_feed_stage,
            is_final=is_final,
            is_reboiler=is_final,
        )
        steps.append(step)
        if is_final:
            return tuple(steps)
        if not math.isfinite(operating_y):
            raise StageLimitError("La línea operativa produjo un valor no finito")
        if (
            abs(equilibrium_x - current_x) <= GENERAL_TOL
            and abs(operating_y - current_y) <= GENERAL_TOL
        ):
            raise StageLimitError("El escalonamiento dejó de avanzar")
        if operating_y >= current_y - GENERAL_TOL:
            raise StageLimitError("El escalonamiento dejó de avanzar")
        current_x = equilibrium_x
        current_y = operating_y

    raise StageLimitError(
        f"El escalonamiento alcanzó el límite de {max_stages} etapas"
    )


def solve_mccabe_thiele(
    *,
    inputs: McCabeInputs,
    model: BinaryEquilibriumModel,
    selected_component_1: Component,
    selected_component_2: Component,
    antoine_a: AntoineParameters,
    antoine_b: AntoineParameters,
    thermophysical_a: ThermophysicalProperties,
    thermophysical_b: ThermophysicalProperties,
    van_laar: VanLaarPair | None = None,
) -> McCabeThieleResult:
    validate_inputs(inputs)
    distillate, bottoms = solve_material_balance(inputs)
    feed = calculate_feed_condition(
        inputs,
        model,
        thermophysical_a,
        thermophysical_b,
    )
    if model.crosses_diagonal(inputs.bottoms_x_a, inputs.distillate_x_a):
        raise AzeotropicBarrierError(
            "Un azeótropo bloquea la separación solicitada"
        )
    feed_line = build_feed_line(feed.q, inputs.feed_z_a)
    minimum = calculate_minimum_reflux(
        model,
        inputs,
        feed_line,
        distillate_flow_kmol_h=distillate,
        q=feed.q,
    )
    operating = resolve_operating_reflux(inputs, minimum)
    flows = calculate_internal_flows(
        feed_flow_kmol_h=inputs.feed_flow_kmol_h,
        distillate_flow_kmol_h=distillate,
        q=feed.q,
        reflux=operating.r_operating,
    )
    if any(
        value <= FLOW_TOL_KMOL_H
        for value in (
            flows.liquid_rectifying_kmol_h,
            flows.vapor_rectifying_kmol_h,
            flows.liquid_stripping_kmol_h,
            flows.vapor_stripping_kmol_h,
        )
    ):
        raise InvalidInternalFlowError(
            "Rop produce uno o más flujos internos no positivos"
        )
    geometry = evaluate_operating_geometry(
        model,
        inputs,
        feed_line,
        operating.r_operating,
    )
    if not geometry.is_feasible:
        raise NoPhysicalSeparationError(
            "Rop no produce una geometría operativa físicamente factible"
        )
    lines = build_operating_lines(inputs, feed.q, operating)
    stages = step_stages(model, inputs, lines)
    return McCabeThieleResult(
        inputs=inputs,
        selected_component_1=selected_component_1,
        selected_component_2=selected_component_2,
        component_a=model.component_a,
        component_b=model.component_b,
        antoine_a=antoine_a,
        antoine_b=antoine_b,
        thermophysical_a=thermophysical_a,
        thermophysical_b=thermophysical_b,
        van_laar=van_laar,
        equilibrium_points=model.profile,
        distillate_flow_kmol_h=distillate,
        bottoms_flow_kmol_h=bottoms,
        feed_condition=feed,
        minimum_reflux=minimum,
        operating_reflux=operating,
        internal_flows_at_operating_reflux=flows,
        operating_lines=lines,
        stages=stages,
    )

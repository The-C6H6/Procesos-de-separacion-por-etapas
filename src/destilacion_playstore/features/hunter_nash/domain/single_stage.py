"""Material-balance solver for one equilibrium liquid-liquid extraction stage."""

from math import isfinite

from destilacion_playstore.core.exceptions import (
    TernaryEquilibriumError,
    TernaryValidationError,
)

from .equilibrium import TernaryEquilibriumModel
from .geometry import lever_rule_flows
from .models import (
    SingleStageInputs,
    SingleStageResult,
    TernaryComposition,
    TieLineOrigin,
    TieLineQuery,
)
from .tolerances import BALANCE_ABS_TOL_KG_H, BALANCE_REL_TOL
from .validation import validate_single_stage_inputs


def solve_single_stage(
    model: TernaryEquilibriumModel,
    inputs: SingleStageInputs,
) -> SingleStageResult:
    """Mix feed and solvent, resolve their physical tie line, and audit phase balances."""
    if not isinstance(model, TernaryEquilibriumModel):
        raise TernaryValidationError("Se requiere un modelo de equilibrio ternario válido")
    if not isinstance(inputs, SingleStageInputs):
        raise TernaryValidationError("Las entradas de extracción de una etapa no son válidas")
    validate_single_stage_inputs(inputs)

    total_flow = inputs.feed_flow_kg_h + inputs.solvent_flow_kg_h
    if not isfinite(total_flow) or total_flow <= 0.0:
        raise TernaryValidationError("El flujo total debe ser finito y mayor que cero")
    mixture_values = tuple(
        (inputs.feed_flow_kg_h * feed_fraction
         + inputs.solvent_flow_kg_h * solvent_fraction) / total_flow
        for feed_fraction, solvent_fraction in zip(
            inputs.feed.as_tuple(), inputs.solvent.as_tuple(), strict=True
        )
    )
    try:
        mixture = TernaryComposition(*mixture_values)
    except ValueError as error:
        raise TernaryValidationError("El balance de mezcla produjo una composición inválida") from error

    equilibrium_line = model.tie_line_through(mixture, TieLineQuery.SEGMENT)
    extract_flow, raffinate_flow = lever_rule_flows(
        total_flow,
        mixture,
        equilibrium_line.extract,
        equilibrium_line.raffinate,
    )

    global_residual = total_flow - extract_flow - raffinate_flow
    component_residuals = tuple(
        total_flow * mixture_fraction
        - extract_flow * extract_fraction
        - raffinate_flow * raffinate_fraction
        for mixture_fraction, extract_fraction, raffinate_fraction in zip(
            mixture.as_tuple(),
            equilibrium_line.extract.as_tuple(),
            equilibrium_line.raffinate.as_tuple(),
            strict=True,
        )
    )
    balance_tolerance = max(BALANCE_ABS_TOL_KG_H, BALANCE_REL_TOL * total_flow)
    if abs(global_residual) > balance_tolerance or any(
        abs(residual) > balance_tolerance for residual in component_residuals
    ):
        raise TernaryEquilibriumError("Single-stage material balances exceed the configured tolerance")

    warnings = list(equilibrium_line.warnings)
    if equilibrium_line.origin is TieLineOrigin.EXTRAPOLATED:
        warning = "La línea de reparto se obtuvo mediante extrapolación controlada."
        if warning not in warnings:
            warnings.append(warning)

    return SingleStageResult(
        inputs=inputs,
        system=model.system,
        mixture=mixture,
        equilibrium_line=equilibrium_line,
        extract_flow_kg_h=extract_flow,
        raffinate_flow_kg_h=raffinate_flow,
        global_balance_residual=global_residual,
        component_balance_residuals=component_residuals,
        warnings=tuple(warnings),
    )

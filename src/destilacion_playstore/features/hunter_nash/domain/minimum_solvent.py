"""Audited minimum-solvent discovery and operating-flow resolution."""

from dataclasses import replace
from math import hypot, isfinite
from numbers import Real

from destilacion_playstore.core.exceptions import (
    InsufficientSolventError,
    NoPhysicalMinimumSolventError,
    TernaryEquilibriumError,
    TernaryGeometryError,
    TernaryValidationError,
)

from .equilibrium import TernaryEquilibriumModel
from .geometry import (
    cartesian_to_ternary,
    lever_rule_flows,
    line_intersection,
    ternary_to_cartesian,
)
from .models import (
    CandidateRejectionReason,
    CandidateStatus,
    CartesianLine,
    CartesianPoint,
    HunterNashInputs,
    MinimumSolventCandidate,
    MinimumSolventResult,
    SolventMode,
    TernaryComposition,
    TieLineQuery,
)
from .tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    COORDINATE_TOL,
    PHASE_FLOW_ZERO_TOL_KG_H,
    flow_values_within_tolerance,
)
from .validation import validate_hunter_nash_inputs


def _line_parameter(point: CartesianPoint, line: CartesianLine) -> float:
    dx = line.end.x - line.start.x
    dy = line.end.y - line.start.y
    length_squared = dx * dx + dy * dy
    if length_squared <= COORDINATE_TOL**2:
        raise TernaryGeometryError("Minimum-solvent construction contains a degenerate line")
    return ((point.x - line.start.x) * dx + (point.y - line.start.y) * dy) / length_squared


def _same_candidate(
    first: MinimumSolventCandidate,
    extract: TernaryComposition,
    mixture: CartesianPoint | None,
    solvent_flow: float | None,
) -> bool:
    if first.extract is None:
        return False
    prior_extract = ternary_to_cartesian(first.extract)
    current_extract = ternary_to_cartesian(extract)
    if hypot(prior_extract.x - current_extract.x, prior_extract.y - current_extract.y) > COORDINATE_TOL:
        return False
    prior_mixture = first.external_mixture
    if first.mixture is not None:
        prior_mixture = ternary_to_cartesian(first.mixture)
    if mixture is None or prior_mixture is None:
        return mixture is None and prior_mixture is None
    same_point = hypot(mixture.x - prior_mixture.x, mixture.y - prior_mixture.y) <= COORDINATE_TOL
    same_flow = (
        solvent_flow is None
        and first.solvent_flow_kg_h is None
    ) or (
        solvent_flow is not None
        and first.solvent_flow_kg_h is not None
        and flow_values_within_tolerance(solvent_flow, first.solvent_flow_kg_h)
    )
    return same_point and same_flow


def calculate_minimum_solvent(
    model: TernaryEquilibriumModel,
    inputs: HunterNashInputs,
    target_raffinate: TernaryComposition,
) -> MinimumSolventResult:
    """Discover every physical Emax candidate and retain its feasibility audit."""
    if not isinstance(model, TernaryEquilibriumModel):
        raise TernaryValidationError("Se requiere un modelo de equilibrio ternario válido")
    if not isinstance(inputs, HunterNashInputs):
        raise TernaryValidationError("Las entradas de Hunter-Nash no son válidas")
    validate_hunter_nash_inputs(inputs)
    if not isinstance(target_raffinate, TernaryComposition):
        raise TernaryValidationError("El refinado objetivo requiere una composición ternaria válida")

    try:
        tie_lines = model.tie_lines_through(inputs.feed, TieLineQuery.INFINITE_LINE)
    except TernaryEquilibriumError as error:
        raise NoPhysicalMinimumSolventError(
            "No se encontró candidato de solvente mínimo", ()
        ) from error
    if not tie_lines:
        raise NoPhysicalMinimumSolventError("No se encontró candidato de solvente mínimo", ())

    feed_cartesian = ternary_to_cartesian(inputs.feed)
    solvent_cartesian = ternary_to_cartesian(inputs.solvent)
    feed_solvent_line = CartesianLine(feed_cartesian, solvent_cartesian)
    candidates: list[MinimumSolventCandidate] = []
    for tie_line in tie_lines:
        emax = tie_line.extract
        emax_cartesian = ternary_to_cartesian(emax)
        target_cartesian = ternary_to_cartesian(target_raffinate)
        emax_target_line = CartesianLine(emax_cartesian, target_cartesian)
        if hypot(
            emax_target_line.end.x - emax_target_line.start.x,
            emax_target_line.end.y - emax_target_line.start.y,
        ) <= COORDINATE_TOL:
            candidate = MinimumSolventCandidate(
                CandidateStatus.REJECTED,
                extract=emax,
                rejection_reason=CandidateRejectionReason.INVALID_GEOMETRY,
                feed_tie_line=tie_line,
            )
            if not any(_same_candidate(old, emax, None, None) for old in candidates):
                candidates.append(candidate)
            continue
        feed_solvent_length = hypot(
            feed_solvent_line.end.x - feed_solvent_line.start.x,
            feed_solvent_line.end.y - feed_solvent_line.start.y,
        )
        if feed_solvent_length <= COORDINATE_TOL:
            candidate = MinimumSolventCandidate(
                CandidateStatus.REJECTED,
                extract=emax,
                rejection_reason=CandidateRejectionReason.INVALID_GEOMETRY,
                feed_tie_line=tie_line,
            )
            if not any(_same_candidate(old, emax, None, None) for old in candidates):
                candidates.append(candidate)
            continue
        try:
            mmin_cartesian = line_intersection(emax_target_line, feed_solvent_line)
        except TernaryGeometryError:
            candidate = MinimumSolventCandidate(
                CandidateStatus.REJECTED,
                extract=emax,
                rejection_reason=CandidateRejectionReason.PARALLEL_LINES,
                feed_tie_line=tie_line,
            )
            if not any(_same_candidate(old, emax, None, None) for old in candidates):
                candidates.append(candidate)
            continue

        try:
            mixture = cartesian_to_ternary(mmin_cartesian)
        except TernaryGeometryError:
            candidate = MinimumSolventCandidate(
                CandidateStatus.REJECTED,
                extract=emax,
                rejection_reason=CandidateRejectionReason.OUT_OF_DOMAIN,
                external_mixture=mmin_cartesian,
            )
        else:
            m_parameter = _line_parameter(mmin_cartesian, emax_target_line)
            solvent_parameter = _line_parameter(mmin_cartesian, feed_solvent_line)
            if not -COORDINATE_TOL <= m_parameter <= 1.0 + COORDINATE_TOL:
                candidate = MinimumSolventCandidate(
                    CandidateStatus.REJECTED,
                    extract=emax,
                    mixture=mixture,
                    rejection_reason=CandidateRejectionReason.WRONG_EXTENSION_DIRECTION,
                )
            elif solvent_parameter <= COORDINATE_TOL or solvent_parameter >= 1.0 - COORDINATE_TOL:
                candidate = MinimumSolventCandidate(
                    CandidateStatus.REJECTED,
                    extract=emax,
                    mixture=mixture,
                    rejection_reason=CandidateRejectionReason.NONPOSITIVE_LEVER_FLOW,
                )
            else:
                solvent_flow = inputs.feed_flow_kg_h * solvent_parameter / (1.0 - solvent_parameter)
                total_flow = inputs.feed_flow_kg_h + solvent_flow
                residuals = tuple(
                    inputs.feed_flow_kg_h * feed_fraction
                    + solvent_flow * solvent_fraction
                    - total_flow * mixture_fraction
                    for feed_fraction, solvent_fraction, mixture_fraction in zip(
                        inputs.feed.as_tuple(), inputs.solvent.as_tuple(), mixture.as_tuple(), strict=True
                    )
                )
                try:
                    extract_flow, raffinate_flow = lever_rule_flows(
                        total_flow,
                        mixture,
                        emax,
                        target_raffinate,
                    )
                    phase_flow_is_zero = any(
                        not isfinite(flow) or flow <= PHASE_FLOW_ZERO_TOL_KG_H
                        for flow in (extract_flow, raffinate_flow)
                    )
                except TernaryGeometryError:
                    phase_flow_is_zero = True
                    candidate = MinimumSolventCandidate(
                        CandidateStatus.REJECTED,
                        extract=emax,
                        mixture=mixture,
                        solvent_flow_kg_h=solvent_flow,
                        rejection_reason=CandidateRejectionReason.INFEASIBLE_BALANCE,
                    )
                    residual = float("inf")
                else:
                    phase_residuals = tuple(
                        total_flow * mixture_fraction
                        - extract_flow * extract_fraction
                        - raffinate_flow * raffinate_fraction
                        for mixture_fraction, extract_fraction, raffinate_fraction in zip(
                            mixture.as_tuple(), emax.as_tuple(), target_raffinate.as_tuple(), strict=True
                        )
                    )
                    residual = max(
                        *(abs(value) for value in residuals),
                        *(abs(value) for value in phase_residuals),
                    )
                tolerance = max(BALANCE_ABS_TOL_KG_H, BALANCE_REL_TOL * total_flow)
                if phase_flow_is_zero:
                    candidate = MinimumSolventCandidate(
                        CandidateStatus.REJECTED,
                        extract=emax,
                        mixture=mixture,
                        solvent_flow_kg_h=solvent_flow,
                        residual_kg_h=residual,
                        rejection_reason=CandidateRejectionReason.INFEASIBLE_BALANCE,
                    )
                elif not isfinite(solvent_flow) or solvent_flow <= 0.0:
                    candidate = MinimumSolventCandidate(
                        CandidateStatus.REJECTED,
                        extract=emax,
                        mixture=mixture,
                        solvent_flow_kg_h=solvent_flow,
                        residual_kg_h=residual,
                        rejection_reason=CandidateRejectionReason.NONFINITE_VALUE,
                    )
                elif residual > tolerance:
                    candidate = MinimumSolventCandidate(
                        CandidateStatus.REJECTED,
                        extract=emax,
                        mixture=mixture,
                        solvent_flow_kg_h=solvent_flow,
                        residual_kg_h=residual,
                        rejection_reason=CandidateRejectionReason.INFEASIBLE_BALANCE,
                    )
                else:
                    candidate = MinimumSolventCandidate(
                        CandidateStatus.APPLICABLE,
                        extract=emax,
                        mixture=mixture,
                        solvent_flow_kg_h=float(solvent_flow),
                        residual_kg_h=float(residual),
                    )

        candidate = replace(candidate, feed_tie_line=tie_line)
        mixture_for_dedup = candidate.external_mixture
        if candidate.mixture is not None:
            mixture_for_dedup = ternary_to_cartesian(candidate.mixture)
        flow_for_dedup = candidate.solvent_flow_kg_h
        if not any(_same_candidate(old, emax, mixture_for_dedup, flow_for_dedup) for old in candidates):
            candidates.append(candidate)

    applicable = [
        (index, candidate)
        for index, candidate in enumerate(candidates)
        if candidate.status is CandidateStatus.APPLICABLE
    ]
    if not applicable:
        raise NoPhysicalMinimumSolventError(
            "No physically applicable minimum-solvent candidate was found",
            tuple(candidates),
        )
    greatest_flow = max(candidate.solvent_flow_kg_h for _, candidate in applicable)
    controlling_index, _ = next(
        (index, candidate)
        for index, candidate in applicable
        if flow_values_within_tolerance(candidate.solvent_flow_kg_h, greatest_flow)
    )
    return MinimumSolventResult(
        tuple(candidates),
        float(greatest_flow),
        controlling_index,
    )


def resolve_operating_solvent(
    inputs: HunterNashInputs,
    minimum: MinimumSolventResult,
) -> float:
    """Resolve the requested operating solvent and enforce strict feasibility."""
    if not isinstance(inputs, HunterNashInputs):
        raise TernaryValidationError("Las entradas de Hunter-Nash no son válidas")
    if not isinstance(minimum, MinimumSolventResult):
        raise TernaryValidationError("El resultado de solvente mínimo no es válido")
    validate_hunter_nash_inputs(inputs)
    value = inputs.solvent_value
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise TernaryValidationError("El flujo o factor de solvente debe ser finito")
    if inputs.solvent_mode is SolventMode.DIRECT:
        if value <= minimum.controlling_kg_h:
            raise InsufficientSolventError("El flujo de solvente debe ser estrictamente mayor que Smin")
        return float(value)
    if inputs.solvent_mode is SolventMode.MINIMUM_MULTIPLE:
        if value <= 1.0:
            raise TernaryValidationError("El factor de solvente mínimo debe ser mayor que uno")
        operating = value * minimum.controlling_kg_h
        if not isfinite(operating):
            raise TernaryValidationError("El flujo operativo de solvente debe ser finito")
        return float(operating)
    raise TernaryValidationError("El modo de solvente no es válido")

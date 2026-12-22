"""Audited numerical construction of exits from a fixed Hunter-Nash pinch."""

from dataclasses import dataclass
from enum import StrEnum
from math import hypot, isfinite
from numbers import Real

import numpy as np
from numpy.polynomial import Polynomial

from destilacion_playstore.core.exceptions import ConvergenceError, TernaryGeometryError

from .equilibrium import BinodalBranch, TernaryEquilibriumModel
from .geometry import (
    cartesian_to_ternary,
    line_intersection,
    lever_rule_flows,
    ternary_to_cartesian,
)
from .models import CartesianLine, CartesianPoint, HunterNashInputs, TernaryComposition, TieLineOrigin
from .polynomial_roots import isolate_unit_polynomial_roots
from .tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    COORDINATE_TOL,
    GEOMETRIC_RESIDUAL_TOL,
    PHASE_FLOW_ZERO_TOL_KG_H,
)
from .validation import validate_hunter_nash_inputs


class PinchConstructionStatus(StrEnum):
    UNCLASSIFIED = "unclassified"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class ExitRootProvenance:
    """Source span and isolator evidence; local_parameter is the root estimate.

    At float resolution, family_parameter may use another coordinate inside the
    certified enclosure so an interior root stays distinct from a span endpoint.
    """

    span_lower: float
    span_upper: float
    span_origin: TieLineOrigin
    local_parameter: float
    multiplicity: int
    root_lower: float
    root_upper: float


@dataclass(frozen=True, slots=True)
class PinchExitConstruction:
    first_extract: TernaryComposition
    family_parameter: float
    provenance: tuple[ExitRootProvenance, ...]
    mixture: TernaryComposition | None
    required_solvent_flow_kg_h: float | None
    extract_flow_kg_h: float | None
    raffinate_flow_kg_h: float | None
    pinch_extract_flow_kg_h: float | None
    pinch_raffinate_flow_kg_h: float | None
    maximum_component_balance_residual_kg_h: float | None
    rejection_reason: str | None
    status: PinchConstructionStatus


@dataclass(frozen=True, slots=True)
class PinchConstructionAudit:
    pinch_parameter: float
    pinch_extract: TernaryComposition | None
    pinch_raffinate: TernaryComposition | None
    target_raffinate: TernaryComposition
    operating_point: CartesianPoint | None
    exits: tuple[PinchExitConstruction, ...]
    rejection_reason: str | None = None


def _cross(a: tuple[float, float], b: tuple[float, float]) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _line_distance(point: CartesianPoint, line: CartesianLine) -> float:
    dx = line.end.x - line.start.x
    dy = line.end.y - line.start.y
    length = hypot(dx, dy)
    if length <= COORDINATE_TOL:
        raise TernaryGeometryError("Construction line is degenerate")
    return abs(_cross((point.x - line.start.x, point.y - line.start.y), (dx, dy))) / length


def _segment_parameter(point: CartesianPoint, start: CartesianPoint, end: CartesianPoint) -> float:
    dx, dy = end.x - start.x, end.y - start.y
    length2 = dx * dx + dy * dy
    if length2 <= COORDINATE_TOL**2:
        raise TernaryGeometryError("Construction segment is degenerate")
    return ((point.x - start.x) * dx + (point.y - start.y) * dy) / length2


def _rejected(
    composition: TernaryComposition,
    parameter: float,
    provenance: tuple[ExitRootProvenance, ...],
    reason: str,
    *,
    mixture: TernaryComposition | None = None,
    solvent_flow: float | None = None,
    extract_flow: float | None = None,
    raffinate_flow: float | None = None,
    pinch_extract_flow: float | None = None,
    pinch_raffinate_flow: float | None = None,
    residual: float | None = None,
) -> PinchExitConstruction:
    return PinchExitConstruction(
        composition, parameter, provenance, mixture, solvent_flow, extract_flow,
        raffinate_flow, pinch_extract_flow, pinch_raffinate_flow, residual,
        reason, PinchConstructionStatus.REJECTED,
    )


def _candidate(
    model: TernaryEquilibriumModel,
    inputs: HunterNashInputs,
    target: TernaryComposition,
    pinch_extract: TernaryComposition,
    pinch_raffinate: TernaryComposition,
    operating: CartesianPoint,
    first_extract: TernaryComposition,
    parameter: float,
    provenance: tuple[ExitRootProvenance, ...],
) -> PinchExitConstruction:
    feed_xy = ternary_to_cartesian(inputs.feed)
    solvent_xy = ternary_to_cartesian(inputs.solvent)
    target_xy = ternary_to_cartesian(target)
    first_xy = ternary_to_cartesian(first_extract)
    mixture = None
    solvent_flow = extract_flow = raffinate_flow = None
    pinch_extract_flow = pinch_raffinate_flow = None
    max_residual = None
    try:
        mixture_xy = line_intersection(
            CartesianLine(first_xy, target_xy), CartesianLine(feed_xy, solvent_xy)
        )
        mixture = cartesian_to_ternary(mixture_xy)
        feed_solvent_parameter = _segment_parameter(mixture_xy, feed_xy, solvent_xy)
        phase_parameter = _segment_parameter(mixture_xy, first_xy, target_xy)
        if not -COORDINATE_TOL <= feed_solvent_parameter <= 1.0 + COORDINATE_TOL:
            raise TernaryGeometryError("Mixture lies outside the feed-solvent segment")
        if not -COORDINATE_TOL <= phase_parameter <= 1.0 + COORDINATE_TOL:
            raise TernaryGeometryError("Mixture lies outside the extract-raffinate segment")
        if not 0.0 < feed_solvent_parameter < 1.0:
            raise TernaryGeometryError("Feed and solvent flows must be strictly positive")
        solvent_flow = inputs.feed_flow_kg_h * feed_solvent_parameter / (1.0 - feed_solvent_parameter)
        if not isfinite(solvent_flow) or solvent_flow <= PHASE_FLOW_ZERO_TOL_KG_H:
            raise TernaryGeometryError("Required solvent flow is nonpositive or nonfinite")
        extract_flow, raffinate_flow = lever_rule_flows(
            inputs.feed_flow_kg_h + solvent_flow, mixture, first_extract, target
        )
        if min(extract_flow, raffinate_flow) <= PHASE_FLOW_ZERO_TOL_KG_H:
            raise TernaryGeometryError("Overall phase flows must be strictly positive")
        tolerance = max(
            BALANCE_ABS_TOL_KG_H,
            BALANCE_REL_TOL * (inputs.feed_flow_kg_h + solvent_flow),
        )
        exit_residuals = tuple(
            inputs.feed_flow_kg_h * feed_component + solvent_flow * solvent_component
            - extract_flow * extract_component - raffinate_flow * raffinate_component
            for feed_component, solvent_component, extract_component, raffinate_component in zip(
                inputs.feed.as_tuple(), inputs.solvent.as_tuple(), first_extract.as_tuple(), target.as_tuple(), strict=True
            )
        )
        max_residual = max(abs(value) for value in exit_residuals)
        if max_residual > tolerance:
            raise TernaryGeometryError("Overall component balances exceed tolerance")

        matrix = np.column_stack((
            np.asarray(pinch_raffinate.as_tuple(), dtype=float),
            -np.asarray(pinch_extract.as_tuple(), dtype=float),
        ))
        rhs = (
            raffinate_flow * np.asarray(target.as_tuple(), dtype=float)
            - solvent_flow * np.asarray(inputs.solvent.as_tuple(), dtype=float)
        )
        try:
            flows, _, rank, _ = np.linalg.lstsq(matrix, rhs, rcond=None)
        except np.linalg.LinAlgError as error:
            raise ConvergenceError("Pinch phase-flow least squares did not converge") from error
        if rank < 2 or not np.all(np.isfinite(flows)):
            raise TernaryGeometryError("Pinch phase-flow balance system is singular")
        pinch_raffinate_flow, pinch_extract_flow = (float(value) for value in flows)
        pinch_residual = matrix @ flows - rhs
        pinch_tolerance = max(
            BALANCE_ABS_TOL_KG_H,
            BALANCE_REL_TOL * (abs(pinch_raffinate_flow) + abs(pinch_extract_flow) + raffinate_flow + solvent_flow),
        )
        max_residual = max(max_residual, float(np.max(np.abs(pinch_residual))))
        if np.max(np.abs(pinch_residual)) > pinch_tolerance:
            raise TernaryGeometryError("Pinch component balances exceed tolerance")
        if min(pinch_raffinate_flow, pinch_extract_flow) <= PHASE_FLOW_ZERO_TOL_KG_H:
            raise TernaryGeometryError("Pinch phase flows must be strictly positive")
        return PinchExitConstruction(
            first_extract, parameter, provenance, mixture, float(solvent_flow),
            float(extract_flow), float(raffinate_flow), pinch_extract_flow,
            pinch_raffinate_flow, max_residual, None, PinchConstructionStatus.UNCLASSIFIED,
        )
    except TernaryGeometryError as error:
        return _rejected(
            first_extract, parameter, provenance, str(error), mixture=mixture,
            solvent_flow=solvent_flow, extract_flow=extract_flow,
            raffinate_flow=raffinate_flow, pinch_extract_flow=pinch_extract_flow,
            pinch_raffinate_flow=pinch_raffinate_flow, residual=max_residual,
        )


def construct_pinch_exits(
    model: TernaryEquilibriumModel,
    inputs: HunterNashInputs,
    target_raffinate: TernaryComposition,
    pinch_parameter: float,
) -> PinchConstructionAudit:
    """Enumerate and audit every extract-branch exit from one isolated pinch parameter."""
    if (
        isinstance(pinch_parameter, bool)
        or not isinstance(pinch_parameter, Real)
        or not isfinite(pinch_parameter)
    ):
        raise ValueError("Pinch parameter must be finite")
    validate_hunter_nash_inputs(inputs)
    if not isinstance(target_raffinate, TernaryComposition):
        raise ValueError("Target raffinate must be a ternary composition")
    pinch_extract = pinch_raffinate = None
    try:
        pinch_extract = model.composition_at_parameter(BinodalBranch.EXTRACT, float(pinch_parameter))
        pinch_raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, float(pinch_parameter))
        e_xy, r_xy = ternary_to_cartesian(pinch_extract), ternary_to_cartesian(pinch_raffinate)
        s_xy, rn_xy = ternary_to_cartesian(inputs.solvent), ternary_to_cartesian(target_raffinate)
        difference = (r_xy.x - e_xy.x, r_xy.y - e_xy.y)
        target_direction = (rn_xy.x - s_xy.x, rn_xy.y - s_xy.y)
        denominator = _cross(target_direction, difference)
        target_length = hypot(*target_direction)
        difference_length = hypot(*difference)
        if target_length <= COORDINATE_TOL or difference_length <= COORDINATE_TOL:
            raise TernaryGeometryError("Pinch or solvent-target line is degenerate")
        if abs(denominator) <= GEOMETRIC_RESIDUAL_TOL * target_length * difference_length:
            raise TernaryGeometryError("Pinch operating point is a pole or parallel construction")
        ratio = _cross((e_xy.x - s_xy.x, e_xy.y - s_xy.y), difference) / denominator
        operating = CartesianPoint(
            s_xy.x + ratio * target_direction[0],
            s_xy.y + ratio * target_direction[1],
        )
        feed_xy = ternary_to_cartesian(inputs.feed)
        branch_spans = tuple(model.cartesian_polynomial_spans(BinodalBranch.EXTRACT))
        if not branch_spans:
            raise TernaryGeometryError("Extract branch has no polynomial spans")
    except TernaryGeometryError as error:
        return PinchConstructionAudit(
            float(pinch_parameter), pinch_extract, pinch_raffinate, target_raffinate,
            None, (), str(error),
        )

    raw_hits: list[tuple[TernaryComposition, float, ExitRootProvenance]] = []
    for span in branch_spans:
        ex = Polynomial(span.x_coefficients) - operating.x
        ey = Polynomial(span.y_coefficients) - operating.y
        fx, fy = feed_xy.x - operating.x, feed_xy.y - operating.y
        residual = ex * fy - ey * fx
        isolated = isolate_unit_polynomial_roots(tuple(float(value) for value in residual.coef))
        if isolated.identically_zero:
            raise TernaryGeometryError("Feed-operating line overlaps an extract span continuum")
        for root in isolated.intervals:
            local = root.estimate
            exact_lower = root.lower == root.upper == 0.0
            exact_upper = root.lower == root.upper == 1.0
            if exact_lower:
                parameter = span.lower
            elif exact_upper:
                parameter = span.upper
            else:
                parameter = span.lower + local * (span.upper - span.lower)
                if parameter <= span.lower and root.upper > 0.0:
                    parameter = span.lower + root.upper * (span.upper - span.lower)
                elif parameter >= span.upper and root.lower < 1.0:
                    parameter = span.lower + root.lower * (span.upper - span.lower)
                if not span.lower < parameter < span.upper:
                    raise ConvergenceError(
                        "Interior root cannot be represented distinctly from its span endpoint"
                    )
            authoritative = model.composition_at_parameter(BinodalBranch.EXTRACT, parameter)
            candidate_xy = ternary_to_cartesian(authoritative)
            line_residual = _line_distance(candidate_xy, CartesianLine(feed_xy, operating))
            if line_residual > GEOMETRIC_RESIDUAL_TOL:
                raise ConvergenceError("Isolated extract root failed normalized line reconciliation")
            polynomial_xy = span.evaluate(parameter)
            if hypot(polynomial_xy.x - candidate_xy.x, polynomial_xy.y - candidate_xy.y) > GEOMETRIC_RESIDUAL_TOL:
                raise ConvergenceError("Isolated extract root failed authoritative composition reconciliation")
            raw_hits.append((authoritative, parameter, ExitRootProvenance(
                span.lower, span.upper, span.origin, local, root.multiplicity,
                root.lower, root.upper,
            )))

    merged: list[tuple[TernaryComposition, float, list[ExitRootProvenance]]] = []
    for composition, parameter, provenance in raw_hits:
        duplicate = None
        for index, (prior, prior_parameter, prior_provenance) in enumerate(merged):
            shared_boundaries = {
                bound
                for item in prior_provenance
                for bound in (item.span_lower, item.span_upper)
                if bound in (provenance.span_lower, provenance.span_upper)
            }
            shared_endpoint = (
                any(
                    parameter == boundary
                    and prior_parameter == boundary
                    and any(
                        item.local_parameter == endpoint
                        and item.root_lower == item.root_upper == endpoint
                        and (item.span_lower if endpoint == 0.0 else item.span_upper) == boundary
                        for item in (provenance,)
                        for endpoint in (0.0, 1.0)
                    )
                    and any(
                        item.local_parameter == endpoint
                        and item.root_lower == item.root_upper == endpoint
                        and (item.span_lower if endpoint == 0.0 else item.span_upper) == boundary
                        for item in prior_provenance
                        for endpoint in (0.0, 1.0)
                    )
                    for boundary in shared_boundaries
                )
                and hypot(
                    ternary_to_cartesian(composition).x - ternary_to_cartesian(prior).x,
                    ternary_to_cartesian(composition).y - ternary_to_cartesian(prior).y,
                ) <= GEOMETRIC_RESIDUAL_TOL
            )
            if shared_endpoint:
                duplicate = index
                break
        if duplicate is None:
            merged.append((composition, parameter, [provenance]))
        else:
            merged[duplicate][2].append(provenance)

    exits = []
    for composition, parameter, provenances in merged:
        exits.append(_candidate(
            model, inputs, target_raffinate, pinch_extract, pinch_raffinate,
            operating, composition, parameter, tuple(provenances),
        ))
    return PinchConstructionAudit(
        float(pinch_parameter), pinch_extract, pinch_raffinate, target_raffinate,
        operating, tuple(exits), None,
    )

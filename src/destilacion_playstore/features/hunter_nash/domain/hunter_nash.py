"""Integer Hunter-Nash stepping and countercurrent balance reconstruction."""

from dataclasses import dataclass, replace
from math import hypot, isfinite
from numbers import Real

import numpy as np

from destilacion_playstore.core.exceptions import (
    HunterNashStageLimitError,
    TernaryEquilibriumError,
    TernaryGeometryError,
    TernaryValidationError,
    UnreachableRaffinateTargetError,
)

from .equilibrium import TernaryEquilibriumModel
from .geometry import (
    line_intersection,
    ternary_to_cartesian,
)
from .minimum_solvent import calculate_minimum_solvent, resolve_operating_solvent
from .models import (
    BinodalBranch,
    CartesianLine,
    CartesianPoint,
    ComponentRole,
    HunterNashInputs,
    HunterNashResult,
    HunterNashStage,
    MinimumSolventResult,
    TernaryComposition,
    TieLineOrigin,
    TieLineQuery,
)
from .tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    CYCLE_COORDINATE_TOL,
    COORDINATE_TOL,
    MAX_HUNTER_NASH_STAGES,
    PROGRESS_TOL,
)
from .validation import validate_hunter_nash_inputs


@dataclass(frozen=True, slots=True)
class _InitialConstruction:
    minimum_solvent: MinimumSolventResult
    operating_solvent_kg_h: float
    mixture: TernaryComposition
    first_extract: TernaryComposition
    operating_point: CartesianPoint


def _role_fraction(model: TernaryEquilibriumModel, point: TernaryComposition) -> float:
    key = model.system.inputs.roles.solute
    return point.as_tuple()[{"A": 0, "B": 1, "C": 2}[key.value]]


def _composition_distance(first: TernaryComposition, second: TernaryComposition) -> float:
    first_point = ternary_to_cartesian(first)
    second_point = ternary_to_cartesian(second)
    return hypot(first_point.x - second_point.x, first_point.y - second_point.y)


def locate_target_raffinate(
    model: TernaryEquilibriumModel, inputs: HunterNashInputs
) -> TernaryComposition:
    """Resolve the unique raffinate state at the requested role-normalized solute fraction."""
    if not isinstance(model, TernaryEquilibriumModel):
        raise TernaryValidationError("Se requiere un modelo de equilibrio ternario válido")
    if not isinstance(inputs, HunterNashInputs):
        raise TernaryValidationError("Las entradas de Hunter-Nash no son válidas")
    validate_hunter_nash_inputs(inputs)
    solute_key = model.system.inputs.roles.solute
    solute_index = {"A": 0, "B": 1, "C": 2}[solute_key.value]
    feed_fraction = inputs.feed.as_tuple()[solute_index]
    if inputs.target_raffinate_solute_fraction >= feed_fraction - PROGRESS_TOL:
        raise UnreachableRaffinateTargetError(
            "The raffinate target must reduce the solute fraction relative to the feed"
        )
    try:
        return model.composition_at_role_fraction(
            BinodalBranch.RAFFINATE,
            ComponentRole.SOLUTE,
            inputs.target_raffinate_solute_fraction,
        )
    except TernaryEquilibriumError as error:
        if "multiple" in str(error).casefold() or "several" in str(error).casefold():
            raise TernaryEquilibriumError(
                "The target solute fraction has multiple physical raffinate intersections"
            ) from error
        raise UnreachableRaffinateTargetError(
            f"The requested raffinate target has no physical branch intersection: {error}"
        ) from error


def _build_initial_construction(
    model: TernaryEquilibriumModel,
    inputs: HunterNashInputs,
    target_raffinate: TernaryComposition,
) -> _InitialConstruction:
    minimum = calculate_minimum_solvent(model, inputs, target_raffinate)
    solvent_flow = resolve_operating_solvent(inputs, minimum)
    total_flow = inputs.feed_flow_kg_h + solvent_flow
    mixture = TernaryComposition(*(
        (inputs.feed_flow_kg_h * feed + solvent_flow * solvent) / total_flow
        for feed, solvent in zip(inputs.feed.as_tuple(), inputs.solvent.as_tuple(), strict=True)
    ))
    mixture_cartesian = ternary_to_cartesian(mixture)
    target_cartesian = ternary_to_cartesian(target_raffinate)
    feed_cartesian = ternary_to_cartesian(inputs.feed)
    solvent_cartesian = ternary_to_cartesian(inputs.solvent)
    m_target = CartesianLine(mixture_cartesian, target_cartesian)
    try:
        e1_candidates = model.branch_intersections(
            m_target, BinodalBranch.EXTRACT, infinite=True
        )
    except TernaryEquilibriumError as error:
        raise TernaryGeometryError("M-R_N does not intersect the extract branch") from error
    # E1 lies on the continuation of M -> R_N through M, on the feed side.
    def parameter(composition: TernaryComposition) -> float:
        point = ternary_to_cartesian(composition)
        dx = target_cartesian.x - mixture_cartesian.x
        dy = target_cartesian.y - mixture_cartesian.y
        length2 = dx * dx + dy * dy
        if length2 <= COORDINATE_TOL**2:
            raise TernaryGeometryError("M and R_N define a degenerate construction")
        return ((point.x - mixture_cartesian.x) * dx + (point.y - mixture_cartesian.y) * dy) / length2

    forward = [item for item in e1_candidates if parameter(item.composition) < -COORDINATE_TOL]
    if not forward:
        raise TernaryGeometryError("M-R_N has no extract-branch intersection in the physical construction direction")
    e1_candidates = tuple(forward)
    if len(e1_candidates) > 1:
        raise TernaryGeometryError("M-R_N has multiple extract-branch intersections in the physical direction")
    first_extract = e1_candidates[0].composition
    e1_cartesian = ternary_to_cartesian(first_extract)
    try:
        operating_point = line_intersection(
            CartesianLine(solvent_cartesian, target_cartesian),
            CartesianLine(feed_cartesian, e1_cartesian),
        )
    except TernaryGeometryError as error:
        raise TernaryGeometryError("S-R_N and F-E1 are parallel or degenerate") from error
    return _InitialConstruction(minimum, solvent_flow, mixture, first_extract, operating_point)


def _step_stages(
    model: TernaryEquilibriumModel,
    feed: TernaryComposition,
    first_extract: TernaryComposition,
    target_raffinate: TernaryComposition,
    operating_point: CartesianPoint,
) -> tuple[HunterNashStage, ...]:
    target_solute = _role_fraction(model, target_raffinate)
    current_extract = first_extract
    stages: list[HunterNashStage] = []
    seen = {ternary_to_cartesian(first_extract)}
    previous_raffinate_fraction = _role_fraction(model, feed)
    for number in range(1, MAX_HUNTER_NASH_STAGES + 1):
        tie = model.tie_line_through(current_extract, TieLineQuery.SEGMENT)
        equilibrium_residual = _composition_distance(current_extract, tie.extract)
        if equilibrium_residual > COORDINATE_TOL:
            raise TernaryEquilibriumError(
                "Resolved equilibrium tie line does not contain the current extract point"
            )
        raffinate_fraction = _role_fraction(model, tie.raffinate)
        if raffinate_fraction >= previous_raffinate_fraction - PROGRESS_TOL:
            raise UnreachableRaffinateTargetError("Hunter-Nash raffinate stepping lost extraction progress")
        is_final = raffinate_fraction <= target_solute + PROGRESS_TOL
        if is_final:
            stages.append(HunterNashStage(
                number,
                current_extract,
                tie.raffinate,
                tie_line_origin=tie.origin,
                tie_line_parameter=tie.parameter,
                equilibrium_residual=equilibrium_residual,
                is_final=True,
            ))
            return tuple(stages)
        previous_raffinate_fraction = raffinate_fraction

        raffinate_cartesian = ternary_to_cartesian(tie.raffinate)
        line = CartesianLine(raffinate_cartesian, operating_point)
        try:
            candidates = model.branch_intersections(line, BinodalBranch.EXTRACT, infinite=True)
        except TernaryEquilibriumError as error:
            raise UnreachableRaffinateTargetError("R_i-P has no next extract-branch intersection") from error
        dx = operating_point.x - raffinate_cartesian.x
        dy = operating_point.y - raffinate_cartesian.y
        length2 = dx * dx + dy * dy
        if length2 <= COORDINATE_TOL**2:
            raise TernaryGeometryError("R_i and P define a degenerate operating line")
        valid = []
        for item in candidates:
            point = ternary_to_cartesian(item.composition)
            parameter = ((point.x - raffinate_cartesian.x) * dx + (point.y - raffinate_cartesian.y) * dy) / length2
            if parameter < 1.0 - COORDINATE_TOL:
                continue
            valid.append((parameter, item))
        if not valid:
            raise UnreachableRaffinateTargetError("R_i-P has no physically forward extract-branch intersection")
        _, next_intersection = min(valid, key=lambda pair: pair[0])
        next_point = ternary_to_cartesian(next_intersection.composition)
        if any(hypot(next_point.x - prior.x, next_point.y - prior.y) <= CYCLE_COORDINATE_TOL for prior in seen):
            raise UnreachableRaffinateTargetError("Hunter-Nash stepping repeated a previous extract point")
        stages.append(HunterNashStage(
            number,
            current_extract,
            tie.raffinate,
            tie_line_origin=tie.origin,
            tie_line_parameter=tie.parameter,
            equilibrium_residual=equilibrium_residual,
            is_final=False,
            next_extract=next_intersection.composition,
            operating_point=operating_point,
            operating_line_parameter=min(valid, key=lambda pair: pair[0])[0],
            geometric_residual=next_intersection.residual,
        ))
        seen.add(next_point)
        current_extract = next_intersection.composition
    raise HunterNashStageLimitError(f"Hunter-Nash exceeded {MAX_HUNTER_NASH_STAGES} integer stages")


def reconstruct_stage_flows(
    inputs: HunterNashInputs,
    operating_solvent_kg_h: float,
    stages: tuple[HunterNashStage, ...],
) -> tuple[HunterNashStage, ...]:
    """Solve coupled stage balances with feed and solvent as countercurrent boundaries."""
    validate_hunter_nash_inputs(inputs)
    if not stages or any(not isinstance(stage, HunterNashStage) for stage in stages):
        raise TernaryValidationError("At least one valid Hunter-Nash stage is required")
    if (
        isinstance(operating_solvent_kg_h, bool)
        or not isinstance(operating_solvent_kg_h, Real)
        or not isfinite(operating_solvent_kg_h)
        or operating_solvent_kg_h <= 0.0
    ):
        raise TernaryValidationError("Operating solvent flow must be finite and positive")
    if any(stage.number != index + 1 for index, stage in enumerate(stages)):
        raise TernaryValidationError("Hunter-Nash stage numbers must be sequential from one")
    if any(stage.is_final for stage in stages[:-1]) or not stages[-1].is_final:
        raise TernaryValidationError("Only the last Hunter-Nash stage can be final")
    prior_operating_point: CartesianPoint | None = None
    for index, stage in enumerate(stages[:-1]):
        if stage.next_extract is None or stage.operating_point is None:
            raise TernaryValidationError("Nonfinal stages require a complete operating construction")
        if prior_operating_point is not None and hypot(
            stage.operating_point.x - prior_operating_point.x,
            stage.operating_point.y - prior_operating_point.y,
        ) > COORDINATE_TOL:
            raise TernaryGeometryError("The operating point must remain fixed across all stages")
        prior_operating_point = stage.operating_point
        if _composition_distance(stage.next_extract, stages[index + 1].extract) > COORDINATE_TOL:
            raise TernaryEquilibriumError("A stage next-extract audit does not match the following stage")
    count = len(stages)
    size = 2 * count
    matrix = np.zeros((3 * count, size), dtype=float)
    rhs = np.zeros(3 * count, dtype=float)
    for index, stage in enumerate(stages):
        next_e = stages[index + 1].extract if index + 1 < count else inputs.solvent
        prior_r = inputs.feed if index == 0 else stages[index - 1].raffinate
        row0 = 3 * index
        for component, (r_prev, e_current, r_current, e_next) in enumerate(zip(
            prior_r.as_tuple(), stage.extract.as_tuple(), stage.raffinate.as_tuple(), next_e.as_tuple(), strict=True
        )):
            matrix[row0 + component, index] = -e_current
            matrix[row0 + component, count + index] = -r_current
            if index + 1 < count:
                matrix[row0 + component, index + 1] += e_next
            else:
                rhs[row0 + component] -= operating_solvent_kg_h * e_next
            if index > 0:
                matrix[row0 + component, count + index - 1] += r_prev
            else:
                rhs[row0 + component] -= inputs.feed_flow_kg_h * r_prev
    solution, _, rank, _ = np.linalg.lstsq(matrix, rhs, rcond=None)
    if rank < size or not np.all(np.isfinite(solution)):
        raise TernaryGeometryError("Countercurrent stage-flow balance system is singular")
    flows = solution
    tolerance = max(BALANCE_ABS_TOL_KG_H, BALANCE_REL_TOL * (inputs.feed_flow_kg_h + operating_solvent_kg_h))
    if np.any(flows < 0.0):
        raise TernaryGeometryError("Countercurrent stage balances require a negative phase flow")
    result = []
    for index, stage in enumerate(stages):
        extract_flow = float(flows[index])
        raffinate_flow = float(flows[count + index])
        incoming_r = inputs.feed if index == 0 else stages[index - 1].raffinate
        incoming_r_flow = inputs.feed_flow_kg_h if index == 0 else flows[count + index - 1]
        incoming_e = stages[index + 1].extract if index + 1 < count else inputs.solvent
        incoming_e_flow = flows[index + 1] if index + 1 < count else operating_solvent_kg_h
        residuals = tuple(
            incoming_r_flow * r_in + incoming_e_flow * e_in - extract_flow * e_out - raffinate_flow * r_out
            for r_in, e_in, e_out, r_out in zip(
                incoming_r.as_tuple(), incoming_e.as_tuple(), stage.extract.as_tuple(), stage.raffinate.as_tuple(), strict=True
            )
        )
        global_residual = incoming_r_flow + incoming_e_flow - extract_flow - raffinate_flow
        if abs(global_residual) > tolerance or any(abs(value) > tolerance for value in residuals):
            raise TernaryGeometryError("Countercurrent stage balances exceed the configured residual tolerance")
        result.append(replace(
            stage,
            extract_flow_kg_h=extract_flow,
            raffinate_flow_kg_h=raffinate_flow,
            residuals_kg_h=residuals,
            global_balance_residual_kg_h=global_residual,
        ))
    return tuple(result)


def solve_hunter_nash(
    model: TernaryEquilibriumModel, inputs: HunterNashInputs
) -> HunterNashResult:
    """Solve target location, operating construction, integer stages, and audited flows."""
    target = locate_target_raffinate(model, inputs)
    initial = _build_initial_construction(model, inputs, target)
    stages = _step_stages(model, inputs.feed, initial.first_extract, target, initial.operating_point)
    stages = reconstruct_stage_flows(inputs, initial.operating_solvent_kg_h, stages)
    first_stage = stages[0]
    final_stage = stages[-1]
    if first_stage.extract_flow_kg_h is None or final_stage.raffinate_flow_kg_h is None:
        raise TernaryGeometryError(
            "Countercurrent solver returned a missing reconstructed boundary flow"
        )
    overall_global_residual = (
        inputs.feed_flow_kg_h
        + initial.operating_solvent_kg_h
        - first_stage.extract_flow_kg_h
        - final_stage.raffinate_flow_kg_h
    )
    overall_component_residuals = tuple(
        inputs.feed_flow_kg_h * feed_fraction
        + initial.operating_solvent_kg_h * solvent_fraction
        - first_stage.extract_flow_kg_h * extract_fraction
        - final_stage.raffinate_flow_kg_h * raffinate_fraction
        for feed_fraction, solvent_fraction, extract_fraction, raffinate_fraction in zip(
            inputs.feed.as_tuple(),
            inputs.solvent.as_tuple(),
            first_stage.extract.as_tuple(),
            final_stage.raffinate.as_tuple(),
            strict=True,
        )
    )
    overall_tolerance = max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (inputs.feed_flow_kg_h + initial.operating_solvent_kg_h),
    )
    if abs(overall_global_residual) > overall_tolerance or any(
        abs(value) > overall_tolerance for value in overall_component_residuals
    ):
        raise TernaryGeometryError("Overall Hunter-Nash column balances exceed configured tolerance")
    warnings = list(model.system.warnings)
    warnings.extend(initial.minimum_solvent.warnings)
    if any(stage.tie_line_origin is TieLineOrigin.EXTRAPOLATED for stage in stages):
        warnings.append("One or more equilibrium tie lines were obtained by controlled extrapolation.")
    return HunterNashResult(
        inputs,
        model.system,
        target,
        initial.minimum_solvent,
        initial.operating_solvent_kg_h,
        initial.mixture,
        initial.first_extract,
        stages,
        initial.operating_point,
        tuple(dict.fromkeys(warnings)),
        overall_global_residual,
        overall_component_residuals,
    )

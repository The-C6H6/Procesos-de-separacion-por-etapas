"""Integer Hunter-Nash stepping and countercurrent balance reconstruction."""

from dataclasses import dataclass, replace
from math import hypot, isfinite
from numbers import Real

import numpy as np
from scipy.optimize import brentq, minimize_scalar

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
    HunterNashDesignConstruction,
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
    ROOT_PARAMETER_WIDTH_TOL,
    ROOT_RESIDUAL_TOL,
)
from .validation import validate_hunter_nash_inputs

_SHOOTING_SEED_INTERVALS = 4
_SHOOTING_CURVATURE_REL_TOL = 5e-2
_SHOOTING_MAX_DEPTH = 8
_SHOOTING_MAX_EVALUATIONS = 256
# Across all stage counts, 64 distinct trial cascades bound work on mobile devices.
_SHOOTING_MAX_TOTAL_EVALUATIONS = 64


def _bracketed_shooting_roots(residual, lower: float, upper: float) -> tuple[tuple[float, ...], int]:
    """Find signed and tangent roots by refining local extrema inside coarse brackets."""
    cache: dict[float, float] = {}

    def value(parameter: float) -> float:
        key = float(parameter)
        if key not in cache:
            if len(cache) >= _SHOOTING_MAX_EVALUATIONS:
                raise TernaryEquilibriumError("Shooting root discovery exceeded its evaluation budget")
            result = float(residual(key))
            cache[key] = result
        return cache[key]

    boundaries = np.linspace(lower, upper, _SHOOTING_SEED_INTERVALS + 1)
    probes = set(map(float, boundaries))

    def refine(left: float, right: float, depth: int) -> None:
        left_value, right_value = value(left), value(right)
        midpoint = (left + right) / 2
        midpoint_value = value(midpoint)
        probes.add(midpoint)
        if depth >= _SHOOTING_MAX_DEPTH or not all(
            map(isfinite, (left_value, midpoint_value, right_value))
        ):
            return
        scale = max(abs(left_value), abs(midpoint_value), abs(right_value), ROOT_RESIDUAL_TOL)
        curvature = abs(midpoint_value - (left_value + right_value) / 2)
        if curvature > _SHOOTING_CURVATURE_REL_TOL * scale:
            refine(left, midpoint, depth + 1)
            refine(midpoint, right, depth + 1)

    for left, right in zip(boundaries, boundaries[1:]):
        refine(float(left), float(right), 0)

    ordered = sorted(probes)
    extrema: list[float] = []
    for index in range(1, len(ordered) - 1):
        left, center, right = ordered[index - 1:index + 2]
        f_left, f_center, f_right = value(left), value(center), value(right)
        if not all(map(isfinite, (f_left, f_center, f_right))):
            continue
        is_minimum = f_center < min(f_left, f_right)
        is_maximum = f_center > max(f_left, f_right)
        if not (is_minimum or is_maximum):
            continue
        sign = 1.0 if is_minimum else -1.0
        optimum = minimize_scalar(
            lambda parameter: sign * value(float(parameter)),
            bounds=(left, right),
            method="bounded",
            options={"xatol": ROOT_PARAMETER_WIDTH_TOL},
        )
        if optimum.success and left < optimum.x < right and isfinite(value(float(optimum.x))):
            extremum = float(optimum.x)
            probes.add(extremum)
            if abs(value(extremum)) <= ROOT_RESIDUAL_TOL:
                extrema.append(extremum)

    ordered = sorted(probes)
    roots = list(extrema)
    for point in (lower, upper):
        if isfinite(value(point)) and abs(value(point)) <= ROOT_RESIDUAL_TOL:
            roots.append(point)
    for left, right in zip(ordered, ordered[1:]):
        f_left, f_right = value(left), value(right)
        if not isfinite(f_left) or not isfinite(f_right) or f_left * f_right >= 0.0:
            continue
        root = brentq(
            value,
            left,
            right,
            xtol=ROOT_PARAMETER_WIDTH_TOL,
            rtol=4 * np.finfo(float).eps,
        )
        roots.append(float(root))
    unique: list[float] = []
    for root in sorted(roots):
        if not unique or abs(root - unique[-1]) > ROOT_PARAMETER_WIDTH_TOL:
            unique.append(root)
    return tuple(unique), len(cache)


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
    fixed_solvent_flow_kg_h: float | None = None,
    minimum_solvent: MinimumSolventResult | None = None,
) -> _InitialConstruction:
    minimum = minimum_solvent or calculate_minimum_solvent(model, inputs, target_raffinate)
    solvent_flow = (
        resolve_operating_solvent(inputs, minimum)
        if fixed_solvent_flow_kg_h is None
        else fixed_solvent_flow_kg_h
    )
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
    fixed_stage_count: int | None = None,
) -> tuple[HunterNashStage, ...]:
    """Step to the target, or exactly ``fixed_stage_count`` complete stages for shooting."""
    target_solute = _role_fraction(model, target_raffinate)
    current_extract = first_extract
    stages: list[HunterNashStage] = []
    seen = {ternary_to_cartesian(first_extract)}
    # The first raffinate also receives countercurrent extract, so feed is not R0.
    previous_raffinate_fraction = None
    for number in range(1, MAX_HUNTER_NASH_STAGES + 1):
        tie = model.tie_line_through(current_extract, TieLineQuery.SEGMENT)
        equilibrium_residual = _composition_distance(current_extract, tie.extract)
        if equilibrium_residual > COORDINATE_TOL:
            raise TernaryEquilibriumError(
                "Resolved equilibrium tie line does not contain the current extract point"
            )
        raffinate_fraction = _role_fraction(model, tie.raffinate)
        if (
            previous_raffinate_fraction is not None
            and raffinate_fraction >= previous_raffinate_fraction - PROGRESS_TOL
        ):
            raise UnreachableRaffinateTargetError("Hunter-Nash raffinate stepping lost extraction progress")
        is_final = (
            number == fixed_stage_count
            if fixed_stage_count is not None
            else raffinate_fraction <= target_solute + PROGRESS_TOL
        )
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
            valid.append((parameter, item))
        if not valid:
            raise UnreachableRaffinateTargetError("R_i-P has no physically forward extract-branch intersection")
        distinct = []
        for parameter, candidate in valid:
            if not any(
                _composition_distance(candidate.composition, prior.composition) <= COORDINATE_TOL
                for _, prior in distinct
            ):
                distinct.append((parameter, candidate))
        if len(distinct) > 1:
            raise UnreachableRaffinateTargetError(
                "R_i-P has multiple distinct extract-branch intersections: "
                f"{tuple((parameter, item.composition.as_tuple()) for parameter, item in distinct)}"
            )
        operating_parameter, next_intersection = distinct[0]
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
            operating_line_parameter=operating_parameter,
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
    design_construction = HunterNashDesignConstruction(
        target, initial.mixture, initial.first_extract, initial.operating_point, stages
    )
    construction_reconciled = False
    final_fraction = _role_fraction(model, stages[-1].raffinate)
    target_fraction = _role_fraction(model, target)
    if abs(final_fraction - target_fraction) > ROOT_RESIDUAL_TOL:
        evaluation_cache: dict[tuple[int, str], tuple[float, _InitialConstruction | None, tuple[HunterNashStage, ...] | None]] = {}

        def evaluate(candidate_fraction: float, count: int):
            key = (count, float(candidate_fraction).hex())
            if key in evaluation_cache:
                return evaluation_cache[key]
            if len(evaluation_cache) >= _SHOOTING_MAX_TOTAL_EVALUATIONS:
                raise UnreachableRaffinateTargetError(
                    "Hunter-Nash shooting exceeded the global shooting evaluation budget"
                )
            try:
                value = _evaluate_candidate(candidate_fraction, count)
            except (TernaryEquilibriumError, TernaryGeometryError, UnreachableRaffinateTargetError):
                value = (float("nan"), None, None)
            evaluation_cache[key] = value
            return value

        def _evaluate_candidate(candidate_fraction: float, count: int):
            candidate = model.composition_at_role_fraction(
                BinodalBranch.RAFFINATE, ComponentRole.SOLUTE, candidate_fraction
            )
            construction = _build_initial_construction(
                model,
                inputs,
                candidate,
                initial.operating_solvent_kg_h,
                initial.minimum_solvent,
            )
            cascade = _step_stages(
                model, inputs.feed, construction.first_extract, candidate,
                construction.operating_point, count,
            )
            return _role_fraction(model, cascade[-1].raffinate) - candidate_fraction, construction, cascade

        initial_count = len(stages)
        def solve_count(count: int):
            roots, _ = _bracketed_shooting_roots(
                lambda fraction: evaluate(fraction, count)[0],
                0.0,
                target_fraction,
            )
            viable = []
            for root in roots:
                residual, construction, cascade = evaluate(root, count)
                if (
                    construction is not None
                    and cascade is not None
                    and abs(residual) <= ROOT_RESIDUAL_TOL
                    and _role_fraction(model, cascade[-1].raffinate) <= target_fraction + PROGRESS_TOL
                ):
                    viable.append((root, construction, cascade))
            if viable:
                if len(viable) > 1:
                    raise UnreachableRaffinateTargetError(
                        f"Multiple physical self-consistent cascades exist for {count} stages"
                    )
                _, candidate_initial, candidate_stages = viable[0]
                return candidate_initial, candidate_stages
            return None

        # Always start with the geometric staircase count. Only a reconciled cascade
        # whose penultimate raffinate crosses the target justifies searching lower counts.
        candidate = solve_count(initial_count)
        reconciled = None
        if candidate is not None:
            candidate_initial, candidate_stages = candidate
            penultimate_crosses = (
                initial_count > 1
                and _role_fraction(model, candidate_stages[-2].raffinate)
                <= target_fraction + PROGRESS_TOL
            )
            if not penultimate_crosses:
                reconciled = candidate
            else:
                for count in range(initial_count - 1, 0, -1):
                    lower_candidate = solve_count(count)
                    if lower_candidate is None:
                        continue
                    _, lower_stages = lower_candidate
                    lower_penultimate_crosses = (
                        count > 1
                        and _role_fraction(model, lower_stages[-2].raffinate)
                        <= target_fraction + PROGRESS_TOL
                    )
                    if not lower_penultimate_crosses:
                        reconciled = lower_candidate
                        break
                if reconciled is None:
                    raise UnreachableRaffinateTargetError(
                        "The autoconsistent cascade crosses the target before its last stage, "
                        "and no lower integer-stage solution was found"
                    )
        else:
            # Larger counts are needed only when the geometric staircase count has no
            # autoconsistent cascade that reaches the requested objective.
            for count in range(initial_count + 1, MAX_HUNTER_NASH_STAGES + 1):
                higher_candidate = solve_count(count)
                if higher_candidate is None:
                    continue
                _, higher_stages = higher_candidate
                penultimate_crosses = (
                    count > 1
                    and _role_fraction(model, higher_stages[-2].raffinate)
                    <= target_fraction + PROGRESS_TOL
                )
                if penultimate_crosses:
                    raise UnreachableRaffinateTargetError(
                        "A higher-count autoconsistent cascade crosses the target before its last stage"
                    )
                reconciled = higher_candidate
                break
        if reconciled is None:
            raise UnreachableRaffinateTargetError("No physical self-consistent integer-stage cascade reaches the requested raffinate target")
        initial, stages = reconciled
        construction_reconciled = (
            initial.mixture != design_construction.mixture
            or initial.first_extract != design_construction.first_extract
            or initial.operating_point != design_construction.operating_point
            or stages != design_construction.stages
        )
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
    if construction_reconciled:
        warnings.append(
            "La construcción inicial basada en el refinado objetivo difiere de la cascada "
            "reconciliada con etapas enteras; ambas se conservan en el resultado."
        )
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
        design_construction,
    )

"""Parametric ternary binodal and tie-line equilibrium model."""

from dataclasses import dataclass
from math import hypot, isfinite
from typing import Callable
from numbers import Real

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.integrate import quad
from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import TernaryEquilibriumError, TernaryGeometryError

from .geometry import (
    point_on_segment,
    ternary_to_cartesian,
)
from .models import (
    BinodalBranch,
    BranchIntersection,
    CartesianLine,
    CartesianPoint,
    ComponentRole,
    PlaitPoint,
    PlaitPointOrigin,
    ResolvedTieLine,
    TernaryComposition,
    TernaryEquilibriumSystem,
    TernaryLine,
    TernarySystemInputs,
    TieLineOrigin,
    TieLineProjectionAudit,
    TieLineQuery,
)
from .ordering import order_tie_lines
from .binodal_ordering import order_solubility_points
from .tolerances import (
    COMPOSITION_TOL,
    BINODAL_ENDPOINT_DISTANCE_TOL,
    COORDINATE_TOL,
    INTERPOLATION_VALIDATION_SAMPLES,
    MAX_EXTRAPOLATION_SPANS_PER_SIDE,
    PROJECTION_POLY_COEFF_TOL,
    PROJECTION_ROOT_IMAG_TOL,
    PROJECTION_ROOT_INTERVAL_TOL,
    ROOT_ADAPTIVE_MAX_DEPTH,
    PLAIT_RESIDUAL_TOL,
    ROOT_PARAMETER_WIDTH_TOL,
    ROOT_RESIDUAL_TOL,
    ROOT_PARAMETER_SNAP_TOL,
)
from .validation import validate_system_inputs


def _xy(composition: TernaryComposition) -> tuple[float, float]:
    point = ternary_to_cartesian(composition)
    return point.x, point.y


def _segments_cross(a, b, c, d) -> bool:
    def orientation(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    first_c, first_d = orientation(a, b, c), orientation(a, b, d)
    second_a, second_b = orientation(c, d, a), orientation(c, d, b)
    tolerance = COORDINATE_TOL
    orientation_tolerance = tolerance**2
    if first_c * first_d < -orientation_tolerance and second_a * second_b < -orientation_tolerance:
        return True

    def on_segment(p, q, r):
        return (
            min(p[0], q[0]) - tolerance <= r[0] <= max(p[0], q[0]) + tolerance
            and min(p[1], q[1]) - tolerance <= r[1] <= max(p[1], q[1]) + tolerance
        )

    return any(
        abs(value) <= orientation_tolerance and on_segment(p, q, r)
        for value, p, q, r in (
            (first_c, a, b, c), (first_d, a, b, d),
            (second_a, c, d, a), (second_b, c, d, b),
        )
    )


def _closure_crosses_opposite_branch(
    bridge_segments: tuple[tuple[tuple[float, float], tuple[float, float]], ...],
    other_path: tuple[tuple[float, float], ...],
) -> bool:
    """Check a plait bridge against the opposing branch except its two adjacent chords."""
    other_chords = tuple(zip(other_path, other_path[1:]))
    nonadjacent_chords = other_chords[:-2]
    return any(
        _segments_cross(*bridge, *chord)
        for bridge in bridge_segments
        for chord in nonadjacent_chords
    )


def _branch_join_fraction(branch_length: float, bridge_length: float) -> float:
    if (
        not isfinite(branch_length)
        or not isfinite(bridge_length)
        or branch_length < 0.0
        or bridge_length < 0.0
    ):
        raise TernaryEquilibriumError("Plait continuation lengths must be finite and nonnegative")
    total_length = branch_length + bridge_length
    return branch_length / total_length if total_length > COORDINATE_TOL else 1.0


def _as_composition(values: tuple[float, float, float]) -> TernaryComposition:
    clipped = tuple(0.0 if -COMPOSITION_TOL <= x < 0 else x for x in values)
    if any(x < 0 or x > 1 for x in clipped) or abs(sum(clipped) - 1.0) > COMPOSITION_TOL:
        raise TernaryEquilibriumError("Interpolated equilibrium branch leaves the ternary simplex")
    return TernaryComposition(*clipped)


def _safe_terminal_extension(
    lines: tuple, branch: BinodalBranch, endpoint: TernaryComposition
) -> bool:
    points = [
        line.extract if branch is BinodalBranch.EXTRACT else line.raffinate
        for line in lines
    ]
    prior_xy, last_xy, end_xy = _xy(points[-2]), _xy(points[-1]), _xy(endpoint)
    old = (last_xy[0] - prior_xy[0], last_xy[1] - prior_xy[1])
    new = (end_xy[0] - last_xy[0], end_xy[1] - last_xy[1])
    if old[0] * new[0] + old[1] * new[1] <= 0:
        return False
    segments = tuple(zip(points[:-1], points[1:], strict=True))
    return not any(
        _segments_cross(_xy(start), _xy(end), last_xy, end_xy)
        for start, end in segments[:-1]
    )


def _arc_parameters(points: tuple[TernaryComposition, ...]) -> tuple[float, ...]:
    coordinates = tuple(_xy(point) for point in points)
    lengths = tuple(hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(coordinates, coordinates[1:]))
    total = sum(lengths)
    if total <= COORDINATE_TOL:
        raise TernaryEquilibriumError("A solubility branch has zero Cartesian length")
    cumulative = [0.0]
    for length in lengths:
        cumulative.append(cumulative[-1] + length / total)
    return tuple(cumulative)


def _branch_interpolators(points: tuple[TernaryComposition, ...]):
    parameters = np.asarray(_arc_parameters(points), dtype=float)
    values = np.asarray([point.as_tuple() for point in points], dtype=float)
    return parameters, PchipInterpolator(parameters, values[:, 0]), PchipInterpolator(parameters, values[:, 1])


def _projection_stationary_roots(
    first_descending: np.ndarray,
    second_descending: np.ndarray,
    target: tuple[float, float],
    width: float,
) -> tuple[float, ...]:
    """Find all in-interval stationary points of squared Cartesian distance to a cubic."""
    first_descending = np.asarray(first_descending, dtype=float)
    second_descending = np.asarray(second_descending, dtype=float)
    if (
        first_descending.ndim != 1
        or second_descending.ndim != 1
        or len(first_descending) != 4
        or len(second_descending) != 4
        or not np.all(np.isfinite(first_descending))
        or not np.all(np.isfinite(second_descending))
        or not all(isfinite(value) for value in (*target, width))
        or width <= 0.0
    ):
        raise TernaryEquilibriumError("Endpoint-projection polynomial coefficients must be finite")
    # Ternary Cartesian coordinates are x = 1 - a/2 - b and y = sqrt(3)*a/2.
    x = -0.5 * np.asarray(first_descending, dtype=float) - np.asarray(second_descending, dtype=float)
    x[-1] += 1.0 - target[0]
    y = (3.0**0.5 / 2.0) * np.asarray(first_descending, dtype=float)
    y[-1] -= target[1]
    x = x[::-1]
    y = y[::-1]
    derivative = 2.0 * np.polynomial.polynomial.polyadd(
        np.polynomial.polynomial.polymul(x, np.polynomial.polynomial.polyder(x)),
        np.polynomial.polynomial.polymul(y, np.polynomial.polynomial.polyder(y)),
    )
    if not np.all(np.isfinite(derivative)):
        raise TernaryEquilibriumError("Endpoint-projection polynomial coefficients must be finite")
    scale = max(1.0, float(np.max(np.abs(derivative))))
    while len(derivative) > 1 and abs(float(derivative[-1])) <= PROJECTION_POLY_COEFF_TOL * scale:
        derivative = derivative[:-1]
    if len(derivative) <= 1:
        return ()
    try:
        roots = np.polynomial.polynomial.polyroots(derivative)
    except (np.linalg.LinAlgError, ValueError, FloatingPointError) as error:
        raise TernaryEquilibriumError("Could not solve the endpoint-projection polynomial") from error
    candidates = []
    for root in roots:
        real = float(root.real)
        if abs(float(root.imag)) > PROJECTION_ROOT_IMAG_TOL * max(1.0, abs(real)):
            continue
        if -PROJECTION_ROOT_INTERVAL_TOL <= real <= width + PROJECTION_ROOT_INTERVAL_TOL:
            candidates.append(min(width, max(0.0, real)))
    deduplicated = []
    for candidate in sorted(candidates):
        if not deduplicated or candidate - deduplicated[-1] > PROJECTION_ROOT_INTERVAL_TOL:
            deduplicated.append(candidate)
    return tuple(deduplicated)


def _project_endpoint(point: TernaryComposition, branch_points: tuple[TernaryComposition, ...]):
    parameters, first, second = _branch_interpolators(branch_points)
    target = _xy(point)

    def distance(parameter: float) -> float:
        a, b = float(first(parameter)), float(second(parameter))
        coordinates = _xy(_as_composition((a, b, 1.0 - a - b)))
        return hypot(target[0] - coordinates[0], target[1] - coordinates[1])

    candidates = [(distance(float(parameter)), float(parameter)) for parameter in parameters]
    for index, (lower, upper) in enumerate(zip(parameters, parameters[1:])):
        roots = _projection_stationary_roots(
            first.c[:, index],
            second.c[:, index],
            target,
            float(upper - lower),
        )
        candidates.extend(
            (distance(float(lower + root)), float(lower + root))
            for root in roots
        )
    residual, parameter = min(candidates)
    if residual > BINODAL_ENDPOINT_DISTANCE_TOL:
        raise TernaryEquilibriumError(
            f"Experimental tie-line endpoint is not covered by its declared binodal branch "
            f"(distance {residual:.6g} exceeds {BINODAL_ENDPOINT_DISTANCE_TOL:g})"
        )
    return parameter, residual


def build_equilibrium_system(inputs: TernarySystemInputs) -> TernaryEquilibriumSystem:
    """Validate, order and preserve audit provenance for paired equilibrium data."""
    validate_system_inputs(inputs)
    audit = order_tie_lines(inputs.tie_lines, inputs.explicit_plait_point)
    warnings = list(audit.warnings)
    plait_reliable = inputs.explicit_plait_point is not None
    closure_parameter: float | None = None
    if inputs.explicit_plait_point is not None:
        plait = PlaitPoint(inputs.explicit_plait_point, PlaitPointOrigin.EXPERIMENTAL)
    else:
        phase_separations = tuple(
            hypot(*tuple(a - b for a, b in zip(_xy(line.extract), _xy(line.raffinate), strict=True)))
            for line in audit.ordered_tie_lines
        )
        terminal, preceding = audit.ordered_tie_lines[-1], audit.ordered_tie_lines[-2]
        e, r = _xy(terminal.extract), _xy(terminal.raffinate)
        prior_e, prior_r = _xy(preceding.extract), _xy(preceding.raffinate)
        span = audit.parameters[-1] - audit.parameters[-2]
        e_trend = ((e[0] - prior_e[0]) / span, (e[1] - prior_e[1]) / span)
        r_trend = ((r[0] - prior_r[0]) / span, (r[1] - prior_r[1]) / span)
        separation = (e[0] - r[0], e[1] - r[1])
        relative_trend = (e_trend[0] - r_trend[0], e_trend[1] - r_trend[1])
        trend_norm = relative_trend[0] ** 2 + relative_trend[1] ** 2
        continuation = (
            max(0.0, -(separation[0] * relative_trend[0] + separation[1] * relative_trend[1]) / trend_norm)
            if trend_norm > COORDINATE_TOL**2 else 0.0
        )
        estimate_e = tuple(
            value + continuation * (value - prior) / span
            for value, prior in zip(terminal.extract.as_tuple(), preceding.extract.as_tuple(), strict=True)
        )
        estimate_r = tuple(
            value + continuation * (value - prior) / span
            for value, prior in zip(terminal.raffinate.as_tuple(), preceding.raffinate.as_tuple(), strict=True)
        )
        residual = 0.5 * hypot(
            separation[0] + relative_trend[0] * continuation,
            separation[1] + relative_trend[1] * continuation,
        )
        midpoint = tuple((a + b) / 2.0 for a, b in zip(estimate_e, estimate_r, strict=True))
        extensions_physical = True
        try:
            _as_composition(estimate_e)
            _as_composition(estimate_r)
            estimate = _as_composition(midpoint)
        except TernaryEquilibriumError:
            extensions_physical = False
            estimate = TernaryComposition(*((a + b) / 2.0 for a, b in zip(
                terminal.extract.as_tuple(), terminal.raffinate.as_tuple(), strict=True
            )))
            residual = max(residual, 1.0)
        plait = PlaitPoint(
            estimate,
            PlaitPointOrigin.ESTIMATED,
            residual,
        )
        if (
            len(phase_separations) < 2
            or any(a <= b + COORDINATE_TOL for a, b in zip(phase_separations, phase_separations[1:]))
            or continuation > MAX_EXTRAPOLATION_SPANS_PER_SIDE
            or residual > PLAIT_RESIDUAL_TOL
            or not extensions_physical
            or not _safe_terminal_extension(
                audit.ordered_tie_lines, BinodalBranch.EXTRACT, TernaryComposition(*estimate_e)
            )
            or not _safe_terminal_extension(
                audit.ordered_tie_lines, BinodalBranch.RAFFINATE, TernaryComposition(*estimate_r)
            )
        ):
            warnings.append("Plait-point estimate is unreliable; terminal continuation is unavailable")
        else:
            plait_reliable = True
            closure_parameter = 1.0 + continuation
    binodal_audit = order_solubility_points(
        inputs.solubility_points,
        inputs.roles,
        audit.ordered_tie_lines,
        plait if plait.origin is PlaitPointOrigin.EXPERIMENTAL or plait_reliable else None,
    )
    projections = []
    for line in audit.ordered_tie_lines:
        extract_parameter, extract_residual = _project_endpoint(
            line.extract, binodal_audit.extract_branch_points
        )
        raffinate_parameter, raffinate_residual = _project_endpoint(
            line.raffinate, binodal_audit.raffinate_branch_points
        )
        projections.append(
            TieLineProjectionAudit(
                line,
                extract_parameter,
                raffinate_parameter,
                extract_residual,
                raffinate_residual,
            )
        )
    return TernaryEquilibriumSystem(
        inputs,
        audit.ordered_tie_lines,
        audit,
        plait,
        tuple(warnings),
        plait_reliable,
        closure_parameter,
        binodal_audit,
        tuple(projections),
    )


@dataclass(frozen=True, slots=True)
class _Branch:
    first: PchipInterpolator
    second: PchipInterpolator


class TernaryEquilibriumModel:
    """Interpolate both equilibrium branches on the ordering audit's shared parameter."""

    def __init__(self, system: TernaryEquilibriumSystem):
        self.system = system
        self.parameter_values = system.ordering_audit.parameters
        self._plait_reliable = system.plait_continuation_reliable
        if len(self.parameter_values) < 3 or len(system.tie_line_projection_audit) != len(self.parameter_values):
            raise TernaryEquilibriumError("At least three ordered tie lines are required")
        if system.binodal_ordering_audit is None:
            raise TernaryEquilibriumError("Solubility binodal ordering audit is required")
        extract_parameters = np.asarray(
            [item.extract_parameter for item in system.tie_line_projection_audit], dtype=float
        )
        raffinate_parameters = np.asarray(
            [item.raffinate_parameter for item in system.tie_line_projection_audit], dtype=float
        )
        self._branch_parameters = {
            BinodalBranch.EXTRACT: PchipInterpolator(self.parameter_values, extract_parameters),
            BinodalBranch.RAFFINATE: PchipInterpolator(self.parameter_values, raffinate_parameters),
        }
        for values in (extract_parameters, raffinate_parameters):
            differences = np.diff(values)
            if not (np.all(differences > COORDINATE_TOL) or np.all(differences < -COORDINATE_TOL)):
                raise TernaryEquilibriumError("Projected tie-line order reverses or is ambiguous on a binodal branch")
        self._branches = {
            BinodalBranch.EXTRACT: self._make_branch(
                system.binodal_ordering_audit.extract_branch_points
            ),
            BinodalBranch.RAFFINATE: self._make_branch(
                system.binodal_ordering_audit.raffinate_branch_points
            ),
        }
        self._plait_closure_parameter: float | None = None
        self._plait_branch_join_parameter: float | None = None
        self._explicit_plait_closure = False
        if system.plait_point is not None and system.plait_point.origin is PlaitPointOrigin.EXPERIMENTAL:
            self._explicit_plait_closure = True
            self._plait_closure_parameter = (
                self.parameter_values[-1]
                + MAX_EXTRAPOLATION_SPANS_PER_SIDE
                * (self.parameter_values[-1] - self.parameter_values[0])
            )
            if self._plait_closure_parameter <= self.parameter_values[-1]:
                raise TernaryEquilibriumError("Explicit plait closure exceeds the allowed continuation span")
            for branch in BinodalBranch:
                _as_composition(system.plait_point.composition.as_tuple())
        elif system.plait_point is not None and system.plait_continuation_reliable:
            self._plait_closure_parameter = system.plait_closure_parameter
            if self._plait_closure_parameter is None:
                raise TernaryEquilibriumError("Reliable estimated plait is missing its closure parameter")
        if self._plait_closure_parameter is not None:
            if self._plait_closure_parameter <= self.parameter_values[-1] + ROOT_PARAMETER_SNAP_TOL:
                raise TernaryEquilibriumError("Plait continuation must extend beyond the final experimental tie line")
            extract_terminal = system.binodal_ordering_audit.extract_branch_points[-1]
            raffinate_terminal = system.binodal_ordering_audit.raffinate_branch_points[0]
            plait = system.plait_point.composition
            remaining_length = 0.0
            bridge_length = 0.0
            for branch, terminal in (
                (BinodalBranch.EXTRACT, extract_terminal),
                (BinodalBranch.RAFFINATE, raffinate_terminal),
            ):
                start = float(self._branch_parameters[branch](1.0))
                terminal_parameter = 1.0 if branch is BinodalBranch.EXTRACT else 0.0
                remaining_length += self._branch_arc_length(branch, start, terminal_parameter)
                terminal_xy, plait_xy = _xy(terminal), _xy(plait)
                bridge_length += hypot(plait_xy[0] - terminal_xy[0], plait_xy[1] - terminal_xy[1])
            fraction = _branch_join_fraction(remaining_length, bridge_length)
            self._plait_branch_join_parameter = (
                self.parameter_values[-1]
                + fraction * (self._plait_closure_parameter - self.parameter_values[-1])
            )
        parameters = np.linspace(0.0, 1.0, INTERPOLATION_VALIDATION_SAMPLES)
        sampled = {
            branch: tuple(self._composition(branch, float(t)) for t in parameters)
            for branch in BinodalBranch
        }
        for branch, points in sampled.items():
            coordinates = tuple(_xy(point) for point in points)
            for i in range(len(coordinates) - 1):
                for j in range(i + 2, len(coordinates) - 1):
                    if _segments_cross(coordinates[i], coordinates[i + 1], coordinates[j], coordinates[j + 1]):
                        raise TernaryEquilibriumError("Interpolated equilibrium branch self-intersects")
        tie_segments = tuple(
            (_xy(sampled[BinodalBranch.EXTRACT][i]), _xy(sampled[BinodalBranch.RAFFINATE][i]))
            for i in range(len(parameters))
        )
        for i in range(len(tie_segments)):
            for j in range(i + 1, len(tie_segments)):
                if _segments_cross(*tie_segments[i], *tie_segments[j]):
                    raise TernaryEquilibriumError("Interpolated tie lines cross or overlap")
        self._base_branch_paths = {
            branch: tuple(_xy(point) for point in sampled[branch])
            for branch in BinodalBranch
        }
        self._validated_plait_closures: set[BinodalBranch] = set()
        self._endpoint_bounds_cache: dict[tuple[BinodalBranch, str], float] = {}
        if self._plait_closure_parameter is not None:
            closure_paths = {}
            for branch in BinodalBranch:
                if not self._continues_without_reversal(
                    branch, system.plait_point.composition, self._plait_closure_parameter
                ):
                    raise TernaryEquilibriumError(
                        "Plait continuation reverses or self-intersects a solubility branch"
                    )
                closure_paths[branch] = self._continuation_path(branch, self._plait_closure_parameter)
            phase_separations = tuple(
                hypot(extract[0] - raffinate[0], extract[1] - raffinate[1])
                for extract, raffinate in zip(
                    closure_paths[BinodalBranch.EXTRACT],
                    closure_paths[BinodalBranch.RAFFINATE],
                    strict=True,
                )
            )
            if any(
                following > preceding + COORDINATE_TOL
                for preceding, following in zip(phase_separations, phase_separations[1:])
            ):
                raise TernaryEquilibriumError("Plait continuation reverses phase-separation progress")
            bridge_segments = {}
            for branch in BinodalBranch:
                join_index = min(
                    range(len(closure_paths[branch])),
                    key=lambda index: hypot(
                        closure_paths[branch][index][0]
                        - _xy(self._branch_composition(
                            branch,
                            1.0 if branch is BinodalBranch.EXTRACT else 0.0,
                        ))[0],
                        closure_paths[branch][index][1]
                        - _xy(self._branch_composition(
                            branch,
                            1.0 if branch is BinodalBranch.EXTRACT else 0.0,
                        ))[1],
                    ),
                )
                bridge_segments[branch] = tuple(
                    zip(closure_paths[branch][join_index:], closure_paths[branch][join_index + 1:])
                )
                other = BinodalBranch.RAFFINATE if branch is BinodalBranch.EXTRACT else BinodalBranch.EXTRACT
                other_path = self._base_branch_paths[other]
                # Exclude the final two base chords: the branch and its plait bridge share this neighborhood.
                if _closure_crosses_opposite_branch(bridge_segments[branch], other_path):
                    raise TernaryEquilibriumError("A plait closure crosses the opposite solubility branch")
            extract_start = closure_paths[BinodalBranch.EXTRACT][-1]
            raffinate_start = closure_paths[BinodalBranch.RAFFINATE][-1]
            plait_xy = _xy(system.plait_point.composition)
            extract_vector = (plait_xy[0] - extract_start[0], plait_xy[1] - extract_start[1])
            raffinate_vector = (plait_xy[0] - raffinate_start[0], plait_xy[1] - raffinate_start[1])
            vector_scale = hypot(*extract_vector) * hypot(*raffinate_vector)
            if (
                abs(extract_vector[0] * raffinate_vector[1] - extract_vector[1] * raffinate_vector[0])
                <= COORDINATE_TOL * max(vector_scale, COORDINATE_TOL)
                and extract_vector[0] * raffinate_vector[0] + extract_vector[1] * raffinate_vector[1]
                > COORDINATE_TOL**2
            ):
                raise TernaryEquilibriumError("The two plait closure paths cross")

    def _make_branch(self, points: tuple[TernaryComposition, ...]) -> _Branch:
        arrays = np.asarray([point.as_tuple() for point in points], dtype=float)
        parameters = np.asarray(_arc_parameters(points), dtype=float)
        # Interpolate two fractions; the remaining fraction is reconstructed from unity.
        first_index, second_index = 0, 1
        return _Branch(
            PchipInterpolator(parameters, arrays[:, first_index], extrapolate=True),
            PchipInterpolator(parameters, arrays[:, second_index], extrapolate=True),
        )

    def _composition(self, branch: BinodalBranch, parameter: float) -> TernaryComposition:
        if isinstance(parameter, bool) or not isinstance(parameter, Real) or not isfinite(parameter):
            raise TernaryEquilibriumError("Equilibrium parameter must be finite")
        if parameter < 0.0:
            span = self.parameter_values[1] - self.parameter_values[0]
            if span <= 0 or parameter < -MAX_EXTRAPOLATION_SPANS_PER_SIDE * span:
                raise TernaryEquilibriumError("Requested continuation exceeds the configured endpoint span")
            branch_parameter = float(self._branch_parameters[BinodalBranch(branch)](parameter))
            continued = self._branch_composition(BinodalBranch(branch), branch_parameter)
            if not self._continues_before_start(BinodalBranch(branch), continued, parameter):
                raise TernaryEquilibriumError("Initial continuation reverses or self-intersects the solubility branch")
            return continued
        if parameter > 1.0:
            if self._plait_closure_parameter is not None:
                if parameter > self._plait_closure_parameter + ROOT_PARAMETER_SNAP_TOL:
                    raise TernaryEquilibriumError("Continuation cannot pass the plait point")
                if abs(parameter - self._plait_closure_parameter) <= ROOT_PARAMETER_SNAP_TOL:
                    continued = self.system.plait_point.composition
                    if not self._continues_without_reversal(
                        BinodalBranch(branch), continued, self._plait_closure_parameter
                    ):
                        raise TernaryEquilibriumError("Plait continuation reverses or self-intersects a solubility branch")
                    return continued
                if parameter > 1.0:
                    branch = BinodalBranch(branch)
                    continued = self._plait_continuation_composition(branch, parameter)
                    if not self._continues_without_reversal(branch, continued, parameter):
                        raise TernaryEquilibriumError("Plait continuation reverses or self-intersects a solubility branch")
                    return continued
            if not self._plait_reliable:
                raise TernaryEquilibriumError("Plait-point continuation is unavailable because its estimate is unreliable")
            if self._plait_closure_parameter is None or parameter > self._plait_closure_parameter:
                raise TernaryEquilibriumError("Requested continuation exceeds the configured endpoint span")
        curve = self._branches[BinodalBranch(branch)]
        branch_parameter = float(self._branch_parameters[BinodalBranch(branch)](parameter))
        return self._branch_composition(BinodalBranch(branch), branch_parameter)

    def _branch_composition(self, branch: BinodalBranch, parameter: float) -> TernaryComposition:
        curve = self._branches[branch]
        a, b = float(curve.first(parameter)), float(curve.second(parameter))
        return _as_composition((a, b, 1.0 - a - b))

    def _branch_arc_length(self, branch: BinodalBranch, start: float, end: float) -> float:
        curve = self._branches[branch]

        def speed(parameter: float) -> float:
            a_prime = float(curve.first.derivative()(parameter))
            b_prime = float(curve.second.derivative()(parameter))
            x_prime = -0.5 * a_prime - b_prime
            y_prime = (3.0**0.5 / 2.0) * a_prime
            return hypot(x_prime, y_prime)

        length, _ = quad(speed, min(start, end), max(start, end), epsabs=1e-12, epsrel=1e-10)
        return float(length)

    def _plait_continuation_composition(
        self, branch: BinodalBranch, parameter: float
    ) -> TernaryComposition:
        start_parameter = float(self._branch_parameters[branch](1.0))
        terminal_parameter = 1.0 if branch is BinodalBranch.EXTRACT else 0.0
        join_parameter = self._plait_branch_join_parameter
        if join_parameter is None:
            raise TernaryEquilibriumError("Plait continuation join is unavailable")
        if parameter <= join_parameter or join_parameter >= self._plait_closure_parameter - ROOT_PARAMETER_SNAP_TOL:
            fraction = (parameter - 1.0) / (join_parameter - 1.0)
            branch_parameter = start_parameter + fraction * (terminal_parameter - start_parameter)
            return self._branch_composition(branch, branch_parameter)
        start = self._branch_composition(branch, terminal_parameter)
        fraction = (parameter - join_parameter) / (self._plait_closure_parameter - join_parameter)
        continued = TernaryComposition(*(
            (1.0 - fraction) * value + fraction * plait_value
            for value, plait_value in zip(
                start.as_tuple(), self.system.plait_point.composition.as_tuple(), strict=True
            )
        ))
        return _as_composition(continued.as_tuple())

    def _continuation_path(
        self, branch: BinodalBranch, parameter: float
    ) -> tuple[tuple[float, float], ...]:
        if parameter <= 1.0:
            return ()
        values = np.linspace(1.0, parameter, 65)
        return tuple(
            _xy(self._plait_continuation_composition(branch, float(value)))
            for value in values
        )

    def _continues_without_reversal(
        self, branch: BinodalBranch, continued: TernaryComposition, parameter: float
    ) -> bool:
        branch = BinodalBranch(branch)
        if (
            branch in self._validated_plait_closures
            and parameter <= self._plait_closure_parameter + ROOT_PARAMETER_SNAP_TOL
        ):
            cached_parameter = min(parameter, self._plait_closure_parameter)
            expected = self._plait_continuation_composition(branch, cached_parameter)
            return hypot(
                _xy(expected)[0] - _xy(continued)[0],
                _xy(expected)[1] - _xy(continued)[1],
            ) <= COORDINATE_TOL
        continuation = self._continuation_path(branch, parameter)
        if not continuation or hypot(
            continuation[-1][0] - _xy(continued)[0],
            continuation[-1][1] - _xy(continued)[1],
        ) > COORDINATE_TOL:
            return False
        branch_points = (
            self.system.binodal_ordering_audit.extract_branch_points
            if branch is BinodalBranch.EXTRACT
            else self.system.binodal_ordering_audit.raffinate_branch_points
        )
        branch_parameters, _, _ = _branch_interpolators(branch_points)
        solubility_path = tuple(
            _xy(self._branch_composition(branch, float(value)))
            for value in np.linspace(float(branch_parameters[0]), float(branch_parameters[-1]), INTERPOLATION_VALIDATION_SAMPLES)
        )
        terminal = _xy(branch_points[-1] if branch is BinodalBranch.EXTRACT else branch_points[0])
        terminal_index = min(
            range(len(continuation)),
            key=lambda index: hypot(continuation[index][0] - terminal[0], continuation[index][1] - terminal[1]),
        )
        extension = continuation[terminal_index:]
        extension_segments = tuple(zip(extension, extension[1:]))
        terminal_path_index = min(
            range(len(solubility_path)),
            key=lambda index: hypot(solubility_path[index][0] - terminal[0], solubility_path[index][1] - terminal[1]),
        )
        base_segments = tuple(zip(solubility_path, solubility_path[1:]))
        if any(
            _segments_cross(*segment, *base_segments[index])
            for segment in extension_segments
            for index in range(len(base_segments))
            if abs(index - terminal_path_index) > 3
        ):
            return False
        if (
            self._plait_closure_parameter is not None
            and abs(parameter - self._plait_closure_parameter) <= ROOT_PARAMETER_SNAP_TOL
        ):
            self._validated_plait_closures.add(branch)
        return True

    def _continues_before_start(
        self, branch: BinodalBranch, continued: TernaryComposition, parameter: float
    ) -> bool:
        branch = BinodalBranch(branch)
        validated_lower = self._endpoint_bounds_cache.get((branch, "lower"))
        if validated_lower is not None and validated_lower - ROOT_PARAMETER_SNAP_TOL <= parameter < 0.0:
            return True
        branch_parameters = tuple(
            float(self._branch_parameters[branch](value))
            for value in np.linspace(parameter, 0.0, 65)
        )
        differences = np.diff(branch_parameters)
        observed = np.diff(
            [item.extract_parameter if branch is BinodalBranch.EXTRACT else item.raffinate_parameter
             for item in self.system.tie_line_projection_audit]
        )
        direction = 1.0 if observed[0] > 0.0 else -1.0
        if any(direction * difference < -PROJECTION_ROOT_INTERVAL_TOL for difference in differences):
            return False
        if all(0.0 <= value <= 1.0 for value in branch_parameters):
            return True
        if max(max(0.0, -min(branch_parameters)), max(0.0, max(branch_parameters) - 1.0)) <= 1e-5:
            return True
        continuation = tuple(
            _xy(self._branch_composition(branch, branch_parameter))
            for branch_parameter in branch_parameters
        )
        continued_xy = _xy(continued)
        if hypot(continuation[0][0] - continued_xy[0], continuation[0][1] - continued_xy[1]) > COORDINATE_TOL:
            return False
        segments = tuple(zip(continuation, continuation[1:]))
        if any(
            _segments_cross(*segments[first], *segments[second])
            for first in range(len(segments))
            for second in range(first + 2, len(segments))
        ):
            return False
        points = (
            self.system.binodal_ordering_audit.extract_branch_points
            if branch is BinodalBranch.EXTRACT
            else self.system.binodal_ordering_audit.raffinate_branch_points
        )
        arc_parameters, _, _ = _branch_interpolators(points)
        coordinates = tuple(
            _xy(self._branch_composition(branch, float(value)))
            for value in np.linspace(float(arc_parameters[0]), float(arc_parameters[-1]), INTERPOLATION_VALIDATION_SAMPLES)
        )
        continuation_lower = min(branch_parameters)
        continuation_upper = max(branch_parameters)
        sample_width = (float(arc_parameters[-1]) - float(arc_parameters[0])) / (len(coordinates) - 1)
        for continuation_segment in segments:
            for index in range(len(coordinates) - 1):
                segment_parameter = float(arc_parameters[0]) + (index + 0.5) * sample_width
                if continuation_lower - sample_width <= segment_parameter <= continuation_upper + sample_width:
                    continue
                if _segments_cross(*continuation_segment, coordinates[index], coordinates[index + 1]):
                    return False
        return True

    def composition_at_parameter(
        self, branch: BinodalBranch, parameter: float
    ) -> TernaryComposition:
        return self._composition(BinodalBranch(branch), parameter)

    def _extrapolation_upper(self, branch: BinodalBranch) -> float:
        branch = BinodalBranch(branch)
        cache_key = (branch, "upper")
        if cache_key in self._endpoint_bounds_cache:
            return self._endpoint_bounds_cache[cache_key]
        if not self._plait_reliable:
            self._endpoint_bounds_cache[cache_key] = 1.0
            return 1.0
        if self._explicit_plait_closure:
            upper = max(1.0, self._plait_closure_parameter - 0.05 * (self._plait_closure_parameter - 1.0))
            self._endpoint_bounds_cache[cache_key] = upper
            return upper
        span = self.parameter_values[-1] - self.parameter_values[-2]
        domain_span = self.parameter_values[-1] - self.parameter_values[0]
        upper = 1.0 + MAX_EXTRAPOLATION_SPANS_PER_SIDE * domain_span
        if self._plait_closure_parameter is not None:
            upper = min(upper, self._plait_closure_parameter - 0.05 * (self._plait_closure_parameter - 1.0))
        lower_valid = 1.0
        # Locate the first boundary/reversal/crossing and keep the valid side.
        for index in range(1, 129):
            candidate = 1.0 + (upper - 1.0) * index / 128.0
            try:
                self._composition(branch, candidate)
            except TernaryEquilibriumError:
                low, high = lower_valid, candidate
                for _ in range(40):
                    middle = (low + high) / 2.0
                    try:
                        self._composition(branch, middle)
                    except TernaryEquilibriumError:
                        high = middle
                    else:
                        low = middle
                self._endpoint_bounds_cache[cache_key] = low
                return low
            lower_valid = candidate
        self._endpoint_bounds_cache[cache_key] = lower_valid
        return lower_valid

    def _extrapolation_lower(self, branch: BinodalBranch) -> float:
        branch = BinodalBranch(branch)
        cache_key = (branch, "lower")
        if cache_key in self._endpoint_bounds_cache:
            return self._endpoint_bounds_cache[cache_key]
        span = self.parameter_values[1] - self.parameter_values[0]
        domain_span = self.parameter_values[-1] - self.parameter_values[0]
        lower = -MAX_EXTRAPOLATION_SPANS_PER_SIDE * domain_span
        upper_valid = 0.0
        for index in range(1, 129):
            candidate = lower * index / 128.0
            try:
                self._composition(branch, candidate)
            except TernaryEquilibriumError:
                low, high = candidate, upper_valid
                for _ in range(40):
                    middle = (low + high) / 2.0
                    try:
                        self._composition(branch, middle)
                    except TernaryEquilibriumError:
                        low = middle
                    else:
                        high = middle
                self._endpoint_bounds_cache[cache_key] = high
                return high
            upper_valid = candidate
        self._endpoint_bounds_cache[cache_key] = upper_valid
        return upper_valid

    def _line_residual(
        self, line: TernaryLine | CartesianLine, branch: BinodalBranch, parameter: float
    ) -> float:
        if isinstance(line, TernaryLine):
            start = ternary_to_cartesian(line.start)
            end = ternary_to_cartesian(line.end)
        else:
            start, end = line.start, line.end
        point = ternary_to_cartesian(self._composition(branch, parameter))
        dx, dy = end.x - start.x, end.y - start.y
        length = hypot(dx, dy)
        if length <= COORDINATE_TOL:
            raise TernaryGeometryError("Intersection line endpoints must be distinct")
        return (dx * (point.y - start.y) - dy * (point.x - start.x)) / length

    def _point_on_segment(self, point: TernaryComposition, line: TernaryLine | CartesianLine) -> bool:
        query = ternary_to_cartesian(point)
        if isinstance(line, TernaryLine):
            start, end = ternary_to_cartesian(line.start), ternary_to_cartesian(line.end)
        else:
            start, end = line.start, line.end
        dx, dy = end.x - start.x, end.y - start.y
        length_squared = dx * dx + dy * dy
        if length_squared <= COORDINATE_TOL**2:
            raise TernaryGeometryError("Intersection line endpoints must be distinct")
        cross = dx * (query.y - start.y) - dy * (query.x - start.x)
        parameter = ((query.x - start.x) * dx + (query.y - start.y) * dy) / length_squared
        return abs(cross) / length_squared**0.5 <= COORDINATE_TOL and -COORDINATE_TOL <= parameter <= 1 + COORDINATE_TOL

    def _roots(
        self,
        function: Callable[[float], float],
        lower: float | None = None,
        upper: float | None = None,
        coordinate_at: Callable[[float], tuple[float, ...]] | None = None,
    ) -> tuple[float, ...]:
        if lower is None:
            lower = max(self._extrapolation_lower(branch) for branch in BinodalBranch)
        if upper is None:
            upper = min(self._extrapolation_upper(branch) for branch in BinodalBranch)
        samples: dict[float, float] = {}

        def refine(left: float, right: float, f_left: float, f_right: float, depth: int) -> None:
            samples[left], samples[right] = f_left, f_right
            if right - left <= ROOT_PARAMETER_WIDTH_TOL or depth >= ROOT_ADAPTIVE_MAX_DEPTH:
                return
            midpoint = (left + right) / 2.0
            f_mid = function(midpoint)
            samples[midpoint] = f_mid
            scale = max(abs(f_left), abs(f_mid), abs(f_right), ROOT_RESIDUAL_TOL)
            sign_change = f_left * f_mid < 0.0 or f_mid * f_right < 0.0
            valley = abs(f_mid) < 0.5 * min(abs(f_left), abs(f_right))
            curvature = abs(f_mid - (f_left + f_right) / 2.0) > 0.05 * scale
            if sign_change or valley or curvature:
                refine(left, midpoint, f_left, f_mid, depth + 1)
                refine(midpoint, right, f_mid, f_right, depth + 1)

        seeds = sorted({lower, upper, *(node for node in self.parameter_values if lower < node < upper)})
        seed_values = [function(float(t)) for t in seeds]
        for index in range(len(seeds) - 1):
            refine(
                float(seeds[index]), float(seeds[index + 1]),
                seed_values[index], seed_values[index + 1], 0,
            )
        if not samples or lower == upper:
            endpoint_value = function(lower)
            if abs(endpoint_value) <= ROOT_RESIDUAL_TOL:
                return (float(lower),)
            return ()
        grid = np.asarray(sorted(samples))
        values = [samples[float(t)] for t in grid]
        if max(abs(value) for value in values) <= ROOT_RESIDUAL_TOL:
            raise TernaryEquilibriumError("Query coincides with a continuous equilibrium branch")
        candidates: list[float] = []
        numerical_zero_tolerance = np.finfo(float).eps * max(abs(value) for value in values)
        for i in range(len(grid) - 1):
            x0, x1, y0, y1 = grid[i], grid[i + 1], values[i], values[i + 1]
            is_known_node = any(abs(float(x0) - node) <= ROOT_PARAMETER_SNAP_TOL for node in self.parameter_values)
            if (
                ((i == 0 or is_known_node) and abs(y0) <= ROOT_RESIDUAL_TOL)
                or abs(y0) <= numerical_zero_tolerance
            ):
                candidates.append(x0)
            if y0 * y1 < 0:
                candidates.append(brentq(function, x0, x1, xtol=1e-13))
        if abs(values[-1]) <= ROOT_RESIDUAL_TOL:
            candidates.append(float(grid[-1]))
        # A tangency is stationary, so bracket residual derivative zeros independently
        # of the original residual's sign.
        derivative_step = max((upper - lower) * 1e-6, 1e-8)

        def derivative(parameter: float) -> float:
            left = max(lower, parameter - derivative_step)
            right = min(upper, parameter + derivative_step)
            if right == left:
                return 0.0
            return (function(right) - function(left)) / (right - left)

        derivative_values = [derivative(float(t)) for t in grid]
        for i in range(len(grid) - 1):
            if derivative_values[i] * derivative_values[i + 1] < 0:
                stationary = brentq(derivative, float(grid[i]), float(grid[i + 1]), xtol=1e-13)
                if abs(function(stationary)) <= ROOT_RESIDUAL_TOL:
                    candidates.append(stationary)
        roots: list[float] = []
        for root in sorted(candidates):
            nearest_node = min(self.parameter_values, key=lambda node: abs(root - node))
            if (
                abs(root - nearest_node) <= ROOT_PARAMETER_SNAP_TOL
                and abs(function(nearest_node)) <= ROOT_RESIDUAL_TOL
            ):
                root = nearest_node
            if abs(function(root)) > ROOT_RESIDUAL_TOL:
                continue
            coordinate = coordinate_at(root) if coordinate_at is not None else _xy(
                self._composition(BinodalBranch.EXTRACT, root)
            )
            if not any(
                hypot(*tuple(a - b for a, b in zip(
                    coordinate,
                    coordinate_at(prior) if coordinate_at is not None else _xy(
                        self._composition(BinodalBranch.EXTRACT, prior)
                    ),
                    strict=True,
                ))) <= COORDINATE_TOL
                for prior in roots
            ):
                roots.append(root)
        return tuple(float(root) for root in roots)

    def branch_intersections(
        self, line: TernaryLine | CartesianLine, branch: BinodalBranch, *, infinite: bool
    ) -> tuple[BranchIntersection, ...]:
        if not isinstance(infinite, bool):
            raise TernaryEquilibriumError("Line extent flag must be boolean")
        roots = self._roots(
            lambda t: self._line_residual(line, branch, t),
            lower=self._extrapolation_lower(BinodalBranch(branch)),
            upper=self._extrapolation_upper(BinodalBranch(branch)),
            coordinate_at=lambda t: _xy(self._composition(BinodalBranch(branch), t)),
        )
        result = []
        for parameter in roots:
            composition = self._composition(branch, parameter)
            if not infinite and not self._point_on_segment(composition, line):
                continue
            origin = self._origin_for_parameter(parameter)
            result.append(BranchIntersection(
                branch,
                composition,
                abs(self._line_residual(line, branch, parameter)),
                parameter,
                origin,
            ))
        return tuple(result)

    def _origin_for_parameter(self, parameter: float) -> TieLineOrigin:
        if any(abs(parameter - node) <= ROOT_PARAMETER_SNAP_TOL for node in self.parameter_values):
            return TieLineOrigin.EXPERIMENTAL
        if parameter < 0.0 or parameter > 1.0:
            return TieLineOrigin.EXTRAPOLATED
        return TieLineOrigin.INTERPOLATED

    def composition_at_role_fraction(
        self, branch: BinodalBranch, role: ComponentRole, fraction: float
    ) -> TernaryComposition:
        if isinstance(fraction, bool) or not isinstance(fraction, Real) or not isfinite(fraction) or not 0 <= fraction <= 1:
            raise TernaryEquilibriumError("Requested role fraction must be between zero and one")
        key = self.system.inputs.roles.key_for(role)
        index = {"A": 0, "B": 1, "C": 2}[key.value]
        roots = self._roots(
            lambda t: self._composition(branch, t).as_tuple()[index] - fraction,
            lower=self._extrapolation_lower(BinodalBranch(branch)),
            upper=self._extrapolation_upper(BinodalBranch(branch)),
            coordinate_at=lambda t: _xy(self._composition(BinodalBranch(branch), t)),
        )
        if not roots:
            raise TernaryEquilibriumError("Requested role fraction does not intersect this branch")
        if len(roots) != 1:
            raise TernaryEquilibriumError("Requested role fraction has multiple branch intersections")
        return self._composition(branch, roots[0])

    def tie_line_through(self, point: TernaryComposition, query: TieLineQuery) -> ResolvedTieLine:
        matches = self.tie_lines_through(point, query)
        if not matches:
            raise TernaryEquilibriumError("No equilibrium tie line passes through the requested point")
        if len(matches) > 1:
            raise TernaryEquilibriumError("Several equilibrium tie lines pass through the requested point")
        return matches[0]

    def tie_lines_through(
        self, point: TernaryComposition, query: TieLineQuery
    ) -> tuple[ResolvedTieLine, ...]:
        """Return every paired equilibrium tie line passing through a physical point."""
        if not isinstance(point, TernaryComposition):
            raise TernaryEquilibriumError("Tie-line query must be a physical composition")
        if not isinstance(query, TieLineQuery):
            raise TernaryEquilibriumError("Tie-line query type is invalid")
        upper = min(self._extrapolation_upper(branch) for branch in BinodalBranch)
        if self._plait_closure_parameter is not None:
            upper = min(
                upper,
                self._plait_closure_parameter - max(
                    10.0 * ROOT_PARAMETER_SNAP_TOL, 10.0 * COORDINATE_TOL**0.5
                ),
            )
            while upper > 1.0:
                extract = _xy(self._composition(BinodalBranch.EXTRACT, upper))
                raffinate = _xy(self._composition(BinodalBranch.RAFFINATE, upper))
                if hypot(extract[0] - raffinate[0], extract[1] - raffinate[1]) > 10 * COORDINATE_TOL:
                    break
                upper = 1.0 + 0.8 * (upper - 1.0)
        roots = self._roots(
            lambda t: self._tie_residual(point, t),
            upper=upper,
            coordinate_at=lambda t: (
                *_xy(self._composition(BinodalBranch.EXTRACT, t)),
                *_xy(self._composition(BinodalBranch.RAFFINATE, t)),
            ),
        )
        matches = []
        for t in roots:
            extract = self._composition(BinodalBranch.EXTRACT, t)
            raffinate = self._composition(BinodalBranch.RAFFINATE, t)
            tie = TernaryLine(extract, raffinate)
            if query is TieLineQuery.SEGMENT and not point_on_segment(point, tie):
                continue
            origin = self._origin_for_parameter(t)
            matches.append(ResolvedTieLine(extract, raffinate, origin, point, t))
        return tuple(matches)

    def _tie_residual(self, point: TernaryComposition, parameter: float) -> float:
        extract = ternary_to_cartesian(self._composition(BinodalBranch.EXTRACT, parameter))
        raffinate = ternary_to_cartesian(self._composition(BinodalBranch.RAFFINATE, parameter))
        query = ternary_to_cartesian(point)
        dx, dy = raffinate.x - extract.x, raffinate.y - extract.y
        length = hypot(dx, dy)
        if length <= COORDINATE_TOL:
            raise TernaryEquilibriumError("Tie line degenerates at this equilibrium parameter")
        return (dx * (query.y - extract.y) - dy * (query.x - extract.x)) / length

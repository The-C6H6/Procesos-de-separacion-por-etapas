"""Deterministic geometric ordering and branch split for solubility data."""

from math import hypot
from typing import TypeAlias

from destilacion_playstore.core.exceptions import TernaryEquilibriumError

from .geometry import ternary_to_cartesian
from .models import (
    BinodalOrderingAudit,
    ComponentRoleMap,
    ExperimentalTieLine,
    PlaitPoint,
    PlaitPointOrigin,
    TernaryComposition,
)
from .tolerances import ORDERING_AMBIGUITY_TOL

_Point2D: TypeAlias = tuple[float, float]


def _xy(point: TernaryComposition) -> tuple[float, float]:
    converted = ternary_to_cartesian(point)
    return converted.x, converted.y


def _distance(first: tuple[float, float], second: tuple[float, float]) -> float:
    return hypot(first[0] - second[0], first[1] - second[1])


def _cross(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _intersects(a: _Point2D, b: _Point2D, c: _Point2D, d: _Point2D) -> bool:
    tolerance = ORDERING_AMBIGUITY_TOL
    orientations = (_cross(a, b, c), _cross(a, b, d), _cross(c, d, a), _cross(c, d, b))
    first, second, third, fourth = orientations
    if first * second < 0.0 and third * fourth < 0.0:
        return True

    def on_segment(point: _Point2D, start: _Point2D, end: _Point2D) -> bool:
        return (
            min(start[0], end[0]) - tolerance <= point[0] <= max(start[0], end[0]) + tolerance
            and min(start[1], end[1]) - tolerance <= point[1] <= max(start[1], end[1]) + tolerance
        )

    return any(
        abs(orientation) <= tolerance and on_segment(point, start, end)
        for orientation, point, start, end in (
            (first, c, a, b), (second, d, a, b), (third, a, c, d), (fourth, b, c, d)
        )
    )


def _path_is_simple(path: tuple[int, ...], coordinates: tuple[_Point2D, ...]) -> bool:
    segments = tuple(zip(path, path[1:]))
    for first_index, (a, b) in enumerate(segments):
        for c, d in segments[first_index + 2 :]:
            if _intersects(coordinates[a], coordinates[b], coordinates[c], coordinates[d]):
                return False
    return True


def _path_between(adjacency: list[list[int]], start: int, end: int) -> tuple[int, ...]:
    stack = [(start, -1, (start,))]
    while stack:
        node, parent, path = stack.pop()
        if node == end:
            return path
        for neighbor in adjacency[node]:
            if neighbor != parent:
                stack.append((neighbor, node, (*path, neighbor)))
    return ()


def order_solubility_points(
    points: tuple[TernaryComposition, ...],
    roles: ComponentRoleMap,
    ordered_tie_lines: tuple[ExperimentalTieLine, ...],
    plait_point: PlaitPoint | None,
) -> BinodalOrderingAudit:
    """Return a role-oriented MST path and the best supported shared branch boundary."""
    if not isinstance(points, tuple) or len(points) < 3 or any(
        not isinstance(point, TernaryComposition) for point in points
    ):
        raise TernaryEquilibriumError("At least three ternary solubility points are required")
    if not isinstance(roles, ComponentRoleMap):
        raise TernaryEquilibriumError("A valid component role map is required")
    if not isinstance(ordered_tie_lines, tuple) or any(
        not isinstance(line, ExperimentalTieLine) for line in ordered_tie_lines
    ):
        raise TernaryEquilibriumError("Experimental tie-line data is invalid")
    if plait_point is not None and not isinstance(plait_point, PlaitPoint):
        raise TernaryEquilibriumError("The plait point must be a ternary plait-point record")

    coordinates = tuple(_xy(point) for point in points)
    count = len(points)
    if any(
        _distance(coordinates[first], coordinates[second]) <= ORDERING_AMBIGUITY_TOL
        for first in range(count)
        for second in range(first + 1, count)
    ):
        raise TernaryEquilibriumError("Solubility points contain duplicate or repeated points")

    # Canonical vertex ordering makes equal-weight edge processing independent of input rows.
    canonical = tuple(sorted(range(count), key=lambda index: points[index].as_tuple()))
    canonical_rank = {index: rank for rank, index in enumerate(canonical)}
    edges = sorted(
        (
            _distance(coordinates[first], coordinates[second]),
            canonical_rank[first],
            canonical_rank[second],
            first,
            second,
        )
        for offset, first in enumerate(canonical)
        for second in canonical[offset + 1 :]
    )
    parents = list(range(count))

    def root(node: int) -> int:
        while parents[node] != node:
            parents[node] = parents[parents[node]]
            node = parents[node]
        return node

    adjacency: list[list[int]] = [[] for _ in points]
    selected: set[tuple[int, int]] = set()
    for distance, _, _, first, second in edges:
        first_root, second_root = root(first), root(second)
        if first_root == second_root:
            continue
        parents[first_root] = second_root
        adjacency[first].append(second)
        adjacency[second].append(first)
        selected.add((min(first, second), max(first, second)))
        if len(selected) == count - 1:
            break

    if any(len(neighbors) > 2 for neighbors in adjacency):
        raise TernaryEquilibriumError("Solubility-point minimum spanning tree is not a single path")
    endpoints = [index for index, neighbors in enumerate(adjacency) if len(neighbors) == 1]
    if len(endpoints) != 2:
        raise TernaryEquilibriumError("Solubility-point minimum spanning tree is not a single path")

    for distance, _, _, first, second in edges:
        edge = (min(first, second), max(first, second))
        if edge in selected:
            continue
        path = _path_between(adjacency, first, second)
        path_edges = [
            _distance(coordinates[a], coordinates[b]) for a, b in zip(path, path[1:])
        ]
        if path_edges and distance <= max(path_edges) + ORDERING_AMBIGUITY_TOL:
            raise TernaryEquilibriumError("Solubility-point ordering has materially equal alternative paths")

    path = _path_between(adjacency, *endpoints)
    if not _path_is_simple(path, coordinates):
        raise TernaryEquilibriumError("Solubility-point candidate self-intersects")

    component_slots = {"A": 0, "B": 1, "C": 2}
    solvent_slot = component_slots[roles.extraction_solvent.value]
    carrier_slot = component_slots[roles.carrier.value]
    start = points[path[0]].as_tuple()
    end = points[path[-1]].as_tuple()
    forward_is_physical = (
        start[solvent_slot] > end[solvent_slot] + ORDERING_AMBIGUITY_TOL
        and end[carrier_slot] > start[carrier_slot] + ORDERING_AMBIGUITY_TOL
    )
    reverse_is_physical = (
        end[solvent_slot] > start[solvent_slot] + ORDERING_AMBIGUITY_TOL
        and start[carrier_slot] > end[carrier_slot] + ORDERING_AMBIGUITY_TOL
    )
    if forward_is_physical == reverse_is_physical:
        raise TernaryEquilibriumError(
            "Solubility-point endpoints cannot be oriented solvent-rich to carrier-rich"
        )
    if reverse_is_physical:
        path = tuple(reversed(path))

    if plait_point is not None:
        plait_xy = _xy(plait_point.composition)
        distances = tuple(_distance(coordinates[index], plait_xy) for index in path)
        nearest = sorted(range(count), key=lambda index: distances[index])
        if (
            plait_point.origin is PlaitPointOrigin.EXPERIMENTAL
            and len(nearest) > 1
            and abs(distances[nearest[0]] - distances[nearest[1]]) <= ORDERING_AMBIGUITY_TOL
        ):
            raise TernaryEquilibriumError("Plait-point split is ambiguous between solubility samples")
        split = nearest[0]
    else:
        if not ordered_tie_lines:
            raise TernaryEquilibriumError("Tie-line endpoint data is required to estimate the plait split")
        extract_endpoints = tuple(_xy(line.extract) for line in ordered_tie_lines)
        raffinate_endpoints = tuple(_xy(line.raffinate) for line in ordered_tie_lines)
        scores = []
        for candidate in range(count):
            extract_side = path[: candidate + 1]
            raffinate_side = path[candidate:]
            score = sum(
                min(_distance(coordinates[index], endpoint) for endpoint in extract_endpoints)
                for index in extract_side
            ) + sum(
                min(_distance(coordinates[index], endpoint) for endpoint in raffinate_endpoints)
                for index in raffinate_side
            )
            scores.append(score)
        ranked = sorted(range(count), key=lambda index: scores[index])
        split = ranked[0]
        if len(ranked) > 1 and abs(scores[ranked[0]] - scores[ranked[1]]) <= ORDERING_AMBIGUITY_TOL:
            raise TernaryEquilibriumError("Tie-line endpoint families do not identify a unique plait split")

    if split < 1 or split > count - 2:
        raise TernaryEquilibriumError("Solubility data does not provide adequate branch coverage")
    ordered_points = tuple(points[index] for index in path)
    return BinodalOrderingAudit(
        original_to_ordered_indices=tuple(path),
        ordered_points=ordered_points,
        extract_branch_points=ordered_points[: split + 1],
        raffinate_branch_points=ordered_points[split:],
        split_index=split,
        direction="forward",
        source_row_indices=tuple(path),
    )

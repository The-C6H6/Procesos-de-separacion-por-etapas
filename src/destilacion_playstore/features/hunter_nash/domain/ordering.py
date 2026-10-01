"""Deterministic paired ordering for experimental tie-line observations."""

from math import hypot, isfinite
from numbers import Real

from destilacion_playstore.core.exceptions import TernaryEquilibriumError

from .geometry import ternary_to_cartesian
from .models import (
    ExperimentalTieLine,
    TernaryComposition,
    TieLineOrderingAudit,
)
from .tolerances import ORDERING_AMBIGUITY_TOL


def _coordinates(point: TernaryComposition) -> tuple[float, float]:
    cartesian = ternary_to_cartesian(point)
    return cartesian.x, cartesian.y


def _distance(first: tuple[float, float], second: tuple[float, float]) -> float:
    return hypot(first[0] - second[0], first[1] - second[1])


def _orientation(
    a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]
) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(
    point: tuple[float, float], start: tuple[float, float], end: tuple[float, float], tol: float
) -> bool:
    return (
        min(start[0], end[0]) - tol <= point[0] <= max(start[0], end[0]) + tol
        and min(start[1], end[1]) - tol <= point[1] <= max(start[1], end[1]) + tol
    )


def _segments_intersect(
    first: tuple[tuple[float, float], tuple[float, float]],
    second: tuple[tuple[float, float], tuple[float, float]],
) -> bool:
    a, b = first
    c, d = second
    tol = ORDERING_AMBIGUITY_TOL
    o1, o2 = _orientation(a, b, c), _orientation(a, b, d)
    o3, o4 = _orientation(c, d, a), _orientation(c, d, b)
    if ((o1 > tol and o2 < -tol) or (o1 < -tol and o2 > tol)) and (
        (o3 > tol and o4 < -tol) or (o3 < -tol and o4 > tol)
    ):
        return True
    return any(
        abs(orientation) <= tol and _on_segment(point, start, end, tol)
        for orientation, point, start, end in (
            (o1, c, a, b), (o2, d, a, b), (o3, a, c, d), (o4, b, c, d)
        )
    )


def _validate_crossings(lines: tuple[ExperimentalTieLine, ...]) -> None:
    extracts = [_coordinates(line.extract) for line in lines]
    raffinates = [_coordinates(line.raffinate) for line in lines]
    tie_segments = list(zip(extracts, raffinates, strict=True))
    for first in range(len(lines)):
        for second in range(first + 1, len(lines)):
            if _segments_intersect(tie_segments[first], tie_segments[second]):
                raise TernaryEquilibriumError("Experimental tie lines cross or overlap")
    for branch in (extracts, raffinates):
        segments = list(zip(branch, branch[1:]))
        for first in range(len(segments)):
            for second in range(first + 2, len(segments)):
                if _segments_intersect(segments[first], segments[second]):
                    raise TernaryEquilibriumError("An equilibrium branch self-intersects")


def _tree_path(adjacency: list[list[tuple[int, float]]], start: int, end: int):
    stack = [(start, -1, [])]
    while stack:
        node, parent, path = stack.pop()
        if node == end:
            return path + [node]
        for neighbor, weight in adjacency[node]:
            if neighbor != parent:
                stack.append((neighbor, node, path + [node]))
    return []


def order_tie_lines(
    lines: tuple[ExperimentalTieLine, ...],
    plait_point: TernaryComposition | None = None,
    *,
    ordering_tolerance: float = ORDERING_AMBIGUITY_TOL,
) -> TieLineOrderingAudit:
    """Order intact extract/raffinate pairs by their complete-graph MST path."""
    if len(lines) < 2 or any(not isinstance(line, ExperimentalTieLine) for line in lines):
        raise TernaryEquilibriumError("At least two complete experimental tie lines are required")
    if (
        isinstance(ordering_tolerance, bool)
        or not isinstance(ordering_tolerance, Real)
        or not isfinite(ordering_tolerance)
        or ordering_tolerance < 0
    ):
        raise ValueError("Ordering tolerance must be finite and nonnegative")
    if plait_point is not None and not isinstance(plait_point, TernaryComposition):
        raise TernaryEquilibriumError("The explicit plait point must be a ternary composition")

    extract_xy = [_coordinates(line.extract) for line in lines]
    raffinate_xy = [_coordinates(line.raffinate) for line in lines]
    count = len(lines)
    edges = sorted(
        (
            _distance(extract_xy[i], extract_xy[j])
            + _distance(raffinate_xy[i], raffinate_xy[j]),
            i,
            j,
        )
        for i in range(count)
        for j in range(i + 1, count)
    )
    parents = list(range(count))

    def root(node: int) -> int:
        while parents[node] != node:
            parents[node] = parents[parents[node]]
            node = parents[node]
        return node

    selected: set[tuple[int, int]] = set()
    adjacency: list[list[tuple[int, float]]] = [[] for _ in lines]
    for weight, first, second in edges:
        first_root, second_root = root(first), root(second)
        if first_root == second_root:
            continue
        parents[first_root] = second_root
        selected.add((first, second))
        adjacency[first].append((second, weight))
        adjacency[second].append((first, weight))
        if len(selected) == count - 1:
            break

    degrees = [len(neighbors) for neighbors in adjacency]
    endpoints = [index for index, degree in enumerate(degrees) if degree == 1]
    if len(endpoints) != 2 or any(degree > 2 for degree in degrees):
        raise TernaryEquilibriumError("Tie-line minimum spanning tree is not a single path")

    for weight, first, second in edges:
        edge = (first, second)
        if edge in selected:
            continue
        path = _tree_path(adjacency, first, second)
        path_weights = [
            next(w for neighbor, w in adjacency[a] if neighbor == b)
            for a, b in zip(path, path[1:])
        ]
        if path_weights and weight <= max(path_weights) + ordering_tolerance:
            raise TernaryEquilibriumError("Tie-line ordering has materially different near-equal paths")

    canonical = _tree_path(adjacency, min(endpoints), max(endpoints))
    if plait_point is not None:
        plait_xy = _coordinates(plait_point)
        proximity = [
            _distance(extract_xy[index], plait_xy)
            + _distance(raffinate_xy[index], plait_xy)
            for index in endpoints
        ]
        if proximity[0] < proximity[1]:
            canonical.reverse()
    else:
        separation = [
            _distance(extract_xy[index], raffinate_xy[index]) for index in endpoints
        ]
        if separation[0] < separation[1]:
            canonical.reverse()

    ordered = tuple(lines[index] for index in canonical)
    _validate_crossings(ordered)
    joint_distances = tuple(
        _distance(extract_xy[first], extract_xy[second])
        + _distance(raffinate_xy[first], raffinate_xy[second])
        for first, second in zip(canonical, canonical[1:])
    )
    extract_lengths = tuple(
        _distance(extract_xy[first], extract_xy[second])
        for first, second in zip(canonical, canonical[1:])
    )
    raffinate_lengths = tuple(
        _distance(raffinate_xy[first], raffinate_xy[second])
        for first, second in zip(canonical, canonical[1:])
    )

    def normalized_parameters(lengths: tuple[float, ...]) -> tuple[float, ...]:
        total = sum(lengths)
        if total == 0.0:
            raise TernaryEquilibriumError("An equilibrium branch contains duplicate points")
        cumulative = [0.0]
        for length in lengths:
            cumulative.append(cumulative[-1] + length / total)
        return tuple(cumulative)

    direction = "forward" if canonical[0] == min(endpoints) else "reverse"
    return TieLineOrderingAudit(
        original_to_ordered_indices=tuple(canonical),
        extract_parameters=normalized_parameters(extract_lengths),
        raffinate_parameters=normalized_parameters(raffinate_lengths),
        ordered_tie_lines=ordered,
        direction=direction,
        joint_distances=joint_distances,
        source_row_indices=tuple(canonical),
    )

"""Pure coordinate geometry and material-balance helpers for ternary systems."""

from dataclasses import dataclass
from math import isfinite, sqrt
from numbers import Real

from .models import TernaryComposition, TernaryLine
from .tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    COMPOSITION_TOL,
    COORDINATE_TOL,
    GEOMETRIC_RESIDUAL_TOL,
)


class TernaryGeometryError(ValueError):
    """Raised when a ternary geometric or lever-rule operation is undefined."""


@dataclass(frozen=True, slots=True)
class CartesianPoint:
    """A finite point in the Cartesian plane."""

    x: float
    y: float

    def __post_init__(self) -> None:
        if any(
            isinstance(value, bool)
            or not isinstance(value, Real)
            or not isfinite(value)
            for value in (self.x, self.y)
        ):
            raise ValueError("Cartesian coordinates must be finite numbers")


_TRIANGLE_HEIGHT = sqrt(3.0) / 2.0


def ternary_to_cartesian(value: TernaryComposition) -> CartesianPoint:
    """Map A to the top vertex, B to bottom-left, and C to bottom-right."""
    return CartesianPoint(0.5 * value.a + value.c, _TRIANGLE_HEIGHT * value.a)


def cartesian_to_ternary(point: CartesianPoint) -> TernaryComposition:
    """Map a point inside the equilateral diagram back to original A/B/C order."""
    a = point.y / _TRIANGLE_HEIGHT
    c = point.x - 0.5 * a
    b = 1.0 - a - c
    fractions = [a, b, c]
    if any(component < -COMPOSITION_TOL or component > 1.0 + COMPOSITION_TOL for component in fractions):
        raise TernaryGeometryError("Cartesian point lies outside the ternary diagram")
    fractions = [min(1.0, max(0.0, component)) for component in fractions]
    total = sum(fractions)
    if total <= 0.0:
        raise TernaryGeometryError("Cartesian point does not define a composition")
    fractions = [component / total for component in fractions]
    return TernaryComposition(*fractions)


def _vector(line: TernaryLine) -> tuple[float, float]:
    start = ternary_to_cartesian(line.start)
    end = ternary_to_cartesian(line.end)
    return end.x - start.x, end.y - start.y


def _cross(first: tuple[float, float], second: tuple[float, float]) -> float:
    return first[0] * second[1] - first[1] * second[0]


def _nondegenerate(line: TernaryLine) -> tuple[CartesianPoint, tuple[float, float]]:
    start = ternary_to_cartesian(line.start)
    direction = _vector(line)
    length = sqrt(direction[0] ** 2 + direction[1] ** 2)
    if length <= COORDINATE_TOL:
        raise TernaryGeometryError("Line endpoints must be distinct")
    return start, direction


def collinearity_residual(point: TernaryComposition, line: TernaryLine) -> float:
    """Return the shortest Cartesian distance from point to the infinite line."""
    start, direction = _nondegenerate(line)
    cartesian = ternary_to_cartesian(point)
    offset = (cartesian.x - start.x, cartesian.y - start.y)
    length = sqrt(direction[0] ** 2 + direction[1] ** 2)
    return abs(_cross(direction, offset)) / length


def line_parameter(point: TernaryComposition, line: TernaryLine) -> float:
    """Return t for start + t*(end-start), allowing points on the infinite line."""
    start, direction = _nondegenerate(line)
    cartesian = ternary_to_cartesian(point)
    offset = (cartesian.x - start.x, cartesian.y - start.y)
    length_squared = direction[0] ** 2 + direction[1] ** 2
    return (offset[0] * direction[0] + offset[1] * direction[1]) / length_squared


def point_on_segment(point: TernaryComposition, line: TernaryLine) -> bool:
    """Return whether a composition lies on the finite segment, within tolerance."""
    return (
        collinearity_residual(point, line) <= GEOMETRIC_RESIDUAL_TOL
        and -COORDINATE_TOL <= line_parameter(point, line) <= 1.0 + COORDINATE_TOL
    )


def line_intersection(first: TernaryLine, second: TernaryLine) -> TernaryComposition:
    """Intersect infinite lines and return their ternary composition."""
    first_start, first_direction = _nondegenerate(first)
    second_start, second_direction = _nondegenerate(second)
    denominator = _cross(first_direction, second_direction)
    first_length = sqrt(first_direction[0] ** 2 + first_direction[1] ** 2)
    second_length = sqrt(second_direction[0] ** 2 + second_direction[1] ** 2)
    if abs(denominator) <= GEOMETRIC_RESIDUAL_TOL * first_length * second_length:
        raise TernaryGeometryError("Lines are parallel or coincident within tolerance")
    offset = (second_start.x - first_start.x, second_start.y - first_start.y)
    parameter = _cross(offset, second_direction) / denominator
    point = CartesianPoint(
        first_start.x + parameter * first_direction[0],
        first_start.y + parameter * first_direction[1],
    )
    return cartesian_to_ternary(point)


def lever_rule_flows(
    total_flow_kg_h: float,
    mixture: TernaryComposition,
    extract: TernaryComposition,
    raffinate: TernaryComposition,
) -> tuple[float, float]:
    """Split total flow along the extract-to-raffinate segment and verify balances."""
    if (
        isinstance(total_flow_kg_h, bool)
        or not isinstance(total_flow_kg_h, Real)
        or not isfinite(total_flow_kg_h)
        or total_flow_kg_h <= 0.0
    ):
        raise TernaryGeometryError("Total flow must be a finite positive value")
    line = TernaryLine(extract, raffinate)
    if collinearity_residual(mixture, line) > GEOMETRIC_RESIDUAL_TOL:
        raise TernaryGeometryError("Mixture does not lie on the phase line")
    raffinate_fraction = line_parameter(mixture, line)
    if not -COORDINATE_TOL <= raffinate_fraction <= 1.0 + COORDINATE_TOL:
        raise TernaryGeometryError("Mixture lies outside the extract-raffinate segment")
    raffinate_fraction = min(1.0, max(0.0, raffinate_fraction))
    extract_flow = float(total_flow_kg_h) * (1.0 - raffinate_fraction)
    raffinate_flow = float(total_flow_kg_h) * raffinate_fraction

    tolerance = max(BALANCE_ABS_TOL_KG_H, BALANCE_REL_TOL * float(total_flow_kg_h))
    global_residual = abs(total_flow_kg_h - extract_flow - raffinate_flow)
    component_residuals = tuple(
        total_flow_kg_h * mixture_fraction
        - extract_flow * extract_fraction
        - raffinate_flow * raffinate_fraction_component
        for mixture_fraction, extract_fraction, raffinate_fraction_component in zip(
            mixture.as_tuple(), extract.as_tuple(), raffinate.as_tuple(), strict=True
        )
    )
    if global_residual > tolerance or any(abs(residual) > tolerance for residual in component_residuals):
        raise TernaryGeometryError("Lever-rule flows do not satisfy material balances")
    return extract_flow, raffinate_flow

"""Exact local polynomial spans for Cartesian equilibrium curves."""

from dataclasses import dataclass
from math import isfinite
from numbers import Real

import numpy as np
from numpy.polynomial import Polynomial
from scipy.optimize import brentq

from .geometry import ternary_to_cartesian
from .models import CartesianPoint, TernaryComposition, TieLineOrigin


@dataclass(frozen=True, slots=True)
class CartesianPolynomialSpan:
    """A Cartesian polynomial parameterized on a finite closed interval."""

    lower: float
    upper: float
    x_coefficients: tuple[float, ...]
    y_coefficients: tuple[float, ...]
    origin: TieLineOrigin

    def __post_init__(self) -> None:
        if (
            isinstance(self.lower, bool)
            or isinstance(self.upper, bool)
            or not isinstance(self.lower, Real)
            or not isinstance(self.upper, Real)
            or not isfinite(self.lower)
            or not isfinite(self.upper)
            or self.upper <= self.lower
        ):
            raise ValueError("Span bounds must be finite and increasing")
        for name in ("x_coefficients", "y_coefficients"):
            raw_values = tuple(getattr(self, name))
            if any(
                isinstance(value, bool) or not isinstance(value, Real)
                for value in raw_values
            ):
                raise ValueError("Polynomial coefficients must be finite numbers")
            values = tuple(float(value) for value in raw_values)
            if not values or not all(isfinite(value) for value in values):
                raise ValueError("Polynomial coefficients must be finite and nonempty")
            object.__setattr__(self, name, values)
        if not isinstance(self.origin, TieLineOrigin):
            raise ValueError("Span origin must be a TieLineOrigin")

    def evaluate(self, parameter: float) -> CartesianPoint:
        if isinstance(parameter, bool) or not isinstance(parameter, Real) or not isfinite(parameter):
            raise ValueError("Evaluation parameter must be finite")
        if parameter < self.lower or parameter > self.upper:
            raise ValueError("Evaluation parameter must be within span bounds")
        z = (float(parameter) - self.lower) / (self.upper - self.lower)
        x = float(Polynomial(self.x_coefficients)(z))
        y = float(Polynomial(self.y_coefficients)(z))
        return CartesianPoint(x, y)


def compose_local_polynomials(
    outer_coefficients: tuple[float, ...], inner_coefficients: tuple[float, ...]
) -> tuple[float, ...]:
    """Compose ascending-power polynomials while retaining their local origins."""
    result = Polynomial(tuple(outer_coefficients))(Polynomial(tuple(inner_coefficients)))
    return tuple(float(value) for value in result.coef)


def polynomial_preimages(
    coefficients: tuple[float, ...], value: float, lower: float, upper: float
) -> tuple[float, ...]:
    """Isolate real cubic roots of p(z)=value on a closed interval."""
    if (
        any(isinstance(item, bool) or not isinstance(item, Real) for item in (value, lower, upper))
        or not all(isfinite(item) for item in (value, lower, upper))
        or upper < lower
    ):
        raise ValueError("Preimage interval and target must be finite and ordered")
    raw_coefficients = tuple(coefficients)
    if any(
        isinstance(coefficient, bool)
        or not isinstance(coefficient, Real)
        or not isfinite(coefficient)
        for coefficient in raw_coefficients
    ):
        raise ValueError("Polynomial coefficients must be finite numbers")
    polynomial = Polynomial(raw_coefficients) - value
    degree = polynomial.degree()
    if degree < 1:
        return ()
    if degree > 3:
        raise ValueError("Preimage isolation supports polynomials of degree at most three")
    if lower == upper:
        return (float(lower),) if polynomial(float(lower)) == 0.0 else ()

    critical_points = []
    if degree > 1:
        for candidate in polynomial.deriv().roots():
            real = float(candidate.real)
            imaginary_tolerance = 64.0 * np.finfo(float).eps * max(1.0, abs(real))
            if abs(float(candidate.imag)) <= imaginary_tolerance and lower < real < upper:
                critical_points.append(real)
    critical_points = sorted(set(critical_points))

    def evaluation_error_bound(point: float) -> float:
        magnitude = sum(
            abs(float(coefficient)) * abs(point) ** power
            for power, coefficient in enumerate(polynomial.coef)
        )
        return 2.0 * np.finfo(float).eps * magnitude

    # A critical value inside its coefficient-evaluation roundoff is treated as
    # a repeated root; adjacent monotone intervals are then not allowed to
    # report additional roots beside that uncertain stationary point.
    repeated_points = {
        point
        for point in critical_points
        if abs(float(polynomial(point))) <= evaluation_error_bound(point)
    }
    roots = [float(lower)] if polynomial(float(lower)) == 0.0 else []
    roots.extend(point for point in critical_points if point in repeated_points)
    if polynomial(float(upper)) == 0.0:
        roots.append(float(upper))

    partitions = (float(lower), *critical_points, float(upper))
    for left, right in zip(partitions, partitions[1:]):
        if left in repeated_points or right in repeated_points:
            continue
        left_value = float(polynomial(left))
        right_value = float(polynomial(right))
        if (left_value < 0.0 < right_value) or (right_value < 0.0 < left_value):
            roots.append(
                float(
                    brentq(
                        polynomial,
                        left,
                        right,
                        xtol=np.finfo(float).eps,
                        rtol=4.0 * np.finfo(float).eps,
                    )
                )
            )

    ordered = sorted(roots)
    return tuple(root for index, root in enumerate(ordered) if index == 0 or root != ordered[index - 1])


def _piece_coefficients(interpolator, point: float) -> tuple[float, float, float, float, float]:
    index = int(interpolator.x.searchsorted(point, side="right") - 1)
    index = min(max(index, 0), len(interpolator.x) - 2)
    return tuple(float(value) for value in interpolator.c[:, index]) + (float(interpolator.x[index]),)


def _outer_local_coefficients(interpolator, point: float) -> tuple[tuple[float, ...], float]:
    c0, c1, c2, c3, origin = _piece_coefficients(interpolator, point)
    return (c3, c2, c1, c0), origin


def _poly_in_z(interpolator, lower: float, upper: float, probe: float) -> Polynomial:
    c0, c1, c2, c3, origin = _piece_coefficients(interpolator, probe)
    width = upper - lower
    u = Polynomial((lower - origin, width))
    return Polynomial((c3, c2, c1, c0))(u)


def _preimage_breaks(mapping, lower: float, upper: float, knot_values: tuple[float, ...]) -> tuple[float, ...]:
    cuts = {lower, upper}
    cuts.update(float(value) for value in mapping.x if lower < value < upper)
    mapping_cuts = sorted(cuts)
    for start, end in zip(mapping_cuts, mapping_cuts[1:]):
        if end <= start:
            continue
        q = _poly_in_z(mapping, start, end, (start + end) / 2.0)
        for knot in knot_values:
            for z in polynomial_preimages(tuple(q.coef), knot, 0.0, 1.0):
                t = start + z * (end - start)
                if start < t < end:
                    cuts.add(t)
    return tuple(sorted(cuts))


def _cartesian_coefficients(first: Polynomial, second: Polynomial) -> tuple[tuple[float, ...], tuple[float, ...]]:
    basis = tuple(
        ternary_to_cartesian(TernaryComposition(*fractions))
        for fractions in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    )
    component_c = Polynomial((1.0,)) - first - second
    x = basis[0].x * first + basis[1].x * second + basis[2].x * component_c
    y = basis[0].y * first + basis[1].y * second + basis[2].y * component_c
    return tuple(float(v) for v in x.coef), tuple(float(v) for v in y.coef)

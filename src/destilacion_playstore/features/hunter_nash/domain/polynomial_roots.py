"""Certified isolation of roots of represented finite-precision polynomials."""

from dataclasses import dataclass
from math import isfinite, nextafter
from numbers import Real

from destilacion_playstore.core.exceptions import ConvergenceError

from .tolerances import ROOT_PARAMETER_WIDTH_TOL


@dataclass(frozen=True, slots=True)
class PolynomialRootInterval:
    """A float enclosure and estimate for one real root in the unit interval."""

    lower: float
    upper: float
    estimate: float
    multiplicity: int

    def __post_init__(self) -> None:
        values = (self.lower, self.upper, self.estimate)
        if any(isinstance(value, bool) or not isinstance(value, Real) for value in values):
            raise ValueError("Root interval values must be finite real numbers")
        if not all(isfinite(value) for value in values):
            raise ValueError("Root interval values must be finite")
        if not 0.0 <= self.lower <= self.estimate <= self.upper <= 1.0:
            raise ValueError("Root interval must enclose its estimate inside [0, 1]")
        if isinstance(self.multiplicity, bool) or not isinstance(self.multiplicity, int) or self.multiplicity < 1:
            raise ValueError("Root multiplicity must be a positive integer")


@dataclass(frozen=True, slots=True)
class PolynomialRootIsolation:
    """All isolated unit-interval roots, or the zero polynomial continuum flag."""

    intervals: tuple[PolynomialRootInterval, ...]
    identically_zero: bool

    def __post_init__(self) -> None:
        if not isinstance(self.intervals, tuple) or any(
            not isinstance(item, PolynomialRootInterval) for item in self.intervals
        ):
            raise ValueError("Root intervals must be a tuple of PolynomialRootInterval")
        if not isinstance(self.identically_zero, bool):
            raise ValueError("Identically-zero flag must be boolean")
        if self.identically_zero and self.intervals:
            raise ValueError("An identically-zero polynomial has no discrete root intervals")


def isolate_unit_polynomial_roots(
    coefficients: tuple[float, ...], *, width_tolerance: float = ROOT_PARAMETER_WIDTH_TOL
) -> PolynomialRootIsolation:
    """Isolate represented-polynomial roots in [0, 1] using exact rational arithmetic.

    Each input float is interpreted as its exact binary rational value. The
    result certifies that represented polynomial, not an intended decimal fit;
    coefficient roundoff can split or remove an intended repeated root. This
    differs from the cubic partition helper, which treats near-zero critical
    values according to a floating-point roundoff policy.
    """
    raw = tuple(coefficients)
    if not raw or any(isinstance(v, bool) or not isinstance(v, Real) or not isfinite(v) for v in raw):
        raise ValueError("Polynomial coefficients must be finite nonempty real numbers")
    if (
        isinstance(width_tolerance, bool)
        or not isinstance(width_tolerance, Real)
        or not isfinite(width_tolerance)
        or width_tolerance <= 0
    ):
        raise ValueError("Width tolerance must be finite and positive")
    values = tuple(float(v) for v in raw)
    if not all(isfinite(value) for value in values):
        raise ValueError("Polynomial coefficients must be finite nonempty real numbers")
    while len(values) > 1 and values[-1] == 0.0:
        values = values[:-1]
    if all(value == 0.0 for value in values):
        return PolynomialRootIsolation((), True)
    if len(values) == 1:
        return PolynomialRootIsolation((), False)

    # Keep SymPy out of module import paths used by UI and ordinary calculations.
    import sympy as sp

    from scipy.optimize import brentq

    try:
        x = sp.Symbol("x")
        rational_coefficients = tuple(sp.Rational(value) for value in values)
        polynomial = sp.Poly.from_list(list(reversed(rational_coefficients)), gens=x, domain=sp.QQ)
        tolerance = sp.Rational(float(width_tolerance))
        isolation_epsilon = tolerance / 8
        isolated = polynomial.intervals(
            eps=isolation_epsilon, inf=sp.Rational(0), sup=sp.Rational(1)
        )
        records = []
        for (left, right), multiplicity in isolated:
            records.append([left, right, int(multiplicity)])

        def float_bounds(left, right):
            if left == right:
                nearest = float(left)
                represented = sp.Rational(nearest)
                if represented == left:
                    return nearest, nearest
                if represented < left:
                    return max(0.0, nearest), min(1.0, nextafter(nearest, float("inf")))
                return max(0.0, nextafter(nearest, float("-inf"))), min(1.0, nearest)
            lo = float(left)
            hi = float(right)
            if sp.Rational(lo) > left:
                lo = nextafter(lo, float("-inf"))
            if sp.Rational(hi) < right:
                hi = nextafter(hi, float("inf"))
            return max(0.0, lo), min(1.0, hi)

        square_free_polynomial = polynomial.sqf_part()
        refinement_epsilon = isolation_epsilon / 16
        for _ in range(32):
            bounds = [float_bounds(left, right) for left, right, _ in records]
            needs_refinement = {
                index
                for index, (lo, hi) in enumerate(bounds)
                if hi - lo > width_tolerance
            }
            for index in range(1, len(bounds)):
                if bounds[index][0] <= bounds[index - 1][1]:
                    needs_refinement.update((index - 1, index))
            if not needs_refinement:
                break
            refinable = [index for index in needs_refinement if records[index][0] != records[index][1]]
            if not refinable:
                raise ConvergenceError("Root enclosures cannot meet width or separation at float resolution")
            for index in refinable:
                left, right, multiplicity = records[index]
                refined = square_free_polynomial.refine_root(
                    left, right, eps=refinement_epsilon, check_sqf=True
                )
                records[index] = [refined[0], refined[1], multiplicity]
            refinement_epsilon /= 16
        else:
            raise ConvergenceError("Rational root interval refinement did not converge")

        bounds = [float_bounds(left, right) for left, right, _ in records]
        if any(hi - lo > width_tolerance for lo, hi in bounds) or any(
            bounds[index][0] <= bounds[index - 1][1] for index in range(1, len(bounds))
        ):
            raise ConvergenceError("Root enclosures cannot meet width or separation at float resolution")
        records = [
            [left, right, lo, hi, multiplicity]
            for (left, right, multiplicity), (lo, hi) in zip(records, bounds)
        ]

        def evaluate_exact(parameter: float):
            point = sp.Rational(float(parameter))
            return sum(coefficient * point**power for power, coefficient in enumerate(rational_coefficients))

        result = []
        for index, (left, right, lo, hi, multiplicity) in enumerate(records):
            if left == right:
                estimate = float(left)
                if not lo <= estimate <= hi:
                    estimate = lo + (hi - lo) / 2.0
            else:
                f_lo = evaluate_exact(lo)
                f_hi = evaluate_exact(hi)
                if multiplicity % 2 == 1 and f_lo * f_hi < 0:
                    try:
                        estimate = float(brentq(
                            lambda point: float(evaluate_exact(point)), lo, hi,
                            xtol=5e-324, rtol=4 * 2.220446049250313e-16,
                        ))
                    except RuntimeError as error:
                        raise ConvergenceError("Brent root refinement failed") from error
                else:
                    estimate = lo + (hi - lo) / 2.0
            if index and lo <= result[-1].upper:
                raise ConvergenceError("Distinct root enclosures are not separable at float resolution")
            result.append(PolynomialRootInterval(lo, hi, estimate, multiplicity))
        return PolynomialRootIsolation(tuple(result), False)
    except ConvergenceError:
        raise
    except (
        ArithmeticError,
        NotImplementedError,
        sp.polys.polyerrors.BasePolynomialError,
    ) as error:
        raise ConvergenceError("Exact rational root isolation failed") from error

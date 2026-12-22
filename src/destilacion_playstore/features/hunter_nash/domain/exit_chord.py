"""Exit-chord algebra and event isolation for represented polynomial spans.

Root isolation certifies the represented float-coefficient polynomials only;
it does not certify an unrounded source curve or physical applicability.
"""

from dataclasses import dataclass
from math import isfinite
from numbers import Real
from typing import Sequence

from numpy.polynomial import Polynomial

from .models import CartesianPoint
from .polynomial_geometry import CartesianPolynomialSpan
from .polynomial_roots import PolynomialRootIsolation, isolate_unit_polynomial_roots
from .tolerances import ROOT_PARAMETER_WIDTH_TOL


def _finite_coefficients(values: tuple[float, ...], name: str) -> tuple[float, ...]:
    raw = tuple(values)
    if not raw or any(
        isinstance(value, bool)
        or not isinstance(value, Real)
        or not isfinite(value)
        for value in raw
    ):
        raise ValueError(f"{name} must be a finite nonempty tuple")
    converted = tuple(float(value) for value in raw)
    if not all(isfinite(value) for value in converted):
        raise ValueError(f"{name} must be finite")
    return converted


@dataclass(frozen=True, slots=True)
class ExitChordSpan:
    """Exit-chord event polynomials over one source curve's local unit span."""

    extract: CartesianPolynomialSpan
    numerator_coefficients: tuple[float, ...]
    denominator_coefficients: tuple[float, ...]
    stationary_coefficients: tuple[float, ...]
    infinite_solvent_coefficients: tuple[float, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.extract, CartesianPolynomialSpan):
            raise ValueError("Exit chord source must be a CartesianPolynomialSpan")
        for name in (
            "numerator_coefficients",
            "denominator_coefficients",
            "stationary_coefficients",
            "infinite_solvent_coefficients",
        ):
            object.__setattr__(self, name, _finite_coefficients(getattr(self, name), name))
        width = self.extract.upper - self.extract.lower
        if not isfinite(width) or width <= 0:
            raise ValueError("Exit chord source span must have a finite positive width")


@dataclass(frozen=True, slots=True)
class ExitChordRootIsolation:
    """Independent event isolations with their originating local span."""

    span: ExitChordSpan
    stationary: PolynomialRootIsolation
    mixture_pole: PolynomialRootIsolation
    zero_solvent: PolynomialRootIsolation
    infinite_solvent: PolynomialRootIsolation

    def __post_init__(self) -> None:
        if not isinstance(self.span, ExitChordSpan):
            raise ValueError("Exit chord root provenance must be an ExitChordSpan")
        if any(
            not isinstance(getattr(self, name), PolynomialRootIsolation)
            for name in ("stationary", "mixture_pole", "zero_solvent", "infinite_solvent")
        ):
            raise ValueError("Exit chord events must use PolynomialRootIsolation records")


def _cross(first: CartesianPoint, second: CartesianPoint) -> float:
    return first.x * second.y - first.y * second.x


def _linear_combination(
    x_coefficients: tuple[float, ...],
    y_coefficients: tuple[float, ...],
    x_factor: float,
    y_factor: float,
    constant: float,
) -> Polynomial:
    return Polynomial(x_coefficients) * x_factor + Polynomial(y_coefficients) * y_factor + constant


def _as_finite_tuple(polynomial: Polynomial, name: str) -> tuple[float, ...]:
    values = tuple(float(value) for value in polynomial.coef)
    if not values or not all(isfinite(value) for value in values):
        raise ValueError(f"{name} polynomial coefficients must remain finite")
    return values


def build_exit_chord_spans(
    extract_spans: Sequence[CartesianPolynomialSpan],
    *,
    feed: CartesianPoint,
    solvent: CartesianPoint,
    target_raffinate: CartesianPoint,
) -> tuple[ExitChordSpan, ...]:
    """Construct affine chord terms and their stationary/boundary polynomials.

    Inputs and outputs retain each source span's own local parameter and origin.
    No source curve is sampled or reconstructed.
    """
    if not isinstance(feed, CartesianPoint) or not isinstance(solvent, CartesianPoint) or not isinstance(target_raffinate, CartesianPoint):
        raise ValueError("Feed, solvent, and target raffinate must be CartesianPoint values")
    try:
        sources = tuple(extract_spans)
    except TypeError as error:
        raise ValueError("Extract spans must be a nonempty sequence") from error
    if not sources or any(not isinstance(source, CartesianPolynomialSpan) for source in sources):
        raise ValueError("Extract spans must be a nonempty sequence of CartesianPolynomialSpan values")
    for previous, current in zip(sources, sources[1:]):
        if current.lower != previous.upper:
            raise ValueError("Extract spans must be ordered, contiguous, and nonoverlapping")

    result: list[ExitChordSpan] = []
    for source in sources:
        # cross(C-F, T-C) simplifies to cross(C,T)-cross(F,T)+cross(F,C),
        # which is affine in C and avoids an artificial product of curve terms.
        numerator = _linear_combination(
            source.x_coefficients,
            source.y_coefficients,
            target_raffinate.y - feed.y,
            feed.x - target_raffinate.x,
            -_cross(feed, target_raffinate),
        )
        solvent_minus_feed = CartesianPoint(solvent.x - feed.x, solvent.y - feed.y)
        denominator = _linear_combination(
            source.x_coefficients,
            source.y_coefficients,
            solvent_minus_feed.y,
            -solvent_minus_feed.x,
            _cross(solvent_minus_feed, target_raffinate),
        )
        stationary = numerator.deriv() * denominator - numerator * denominator.deriv()
        infinite_solvent = denominator - numerator
        result.append(ExitChordSpan(
            source,
            _as_finite_tuple(numerator, "Numerator"),
            _as_finite_tuple(denominator, "Denominator"),
            _as_finite_tuple(stationary, "Stationary"),
            _as_finite_tuple(infinite_solvent, "Infinite-solvent"),
        ))
    return tuple(result)


def isolate_exit_chord_events(
    spans: Sequence[ExitChordSpan],
) -> tuple[ExitChordRootIsolation, ...]:
    """Isolate all four event types separately in each local source span."""
    try:
        source_spans = tuple(spans)
    except TypeError as error:
        raise ValueError("Exit chord spans must be a nonempty sequence") from error
    if not source_spans or any(not isinstance(span, ExitChordSpan) for span in source_spans):
        raise ValueError("Exit chord spans must be a nonempty sequence of ExitChordSpan values")

    result = []
    for span in source_spans:
        tolerance = min(
            1.0,
            ROOT_PARAMETER_WIDTH_TOL / (span.extract.upper - span.extract.lower),
        )
        result.append(ExitChordRootIsolation(
            span=span,
            stationary=isolate_unit_polynomial_roots(span.stationary_coefficients, width_tolerance=tolerance),
            mixture_pole=isolate_unit_polynomial_roots(span.denominator_coefficients, width_tolerance=tolerance),
            zero_solvent=isolate_unit_polynomial_roots(span.numerator_coefficients, width_tolerance=tolerance),
            infinite_solvent=isolate_unit_polynomial_roots(span.infinite_solvent_coefficients, width_tolerance=tolerance),
        ))
    return tuple(result)

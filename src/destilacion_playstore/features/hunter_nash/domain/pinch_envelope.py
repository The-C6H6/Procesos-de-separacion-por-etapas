"""Paired polynomial algebra for local Hunter-Nash pinch envelopes."""

from dataclasses import dataclass
from math import isfinite
from numbers import Real

from numpy.polynomial import Polynomial

from destilacion_playstore.core.exceptions import TernaryGeometryError

from .equilibrium import TernaryEquilibriumModel
from .geometry import ternary_to_cartesian
from .models import BinodalBranch, CartesianPoint, TernaryComposition
from .polynomial_geometry import CartesianPolynomialSpan, compose_local_polynomials
from .polynomial_roots import PolynomialRootIsolation, isolate_unit_polynomial_roots
from .tolerances import ROOT_PARAMETER_WIDTH_TOL


@dataclass(frozen=True, slots=True)
class PinchEnvelopeSpan:
    """Local numerator, denominator, and stationary algebra for one paired span."""

    lower: float
    upper: float
    numerator_coefficients: tuple[float, ...]
    denominator_coefficients: tuple[float, ...]
    stationary_coefficients: tuple[float, ...]
    extract: CartesianPolynomialSpan
    raffinate: CartesianPolynomialSpan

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
        for name in (
            "numerator_coefficients",
            "denominator_coefficients",
            "stationary_coefficients",
        ):
            raw = tuple(getattr(self, name))
            if not raw or any(
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not isfinite(value)
                for value in raw
            ):
                raise ValueError("Envelope coefficients must be finite nonempty tuples")
            object.__setattr__(self, name, tuple(float(value) for value in raw))
        if not isinstance(self.extract, CartesianPolynomialSpan) or not isinstance(
            self.raffinate, CartesianPolynomialSpan
        ):
            raise ValueError("Envelope branches must be Cartesian polynomial spans")
        if (
            self.extract.lower != self.lower
            or self.extract.upper != self.upper
            or self.raffinate.lower != self.lower
            or self.raffinate.upper != self.upper
        ):
            raise ValueError("Paired branch spans must share envelope bounds")


@dataclass(frozen=True, slots=True)
class PinchEnvelopeRootIsolation:
    """Root events retained with the local envelope span that produced them."""

    span: PinchEnvelopeSpan
    stationary: PolynomialRootIsolation
    denominator: PolynomialRootIsolation


def _point(value: CartesianPoint | TernaryComposition) -> CartesianPoint:
    """Convert compositions to diagram coordinates; Cartesian inputs are used as-is."""
    if isinstance(value, TernaryComposition):
        return ternary_to_cartesian(value)
    if isinstance(value, CartesianPoint):
        return value
    raise TernaryGeometryError("Solvent and target raffinate must be physical points")


def _rebase(span: CartesianPolynomialSpan, lower: float, upper: float) -> CartesianPolynomialSpan:
    old_width = span.upper - span.lower
    new_width = upper - lower
    old_at_new_origin = (lower - span.lower) / old_width
    old_per_new = new_width / old_width
    inner = (old_at_new_origin, old_per_new)
    return CartesianPolynomialSpan(
        lower,
        upper,
        compose_local_polynomials(span.x_coefficients, inner),
        compose_local_polynomials(span.y_coefficients, inner),
        span.origin,
    )


def build_pinch_envelope_spans(
    model: TernaryEquilibriumModel,
    solvent: CartesianPoint | TernaryComposition,
    target_raffinate: CartesianPoint | TernaryComposition,
) -> tuple[PinchEnvelopeSpan, ...]:
    """Build exact local pinch algebra on the shared validated branch domain.

    H identifies stationary operating points on a regular branch of N/D. It
    does not find every stationary solvent requirement. Poles, extract-branch
    tangencies, boundary events, positive flows, and reachability need separate
    analysis; no division by D or physical minimum selection occurs here.
    CartesianPoint inputs are interpreted directly in the same diagram frame as
    the model's branch spans; ternary inputs are converted to that frame.
    """
    if not callable(getattr(model, "cartesian_polynomial_spans", None)):
        raise TernaryGeometryError("A ternary model with polynomial branch spans is required")
    s = _point(solvent)
    rn = _point(target_raffinate)
    extract_spans = tuple(model.cartesian_polynomial_spans(BinodalBranch.EXTRACT))
    raffinate_spans = tuple(model.cartesian_polynomial_spans(BinodalBranch.RAFFINATE))
    if not extract_spans or not raffinate_spans:
        raise TernaryGeometryError("Equilibrium branches have no shared domain")

    lower = max(extract_spans[0].lower, raffinate_spans[0].lower)
    upper = min(extract_spans[-1].upper, raffinate_spans[-1].upper)
    if upper <= lower:
        raise TernaryGeometryError("Equilibrium branches have no shared domain")

    cuts = {lower, upper}
    cuts.update(span.lower for span in (*extract_spans, *raffinate_spans) if lower < span.lower < upper)
    cuts.update(span.upper for span in (*extract_spans, *raffinate_spans) if lower < span.upper < upper)
    ordered = sorted(cuts)
    result = []
    v = (rn.x - s.x, rn.y - s.y)
    for left, right in zip(ordered, ordered[1:]):
        if right <= left:
            continue
        extract_source = next(
            (span for span in extract_spans if span.lower <= left and right <= span.upper),
            None,
        )
        raffinate_source = next(
            (span for span in raffinate_spans if span.lower <= left and right <= span.upper),
            None,
        )
        if extract_source is None or raffinate_source is None:
            raise TernaryGeometryError("Equilibrium branch spans do not cover their shared domain")
        extract = _rebase(extract_source, left, right)
        raffinate = _rebase(raffinate_source, left, right)
        ex = Polynomial(extract.x_coefficients)
        ey = Polynomial(extract.y_coefficients)
        rx = Polynomial(raffinate.x_coefficients)
        ry = Polynomial(raffinate.y_coefficients)
        wx, wy = rx - ex, ry - ey
        # Include the polynomial variation of E-S in cross(E-S, R-E).
        n = (ex - s.x) * wy - (ey - s.y) * wx
        d = v[0] * wy - v[1] * wx
        h = n.deriv() * d - n * d.deriv()
        result.append(PinchEnvelopeSpan(
            left,
            right,
            tuple(float(value) for value in n.coef),
            tuple(float(value) for value in d.coef),
            tuple(float(value) for value in h.coef),
            extract,
            raffinate,
        ))
    if not result:
        raise TernaryGeometryError("Equilibrium branches have no shared domain")
    return tuple(result)


def isolate_pinch_envelope_roots(
    spans: tuple[PinchEnvelopeSpan, ...],
) -> tuple[PinchEnvelopeRootIsolation, ...]:
    """Isolate H and D roots independently on each envelope span's local unit domain."""
    result = []
    for span in tuple(spans):
        if not isinstance(span, PinchEnvelopeSpan):
            raise ValueError("Envelope roots require PinchEnvelopeSpan values")
        local_width_tolerance = min(
            1.0, ROOT_PARAMETER_WIDTH_TOL / (span.upper - span.lower)
        )
        result.append(PinchEnvelopeRootIsolation(
            span=span,
            stationary=isolate_unit_polynomial_roots(
                span.stationary_coefficients, width_tolerance=local_width_tolerance
            ),
            denominator=isolate_unit_polynomial_roots(
                span.denominator_coefficients, width_tolerance=local_width_tolerance
            ),
        ))
    return tuple(result)

import math
import subprocess
import sys
from fractions import Fraction

import pytest
from numpy.polynomial import Polynomial

from destilacion_playstore.core.exceptions import ConvergenceError
from destilacion_playstore.features.hunter_nash.domain.polynomial_roots import (
    PolynomialRootInterval,
    PolynomialRootIsolation,
    isolate_unit_polynomial_roots,
)


def test_distinguishes_zero_polynomial_from_nonzero_constant():
    assert isolate_unit_polynomial_roots((0.0, 0.0)).identically_zero
    result = isolate_unit_polynomial_roots((2.0,))
    assert not result.identically_zero and result.intervals == ()


def test_isolates_endpoint_roots_and_three_separated_simple_roots():
    result = isolate_unit_polynomial_roots((0.0, 1.0))
    assert len(result.intervals) == 1
    assert result.intervals[0].estimate == 0.0
    assert isolate_unit_polynomial_roots((-1.0, 1.0)).intervals[0].estimate == 1.0
    roots = isolate_unit_polynomial_roots((0.0, -0.25, 1.0))
    assert [item.estimate for item in roots.intervals] == pytest.approx((0.0, 0.25))
    three = isolate_unit_polynomial_roots((-0.08, 0.66, -1.5, 1.0))
    assert len(three.intervals) == 3


def test_preserves_even_and_triple_root_multiplicity():
    even = isolate_unit_polynomial_roots((0.0625, -0.5, 1.0))
    assert len(even.intervals) == 1
    assert even.intervals[0].estimate == pytest.approx(0.25)
    assert even.intervals[0].multiplicity == 2
    triple = isolate_unit_polynomial_roots((-0.125, 0.75, -1.5, 1.0))
    assert len(triple.intervals) == 1
    assert triple.intervals[0].multiplicity == 3


def test_intervals_are_bounded_sorted_and_models_frozen():
    result = isolate_unit_polynomial_roots((0.0, -0.25, 1.0))
    assert isinstance(result, PolynomialRootIsolation)
    assert all(isinstance(root, PolynomialRootInterval) for root in result.intervals)
    for root in result.intervals:
        assert 0 <= root.lower <= root.estimate <= root.upper <= 1
        assert root.upper - root.lower <= 1e-8
    with pytest.raises((AttributeError, TypeError)):
        result.identically_zero = True
    with pytest.raises(ValueError, match="finite"):
        PolynomialRootInterval(False, 0.5, 0.25, 1)


def test_non_float_rational_point_uses_smallest_float_enclosure():
    root = isolate_unit_polynomial_roots((-1.0, 3.0)).intervals[0]
    assert Fraction.from_float(root.lower) <= Fraction(1, 3) <= Fraction.from_float(root.upper)
    assert root.upper == math.nextafter(root.lower, math.inf)


def test_refines_rational_intervals_before_reporting_float_overlap(monkeypatch):
    import sympy as sp

    lower_right = sp.Rational(1, 2) + sp.Rational(1, 2**55)
    upper_left = sp.Rational(1, 2) + sp.Rational(1, 2**54)
    coarse_intervals = [
        ((sp.Rational(1, 8), lower_right), 1),
        ((upper_left, sp.Rational(7, 8)), 1),
    ]
    monkeypatch.setattr(sp.Poly, "intervals", lambda self, **kwargs: coarse_intervals)
    roots = isolate_unit_polynomial_roots((0.1875, -1.0, 1.0))
    assert [root.estimate for root in roots.intervals] == pytest.approx((0.25, 0.75))
    assert roots.intervals[0].upper < roots.intervals[1].lower


def test_brentq_nonconvergence_is_translated_with_original_cause(monkeypatch):
    import scipy.optimize

    def fail_refinement(*args, **kwargs):
        raise RuntimeError("root refinement did not converge")

    monkeypatch.setattr(scipy.optimize, "brentq", fail_refinement)
    with pytest.raises(ConvergenceError, match="Brent root refinement failed") as caught:
        isolate_unit_polynomial_roots((-0.5, 0.0, 1.0))
    assert isinstance(caught.value.__cause__, RuntimeError)
    assert str(caught.value.__cause__) == "root refinement did not converge"


@pytest.mark.parametrize("coefficients", [(), (math.inf,), (math.nan,), (True, 1.0)])
def test_rejects_invalid_coefficients(coefficients):
    with pytest.raises(ValueError):
        isolate_unit_polynomial_roots(coefficients)


def test_sympy_is_not_imported_when_module_is_imported():
    code = (
        "import sys; import destilacion_playstore.features.hunter_nash.domain.polynomial_roots; "
        "assert 'sympy' not in sys.modules"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


def test_finds_close_and_near_endpoint_roots_without_inventing_midpoints():
    roots = (2.0**-30, 0.25, 0.25001, 1.0 - 2.0**-30)
    polynomial = Polynomial((1.0,))
    for root in roots:
        polynomial *= Polynomial((-root, 1.0))
    isolated = isolate_unit_polynomial_roots(tuple(polynomial.coef), width_tolerance=1e-10)
    assert len(isolated.intervals) == len(roots)
    assert [item.estimate for item in isolated.intervals] == pytest.approx(roots, abs=1e-9)
    assert all(item.lower <= root <= item.upper for item, root in zip(isolated.intervals, roots))


def test_degree_26_representation_isolated_with_positive_quadratic_factors():
    expected = (0.125, 0.25, 0.375, 0.5, 0.625, 0.875)
    polynomial = Polynomial((1.0,))
    for root in expected:
        polynomial *= Polynomial((-root, 1.0))
    for _ in range(10):
        polynomial *= Polynomial((1.0, 0.0, 1.0))
    isolated = isolate_unit_polynomial_roots(tuple(polynomial.coef))
    assert len(isolated.intervals) == len(expected)
    for interval, root in zip(isolated.intervals, expected):
        assert interval.lower <= root <= interval.upper


@pytest.mark.parametrize("tolerance", [0.0, -1.0, math.inf, math.nan, True])
def test_rejects_invalid_width_tolerance(tolerance):
    with pytest.raises(ValueError):
        isolate_unit_polynomial_roots((1.0, 1.0), width_tolerance=tolerance)

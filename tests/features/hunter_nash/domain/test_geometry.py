import pytest

from destilacion_playstore.features.hunter_nash.domain.geometry import (
    cartesian_to_ternary,
    collinearity_residual,
    lever_rule_flows,
    line_intersection,
    line_parameter,
    point_on_segment,
    ternary_to_cartesian,
    ternary_line_to_cartesian,
)
from destilacion_playstore.core.exceptions import TernaryGeometryError
from destilacion_playstore.features.hunter_nash.domain.models import (
    CartesianLine,
    CartesianPoint,
    TernaryComposition,
    TernaryLine,
)


def test_ternary_vertices_map_to_equilateral_triangle_and_back():
    a = ternary_to_cartesian(TernaryComposition(1.0, 0.0, 0.0))
    b = ternary_to_cartesian(TernaryComposition(0.0, 1.0, 0.0))
    c = ternary_to_cartesian(TernaryComposition(0.0, 0.0, 1.0))

    assert a == CartesianPoint(0.5, 3**0.5 / 2)
    assert b == CartesianPoint(0.0, 0.0)
    assert c == CartesianPoint(1.0, 0.0)
    assert cartesian_to_ternary(a) == TernaryComposition(1.0, 0.0, 0.0)
    assert cartesian_to_ternary(b) == TernaryComposition(0.0, 1.0, 0.0)
    assert cartesian_to_ternary(c) == TernaryComposition(0.0, 0.0, 1.0)


@pytest.mark.parametrize(
    "composition",
    [
        TernaryComposition(0.2, 0.3, 0.5),
        TernaryComposition(1.0, 0.0, 0.0),
        TernaryComposition(0.0, 1.0, 0.0),
        TernaryComposition(0.0, 0.0, 1.0),
    ],
)
def test_ternary_cartesian_round_trip_preserves_abc_order(composition):
    assert cartesian_to_ternary(ternary_to_cartesian(composition)).as_tuple() == pytest.approx(
        composition.as_tuple()
    )


def test_line_intersection_finds_composition_inside_both_segments():
    result = line_intersection(
        TernaryLine(TernaryComposition(0.5, 0.5, 0.0), TernaryComposition(0.0, 0.5, 0.5)),
        TernaryLine(TernaryComposition(0.5, 0.0, 0.5), TernaryComposition(0.0, 1.0, 0.0)),
    )
    assert cartesian_to_ternary(result).as_tuple() == pytest.approx((0.25, 0.5, 0.25))


def test_line_intersection_returns_intersection_outside_finite_segments():
    result = line_intersection(
        TernaryLine(TernaryComposition(0.8, 0.2, 0.0), TernaryComposition(0.6, 0.4, 0.0)),
        TernaryLine(TernaryComposition(0.6, 0.3, 0.1), TernaryComposition(0.7, 0.1, 0.2)),
    )
    assert cartesian_to_ternary(result).as_tuple() == pytest.approx((0.5, 0.5, 0.0))


def test_line_intersection_preserves_crossing_outside_simplex_as_cartesian_point():
    first = TernaryLine(TernaryComposition(0.8, 0.2, 0.0), TernaryComposition(0.6, 0.4, 0.0))
    second = TernaryLine(TernaryComposition(0.2, 0.6, 0.2), TernaryComposition(0.6, 0.0, 0.4))

    result = line_intersection(first, second)

    assert isinstance(result, CartesianPoint)
    assert (result.x, result.y) == pytest.approx((-0.1, -(3**0.5) / 10))
    with pytest.raises(TernaryGeometryError):
        cartesian_to_ternary(result)


def test_ternary_line_has_explicit_cartesian_line_conversion():
    line = TernaryLine(TernaryComposition(0.2, 0.3, 0.5), TernaryComposition(0.1, 0.7, 0.2))

    cartesian_line = ternary_line_to_cartesian(line)

    assert cartesian_line == CartesianLine(ternary_to_cartesian(line.start), ternary_to_cartesian(line.end))


def test_cartesian_line_can_use_an_exterior_operating_point():
    raffinate = TernaryComposition(0.6, 0.4, 0.0)
    exterior_operating_point = CartesianPoint(-0.1, -(3**0.5) / 10)
    line_to_exterior_point = CartesianLine(
        ternary_to_cartesian(raffinate), exterior_operating_point
    )
    solvent_edge = TernaryLine(
        TernaryComposition(1.0, 0.0, 0.0), TernaryComposition(0.0, 0.0, 1.0)
    )

    crossing = line_intersection(line_to_exterior_point, solvent_edge)

    assert (crossing.x, crossing.y) == pytest.approx((0.5, (3**0.5) / 2))


def test_collinearity_residual_is_zero_for_points_on_line():
    line = TernaryLine(TernaryComposition(1.0, 0.0, 0.0), TernaryComposition(0.0, 1.0, 0.0))
    assert collinearity_residual(TernaryComposition(0.5, 0.5, 0.0), line) == pytest.approx(0.0)
    assert collinearity_residual(TernaryComposition(0.0, 0.0, 1.0), line) > 0.0


def test_segment_containment_and_line_parameter_use_start_to_end_orientation():
    line = TernaryLine(TernaryComposition(1.0, 0.0, 0.0), TernaryComposition(0.0, 1.0, 0.0))
    midpoint = TernaryComposition(0.5, 0.5, 0.0)
    assert point_on_segment(midpoint, line)
    assert not point_on_segment(TernaryComposition(0.0, 0.0, 1.0), line)
    assert line_parameter(midpoint, line) == pytest.approx(0.5)
    assert line_parameter(TernaryComposition(0.0, 1.0, 0.0), line) == pytest.approx(1.0)


def test_lever_rule_recovers_phase_flows_and_all_component_balances():
    mixture = TernaryComposition(0.4, 0.4, 0.2)
    extract = TernaryComposition(0.7, 0.1, 0.2)
    raffinate = TernaryComposition(0.1, 0.7, 0.2)
    extract_flow, raffinate_flow = lever_rule_flows(100.0, mixture, extract, raffinate)
    assert (extract_flow, raffinate_flow) == pytest.approx((50.0, 50.0))
    for feed_fraction, extract_fraction, raffinate_fraction in zip(
        mixture.as_tuple(), extract.as_tuple(), raffinate.as_tuple(), strict=True
    ):
        assert 100.0 * feed_fraction == pytest.approx(
            extract_flow * extract_fraction + raffinate_flow * raffinate_fraction
        )


def test_lever_rule_rejects_mixture_outside_extract_raffinate_segment():
    with pytest.raises(TernaryGeometryError):
        lever_rule_flows(
            10.0,
            TernaryComposition(0.8, 0.1, 0.1),
            TernaryComposition(0.7, 0.2, 0.1),
            TernaryComposition(0.1, 0.7, 0.2),
        )


@pytest.mark.parametrize("flow", [0.0, float("nan")])
def test_lever_rule_rejects_nonpositive_or_nonfinite_total_flow(flow):
    with pytest.raises(TernaryGeometryError):
        lever_rule_flows(
            flow,
            TernaryComposition(0.5, 0.3, 0.2),
            TernaryComposition(0.7, 0.2, 0.1),
            TernaryComposition(0.3, 0.4, 0.3),
        )


def test_line_parameter_rejects_degenerate_endpoints():
    point = TernaryComposition(0.4, 0.4, 0.2)
    with pytest.raises(TernaryGeometryError):
        line_parameter(point, TernaryLine(point, point))


@pytest.mark.parametrize(
    "second",
    [
        TernaryLine(TernaryComposition(1.0, 0.0, 0.0), TernaryComposition(0.0, 1.0, 0.0)),
        TernaryLine(TernaryComposition(1.0 - 1e-12, 0.0, 1e-12), TernaryComposition(0.0, 1.0 - 1e-12, 1e-12)),
    ],
)
def test_line_intersection_rejects_nearly_parallel_or_coincident_lines(second):
    first = TernaryLine(TernaryComposition(1.0, 0.0, 0.0), TernaryComposition(0.0, 1.0, 0.0))
    with pytest.raises(TernaryGeometryError):
        line_intersection(first, second)

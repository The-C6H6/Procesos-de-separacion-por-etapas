import pytest

from destilacion_playstore.core.exceptions import TernaryEquilibriumError
from destilacion_playstore.features.hunter_nash.domain.models import (
    CartesianPoint,
    ComponentKey,
    ComponentNames,
    ComponentRoleMap,
    ExperimentalTieLine,
    TernaryComposition,
    TernarySystemInputs,
)
from destilacion_playstore.features.hunter_nash.domain.geometry import cartesian_to_ternary
from destilacion_playstore.features.hunter_nash.domain.ordering import order_tie_lines


def composition(a, b, c):
    return TernaryComposition(a, b, c)


def point(x, y):
    return cartesian_to_ternary(CartesianPoint(x, y))


@pytest.fixture
def lines():
    return (
        ExperimentalTieLine(point(0.25, 0.1), point(0.85, 0.1)),
        ExperimentalTieLine(point(0.3, 0.15), point(0.8, 0.15)),
        ExperimentalTieLine(point(0.35, 0.2), point(0.75, 0.2)),
    )


def pair_signature(ordered):
    return tuple((line.extract.as_tuple(), line.raffinate.as_tuple()) for line in ordered)


def test_ordering_is_independent_of_input_order_and_whole_row_reversal(lines):
    forward = order_tie_lines(lines)
    shuffled = order_tie_lines((lines[2], lines[0], lines[1]))
    reversed_rows = order_tie_lines(tuple(reversed(lines)))

    assert pair_signature(forward.ordered_tie_lines) == pair_signature(shuffled.ordered_tie_lines)
    assert pair_signature(forward.ordered_tie_lines) == pair_signature(reversed_rows.ordered_tie_lines)
    assert shuffled.original_to_ordered_indices == (1, 2, 0)
    assert reversed_rows.original_to_ordered_indices == (2, 1, 0)
    assert shuffled.source_row_indices == (1, 2, 0)


def test_ordering_preserves_extract_raffinate_pairing_and_reports_joint_distances(lines):
    audit = order_tie_lines(lines)

    assert audit.ordered_tie_lines == lines
    assert audit.direction in {"forward", "reverse"}
    assert len(audit.joint_distances) == len(lines) - 1
    assert all(distance > 0 for distance in audit.joint_distances)
    assert audit.parameters == pytest.approx((0.0, 0.5, 1.0))


def test_ordering_parameters_use_joint_distance_when_branch_advances_differ():
    asymmetric = (
        ExperimentalTieLine(point(0.25, 0.1), point(0.45, 0.3)),
        ExperimentalTieLine(point(0.35, 0.1), point(0.55, 0.3)),
        ExperimentalTieLine(point(0.55, 0.1), point(0.6, 0.3)),
    )

    audit = order_tie_lines(asymmetric)

    assert audit.parameters == pytest.approx((0.0, 4 / 9, 1.0))


def test_explicit_plait_point_orients_nearest_pair_as_terminal(lines):
    plait = lines[-1].extract

    audit = order_tie_lines(tuple(reversed(lines)), plait)

    assert audit.ordered_tie_lines[-1] == lines[-1]


def test_absent_plait_orients_toward_minimum_phase_branch_separation(lines):
    audit = order_tie_lines(tuple(reversed(lines)))
    distances = [
        sum((left - right) ** 2 for left, right in zip(
            line.extract.as_tuple(), line.raffinate.as_tuple(), strict=True
        ))
        for line in audit.ordered_tie_lines
    ]
    assert distances[-1] == min(distances)


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (1, 2, 0)])
def test_equal_endpoint_separation_rejects_orientation_independent_of_row_order(order):
    equally_separated = tuple(
        ExperimentalTieLine(point(0.3, y), point(0.7, y))
        for y in (0.1, 0.2, 0.3)
    )

    with pytest.raises(TernaryEquilibriumError, match="orientation is ambiguous"):
        order_tie_lines(tuple(equally_separated[index] for index in order))


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (1, 2, 0)])
def test_equally_near_plait_endpoints_reject_orientation_independent_of_row_order(order):
    symmetric = tuple(
        ExperimentalTieLine(point(0.3, y), point(0.7, y))
        for y in (0.1, 0.2, 0.3)
    )

    with pytest.raises(TernaryEquilibriumError, match="orientation is ambiguous"):
        order_tie_lines(
            tuple(symmetric[index] for index in order),
            plait_point=point(0.5, 0.2),
        )


def test_two_component_role_maps_do_not_change_geometric_order(lines):
    first_inputs = TernarySystemInputs(
        ComponentNames("A", "B", "C"),
        ComponentRoleMap(ComponentKey.A, ComponentKey.B, ComponentKey.C),
        lines,
        solubility_points=tuple(point for line in lines for point in (line.extract, line.raffinate)),
    )
    second_inputs = TernarySystemInputs(
        ComponentNames("A", "B", "C"),
        ComponentRoleMap(ComponentKey.C, ComponentKey.A, ComponentKey.B),
        lines,
        solubility_points=tuple(point for line in lines for point in (line.extract, line.raffinate)),
    )

    first_order = order_tie_lines(first_inputs.tie_lines)
    second_order = order_tie_lines(second_inputs.tie_lines)

    assert first_order.ordered_tie_lines == second_order.ordered_tie_lines


def test_self_intersecting_equilibrium_branch_is_rejected():
    bow_tie = (
        ExperimentalTieLine(
            composition(0.11547005383792516, 0.6922649730810374, 0.1922649730810374),
            composition(0.3328376202461364, 0.6086713511253488, 0.05849102862851478),
        ),
        ExperimentalTieLine(
            composition(0.34641016151377546, 0.17679491924311225, 0.4767949192431123),
            composition(0.13562884249075186, 0.6011634458875592, 0.2632077116216889),
        ),
        ExperimentalTieLine(
            composition(0.34641016151377546, 0.5267949192431123, 0.12679491924311226),
            composition(0.1994901141977543, 0.5042294386921071, 0.2962804471101385),
        ),
        ExperimentalTieLine(
            composition(0.11547005383792516, 0.2922649730810374, 0.5922649730810374),
            composition(0.5598556639019447, 0.05423118846045605, 0.38591314763759915),
        ),
    )

    with pytest.raises(TernaryEquilibriumError, match="branch self-intersects"):
        order_tie_lines(bow_tie)


def test_duplicate_tie_lines_are_rejected(lines):
    with pytest.raises(TernaryEquilibriumError):
        order_tie_lines((lines[0], lines[1], lines[1], lines[2]))


@pytest.mark.parametrize("tolerance", [True, float("nan"), float("inf"), -1.0])
def test_ordering_rejects_invalid_tolerance(lines, tolerance):
    with pytest.raises(ValueError):
        order_tie_lines(lines, ordering_tolerance=tolerance)


def test_crossed_tie_lines_are_rejected():
    crossed = (
        ExperimentalTieLine(point(0.3, 0.1), point(0.7, 0.2)),
        ExperimentalTieLine(point(0.3, 0.2), point(0.7, 0.1)),
        ExperimentalTieLine(point(0.35, 0.25), point(0.65, 0.25)),
    )
    with pytest.raises(TernaryEquilibriumError):
        order_tie_lines(crossed)


def test_two_materially_different_near_equal_paths_are_rejected(lines):
    # The square in joint extract/raffinate space has several equally short paths.
    square = tuple(
        ExperimentalTieLine(point(extract_x, y), point(extract_x + 0.35, y))
        for extract_x, y in ((0.30, 0.2), (0.40, 0.2), (0.40, 0.3), (0.30, 0.3))
    )
    with pytest.raises(TernaryEquilibriumError, match="near-equal paths"):
        order_tie_lines(square)


def test_ordering_requires_three_tie_lines(lines):
    with pytest.raises(TernaryEquilibriumError, match="At least three"):
        order_tie_lines(lines[:2])

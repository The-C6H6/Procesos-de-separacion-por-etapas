import pytest
from itertools import permutations

from destilacion_playstore.core.exceptions import TernaryEquilibriumError
from destilacion_playstore.features.hunter_nash.domain.models import (
    ComponentKey,
    ComponentRoleMap,
    ExperimentalTieLine,
    PlaitPoint,
    TernaryComposition,
)
from destilacion_playstore.features.hunter_nash.domain.binodal_ordering import order_solubility_points
from destilacion_playstore.features.hunter_nash.domain.binodal_ordering import _path_is_simple


def _composition(solvent: float, carrier: float, roles: ComponentRoleMap) -> TernaryComposition:
    return TernaryComposition(*roles.to_abc((1.0 - solvent - carrier, solvent, carrier)))


@pytest.fixture
def binodal_case():
    roles = ComponentRoleMap(ComponentKey.C, ComponentKey.A, ComponentKey.B)
    points = tuple(
        _composition(*pair, roles)
        for pair in ((0.88, 0.04), (0.70, 0.08), (0.50, 0.14), (0.20, 0.45), (0.08, 0.70), (0.04, 0.88))
    )
    ties = tuple(ExperimentalTieLine(points[index], points[-1 - index]) for index in range(3))
    return roles, points, ties


def test_ordering_is_invariant_to_reversed_and_shuffled_rows(binodal_case):
    roles, points, ties = binodal_case
    plait = PlaitPoint(points[2])
    expected = order_solubility_points(points, roles, ties, plait)

    for permuted in (tuple(reversed(points)), (points[2], points[5], points[0], points[4], points[1], points[3])):
        actual = order_solubility_points(permuted, roles, ties, plait)
        assert actual.ordered_points == expected.ordered_points
        assert actual.extract_branch_points == expected.extract_branch_points
        assert actual.raffinate_branch_points == expected.raffinate_branch_points


def test_ordering_rejects_duplicate_points(binodal_case):
    roles, points, ties = binodal_case
    with pytest.raises(TernaryEquilibriumError, match="duplicate"):
        order_solubility_points((*points[:-1], points[0]), roles, ties, None)


def test_ordering_uses_explicit_plait_nearest_sample(binodal_case):
    roles, points, ties = binodal_case
    plait = PlaitPoint(points[2])
    audit = order_solubility_points(points, roles, ties, plait)

    assert audit.ordered_points[audit.split_index] == points[2]
    assert audit.extract_branch_points[-1] == points[2]
    assert audit.raffinate_branch_points[0] == points[2]


def test_three_points_need_two_intervals_on_each_branch(binodal_case):
    roles, points, ties = binodal_case
    with pytest.raises(TernaryEquilibriumError, match="branch coverage"):
        order_solubility_points(points[:3], roles, ties[:1], PlaitPoint(points[0]))


def test_three_points_can_cover_both_branches(binodal_case):
    roles, points, ties = binodal_case
    audit = order_solubility_points(points[:3], roles, ties[:1], PlaitPoint(points[1]))
    assert len(audit.extract_branch_points) == 2
    assert len(audit.raffinate_branch_points) == 2


def test_ordering_rejects_branching_nearest_neighbor_graph():
    roles = ComponentRoleMap(ComponentKey.C, ComponentKey.A, ComponentKey.B)
    points = tuple(_composition(*pair, roles) for pair in ((0.5, 0.1), (0.4, 0.1), (0.6, 0.1), (0.5, 0.2)))
    ties = (ExperimentalTieLine(points[0], points[1]),) * 3
    with pytest.raises(TernaryEquilibriumError, match="single path"):
        order_solubility_points(points, roles, ties, None)


def test_estimated_plait_can_lie_between_samples(binodal_case):
    roles, points, ties = binodal_case
    midpoint = _composition(0.38, 0.27, roles)
    audit = order_solubility_points(points, roles, ties, PlaitPoint(midpoint))
    assert audit.split_index in range(1, len(points) - 1)


@pytest.mark.parametrize("permutation", tuple(permutations(("A", "B", "C"))))
def test_path_orientation_uses_component_roles(permutation):
    keys = {"A": ComponentKey.A, "B": ComponentKey.B, "C": ComponentKey.C}
    roles = ComponentRoleMap(keys[permutation[0]], keys[permutation[1]], keys[permutation[2]])
    points = tuple(_composition(*pair, roles) for pair in ((0.85, 0.05), (0.65, 0.1), (0.4, 0.2), (0.15, 0.55), (0.06, 0.82)))
    ties = (ExperimentalTieLine(points[0], points[-1]),) * 3
    audit = order_solubility_points(tuple(reversed(points)), roles, ties, None)
    assert audit.ordered_points[0] == points[0]
    assert audit.direction == "forward"


def test_orientation_rejects_combined_score_when_solvent_endpoint_is_wrong():
    roles = ComponentRoleMap(ComponentKey.C, ComponentKey.A, ComponentKey.B)
    points = tuple(
        _composition(solvent, carrier, roles)
        for solvent, carrier in ((0.45, 0.25), (0.47, 0.33), (0.50, 0.40))
    )
    ties = (ExperimentalTieLine(points[0], points[-1]),) * 3
    with pytest.raises(TernaryEquilibriumError, match="cannot be oriented"):
        order_solubility_points(points, roles, ties, PlaitPoint(points[1]))


def test_audit_retains_input_row_permutation(binodal_case):
    roles, points, ties = binodal_case
    rows = (points[4], points[0], points[5], points[1], points[3], points[2])
    audit = order_solubility_points(rows, roles, ties, PlaitPoint(points[2]))
    assert tuple(rows[index] for index in audit.original_to_ordered_indices) == audit.ordered_points
    assert audit.source_row_indices == audit.original_to_ordered_indices


def test_self_intersecting_candidate_path_is_rejected():
    coordinates = ((0.0, 0.0), (1.0, 1.0), (0.0, 1.0), (1.0, 0.0))
    assert not _path_is_simple((0, 1, 2, 3), coordinates)


def test_equal_cost_alternative_orders_are_rejected():
    roles = ComponentRoleMap(ComponentKey.C, ComponentKey.A, ComponentKey.B)
    points = (
        TernaryComposition(1.0, 0.0, 0.0),
        TernaryComposition(0.0, 1.0, 0.0),
        TernaryComposition(0.0, 0.0, 1.0),
    )
    ties = tuple(ExperimentalTieLine(points[0], points[1]) for _ in range(3))
    with pytest.raises(TernaryEquilibriumError, match="materially equal alternative paths"):
        order_solubility_points(points, roles, ties, None)

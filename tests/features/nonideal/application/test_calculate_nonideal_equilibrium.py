from dataclasses import replace
from types import SimpleNamespace

import pytest

from destilacion_playstore.core.exceptions import PairNotAvailableError
from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    VanLaarPair,
)
from destilacion_playstore.features.nonideal.application import (
    calculate_nonideal_equilibrium as use_case_module,
)
from destilacion_playstore.features.nonideal.application.calculate_nonideal_equilibrium import (
    CalculateNonidealEquilibrium,
)


def _component(component_id: int, slug: str) -> Component:
    return Component(component_id, slug, slug, slug, None)


def _antoine(component_id: int, boiling_c: float) -> AntoineParameters:
    return AntoineParameters(
        component_id,
        14.0,
        2800.0,
        220.0,
        0.0,
        150.0,
        boiling_c,
        30.0,
        False,
    )


class ComponentFake:
    def __init__(self, components):
        self.by_id = {item.id: item for item in components}
        self.by_slug = {item.slug: item for item in components}

    def get(self, identifier):
        return self.by_id.get(identifier) or self.by_slug[identifier]


class PropertyFake:
    def __init__(self, parameters):
        self.parameters = parameters

    def get_antoine(self, component_id):
        return self.parameters[component_id]


class InteractionFake:
    def __init__(self, pairs):
        self.pairs = tuple(pairs)
        self.requested = None

    def list_ready_pairs(self):
        return self.pairs

    def get_van_laar_pair(self, component_1, component_2):
        self.requested = (component_1, component_2)
        return VanLaarPair(component_1, component_2, 0.8, 1.2, True)


@pytest.fixture
def use_case_parts(monkeypatch):
    light = _component(1, "light")
    heavy = _component(2, "heavy")
    third = _component(3, "third")
    components = ComponentFake((light, heavy, third))
    properties = PropertyFake(
        {1: _antoine(1, 60.0), 2: _antoine(2, 90.0), 3: _antoine(3, 110.0)}
    )
    interactions = InteractionFake(
        (VanLaarPair(2, 1, 1.2, 0.8, False), VanLaarPair(2, 3, 0.5, 0.7, False))
    )
    captured = SimpleNamespace()

    def solver_spy(**kwargs):
        captured.__dict__.update(kwargs)
        return kwargs

    monkeypatch.setattr(use_case_module, "solve_nonideal_equilibrium", solver_spy)
    return CalculateNonidealEquilibrium(components, properties, interactions), interactions, captured


def test_list_components_contains_ready_members_once_and_sorted(use_case_parts) -> None:
    use_case, _, _ = use_case_parts

    assert [item.slug for item in use_case.list_components()] == ["heavy", "light", "third"]


def test_reverse_stored_pair_is_compatible(use_case_parts) -> None:
    use_case, _, _ = use_case_parts

    assert [item.id for item in use_case.list_compatible_components(1)] == [2]


def test_execute_orders_components_and_requests_oriented_pair(use_case_parts) -> None:
    use_case, interactions, captured = use_case_parts

    use_case.execute("heavy", "light", 101.325)

    assert captured.component_a.slug == "light"
    assert captured.component_b.slug == "heavy"
    assert interactions.requested == (1, 2)
    assert (captured.van_laar.a12, captured.van_laar.a21) == (0.8, 1.2)
    assert captured.selected_component_1.slug == "heavy"
    assert captured.selected_component_2.slug == "light"


def test_equal_boiling_points_preserve_selection_order(use_case_parts) -> None:
    use_case, _, captured = use_case_parts
    use_case._properties.parameters[1] = replace(
        use_case._properties.parameters[1], normal_boiling_point_c=90.0
    )

    use_case.execute("heavy", "light", 101.325)

    assert captured.component_a.slug == "heavy"
    assert captured.component_b.slug == "light"


def test_execute_rejects_partner_outside_ready_pairs(use_case_parts) -> None:
    use_case, interactions, _ = use_case_parts
    interactions.pairs = (VanLaarPair(2, 3, 0.5, 0.7, False),)

    with pytest.raises(PairNotAvailableError, match="compatible"):
        use_case.execute("heavy", "light", 101.325)

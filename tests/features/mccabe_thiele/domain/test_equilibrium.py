import pytest

from destilacion_playstore.domain.components.models import AntoineParameters, Component
from destilacion_playstore.domain.thermodynamics.antoine import saturation_pressure_kpa
from destilacion_playstore.features.mccabe_thiele.domain.equilibrium import (
    IdealEquilibriumModel,
    NonidealEquilibriumModel,
    _EquilibriumBase,
    order_components_by_boiling_point,
)
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.interaction_repository import (
    InteractionRepository,
)
from destilacion_playstore.infrastructure.database.property_repository import (
    PropertyRepository,
)


@pytest.fixture
def ideal_model() -> IdealEquilibriumModel:
    benzene = Component(12, "benzene", "benceno", "benzene", "C6H6")
    toluene = Component(49, "toluene", "tolueno", "toluene", "C7H8")
    benzene_antoine = AntoineParameters(
        12, 13.7819, 2726.81, 217.572, 6.0, 104.0, 80.0, 30.72, False
    )
    toluene_antoine = AntoineParameters(
        49, 13.932, 3056.96, 217.625, 13.0, 136.0, 110.6, 33.18, False
    )
    return IdealEquilibriumModel(
        benzene,
        toluene,
        benzene_antoine,
        toluene_antoine,
        101.325,
    )


@pytest.fixture
def ethanol_water_model() -> NonidealEquilibriumModel:
    connection = get_connection()
    components = ComponentRepository(connection)
    properties = PropertyRepository(connection, components)
    interactions = InteractionRepository(connection, components)
    ethanol = components.get("ethanol")
    water = components.get("water")
    model = NonidealEquilibriumModel(
        ethanol,
        water,
        properties.get_antoine(ethanol.id),
        properties.get_antoine(water.id),
        interactions.get_van_laar_pair(ethanol.id, water.id),
        101.325,
    )
    connection.close()
    return model


def test_ideal_adapter_preserves_endpoints_and_monotonic_curve(ideal_model) -> None:
    assert ideal_model.equilibrium_y(0.0) == pytest.approx(0.0)
    assert ideal_model.equilibrium_y(1.0) == pytest.approx(1.0)
    values = tuple(ideal_model.equilibrium_y(index / 10) for index in range(11))
    assert values == tuple(sorted(values))
    assert ideal_model.profile[0].x_a == pytest.approx(1.0)
    assert ideal_model.profile[-1].x_a == pytest.approx(0.0)


def test_nonideal_adapter_matches_ethanol_water_anchor(ethanol_water_model) -> None:
    assert ethanol_water_model.equilibrium_y(0.0) == pytest.approx(0.0)
    assert ethanol_water_model.equilibrium_y(1.0) == pytest.approx(1.0)
    assert ethanol_water_model.bubble_temperature(0.5) == pytest.approx(
        79.8257021016,
        abs=1e-7,
    )
    assert ethanol_water_model.equilibrium_y(0.5) == pytest.approx(
        0.6585522760,
        abs=1e-7,
    )


@pytest.mark.parametrize("composition", [0.2, 0.5, 0.8])
def test_ideal_bubble_and_dew_roots_close_pressure_residual(
    ideal_model,
    composition,
) -> None:
    bubble_c = ideal_model.bubble_temperature(composition)
    bubble_residual = (
        composition
        * saturation_pressure_kpa(bubble_c, ideal_model.antoine_a)
        + (1.0 - composition)
        * saturation_pressure_kpa(bubble_c, ideal_model.antoine_b)
        - ideal_model.pressure_kpa
    )
    dew_c = ideal_model.dew_temperature(composition)
    dew_residual = ideal_model.equilibrium_y(
        ideal_model.liquid_composition_at_vapor(composition)
    ) - composition

    assert abs(bubble_residual) <= 1e-7
    assert abs(dew_residual) <= 1e-7
    assert dew_c >= bubble_c


def test_order_uses_boiling_temperature_at_operating_pressure() -> None:
    first = Component(1, "first", "primero", "first", None)
    second = Component(2, "second", "segundo", "second", None)
    first_parameters = AntoineParameters(
        1, 13.932, 3056.96, 217.625, 0.0, 200.0, 50.0, 1.0, False
    )
    second_parameters = AntoineParameters(
        2, 13.7819, 2726.81, 217.572, 0.0, 200.0, 150.0, 1.0, False
    )

    ordered = order_components_by_boiling_point(
        first,
        second,
        first_parameters,
        second_parameters,
        101.325,
    )

    assert ordered[0][0] is second
    assert ordered[1][0] is first


@pytest.mark.parametrize("azeotrope", [0.1, 0.9])
def test_nontrivial_azeotrope_at_product_endpoint_blocks(azeotrope) -> None:
    class Synthetic:
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a + (x_a - azeotrope) * 0.1

    assert _EquilibriumBase.crosses_diagonal(Synthetic(), 0.1, 0.9)


def test_pure_component_endpoint_equalities_do_not_block() -> None:
    class Synthetic:
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a + x_a * (1.0 - x_a) * 0.1

    assert not _EquilibriumBase.crosses_diagonal(Synthetic(), 0.0, 1.0)


def test_diagonal_crossing_outside_product_interval_does_not_block() -> None:
    class Synthetic:
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a + (x_a - 0.05) * 0.1

    assert not _EquilibriumBase.crosses_diagonal(Synthetic(), 0.1, 0.9)


def test_tangential_azeotrope_between_grid_nodes_blocks() -> None:
    class Synthetic:
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a + (x_a - 0.102) ** 2

    assert _EquilibriumBase.crosses_diagonal(Synthetic(), 0.1, 0.9)


def test_tangential_azeotrope_near_pure_endpoint_is_not_ignored() -> None:
    class Synthetic:
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a + (x_a - 1e-7) ** 2

    assert _EquilibriumBase.crosses_diagonal(Synthetic(), 0.0, 0.9)


def test_tangential_contact_only_at_pure_endpoints_does_not_block() -> None:
    class Synthetic:
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a + 0.1 * x_a**2 * (1.0 - x_a) ** 2

    assert not _EquilibriumBase.crosses_diagonal(Synthetic(), 0.0, 1.0)


def test_near_endpoint_azeotrope_survives_exact_pure_endpoint() -> None:
    class Synthetic:
        @staticmethod
        def equilibrium_y(x_a: float) -> float:
            return x_a + x_a * (x_a - 1e-7) ** 2

    assert _EquilibriumBase.crosses_diagonal(Synthetic(), 0.0, 0.9)

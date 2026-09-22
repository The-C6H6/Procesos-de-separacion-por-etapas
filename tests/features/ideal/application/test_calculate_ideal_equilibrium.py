from unittest.mock import Mock

import pytest

from destilacion_playstore.core.exceptions import InvalidComponentSelectionError
from destilacion_playstore.features.ideal.application.calculate_ideal_equilibrium import (
    CalculateIdealEquilibrium,
)
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.property_repository import (
    PropertyRepository,
)


@pytest.fixture
def connection():
    value = get_connection()
    yield value
    value.close()


def build_use_case(connection) -> CalculateIdealEquilibrium:
    components = ComponentRepository(connection)
    return CalculateIdealEquilibrium(
        components,
        PropertyRepository(connection, components),
    )


def test_list_components_only_returns_ideal_capable_components(connection) -> None:
    components = ComponentRepository(connection)
    available = build_use_case(connection).list_components()

    assert available
    assert all(components.get_capabilities(item.id).ideal_equilibrium_available for item in available)


def test_execute_loads_properties_and_returns_regression_result(connection) -> None:
    result = build_use_case(connection).execute("benzene", "toluene", 101.325)

    assert result.component_a.slug == "benzene"
    assert result.component_b.slug == "toluene"
    assert result.points[0].x_a == pytest.approx(1.0)


def test_execute_assigns_a_to_the_lower_normal_boiling_point(connection) -> None:
    result = build_use_case(connection).execute("toluene", "benzene", 101.325)

    assert result.component_a.slug == "benzene"
    assert result.component_b.slug == "toluene"
    assert result.antoine_a.normal_boiling_point_c < result.antoine_b.normal_boiling_point_c


def test_execute_rejects_same_identifier_before_property_lookup() -> None:
    components = Mock()
    properties = Mock()
    use_case = CalculateIdealEquilibrium(components, properties)

    with pytest.raises(InvalidComponentSelectionError):
        use_case.execute("benzene", "benzene", 101.325)

    properties.get_antoine.assert_not_called()

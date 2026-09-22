import pytest

from destilacion_playstore.core.exceptions import (
    ComponentNotFoundError,
    PropertyNotAvailableError,
)
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.property_repository import (
    PropertyRepository,
)


@pytest.fixture
def repository():
    with get_connection() as connection:
        components = ComponentRepository(connection)
        yield PropertyRepository(connection, components)


def test_get_antoine_preserves_database_values(repository) -> None:
    parameters = repository.get_antoine("benceno")

    assert parameters.component_id == 12
    assert parameters.a == pytest.approx(13.7819)
    assert parameters.t_min_c == pytest.approx(6.0)
    assert parameters.t_max_c == pytest.approx(104.0)


def test_known_component_without_antoine_is_distinct_from_unknown(repository) -> None:
    with pytest.raises(PropertyNotAvailableError, match="Antoine"):
        repository.get_antoine("ethane")

    with pytest.raises(ComponentNotFoundError):
        repository.get_antoine("does_not_exist")


def test_get_thermophysical_preserves_units(repository) -> None:
    properties = repository.get_thermophysical("benzene")

    assert properties.cp_liquid_kj_kmol_k == pytest.approx(135.93816)
    assert properties.delta_h_vap_kj_kmol == pytest.approx(30720.0)
    assert properties.molar_mass_g_mol == pytest.approx(78.100962)


def test_known_component_without_thermophysical_data_is_controlled(repository) -> None:
    with pytest.raises(PropertyNotAvailableError, match="termofísicas"):
        repository.get_thermophysical("1_4_dioxane")


def test_incomplete_thermophysical_data_is_not_returned_as_complete(repository) -> None:
    with pytest.raises(PropertyNotAvailableError, match="termofísicas"):
        repository.get_thermophysical("acetic_anhydride")

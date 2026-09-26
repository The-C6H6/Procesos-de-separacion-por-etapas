import pytest

from destilacion_playstore.core.exceptions import ComponentNotFoundError
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection


@pytest.fixture
def repository():
    with get_connection() as connection:
        yield ComponentRepository(connection)


@pytest.mark.parametrize(
    "identifier",
    [13, "carbon_tetrachloride", "tetracloruro de carbono", "carbon tetrachloride"],
)
def test_get_component_by_supported_identifier(repository, identifier) -> None:
    component = repository.get(identifier)

    assert component.id == 13
    assert component.slug == "carbon_tetrachloride"
    assert component.formula == "CCl4"


def test_get_component_rejects_unknown_identifier(repository) -> None:
    with pytest.raises(ComponentNotFoundError, match="does_not_exist"):
        repository.get("does_not_exist")


def test_identifier_is_bound_as_parameter(repository) -> None:
    with pytest.raises(ComponentNotFoundError):
        repository.get("benzene' OR 1=1 --")


def test_list_ideal_components_uses_database_capability(repository) -> None:
    components = repository.list(ideal_only=True)

    assert len(components) == 42
    assert all(component.slug != "ethane" for component in components)
    assert [component.name_es for component in components] == sorted(
        component.name_es for component in components
    )


def test_get_component_capabilities_uses_database_view(repository) -> None:
    capabilities = repository.get_capabilities("benzene")

    assert capabilities.ideal_equilibrium_available is True
    assert capabilities.feed_enthalpy_available is True
    assert capabilities.mccabe_full_available is True


def test_list_mccabe_components_requires_complete_thermophysical_data(repository) -> None:
    components = repository.list_mccabe_components()

    assert components
    assert all(repository.get_capabilities(item.id).mccabe_full_available for item in components)

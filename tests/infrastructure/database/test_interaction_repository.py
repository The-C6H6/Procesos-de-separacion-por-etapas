import pytest

from destilacion_playstore.core.exceptions import PairNotAvailableError
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.interaction_repository import (
    InteractionRepository,
)


@pytest.fixture
def repository():
    with get_connection() as connection:
        components = ComponentRepository(connection)
        yield InteractionRepository(connection, components)


def test_get_van_laar_pair_in_storage_order(repository) -> None:
    pair = repository.get_van_laar_pair("ethanol", "water")

    assert pair.component_1_id == 21
    assert pair.component_2_id == 50
    assert pair.a12 == pytest.approx(1.6798)
    assert pair.a21 == pytest.approx(0.9227)
    assert pair.reversed_from_storage is False


def test_get_van_laar_pair_reverses_parameters_in_memory(repository) -> None:
    pair = repository.get_van_laar_pair("agua", "etanol")

    assert pair.component_1_id == 50
    assert pair.component_2_id == 21
    assert pair.a12 == pytest.approx(0.9227)
    assert pair.a21 == pytest.approx(1.6798)
    assert pair.reversed_from_storage is True


def test_pair_requires_distinct_components(repository) -> None:
    with pytest.raises(ValueError, match="diferentes"):
        repository.get_van_laar_pair("benzene", "benzene")


def test_missing_van_laar_pair_is_controlled(repository) -> None:
    with pytest.raises(PairNotAvailableError, match="benceno.*tolueno"):
        repository.get_van_laar_pair("benceno", "tolueno")


def test_ready_pairs_come_from_database_view(repository) -> None:
    pairs = repository.list_ready_pairs()

    assert len(pairs) == 13
    assert all(pair.reversed_from_storage is False for pair in pairs)


def test_pair_capabilities_distinguish_ideal_from_nonideal(repository) -> None:
    capabilities = repository.check_pair_capabilities("benceno", "tolueno")

    assert capabilities.ideal_equilibrium_available is True
    assert capabilities.nonideal_equilibrium_available is False
    assert capabilities.mccabe_ideal_full_available is True
    assert capabilities.mccabe_nonideal_full_available is False


def test_pair_capabilities_include_van_laar_when_available(repository) -> None:
    capabilities = repository.check_pair_capabilities("etanol", "agua")

    assert capabilities.van_laar_available is True
    assert capabilities.nonideal_equilibrium_available is True


def test_mccabe_ready_pairs_require_full_properties(repository) -> None:
    pairs = repository.list_mccabe_ready_pairs()

    assert pairs
    assert all(
        repository.check_pair_capabilities(
            pair.component_1_id,
            pair.component_2_id,
        ).mccabe_nonideal_full_available
        for pair in pairs
    )

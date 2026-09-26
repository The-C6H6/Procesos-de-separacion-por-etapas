import pytest

from destilacion_playstore.features.mccabe_thiele.application.calculate_mccabe_thiele import (
    CalculateMcCabeThiele,
)
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    RefluxMode,
)
from destilacion_playstore.infrastructure.database.component_repository import ComponentRepository
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.interaction_repository import InteractionRepository
from destilacion_playstore.infrastructure.database.property_repository import PropertyRepository


@pytest.fixture
def mccabe_inputs() -> McCabeInputs:
    return McCabeInputs(
        "benzene", "toluene", EquilibriumKind.IDEAL, 101.325, 100.0,
        0.5, 92.0329807189, 0.9, 0.1, RefluxMode.MULTIPLE, 1.5,
    )


@pytest.fixture
def mccabe_result(mccabe_inputs):
    connection = get_connection()
    components = ComponentRepository(connection)
    use_case = CalculateMcCabeThiele(
        components,
        PropertyRepository(connection, components),
        InteractionRepository(connection, components),
    )
    result = use_case.execute(mccabe_inputs)
    connection.close()
    return result


import pytest

from destilacion_playstore.domain.components.models import AntoineParameters, Component
from destilacion_playstore.features.ideal.domain.solver import solve_ideal_equilibrium


@pytest.fixture
def ideal_result():
    benzene = Component(12, "benzene", "benceno", "benzene", "C6H6")
    toluene = Component(49, "toluene", "tolueno", "toluene", "C7H8")
    benzene_antoine = AntoineParameters(12, 13.7819, 2726.81, 217.572, 6.0, 104.0, 80.0, 30.72, False)
    toluene_antoine = AntoineParameters(49, 13.932, 3056.96, 217.625, 13.0, 136.0, 110.6, 33.18, False)
    return solve_ideal_equilibrium(
        benzene,
        toluene,
        benzene_antoine,
        toluene_antoine,
        101.325,
    )

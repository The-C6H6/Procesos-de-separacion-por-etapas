import pytest

from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    VanLaarPair,
)
from destilacion_playstore.features.nonideal.domain.solver import (
    solve_nonideal_equilibrium,
)


@pytest.fixture
def ready_nonideal_inputs() -> dict[str, object]:
    acetone = Component(10, "acetone", "acetona", "acetone", "C3H6O")
    chloroform = Component(15, "chloroform", "cloroformo", "chloroform", "CHCl3")
    return {
        "component_a": acetone,
        "component_b": chloroform,
        "antoine_a": AntoineParameters(
            10, 14.3145, 2756.22, 228.06, -26.0, 77.0, 56.2, 29.1, False
        ),
        "antoine_b": AntoineParameters(
            15, 13.7324, 2548.74, 218.552, -23.0, 84.0, 61.1, 29.24, False
        ),
        "van_laar": VanLaarPair(10, 15, -0.8643, -0.5899, False),
        "pressure_kpa": 101.325,
        "selected_component_1": acetone,
        "selected_component_2": chloroform,
    }


@pytest.fixture
def nonideal_result(ready_nonideal_inputs):
    return solve_nonideal_equilibrium(**ready_nonideal_inputs)

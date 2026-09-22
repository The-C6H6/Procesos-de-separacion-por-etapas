from destilacion_playstore.core.exceptions import InvalidComponentSelectionError
from destilacion_playstore.domain.components.models import Component
from destilacion_playstore.features.ideal.domain.models import IdealEquilibriumResult
from destilacion_playstore.features.ideal.domain.solver import solve_ideal_equilibrium
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.property_repository import (
    PropertyRepository,
)


class CalculateIdealEquilibrium:
    def __init__(
        self,
        components: ComponentRepository,
        properties: PropertyRepository,
    ) -> None:
        self._components = components
        self._properties = properties

    def list_components(self) -> tuple[Component, ...]:
        return self._components.list(ideal_only=True)

    def execute(
        self,
        component_a: int | str,
        component_b: int | str,
        pressure_kpa: float,
    ) -> IdealEquilibriumResult:
        if component_a == component_b:
            raise InvalidComponentSelectionError(
                "Selecciona dos componentes diferentes"
            )
        first = self._components.get(component_a)
        second = self._components.get(component_b)
        first_antoine = self._properties.get_antoine(first.id)
        second_antoine = self._properties.get_antoine(second.id)
        ordered = sorted(
            ((first, first_antoine), (second, second_antoine)),
            key=lambda item: item[1].normal_boiling_point_c,
        )
        (
            (more_volatile, more_volatile_antoine),
            (less_volatile, less_volatile_antoine),
        ) = ordered
        return solve_ideal_equilibrium(
            more_volatile,
            less_volatile,
            more_volatile_antoine,
            less_volatile_antoine,
            pressure_kpa,
        )

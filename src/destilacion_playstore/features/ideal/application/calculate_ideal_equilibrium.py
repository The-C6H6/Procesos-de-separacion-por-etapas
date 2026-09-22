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
        return solve_ideal_equilibrium(
            first,
            second,
            self._properties.get_antoine(first.id),
            self._properties.get_antoine(second.id),
            pressure_kpa,
        )

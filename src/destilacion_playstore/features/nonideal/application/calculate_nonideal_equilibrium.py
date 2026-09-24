from destilacion_playstore.core.exceptions import (
    InvalidComponentSelectionError,
    PairNotAvailableError,
)
from destilacion_playstore.domain.components.models import Component
from destilacion_playstore.features.nonideal.domain.models import (
    NonidealEquilibriumResult,
)
from destilacion_playstore.features.nonideal.domain.solver import (
    solve_nonideal_equilibrium,
)
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.interaction_repository import (
    InteractionRepository,
)
from destilacion_playstore.infrastructure.database.property_repository import (
    PropertyRepository,
)


class CalculateNonidealEquilibrium:
    def __init__(
        self,
        components: ComponentRepository,
        properties: PropertyRepository,
        interactions: InteractionRepository,
    ) -> None:
        self._components = components
        self._properties = properties
        self._interactions = interactions

    def _ready_pair_ids(self) -> tuple[tuple[int, int], ...]:
        return tuple(
            (pair.component_1_id, pair.component_2_id)
            for pair in self._interactions.list_ready_pairs()
        )

    def list_components(self) -> tuple[Component, ...]:
        component_ids = {
            component_id
            for pair in self._ready_pair_ids()
            for component_id in pair
        }
        return tuple(
            sorted(
                (self._components.get(component_id) for component_id in component_ids),
                key=lambda component: component.name_es.casefold(),
            )
        )

    def list_compatible_components(
        self,
        component_1: int | str,
    ) -> tuple[Component, ...]:
        first = self._components.get(component_1)
        partner_ids = {
            right if left == first.id else left
            for left, right in self._ready_pair_ids()
            if first.id in (left, right)
        }
        return tuple(
            sorted(
                (self._components.get(component_id) for component_id in partner_ids),
                key=lambda component: component.name_es.casefold(),
            )
        )

    def execute(
        self,
        component_1: int | str,
        component_2: int | str,
        pressure_kpa: float,
    ) -> NonidealEquilibriumResult:
        first = self._components.get(component_1)
        second = self._components.get(component_2)
        if first.id == second.id:
            raise InvalidComponentSelectionError(
                "Selecciona dos componentes diferentes"
            )

        compatible_ids = {
            component.id for component in self.list_compatible_components(first.id)
        }
        if second.id not in compatible_ids:
            raise PairNotAvailableError(
                "El segundo componente no es compatible con el primero"
            )

        first_antoine = self._properties.get_antoine(first.id)
        second_antoine = self._properties.get_antoine(second.id)
        ordered = sorted(
            ((first, first_antoine), (second, second_antoine)),
            key=lambda item: item[1].normal_boiling_point_c,
        )
        (component_a, antoine_a), (component_b, antoine_b) = ordered
        van_laar = self._interactions.get_van_laar_pair(
            component_a.id,
            component_b.id,
        )
        return solve_nonideal_equilibrium(
            component_a=component_a,
            component_b=component_b,
            antoine_a=antoine_a,
            antoine_b=antoine_b,
            van_laar=van_laar,
            pressure_kpa=pressure_kpa,
            selected_component_1=first,
            selected_component_2=second,
        )

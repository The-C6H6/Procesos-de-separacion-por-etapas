from destilacion_playstore.core.exceptions import (
    InvalidComponentSelectionError,
    PairNotAvailableError,
    PropertyNotAvailableError,
)
from destilacion_playstore.domain.components.models import Component
from destilacion_playstore.features.mccabe_thiele.domain.equilibrium import (
    IdealEquilibriumModel,
    NonidealEquilibriumModel,
    order_components_by_boiling_point,
)
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    McCabeThieleResult,
)
from destilacion_playstore.features.mccabe_thiele.domain.solver import (
    solve_mccabe_thiele,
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


class CalculateMcCabeThiele:
    def __init__(
        self,
        components: ComponentRepository,
        properties: PropertyRepository,
        interactions: InteractionRepository,
    ) -> None:
        self._components = components
        self._properties = properties
        self._interactions = interactions

    def _nonideal_pair_ids(self) -> tuple[tuple[int, int], ...]:
        return tuple(
            (pair.component_1_id, pair.component_2_id)
            for pair in self._interactions.list_mccabe_ready_pairs()
        )

    def list_components(self, kind: EquilibriumKind) -> tuple[Component, ...]:
        if kind is EquilibriumKind.IDEAL:
            return self._components.list_mccabe_components()
        ids = {identifier for pair in self._nonideal_pair_ids() for identifier in pair}
        return tuple(
            sorted(
                (self._components.get(identifier) for identifier in ids),
                key=lambda component: component.name_es.casefold(),
            )
        )

    def list_compatible_components(
        self,
        kind: EquilibriumKind,
        component_1: int | str,
    ) -> tuple[Component, ...]:
        first = self._components.get(component_1)
        if kind is EquilibriumKind.IDEAL:
            return tuple(
                component
                for component in self._components.list_mccabe_components()
                if component.id != first.id
            )
        partner_ids = {
            right if left == first.id else left
            for left, right in self._nonideal_pair_ids()
            if first.id in (left, right)
        }
        return tuple(
            sorted(
                (self._components.get(identifier) for identifier in partner_ids),
                key=lambda component: component.name_es.casefold(),
            )
        )

    def execute(self, inputs: McCabeInputs) -> McCabeThieleResult:
        first = self._components.get(inputs.component_1)
        second = self._components.get(inputs.component_2)
        if first.id == second.id:
            raise InvalidComponentSelectionError(
                "Selecciona dos componentes diferentes"
            )
        if not self._components.get_capabilities(first.id).mccabe_full_available:
            raise PropertyNotAvailableError(
                f"Propiedades completas no disponibles para: {first.name_es}"
            )
        if not self._components.get_capabilities(second.id).mccabe_full_available:
            raise PropertyNotAvailableError(
                f"Propiedades completas no disponibles para: {second.name_es}"
            )
        if second.id not in {
            component.id
            for component in self.list_compatible_components(
                inputs.equilibrium_kind,
                first.id,
            )
        }:
            raise PairNotAvailableError(
                "El segundo componente no es compatible con el primero"
            )

        first_antoine = self._properties.get_antoine(first.id)
        second_antoine = self._properties.get_antoine(second.id)
        (component_a, antoine_a), (component_b, antoine_b) = (
            order_components_by_boiling_point(
                first,
                second,
                first_antoine,
                second_antoine,
                inputs.pressure_kpa,
            )
        )
        thermophysical_a = self._properties.get_thermophysical(component_a.id)
        thermophysical_b = self._properties.get_thermophysical(component_b.id)
        van_laar = None
        if inputs.equilibrium_kind is EquilibriumKind.IDEAL:
            model = IdealEquilibriumModel(
                component_a,
                component_b,
                antoine_a,
                antoine_b,
                inputs.pressure_kpa,
            )
        else:
            van_laar = self._interactions.get_van_laar_pair(
                component_a.id,
                component_b.id,
            )
            model = NonidealEquilibriumModel(
                component_a,
                component_b,
                antoine_a,
                antoine_b,
                van_laar,
                inputs.pressure_kpa,
            )
        return solve_mccabe_thiele(
            inputs=inputs,
            model=model,
            selected_component_1=first,
            selected_component_2=second,
            antoine_a=antoine_a,
            antoine_b=antoine_b,
            thermophysical_a=thermophysical_a,
            thermophysical_b=thermophysical_b,
            van_laar=van_laar,
        )

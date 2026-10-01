"""Prepare reusable ternary equilibrium data for calculation use cases."""

from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import TernarySystemInputs


class PrepareTernaryEquilibrium:
    def execute(self, inputs: TernarySystemInputs) -> TernaryEquilibriumModel:
        return TernaryEquilibriumModel(build_equilibrium_system(inputs))

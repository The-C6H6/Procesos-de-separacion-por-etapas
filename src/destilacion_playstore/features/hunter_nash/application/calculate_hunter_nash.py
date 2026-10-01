"""Calculate a Hunter-Nash cascade using a prepared ternary model."""

from destilacion_playstore.features.hunter_nash.domain.equilibrium import TernaryEquilibriumModel
from destilacion_playstore.features.hunter_nash.domain.hunter_nash import solve_hunter_nash
from destilacion_playstore.features.hunter_nash.domain.models import HunterNashInputs, HunterNashResult


class CalculateHunterNash:
    def execute(self, model: TernaryEquilibriumModel, inputs: HunterNashInputs) -> HunterNashResult:
        return solve_hunter_nash(model, inputs)

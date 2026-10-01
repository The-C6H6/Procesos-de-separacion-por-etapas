"""Calculate one equilibrium stage using a prepared ternary model."""

from destilacion_playstore.features.hunter_nash.domain.equilibrium import TernaryEquilibriumModel
from destilacion_playstore.features.hunter_nash.domain.models import SingleStageInputs, SingleStageResult
from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage


class CalculateSingleStage:
    def execute(self, model: TernaryEquilibriumModel, inputs: SingleStageInputs) -> SingleStageResult:
        return solve_single_stage(model, inputs)

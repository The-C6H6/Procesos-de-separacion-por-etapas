from dataclasses import dataclass

from destilacion_playstore.domain.components.models import AntoineParameters, Component


@dataclass(frozen=True, slots=True)
class IdealEquilibriumPoint:
    temperature_c: float
    psat_a_kpa: float
    psat_b_kpa: float
    x_a: float
    y_a: float
    alpha: float


@dataclass(frozen=True, slots=True)
class IdealEquilibriumResult:
    component_a: Component
    component_b: Component
    antoine_a: AntoineParameters
    antoine_b: AntoineParameters
    pressure_kpa: float
    boiling_a_c: float
    boiling_b_c: float
    nominal_step_c: float
    points: tuple[IdealEquilibriumPoint, ...]
    warnings: tuple[str, ...] = ()

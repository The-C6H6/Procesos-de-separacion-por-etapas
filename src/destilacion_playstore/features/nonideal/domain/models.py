from dataclasses import dataclass

from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    VanLaarPair,
)


@dataclass(frozen=True, slots=True)
class NonidealEquilibriumPoint:
    x_a: float
    x_b: float
    gamma_a: float
    gamma_b: float
    temperature_c: float
    psat_a_kpa: float
    psat_b_kpa: float
    y_a: float
    y_b: float
    residual_kpa: float


@dataclass(frozen=True, slots=True)
class NonidealEquilibriumResult:
    selected_component_1: Component
    selected_component_2: Component
    component_a: Component
    component_b: Component
    antoine_a: AntoineParameters
    antoine_b: AntoineParameters
    van_laar: VanLaarPair
    pressure_kpa: float
    common_t_min_c: float
    common_t_max_c: float
    points: tuple[NonidealEquilibriumPoint, ...]
    warnings: tuple[str, ...] = ()

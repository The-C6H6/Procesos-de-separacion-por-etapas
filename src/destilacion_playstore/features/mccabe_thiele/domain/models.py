from dataclasses import dataclass
from enum import StrEnum

from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    ThermophysicalProperties,
    VanLaarPair,
)


class EquilibriumKind(StrEnum):
    IDEAL = "ideal"
    NONIDEAL = "nonideal"


class RefluxMode(StrEnum):
    DIRECT = "direct"
    MULTIPLE = "multiple"


class ThermalState(StrEnum):
    SUBCOOLED_LIQUID = "subcooled_liquid"
    SATURATED_LIQUID = "saturated_liquid"
    TWO_PHASE = "two_phase"
    SATURATED_VAPOR = "saturated_vapor"
    SUPERHEATED_VAPOR = "superheated_vapor"


@dataclass(frozen=True, slots=True)
class McCabeInputs:
    component_1: int | str
    component_2: int | str
    equilibrium_kind: EquilibriumKind
    pressure_kpa: float
    feed_flow_kmol_h: float
    feed_z_a: float
    feed_temperature_c: float
    distillate_x_a: float
    bottoms_x_a: float
    reflux_mode: RefluxMode
    reflux_value: float


@dataclass(frozen=True, slots=True)
class McCabeEquilibriumPoint:
    x_a: float
    y_a: float
    temperature_c: float


@dataclass(frozen=True, slots=True)
class FlashResult:
    vapor_fraction: float
    x_a: float
    x_b: float
    y_a: float
    y_b: float
    k_a: float
    k_b: float


@dataclass(frozen=True, slots=True)
class FeedCondition:
    bubble_temperature_c: float
    dew_temperature_c: float
    thermal_state: ThermalState
    hlf_kj_kmol: float
    hvf_kj_kmol: float
    hf_kj_kmol: float
    q: float
    flash: FlashResult | None = None


@dataclass(frozen=True, slots=True)
class OperatingLine:
    name: str
    slope: float | None
    intercept: float | None
    vertical_x: float | None = None

    def y(self, x_value: float) -> float:
        if self.slope is None or self.intercept is None:
            raise ValueError(f"La línea {self.name} es vertical")
        return self.slope * x_value + self.intercept


@dataclass(frozen=True, slots=True)
class FeedLine:
    line: OperatingLine
    pinch_x: float | None = None
    pinch_y: float | None = None


@dataclass(frozen=True, slots=True)
class RefluxResult:
    pinch_x: float
    pinch_y: float
    minimum_line: OperatingLine
    r_min: float
    r_operating: float


@dataclass(frozen=True, slots=True)
class OperatingLines:
    feed_line: OperatingLine
    rectifying: OperatingLine
    stripping: OperatingLine
    intersection_x: float
    intersection_y: float


@dataclass(frozen=True, slots=True)
class StageStep:
    stage_number: int
    start_x: float
    start_y: float
    equilibrium_x: float
    equilibrium_y: float
    operating_y: float
    section: str
    operating_line: str
    residual: float
    is_feed_stage: bool
    is_final: bool
    is_reboiler: bool


@dataclass(frozen=True, slots=True)
class McCabeThieleResult:
    inputs: McCabeInputs
    selected_component_1: Component
    selected_component_2: Component
    component_a: Component
    component_b: Component
    antoine_a: AntoineParameters
    antoine_b: AntoineParameters
    thermophysical_a: ThermophysicalProperties
    thermophysical_b: ThermophysicalProperties
    van_laar: VanLaarPair | None
    equilibrium_points: tuple[McCabeEquilibriumPoint, ...]
    distillate_flow_kmol_h: float
    bottoms_flow_kmol_h: float
    feed_condition: FeedCondition
    reflux: RefluxResult
    operating_lines: OperatingLines
    stages: tuple[StageStep, ...]
    warnings: tuple[str, ...] = ()

    @property
    def net(self) -> int:
        return len(self.stages)

    @property
    def npt(self) -> int:
        return max(0, self.net - 1)

    @property
    def feed_stage(self) -> int | None:
        return next(
            (step.stage_number for step in self.stages if step.is_feed_stage),
            None,
        )


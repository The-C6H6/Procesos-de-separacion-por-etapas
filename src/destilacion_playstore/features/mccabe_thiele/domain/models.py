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


class MinimumRefluxCandidateKind(StrEnum):
    FEED_PINCH = "feed_pinch"
    RECTIFYING_TANGENCY = "rectifying_tangency"
    STRIPPING_TANGENCY = "stripping_tangency"


class MinimumRefluxCandidateStatus(StrEnum):
    DISCOVERED = "discovered"
    APPLICABLE = "applicable"
    REJECTED = "rejected"


class MinimumRefluxConstraint(StrEnum):
    FEED_PINCH = "feed_pinch"
    RECTIFYING_TANGENCY = "rectifying_tangency"
    STRIPPING_TANGENCY = "stripping_tangency"
    INTERNAL_RECTIFYING_LIQUID_FLOW = "internal_rectifying_liquid_flow"
    INTERNAL_RECTIFYING_VAPOR_FLOW = "internal_rectifying_vapor_flow"
    INTERNAL_STRIPPING_LIQUID_FLOW = "internal_stripping_liquid_flow"
    INTERNAL_STRIPPING_VAPOR_FLOW = "internal_stripping_vapor_flow"
    GLOBAL_OPERATING_GEOMETRY = "global_operating_geometry"


class CandidateRejectionReason(StrEnum):
    NONFINITE_VALUE = "nonfinite_value"
    COORDINATE_OUT_OF_DOMAIN = "coordinate_out_of_domain"
    NEGATIVE_REFLUX = "negative_reflux"
    NEGATIVE_RECTIFYING_LIQUID_FLOW = "negative_rectifying_liquid_flow"
    NEGATIVE_RECTIFYING_VAPOR_FLOW = "negative_rectifying_vapor_flow"
    NEGATIVE_STRIPPING_LIQUID_FLOW = "negative_stripping_liquid_flow"
    NEGATIVE_STRIPPING_VAPOR_FLOW = "negative_stripping_vapor_flow"
    INVALID_FEED_INTERSECTION = "invalid_feed_intersection"
    INVALID_RECTIFYING_GEOMETRY = "invalid_rectifying_geometry"
    INVALID_STRIPPING_GEOMETRY = "invalid_stripping_geometry"
    WRONG_SECTION = "wrong_section"
    AZEOTROPIC_BARRIER = "azeotropic_barrier"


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
class FeedThermodynamicAudit:
    cp_liquid_feed_kj_kmol_k: float
    cp_vapor_feed_kj_kmol_k: float
    latent_heat_feed_kj_kmol: float
    flash_cp_liquid_kj_kmol_k: float | None = None
    flash_cp_vapor_kj_kmol_k: float | None = None
    flash_latent_heat_kj_kmol: float | None = None
    flash_liquid_enthalpy_kj_kmol: float | None = None
    flash_vapor_enthalpy_kj_kmol: float | None = None


@dataclass(frozen=True, slots=True)
class FeedCondition:
    bubble_temperature_c: float
    dew_temperature_c: float
    thermal_state: ThermalState
    hlf_kj_kmol: float
    hvf_kj_kmol: float
    hf_kj_kmol: float
    q: float
    audit: FeedThermodynamicAudit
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
class MinimumRefluxCandidate:
    kind: MinimumRefluxCandidateKind
    section: str
    r_value: float
    x: float | None
    y: float | None
    status: MinimumRefluxCandidateStatus
    rejection_reason: CandidateRejectionReason | None = None

    def __post_init__(self) -> None:
        has_reason = self.rejection_reason is not None
        if self.status is MinimumRefluxCandidateStatus.REJECTED:
            if not has_reason:
                raise ValueError("A rejected candidate requires a rejection reason")
        elif has_reason:
            raise ValueError("Only a rejected candidate may have a rejection reason")


@dataclass(frozen=True, slots=True)
class InternalFlows:
    liquid_rectifying_kmol_h: float
    vapor_rectifying_kmol_h: float
    liquid_stripping_kmol_h: float
    vapor_stripping_kmol_h: float


@dataclass(frozen=True, slots=True)
class RefluxFlowLimits:
    r_liquid_rectifying: float
    r_vapor_rectifying: float
    r_liquid_stripping: float
    r_vapor_stripping: float
    r_min_flow: float
    controlling_constraint: MinimumRefluxConstraint


@dataclass(frozen=True, slots=True)
class OperatingGeometryAssessment:
    is_feasible: bool
    feed_intersection_x: float | None
    feed_intersection_y: float | None
    minimum_rectifying_margin: float | None
    minimum_stripping_margin: float | None
    failure_reason: str | None


@dataclass(frozen=True, slots=True)
class MinimumRefluxResult:
    candidates: tuple[MinimumRefluxCandidate, ...]
    r_min_pinch: float | None
    r_min_tangency: float | None
    r_min_flow: float
    r_min_effective: float
    controlling_constraint: MinimumRefluxConstraint
    minimum_line: OperatingLine
    flow_limits: RefluxFlowLimits


@dataclass(frozen=True, slots=True)
class OperatingRefluxResult:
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
    minimum_reflux: MinimumRefluxResult
    operating_reflux: OperatingRefluxResult
    internal_flows_at_operating_reflux: InternalFlows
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


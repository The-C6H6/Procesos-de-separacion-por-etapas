"""Immutable domain contracts for ternary liquid-liquid extraction."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from numbers import Real

from .tolerances import COMPOSITION_TOL, flow_values_within_tolerance


class ComponentKey(StrEnum):
    A = "A"
    B = "B"
    C = "C"


class ComponentRole(StrEnum):
    SOLUTE = "solute"
    EXTRACTION_SOLVENT = "extraction_solvent"
    CARRIER = "carrier"


class BinodalBranch(StrEnum):
    EXTRACT = "extract"
    RAFFINATE = "raffinate"


class TieLineOrigin(StrEnum):
    EXPERIMENTAL = "experimental"
    INTERPOLATED = "interpolated"
    EXTRAPOLATED = "extrapolated"


class PlaitPointOrigin(StrEnum):
    EXPERIMENTAL = "experimental"
    ESTIMATED = "estimated"


class TieLineQuery(StrEnum):
    SEGMENT = "segment"
    INFINITE_LINE = "infinite_line"


class SolventMode(StrEnum):
    DIRECT = "direct"
    MINIMUM_MULTIPLE = "minimum_multiple"


class CandidateStatus(StrEnum):
    DISCOVERED = "discovered"
    APPLICABLE = "applicable"
    REJECTED = "rejected"


class CandidateRejectionReason(StrEnum):
    NONFINITE_VALUE = "nonfinite_value"
    INVALID_GEOMETRY = "invalid_geometry"
    OUT_OF_DOMAIN = "out_of_domain"
    INFEASIBLE_BALANCE = "infeasible_balance"
    WRONG_EXTENSION_DIRECTION = "wrong_extension_direction"
    PARALLEL_LINES = "parallel_lines"
    NONPOSITIVE_LEVER_FLOW = "nonpositive_lever_flow"


@dataclass(frozen=True, slots=True)
class TernaryComposition:
    a: float
    b: float
    c: float

    def __post_init__(self) -> None:
        values = (self.a, self.b, self.c)
        if any(
            isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value)
            for value in values
        ):
            raise ValueError("Ternary fractions must be finite numbers")
        if any(value < 0.0 or value > 1.0 for value in values):
            raise ValueError("Ternary fractions must be between zero and one")
        if abs(sum(values) - 1.0) > COMPOSITION_TOL:
            raise ValueError("Ternary fractions must sum to one")

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.a, self.b, self.c)


@dataclass(frozen=True, slots=True)
class CartesianPoint:
    """A finite point in the diagram plane, including points outside the simplex."""

    x: float
    y: float

    def __post_init__(self) -> None:
        if any(
            isinstance(value, bool)
            or not isinstance(value, Real)
            or not isfinite(value)
            for value in (self.x, self.y)
        ):
            raise ValueError("Cartesian coordinates must be finite numbers")


@dataclass(frozen=True, slots=True)
class ComponentNames:
    a: str
    b: str
    c: str

    def as_tuple(self) -> tuple[str, str, str]:
        return (self.a, self.b, self.c)


@dataclass(frozen=True, slots=True)
class ComponentRoleMap:
    solute: ComponentKey
    extraction_solvent: ComponentKey
    carrier: ComponentKey

    def __post_init__(self) -> None:
        if any(
            not isinstance(key, ComponentKey)
            for key in (self.solute, self.extraction_solvent, self.carrier)
        ):
            raise ValueError("Component roles must use A/B/C keys")
        if len({self.solute, self.extraction_solvent, self.carrier}) != 3:
            raise ValueError("Component roles must map to distinct A/B/C keys")

    def key_for(self, role: ComponentRole) -> ComponentKey:
        return {
            ComponentRole.SOLUTE: self.solute,
            ComponentRole.EXTRACTION_SOLVENT: self.extraction_solvent,
            ComponentRole.CARRIER: self.carrier,
        }[role]

    def role_for(self, key: ComponentKey) -> ComponentRole:
        return {
            self.solute: ComponentRole.SOLUTE,
            self.extraction_solvent: ComponentRole.EXTRACTION_SOLVENT,
            self.carrier: ComponentRole.CARRIER,
        }[key]

    def to_abc(self, role_values: tuple[float, float, float]) -> tuple[float, float, float]:
        values = dict(zip(ComponentRole, role_values, strict=True))
        return tuple(values[self.role_for(key)] for key in ComponentKey)

    def from_abc(self, abc_values: tuple[float, float, float]) -> tuple[float, float, float]:
        values = dict(zip(ComponentKey, abc_values, strict=True))
        return tuple(values[self.key_for(role)] for role in ComponentRole)


@dataclass(frozen=True, slots=True)
class ExperimentalTieLine:
    extract: TernaryComposition
    raffinate: TernaryComposition


@dataclass(frozen=True, slots=True)
class PlaitPoint:
    composition: TernaryComposition
    origin: PlaitPointOrigin = PlaitPointOrigin.ESTIMATED
    residual: float | None = None

    def __post_init__(self) -> None:
        if self.residual is None:
            return
        if (
            isinstance(self.residual, bool)
            or not isinstance(self.residual, Real)
            or not isfinite(self.residual)
            or self.residual < 0.0
        ):
            raise ValueError("Plait-point residual must be finite and nonnegative")


@dataclass(frozen=True, slots=True)
class TernarySystemInputs:
    names: ComponentNames
    roles: ComponentRoleMap
    tie_lines: tuple[ExperimentalTieLine, ...]
    explicit_plait_point: TernaryComposition | None = None
    solubility_points: tuple[TernaryComposition, ...] = ()


@dataclass(frozen=True, slots=True)
class BinodalOrderingAudit:
    original_to_ordered_indices: tuple[int, ...]
    ordered_points: tuple[TernaryComposition, ...]
    extract_branch_points: tuple[TernaryComposition, ...]
    raffinate_branch_points: tuple[TernaryComposition, ...]
    split_index: int
    direction: str
    source_row_indices: tuple[int, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TieLineOrderingAudit:
    original_to_ordered_indices: tuple[int, ...]
    parameters: tuple[float, ...]
    warnings: tuple[str, ...] = ()
    ordered_tie_lines: tuple[ExperimentalTieLine, ...] = ()
    direction: str = "forward"
    joint_distances: tuple[float, ...] = ()
    source_row_indices: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class TieLineProjectionAudit:
    tie_line: ExperimentalTieLine
    extract_parameter: float
    raffinate_parameter: float
    extract_residual: float
    raffinate_residual: float

    def __post_init__(self) -> None:
        values = (self.extract_parameter, self.raffinate_parameter)
        residuals = (self.extract_residual, self.raffinate_residual)
        if not isinstance(self.tie_line, ExperimentalTieLine):
            raise ValueError("Projection audit requires its original experimental tie line")
        if any(
            isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value)
            for value in (*values, *residuals)
        ) or any(value < 0.0 for value in residuals):
            raise ValueError("Projection parameters and residuals must be finite; residuals must be nonnegative")


@dataclass(frozen=True, slots=True)
class TernaryEquilibriumSystem:
    inputs: TernarySystemInputs
    ordered_tie_lines: tuple[ExperimentalTieLine, ...]
    ordering_audit: TieLineOrderingAudit
    plait_point: PlaitPoint | None
    warnings: tuple[str, ...] = ()
    plait_continuation_reliable: bool = False
    plait_closure_parameter: float | None = None
    binodal_ordering_audit: BinodalOrderingAudit | None = None
    tie_line_projection_audit: tuple[TieLineProjectionAudit, ...] = ()
    binodal_extract_samples: tuple[TernaryComposition, ...] = ()
    binodal_raffinate_samples: tuple[TernaryComposition, ...] = ()

    def __post_init__(self) -> None:
        for name, samples in (
            ("extract", self.binodal_extract_samples),
            ("raffinate", self.binodal_raffinate_samples),
        ):
            if not isinstance(samples, tuple) or any(
                not isinstance(sample, TernaryComposition) for sample in samples
            ):
                raise ValueError(f"Binodal {name} drawing samples must be an immutable composition tuple")


@dataclass(frozen=True, slots=True)
class TernaryLine:
    start: TernaryComposition
    end: TernaryComposition


@dataclass(frozen=True, slots=True)
class CartesianLine:
    start: CartesianPoint
    end: CartesianPoint


@dataclass(frozen=True, slots=True)
class ResolvedTieLine:
    extract: TernaryComposition
    raffinate: TernaryComposition
    origin: TieLineOrigin
    query: TernaryComposition | None = None
    parameter: float | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BranchIntersection:
    branch: BinodalBranch
    composition: TernaryComposition
    residual: float
    parameter: float
    origin: TieLineOrigin


@dataclass(frozen=True, slots=True)
class SingleStageInputs:
    feed_flow_kg_h: float
    feed: TernaryComposition
    solvent_flow_kg_h: float
    solvent: TernaryComposition


@dataclass(frozen=True, slots=True)
class SingleStageResult:
    inputs: SingleStageInputs
    system: TernaryEquilibriumSystem
    mixture: TernaryComposition
    equilibrium_line: ResolvedTieLine
    extract_flow_kg_h: float
    raffinate_flow_kg_h: float
    global_balance_residual: float
    component_balance_residuals: tuple[float, float, float]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MinimumSolventCandidate:
    status: CandidateStatus
    extract: TernaryComposition | None = None
    mixture: TernaryComposition | None = None
    solvent_flow_kg_h: float | None = None
    residual_kg_h: float | None = None
    rejection_reason: CandidateRejectionReason | None = None
    external_mixture: CartesianPoint | None = None
    feed_tie_line: ResolvedTieLine | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, CandidateStatus):
            raise ValueError("Candidate status must be explicit")
        has_reason = self.rejection_reason is not None
        if (self.status is CandidateStatus.REJECTED) != has_reason:
            raise ValueError("Only rejected candidates require a rejection reason")
        if self.status is CandidateStatus.APPLICABLE:
            if (
                not isinstance(self.extract, TernaryComposition)
                or not isinstance(self.mixture, TernaryComposition)
                or isinstance(self.solvent_flow_kg_h, bool)
                or not isinstance(self.solvent_flow_kg_h, Real)
                or not isfinite(self.solvent_flow_kg_h)
                or self.solvent_flow_kg_h <= 0.0
                or isinstance(self.residual_kg_h, bool)
                or not isinstance(self.residual_kg_h, Real)
                or not isfinite(self.residual_kg_h)
                or self.residual_kg_h < 0.0
            ):
                raise ValueError("Applicable candidates require physical points, positive solvent, and a finite residual")
            if self.external_mixture is not None:
                raise ValueError("Applicable candidate mixture must be a physical composition")
        if self.external_mixture is not None and not isinstance(self.external_mixture, CartesianPoint):
            raise ValueError("External candidate mixture must remain Cartesian")
        if self.feed_tie_line is not None and not isinstance(self.feed_tie_line, ResolvedTieLine):
            raise ValueError("Candidate feed tie line must be a resolved equilibrium line")


@dataclass(frozen=True, slots=True)
class MinimumSolventResult:
    candidates: tuple[MinimumSolventCandidate, ...]
    controlling_kg_h: float
    controlling_candidate_index: int
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.candidates, tuple) or not self.candidates or any(
            not isinstance(candidate, MinimumSolventCandidate)
            or candidate.status is CandidateStatus.DISCOVERED
            for candidate in self.candidates
        ):
            raise ValueError("Minimum-solvent results require terminal audited candidates")
        if (
            isinstance(self.controlling_candidate_index, bool)
            or not isinstance(self.controlling_candidate_index, int)
            or not 0 <= self.controlling_candidate_index < len(self.candidates)
        ):
            raise ValueError("Controlling candidate index is invalid")
        controlling = self.candidates[self.controlling_candidate_index]
        if controlling.status is not CandidateStatus.APPLICABLE:
            raise ValueError("Controlling minimum must identify an applicable candidate")
        if (
            isinstance(self.controlling_kg_h, bool)
            or not isinstance(self.controlling_kg_h, Real)
            or not isfinite(self.controlling_kg_h)
            or self.controlling_kg_h <= 0.0
            or not flow_values_within_tolerance(
                self.controlling_kg_h, controlling.solvent_flow_kg_h
            )
        ):
            raise ValueError("Controlling minimum must match its candidate solvent flow within tolerance")
        applicable_flows = tuple(
            candidate.solvent_flow_kg_h
            for candidate in self.candidates
            if candidate.status is CandidateStatus.APPLICABLE
        )
        if not applicable_flows:
            raise ValueError("Minimum-solvent results require an applicable candidate")
        greatest = max(applicable_flows)
        if self.controlling_kg_h != greatest:
            raise ValueError("Effective controlling minimum must equal the greatest applicable flow")
        first_greatest_index = next(
            index
            for index, candidate in enumerate(self.candidates)
            if candidate.status is CandidateStatus.APPLICABLE
            and flow_values_within_tolerance(greatest, candidate.solvent_flow_kg_h)
        )
        if self.controlling_candidate_index != first_greatest_index:
            raise ValueError("Tied controlling candidates must resolve to the first deduplicated candidate")


@dataclass(frozen=True, slots=True)
class HunterNashInputs:
    feed_flow_kg_h: float
    feed: TernaryComposition
    solvent_mode: SolventMode
    solvent_value: float
    solvent: TernaryComposition
    target_raffinate_solute_fraction: float


@dataclass(frozen=True, slots=True)
class HunterNashStage:
    number: int
    extract: TernaryComposition
    raffinate: TernaryComposition
    tie_line_origin: TieLineOrigin | None = None
    tie_line_parameter: float | None = None
    residuals_kg_h: tuple[float, float, float] = (0.0, 0.0, 0.0)
    extract_flow_kg_h: float | None = None
    raffinate_flow_kg_h: float | None = None
    global_balance_residual_kg_h: float = 0.0
    next_extract: TernaryComposition | None = None
    operating_point: CartesianPoint | None = None
    operating_line_parameter: float | None = None
    geometric_residual: float | None = None
    equilibrium_residual: float | None = None
    is_final: bool = True

    def __post_init__(self) -> None:
        if isinstance(self.number, bool) or not isinstance(self.number, int) or self.number < 1:
            raise ValueError("Hunter-Nash stage number must be a positive integer")
        if not isinstance(self.extract, TernaryComposition) or not isinstance(self.raffinate, TernaryComposition):
            raise ValueError("Hunter-Nash stages require physical extract and raffinate compositions")
        if not isinstance(self.tie_line_origin, TieLineOrigin):
            raise ValueError("Hunter-Nash stages require equilibrium provenance")
        if (
            isinstance(self.tie_line_parameter, bool)
            or not isinstance(self.tie_line_parameter, Real)
            or not isfinite(self.tie_line_parameter)
        ):
            raise ValueError("Hunter-Nash stages require a finite equilibrium parameter")
        if not isinstance(self.is_final, bool):
            raise ValueError("Final-stage flag must be boolean")
        if self.next_extract is not None and not isinstance(self.next_extract, TernaryComposition):
            raise ValueError("Next extract must be a physical composition")
        if self.operating_point is not None and not isinstance(self.operating_point, CartesianPoint):
            raise ValueError("Stage operating point must be Cartesian")
        for name, residual in (
            ("equilibrium", self.equilibrium_residual),
            ("geometric", self.geometric_residual),
        ):
            if residual is not None and (
                isinstance(residual, bool)
                or not isinstance(residual, Real)
                or not isfinite(residual)
                or residual < 0.0
            ):
                raise ValueError(f"Stage {name} residual must be finite and nonnegative")
        if self.equilibrium_residual is None:
            raise ValueError("Hunter-Nash stages require an equilibrium residual")
        operating_audit = (
            self.next_extract,
            self.operating_point,
            self.operating_line_parameter,
            self.geometric_residual,
        )
        if self.is_final and any(value is not None for value in operating_audit):
            raise ValueError("Final Hunter-Nash stage cannot store a fractional or next-stage construction")
        if not self.is_final and any(value is None for value in operating_audit):
            raise ValueError("Nonfinal Hunter-Nash stages require complete operating-line audit data")
        if self.operating_line_parameter is not None and (
            isinstance(self.operating_line_parameter, bool)
            or not isinstance(self.operating_line_parameter, Real)
            or not isfinite(self.operating_line_parameter)
        ):
            raise ValueError("Operating-line parameter must be finite")
        if len(self.residuals_kg_h) != 3 or any(
            isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value)
            for value in (*self.residuals_kg_h, self.global_balance_residual_kg_h)
        ):
            raise ValueError("Stage balance residuals must be finite")
        for flow in (self.extract_flow_kg_h, self.raffinate_flow_kg_h):
            if flow is not None and (
                isinstance(flow, bool) or not isinstance(flow, Real) or not isfinite(flow) or flow < 0.0
            ):
                raise ValueError("Stage phase flows must be finite and nonnegative")


@dataclass(frozen=True, slots=True)
class HunterNashDesignConstruction:
    """Preserve the target-based graphical construction before stage reconciliation."""

    target_raffinate: TernaryComposition
    mixture: TernaryComposition
    first_extract: TernaryComposition
    operating_point: CartesianPoint
    stages: tuple[HunterNashStage, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.stages, tuple) or not self.stages:
            raise ValueError("Hunter-Nash design construction requires at least one stage")
        if any(not isinstance(stage, HunterNashStage) for stage in self.stages):
            raise ValueError("Hunter-Nash design construction requires valid stages")


@dataclass(frozen=True, slots=True)
class HunterNashResult:
    inputs: HunterNashInputs
    system: TernaryEquilibriumSystem
    target_raffinate: TernaryComposition
    minimum_solvent: MinimumSolventResult
    operating_solvent_kg_h: float
    mixture: TernaryComposition
    first_extract: TernaryComposition
    stages: tuple[HunterNashStage, ...]
    operating_point: CartesianPoint
    warnings: tuple[str, ...] = ()
    overall_global_balance_residual_kg_h: float = 0.0
    overall_component_balance_residuals_kg_h: tuple[float, float, float] = (0.0, 0.0, 0.0)
    design_construction: HunterNashDesignConstruction | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.stages, tuple) or not self.stages:
            raise ValueError("Hunter-Nash result requires at least one stage")
        values = (self.overall_global_balance_residual_kg_h, *self.overall_component_balance_residuals_kg_h)
        if len(self.overall_component_balance_residuals_kg_h) != 3 or any(
            isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value)
            for value in values
        ):
            raise ValueError("Overall Hunter-Nash balance residuals must be finite")

    @property
    def stage_count(self) -> int:
        return len(self.stages)

    @property
    def achieved_raffinate(self) -> TernaryComposition:
        """Return the final full-stage raffinate composition actually achieved."""
        return self.stages[-1].raffinate

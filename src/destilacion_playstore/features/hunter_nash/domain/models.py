"""Immutable domain contracts for ternary liquid-liquid extraction."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from numbers import Real

from .tolerances import COMPOSITION_TOL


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
class TernaryEquilibriumSystem:
    inputs: TernarySystemInputs
    ordered_tie_lines: tuple[ExperimentalTieLine, ...]
    ordering_audit: TieLineOrderingAudit
    plait_point: PlaitPoint | None
    warnings: tuple[str, ...] = ()
    plait_continuation_reliable: bool = False
    plait_closure_parameter: float | None = None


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

    def __post_init__(self) -> None:
        if not isinstance(self.status, CandidateStatus):
            raise ValueError("Candidate status must be explicit")
        has_reason = self.rejection_reason is not None
        if (self.status is CandidateStatus.REJECTED) != has_reason:
            raise ValueError("Only rejected candidates require a rejection reason")


@dataclass(frozen=True, slots=True)
class MinimumSolventResult:
    candidates: tuple[MinimumSolventCandidate, ...]
    controlling_kg_h: float
    controlling_candidate_index: int
    warnings: tuple[str, ...] = ()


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

    @property
    def stage_count(self) -> int:
        return len(self.stages)

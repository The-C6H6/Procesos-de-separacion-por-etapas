from collections.abc import Iterable


class ComponentNotFoundError(LookupError):
    """Raised when a component identifier has no database match."""


class PropertyNotAvailableError(LookupError):
    """Raised when a known component lacks a requested property set."""


class PairNotAvailableError(LookupError):
    """Raised when a binary interaction pair is unavailable."""


class CalculationError(ValueError):
    """Base class for controlled calculation failures."""


class TernaryValidationError(CalculationError):
    """Raised when ternary extraction inputs violate domain constraints."""


class TernaryGeometryError(CalculationError):
    """Raised when a required ternary geometric construction is invalid."""


class TernaryEquilibriumError(CalculationError):
    """Raised when ternary equilibrium data cannot support a calculation."""


class NoPhysicalMinimumSolventError(TernaryEquilibriumError):
    """Raised when no feasible minimum-solvent candidate exists, with its audit."""

    __slots__ = ("_candidates",)

    def __init__(self, message: str, candidates: Iterable[object]):
        audit = tuple(candidates)
        if any(
            getattr(candidate, "status", None) is None
            or getattr(getattr(candidate, "status", None), "value", None) != "rejected"
            for candidate in audit
        ):
            raise ValueError("Minimum-solvent error candidates must all be terminal rejections")
        self._candidates = audit
        super().__init__(message)

    @property
    def candidates(self) -> tuple[object, ...]:
        return self._candidates


class UnreachableRaffinateTargetError(CalculationError):
    """Raised when equilibrium stepping cannot reach the raffinate target."""


class InsufficientSolventError(CalculationError):
    """Raised when the supplied solvent flow is below the feasible minimum."""


class HunterNashStageLimitError(CalculationError):
    """Raised when Hunter-Nash stepping exceeds the configured stage limit."""


class InvalidPressureError(CalculationError):
    """Raised when pressure is not finite and positive."""


class AntoineRangeError(CalculationError):
    """Raised when Antoine parameters would be extrapolated."""


class DegenerateEquilibriumError(CalculationError):
    """Raised when an equilibrium denominator is numerically singular."""


class InvalidComponentSelectionError(CalculationError):
    """Raised when a binary calculation receives the same component twice."""


class RootNotBracketedError(CalculationError):
    """Raised when a physical root is absent from the allowed interval."""


class ConvergenceError(CalculationError):
    """Raised when a numerical solver cannot converge safely."""


class McCabeValidationError(CalculationError):
    """Raised when McCabe–Thiele inputs violate physical constraints."""


class FlashConvergenceError(ConvergenceError):
    """Raised when a feed flash cannot reach a physical closed solution."""


class AzeotropicBarrierError(CalculationError):
    """Raised when an azeotrope blocks the requested separation."""


class InsufficientRefluxError(CalculationError):
    """Raised when operating reflux cannot produce finite stages."""


class InvalidInternalFlowError(CalculationError):
    """Raised when operating reflux produces a nonpositive internal flow."""


class NoPhysicalSeparationError(CalculationError):
    """Raised when no finite reflux yields feasible operating geometry."""


class StageLimitError(ConvergenceError):
    """Raised when stage stepping stalls or reaches its safety limit."""


class ExportError(RuntimeError):
    """Raised when a result cannot be exported safely."""

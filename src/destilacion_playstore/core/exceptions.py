class ComponentNotFoundError(LookupError):
    """Raised when a component identifier has no database match."""


class PropertyNotAvailableError(LookupError):
    """Raised when a known component lacks a requested property set."""


class PairNotAvailableError(LookupError):
    """Raised when a binary interaction pair is unavailable."""


class CalculationError(ValueError):
    """Base class for controlled calculation failures."""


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


class ExportError(RuntimeError):
    """Raised when a result cannot be exported safely."""

class ComponentNotFoundError(LookupError):
    """Raised when a component identifier has no database match."""


class PropertyNotAvailableError(LookupError):
    """Raised when a known component lacks a requested property set."""


class PairNotAvailableError(LookupError):
    """Raised when a binary interaction pair is unavailable."""

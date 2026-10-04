"""Input validation for ternary extraction domain contracts."""

import math
from numbers import Real

from destilacion_playstore.core.exceptions import TernaryValidationError

from .models import (
    ComponentRoleMap,
    HunterNashInputs,
    SingleStageInputs,
    TernaryComposition,
    TernarySystemInputs,
    SolventMode,
)
from .tolerances import COMPOSITION_TOL


def composition_from_percentages(a: float, b: float, c: float) -> TernaryComposition:
    """Convert mass percentages (m/m) summing to 100 into fractions."""
    values = (a, b, c)
    if any(isinstance(value, bool) or not isinstance(value, Real) for value in values):
        raise TernaryValidationError("Las composiciones porcentuales deben ser numéricas")
    if any(not math.isfinite(value) for value in values):
        raise TernaryValidationError("Las composiciones porcentuales deben ser finitas")
    if any(value < 0.0 or value > 100.0 for value in values):
        raise TernaryValidationError("Cada porcentaje debe estar entre 0 y 100")
    if abs(sum(values) - 100.0) > 100.0 * COMPOSITION_TOL:
        raise TernaryValidationError("Los porcentajes deben sumar 100")
    try:
        return TernaryComposition(*(value / 100.0 for value in values))
    except ValueError as error:
        raise TernaryValidationError(str(error)) from error


def _positive_finite(value: float, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise TernaryValidationError(f"{label} debe ser un número finito")
    if value <= 0.0:
        raise TernaryValidationError(f"{label} debe ser mayor que cero")


def validate_system_inputs(inputs: TernarySystemInputs) -> None:
    """Validate component labels, roles, and equilibrium data point sets."""
    if not isinstance(inputs.roles, ComponentRoleMap):
        raise TernaryValidationError("La asignación de roles A/B/C no es válida")
    names = inputs.names.as_tuple() if hasattr(inputs.names, "as_tuple") else inputs.names
    if len(names) != 3 or any(not isinstance(name, str) or not name.strip() for name in names):
        raise TernaryValidationError("Se requieren nombres no vacíos para A, B y C")
    if len({name.strip().casefold() for name in names}) != 3:
        raise TernaryValidationError("Los nombres de A, B y C deben ser distintos")
    if not isinstance(inputs.solubility_points, tuple) or len(inputs.solubility_points) < 3:
        raise TernaryValidationError("Se requieren al menos tres puntos de solubilidad")
    if any(not isinstance(point, TernaryComposition) for point in inputs.solubility_points):
        raise TernaryValidationError("Cada punto de solubilidad debe ser una composición ternaria válida")
    if len(set(inputs.solubility_points)) != len(inputs.solubility_points):
        raise TernaryValidationError("Los puntos de solubilidad deben ser distintos")
    if len(inputs.tie_lines) < 3:
        raise TernaryValidationError("Se requieren al menos tres líneas de reparto completas")
    for line in inputs.tie_lines:
        if not isinstance(line.extract, TernaryComposition) or not isinstance(line.raffinate, TernaryComposition):
            raise TernaryValidationError("Cada línea de reparto debe incluir ambas fases")
    if inputs.explicit_plait_point is not None and not isinstance(
        inputs.explicit_plait_point, TernaryComposition
    ):
        raise TernaryValidationError("El punto plait requiere una composición ternaria válida")


def validate_single_stage_inputs(inputs: SingleStageInputs) -> None:
    """Validate positive feed and solvent flows for a single-stage calculation."""
    _positive_finite(inputs.feed_flow_kg_h, "El flujo de alimentación")
    _positive_finite(inputs.solvent_flow_kg_h, "El flujo de solvente")
    if not isinstance(inputs.feed, TernaryComposition) or not isinstance(inputs.solvent, TernaryComposition):
        raise TernaryValidationError("Alimentación y solvente requieren composiciones ternarias válidas")


def validate_hunter_nash_inputs(inputs: HunterNashInputs) -> None:
    """Validate positive flow or minimum-solvent multiplier and ternary states."""
    _positive_finite(inputs.feed_flow_kg_h, "El flujo de alimentación")
    _positive_finite(inputs.solvent_value, "El flujo o factor de solvente")
    if not isinstance(inputs.solvent_mode, SolventMode):
        raise TernaryValidationError("El modo de solvente no es válido")
    if (
        isinstance(inputs.target_raffinate_solute_fraction, bool)
        or not isinstance(inputs.target_raffinate_solute_fraction, Real)
        or not math.isfinite(inputs.target_raffinate_solute_fraction)
        or not 0.0 <= inputs.target_raffinate_solute_fraction <= 1.0
    ):
        raise TernaryValidationError(
            "La fracción másica objetivo de soluto debe estar entre cero y uno"
        )
    if not isinstance(inputs.feed, TernaryComposition) or not isinstance(
        inputs.solvent, TernaryComposition
    ):
        raise TernaryValidationError("Las entradas requieren composiciones ternarias válidas")
    if inputs.solvent_mode is SolventMode.MINIMUM_MULTIPLE and inputs.solvent_value <= 1.0:
        raise TernaryValidationError("El factor de solvente mínimo debe ser mayor que uno")

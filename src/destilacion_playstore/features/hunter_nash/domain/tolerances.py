"""Shared numerical policies for ternary extraction calculations."""

COMPOSITION_TOL = 1e-9
COORDINATE_TOL = 1e-9
ROOT_RESIDUAL_TOL = 1e-9
GEOMETRIC_RESIDUAL_TOL = 1e-9
ORDERING_AMBIGUITY_TOL = 1e-8
BALANCE_REL_TOL = 1e-8
BALANCE_ABS_TOL_KG_H = 1e-7
PHASE_FLOW_ZERO_TOL_KG_H = 1e-7
PROGRESS_TOL = 1e-8
CYCLE_COORDINATE_TOL = 1e-7
MAX_EXTRAPOLATION_SPANS_PER_SIDE = 1.0
BINODAL_ENDPOINT_DISTANCE_TOL = 5e-3
PROJECTION_POLY_COEFF_TOL = 1e-14
PROJECTION_ROOT_IMAG_TOL = 1e-9
PROJECTION_ROOT_INTERVAL_TOL = 1e-10
INTERPOLATION_VALIDATION_SAMPLES = 401
ROOT_ADAPTIVE_MAX_DEPTH = 24
ROOT_PARAMETER_WIDTH_TOL = 1e-8
ROOT_PARAMETER_SNAP_TOL = 1e-8
PLAIT_RESIDUAL_TOL = 1e-3
MAX_HUNTER_NASH_STAGES = 100


def flow_values_within_tolerance(first: float, second: float) -> bool:
    """Compare mass-flow values using the shared absolute and relative balance policy."""
    return abs(first - second) <= max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * max(abs(first), abs(second)),
    )

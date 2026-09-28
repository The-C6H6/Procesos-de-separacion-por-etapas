import math

from scipy.optimize import brentq

from destilacion_playstore.core.exceptions import FlashConvergenceError
from destilacion_playstore.domain.components.models import ThermophysicalProperties

from .equilibrium import BinaryEquilibriumModel
from .models import (
    FeedCondition,
    FeedThermodynamicAudit,
    FlashResult,
    McCabeInputs,
    ThermalState,
)

GENERAL_TOL = 1e-6
COMPOSITION_TOL = 1e-8
TEMP_TOL_C = 1e-4


def solve_material_balance(inputs: McCabeInputs) -> tuple[float, float]:
    distillate = (
        inputs.feed_flow_kmol_h
        * (inputs.feed_z_a - inputs.bottoms_x_a)
        / (inputs.distillate_x_a - inputs.bottoms_x_a)
    )
    bottoms = inputs.feed_flow_kmol_h - distillate
    if distillate < -GENERAL_TOL or bottoms < -GENERAL_TOL:
        raise ValueError("El balance produce flujos de producto negativos")
    return max(0.0, distillate), max(0.0, bottoms)


def classify_thermal_state(
    temperature_c: float,
    bubble_temperature_c: float,
    dew_temperature_c: float,
) -> ThermalState:
    if temperature_c < bubble_temperature_c - TEMP_TOL_C:
        return ThermalState.SUBCOOLED_LIQUID
    if abs(temperature_c - bubble_temperature_c) <= TEMP_TOL_C:
        return ThermalState.SATURATED_LIQUID
    if temperature_c < dew_temperature_c - TEMP_TOL_C:
        return ThermalState.TWO_PHASE
    if abs(temperature_c - dew_temperature_c) <= TEMP_TOL_C:
        return ThermalState.SATURATED_VAPOR
    return ThermalState.SUPERHEATED_VAPOR


def _candidate_liquid_compositions(
    model: BinaryEquilibriumModel,
    temperature_c: float,
) -> tuple[float, ...]:
    def closure(x_a: float) -> float:
        k_a, k_b = model.k_values(x_a, temperature_c)
        return x_a * k_a + (1.0 - x_a) * k_b - 1.0

    roots: list[float] = []
    grid = tuple(index / 1000 for index in range(1001))
    previous_x = grid[0]
    previous_value = closure(previous_x)
    for current_x in grid[1:]:
        current_value = closure(current_x)
        if abs(previous_value) <= COMPOSITION_TOL:
            roots.append(previous_x)
        elif previous_value * current_value < 0.0:
            roots.append(brentq(closure, previous_x, current_x))
        previous_x = current_x
        previous_value = current_value
    if abs(previous_value) <= COMPOSITION_TOL:
        roots.append(grid[-1])
    return tuple(dict.fromkeys(round(root, 12) for root in roots))


def solve_flash(
    model: BinaryEquilibriumModel,
    z_a: float,
    temperature_c: float,
) -> FlashResult:
    if not math.isfinite(z_a) or not 0.0 < z_a < 1.0:
        raise FlashConvergenceError("La composición global del flash no es física")
    for x_a in _candidate_liquid_compositions(model, temperature_c):
        k_a, k_b = model.k_values(x_a, temperature_c)
        x_b = 1.0 - x_a
        y_a = k_a * x_a
        y_b = k_b * x_b
        denominator = y_a - x_a
        if abs(denominator) <= COMPOSITION_TOL:
            continue
        vapor_fraction = (z_a - x_a) / denominator
        if not COMPOSITION_TOL < vapor_fraction < 1.0 - COMPOSITION_TOL:
            continue
        if abs(y_a + y_b - 1.0) > COMPOSITION_TOL:
            continue
        rr = (
            z_a * (k_a - 1.0) / (1.0 + vapor_fraction * (k_a - 1.0))
            + (1.0 - z_a)
            * (k_b - 1.0)
            / (1.0 + vapor_fraction * (k_b - 1.0))
        )
        if abs(rr) > COMPOSITION_TOL:
            continue
        return FlashResult(
            vapor_fraction=vapor_fraction,
            x_a=x_a,
            x_b=x_b,
            y_a=y_a,
            y_b=y_b,
            k_a=k_a,
            k_b=k_b,
        )
    raise FlashConvergenceError(
        "No convergió un flash bifásico físico a la temperatura indicada"
    )


def calculate_feed_condition(
    inputs: McCabeInputs,
    model: BinaryEquilibriumModel,
    thermophysical_a: ThermophysicalProperties,
    thermophysical_b: ThermophysicalProperties,
) -> FeedCondition:
    z_a = inputs.feed_z_a
    z_b = 1.0 - z_a
    bubble_c = model.bubble_temperature(z_a)
    dew_c = model.dew_temperature(z_a)
    state = classify_thermal_state(inputs.feed_temperature_c, bubble_c, dew_c)
    cp_liquid = (
        thermophysical_a.cp_liquid_kj_kmol_k * z_a
        + thermophysical_b.cp_liquid_kj_kmol_k * z_b
    )
    cp_vapor = (
        thermophysical_a.cp_vapor_kj_kmol_k * z_a
        + thermophysical_b.cp_vapor_kj_kmol_k * z_b
    )
    latent_a = thermophysical_a.delta_h_vap_kj_kmol
    latent_b = thermophysical_b.delta_h_vap_kj_kmol
    if latent_a is None or latent_b is None:
        raise ValueError("Faltan entalpías de vaporización para la alimentación")
    latent_feed = latent_a * z_a + latent_b * z_b
    hlf = cp_liquid * bubble_c
    hvf = cp_vapor * dew_c + latent_feed
    denominator = hvf - hlf
    if abs(denominator) <= GENERAL_TOL:
        raise FlashConvergenceError("Las entalpías de referencia son degeneradas")

    flash = None
    flash_cp_liquid = None
    flash_cp_vapor = None
    flash_latent_heat = None
    flash_liquid_enthalpy = None
    flash_vapor_enthalpy = None
    if state is ThermalState.SUBCOOLED_LIQUID:
        hf = cp_liquid * inputs.feed_temperature_c
    elif state is ThermalState.SATURATED_LIQUID:
        hf = hlf
    elif state is ThermalState.TWO_PHASE:
        flash = solve_flash(model, z_a, inputs.feed_temperature_c)
        cp_l = (
            thermophysical_a.cp_liquid_kj_kmol_k * flash.x_a
            + thermophysical_b.cp_liquid_kj_kmol_k * flash.x_b
        )
        cp_v = (
            thermophysical_a.cp_vapor_kj_kmol_k * flash.y_a
            + thermophysical_b.cp_vapor_kj_kmol_k * flash.y_b
        )
        latent_vapor = latent_a * flash.y_a + latent_b * flash.y_b
        h_l = cp_l * inputs.feed_temperature_c
        h_v = cp_v * inputs.feed_temperature_c + latent_vapor
        hf = (1.0 - flash.vapor_fraction) * h_l + flash.vapor_fraction * h_v
        flash_cp_liquid = cp_l
        flash_cp_vapor = cp_v
        flash_latent_heat = latent_vapor
        flash_liquid_enthalpy = h_l
        flash_vapor_enthalpy = h_v
    elif state is ThermalState.SATURATED_VAPOR:
        hf = hvf
    else:
        hf = hvf + cp_vapor * (inputs.feed_temperature_c - dew_c)

    return FeedCondition(
        bubble_temperature_c=bubble_c,
        dew_temperature_c=dew_c,
        thermal_state=state,
        hlf_kj_kmol=hlf,
        hvf_kj_kmol=hvf,
        hf_kj_kmol=hf,
        q=(hvf - hf) / denominator,
        audit=FeedThermodynamicAudit(
            cp_liquid_feed_kj_kmol_k=cp_liquid,
            cp_vapor_feed_kj_kmol_k=cp_vapor,
            latent_heat_feed_kj_kmol=latent_feed,
            flash_cp_liquid_kj_kmol_k=flash_cp_liquid,
            flash_cp_vapor_kj_kmol_k=flash_cp_vapor,
            flash_latent_heat_kj_kmol=flash_latent_heat,
            flash_liquid_enthalpy_kj_kmol=flash_liquid_enthalpy,
            flash_vapor_enthalpy_kj_kmol=flash_vapor_enthalpy,
        ),
        flash=flash,
    )

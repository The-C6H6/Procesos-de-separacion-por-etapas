import math

from destilacion_playstore.core.exceptions import McCabeValidationError

from .models import McCabeInputs, RefluxMode


def validate_inputs(inputs: McCabeInputs) -> McCabeInputs:
    numeric_values = {
        "presión": inputs.pressure_kpa,
        "flujo de alimentación": inputs.feed_flow_kmol_h,
        "zF": inputs.feed_z_a,
        "tF": inputs.feed_temperature_c,
        "xD": inputs.distillate_x_a,
        "xW": inputs.bottoms_x_a,
        "reflujo": inputs.reflux_value,
    }
    if any(not math.isfinite(value) for value in numeric_values.values()):
        raise McCabeValidationError("Todas las entradas numéricas deben ser finitas")
    if inputs.component_1 == inputs.component_2:
        raise McCabeValidationError("Los componentes deben ser diferentes")
    if inputs.pressure_kpa <= 0.0:
        raise McCabeValidationError("La presión debe ser mayor que cero")
    if inputs.feed_flow_kmol_h <= 0.0:
        raise McCabeValidationError("El flujo de alimentación debe ser mayor que cero")
    if not (
        0.0
        <= inputs.bottoms_x_a
        < inputs.feed_z_a
        < inputs.distillate_x_a
        <= 1.0
    ):
        raise McCabeValidationError("Las composiciones deben cumplir 0 <= xW < zF < xD <= 1")
    if inputs.reflux_value <= 0.0:
        raise McCabeValidationError("El valor de reflujo debe ser mayor que cero")
    if inputs.reflux_mode is RefluxMode.MULTIPLE and inputs.reflux_value <= 1.0:
        raise McCabeValidationError("El múltiplo de Rmin debe ser mayor que uno")
    return inputs


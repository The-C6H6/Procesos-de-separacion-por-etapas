from dataclasses import replace

import pytest

from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    ThermophysicalProperties,
)
from destilacion_playstore.features.mccabe_thiele.domain.equilibrium import (
    IdealEquilibriumModel,
    NonidealEquilibriumModel,
)
from destilacion_playstore.features.mccabe_thiele.domain.feed import (
    TEMP_TOL_C,
    calculate_feed_condition,
    classify_thermal_state,
    solve_flash,
    solve_material_balance,
)
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    RefluxMode,
    ThermalState,
)
from destilacion_playstore.infrastructure.database.component_repository import (
    ComponentRepository,
)
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.interaction_repository import (
    InteractionRepository,
)
from destilacion_playstore.infrastructure.database.property_repository import (
    PropertyRepository,
)


@pytest.fixture
def inputs() -> McCabeInputs:
    return McCabeInputs(
        component_1="benzene",
        component_2="toluene",
        equilibrium_kind=EquilibriumKind.IDEAL,
        pressure_kpa=101.325,
        feed_flow_kmol_h=100.0,
        feed_z_a=0.5,
        feed_temperature_c=95.0,
        distillate_x_a=0.95,
        bottoms_x_a=0.05,
        reflux_mode=RefluxMode.MULTIPLE,
        reflux_value=1.5,
    )


@pytest.fixture
def ideal_system():
    benzene = Component(12, "benzene", "benceno", "benzene", "C6H6")
    toluene = Component(49, "toluene", "tolueno", "toluene", "C7H8")
    model = IdealEquilibriumModel(
        benzene,
        toluene,
        AntoineParameters(12, 13.7819, 2726.81, 217.572, 6, 104, 80, 30.72, False),
        AntoineParameters(49, 13.932, 3056.96, 217.625, 13, 136, 110.6, 33.18, False),
        101.325,
    )
    thermo_a = ThermophysicalProperties(12, 136.0, 82.0, 30_720.0, 78.11)
    thermo_b = ThermophysicalProperties(49, 159.0, 103.0, 33_180.0, 92.14)
    return model, thermo_a, thermo_b


def test_material_balance_closes_feed(inputs) -> None:
    distillate, bottoms = solve_material_balance(inputs)

    assert distillate == pytest.approx(50.0)
    assert bottoms == pytest.approx(50.0)
    assert distillate + bottoms == pytest.approx(inputs.feed_flow_kmol_h)


@pytest.mark.parametrize(
    ("offset_from_bubble", "offset_from_dew", "expected"),
    [
        (-2 * TEMP_TOL_C, None, ThermalState.SUBCOOLED_LIQUID),
        (TEMP_TOL_C / 2, None, ThermalState.SATURATED_LIQUID),
        (2 * TEMP_TOL_C, -2 * TEMP_TOL_C, ThermalState.TWO_PHASE),
        (None, TEMP_TOL_C / 2, ThermalState.SATURATED_VAPOR),
        (None, 2 * TEMP_TOL_C, ThermalState.SUPERHEATED_VAPOR),
    ],
)
def test_classifies_all_feed_states(
    offset_from_bubble,
    offset_from_dew,
    expected,
) -> None:
    bubble_c = 80.0
    dew_c = 100.0
    if offset_from_bubble is not None and offset_from_dew is not None:
        temperature_c = (bubble_c + dew_c) / 2
    elif offset_from_bubble is not None:
        temperature_c = bubble_c + offset_from_bubble
    else:
        temperature_c = dew_c + offset_from_dew

    assert classify_thermal_state(temperature_c, bubble_c, dew_c) is expected


def test_ideal_flash_satisfies_rachford_rice_and_phase_closure(ideal_system) -> None:
    model, _, _ = ideal_system
    temperature_c = (model.bubble_temperature(0.5) + model.dew_temperature(0.5)) / 2

    flash = solve_flash(model, 0.5, temperature_c)
    rr = (
        0.5 * (flash.k_a - 1) / (1 + flash.vapor_fraction * (flash.k_a - 1))
        + 0.5 * (flash.k_b - 1) / (1 + flash.vapor_fraction * (flash.k_b - 1))
    )

    assert 0.0 < flash.vapor_fraction < 1.0
    assert flash.x_a + flash.x_b == pytest.approx(1.0, abs=1e-8)
    assert flash.y_a + flash.y_b == pytest.approx(1.0, abs=1e-8)
    assert rr == pytest.approx(0.0, abs=1e-8)


def test_nonideal_flash_closes_with_van_laar() -> None:
    connection = get_connection()
    components = ComponentRepository(connection)
    properties = PropertyRepository(connection, components)
    interactions = InteractionRepository(connection, components)
    ethanol = components.get("ethanol")
    water = components.get("water")
    model = NonidealEquilibriumModel(
        ethanol,
        water,
        properties.get_antoine(ethanol.id),
        properties.get_antoine(water.id),
        interactions.get_van_laar_pair(ethanol.id, water.id),
        101.325,
    )
    temperature_c = (model.bubble_temperature(0.5) + model.dew_temperature(0.5)) / 2

    flash = solve_flash(model, 0.5, temperature_c)
    connection.close()

    assert 0.0 < flash.vapor_fraction < 1.0
    assert flash.x_a + flash.x_b == pytest.approx(1.0, abs=1e-8)
    assert flash.y_a + flash.y_b == pytest.approx(1.0, abs=1e-8)


@pytest.mark.parametrize(
    ("location", "q_relation"),
    [
        ("subcooled", "greater"),
        ("bubble", "one"),
        ("two_phase", "between"),
        ("dew", "zero"),
        ("superheated", "less"),
    ],
)
def test_feed_condition_q_matches_thermal_state(inputs, ideal_system, location, q_relation) -> None:
    model, thermo_a, thermo_b = ideal_system
    bubble_c = model.bubble_temperature(inputs.feed_z_a)
    dew_c = model.dew_temperature(inputs.feed_z_a)
    temperatures = {
        "subcooled": bubble_c - 5.0,
        "bubble": bubble_c,
        "two_phase": (bubble_c + dew_c) / 2,
        "dew": dew_c,
        "superheated": dew_c + 5.0,
    }
    actual = replace(inputs, feed_temperature_c=temperatures[location])

    condition = calculate_feed_condition(actual, model, thermo_a, thermo_b)

    if q_relation == "greater":
        assert condition.q > 1.0
    elif q_relation == "one":
        assert condition.q == pytest.approx(1.0)
    elif q_relation == "between":
        assert 0.0 < condition.q < 1.0
        assert condition.flash is not None
    elif q_relation == "zero":
        assert condition.q == pytest.approx(0.0)
    else:
        assert condition.q < 0.0


def test_feed_condition_retains_weighted_thermodynamic_audit(inputs, ideal_system) -> None:
    model, thermo_a, thermo_b = ideal_system
    actual = replace(
        inputs,
        feed_temperature_c=model.bubble_temperature(inputs.feed_z_a) - 5.0,
    )

    condition = calculate_feed_condition(actual, model, thermo_a, thermo_b)

    assert condition.audit.cp_liquid_feed_kj_kmol_k == pytest.approx(147.5)
    assert condition.audit.cp_vapor_feed_kj_kmol_k == pytest.approx(92.5)
    assert condition.audit.latent_heat_feed_kj_kmol == pytest.approx(31_950.0)
    assert condition.audit.flash_cp_liquid_kj_kmol_k is None
    assert condition.audit.flash_cp_vapor_kj_kmol_k is None
    assert condition.audit.flash_latent_heat_kj_kmol is None
    assert condition.audit.flash_liquid_enthalpy_kj_kmol is None
    assert condition.audit.flash_vapor_enthalpy_kj_kmol is None


def test_two_phase_feed_retains_flash_enthalpy_audit(inputs, ideal_system) -> None:
    model, thermo_a, thermo_b = ideal_system
    temperature_c = (
        model.bubble_temperature(inputs.feed_z_a)
        + model.dew_temperature(inputs.feed_z_a)
    ) / 2.0

    condition = calculate_feed_condition(
        replace(inputs, feed_temperature_c=temperature_c),
        model,
        thermo_a,
        thermo_b,
    )

    audit = condition.audit
    assert condition.flash is not None
    assert audit.flash_cp_liquid_kj_kmol_k is not None
    assert audit.flash_cp_vapor_kj_kmol_k is not None
    assert audit.flash_latent_heat_kj_kmol is not None
    assert audit.flash_liquid_enthalpy_kj_kmol is not None
    assert audit.flash_vapor_enthalpy_kj_kmol is not None
    assert condition.hf_kj_kmol == pytest.approx(
        (1.0 - condition.flash.vapor_fraction)
        * audit.flash_liquid_enthalpy_kj_kmol
        + condition.flash.vapor_fraction * audit.flash_vapor_enthalpy_kj_kmol
    )

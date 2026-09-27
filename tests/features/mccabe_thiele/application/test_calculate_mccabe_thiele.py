from dataclasses import replace

import pytest

from destilacion_playstore.core.exceptions import PropertyNotAvailableError
from destilacion_playstore.features.mccabe_thiele.application.calculate_mccabe_thiele import (
    CalculateMcCabeThiele,
)
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    RefluxMode,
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
def use_case():
    connection = get_connection()
    components = ComponentRepository(connection)
    yield CalculateMcCabeThiele(
        components,
        PropertyRepository(connection, components),
        InteractionRepository(connection, components),
    )
    connection.close()


def make_inputs(kind=EquilibriumKind.IDEAL) -> McCabeInputs:
    return McCabeInputs(
        component_1="benzene",
        component_2="toluene",
        equilibrium_kind=kind,
        pressure_kpa=101.325,
        feed_flow_kmol_h=100.0,
        feed_z_a=0.5,
        feed_temperature_c=92.0329807189,
        distillate_x_a=0.9,
        bottoms_x_a=0.1,
        reflux_mode=RefluxMode.MULTIPLE,
        reflux_value=1.5,
    )


def test_ideal_catalog_contains_only_full_mccabe_components(use_case) -> None:
    components = use_case.list_components(EquilibriumKind.IDEAL)

    assert any(component.slug == "benzene" for component in components)
    assert all(
        use_case.list_compatible_components(EquilibriumKind.IDEAL, component.id)
        for component in components
    )


def test_nonideal_catalog_uses_dependent_full_pairs(use_case) -> None:
    first = use_case.list_components(EquilibriumKind.NONIDEAL)
    ethanol = next(component for component in first if component.slug == "ethanol")
    compatible = use_case.list_compatible_components(
        EquilibriumKind.NONIDEAL,
        ethanol.id,
    )

    assert any(component.slug == "water" for component in compatible)


def test_ideal_execution_orients_components_at_operating_pressure(use_case) -> None:
    result = use_case.execute(make_inputs())
    reversed_result = use_case.execute(
        replace(make_inputs(), component_1="toluene", component_2="benzene")
    )

    assert result.component_a.slug == "benzene"
    assert reversed_result.component_a.slug == "benzene"
    assert result.net > 0
    assert result.feed_condition.q == pytest.approx(1.0, abs=1e-4)
    assert result.minimum_reflux.controlling_constraint is not None
    assert all(
        candidate.status.value != "discovered"
        for candidate in result.minimum_reflux.candidates
    )


def test_nonideal_execution_uses_oriented_van_laar_pair(use_case) -> None:
    inputs = McCabeInputs(
        "water", "ethanol", EquilibriumKind.NONIDEAL, 101.325, 100.0,
        0.4, 79.0, 0.7, 0.1, RefluxMode.MULTIPLE, 1.5,
    )

    result = use_case.execute(inputs)

    assert result.component_a.slug == "ethanol"
    assert result.van_laar.component_1_id == result.component_a.id
    assert result.net > 0
    assert result.minimum_reflux.controlling_constraint is not None
    assert all(
        candidate.status.value != "discovered"
        for candidate in result.minimum_reflux.candidates
    )


def test_two_propanol_water_uses_physical_effective_minimum_reflux(
    use_case,
) -> None:
    inputs = McCabeInputs(
        "2-propanol",
        "water",
        EquilibriumKind.NONIDEAL,
        101.325,
        100.0,
        0.4,
        90.0,
        0.6,
        0.1,
        RefluxMode.MULTIPLE,
        1.5,
    )

    result = use_case.execute(inputs)

    assert result.feed_condition.q == pytest.approx(-0.0043457066, abs=1e-8)
    rejected_feed_pinch = next(
        candidate
        for candidate in result.minimum_reflux.candidates
        if candidate.kind.value == "feed_pinch"
        and candidate.status.value == "rejected"
    )
    assert rejected_feed_pinch.x == pytest.approx(0.0425149340, abs=1e-8)
    assert rejected_feed_pinch.y == pytest.approx(0.3984531967, abs=1e-8)
    assert rejected_feed_pinch.r_value == pytest.approx(0.5662409030, abs=1e-8)
    assert rejected_feed_pinch.rejection_reason.value == (
        "negative_stripping_vapor_flow"
    )
    assert result.minimum_reflux.r_min_flow == pytest.approx(
        0.6739095111,
        abs=1e-8,
    )
    assert result.minimum_reflux.flow_limits.controlling_constraint.value == (
        "internal_stripping_vapor_flow"
    )
    assert (
        result.minimum_reflux.r_min_effective
        >= result.minimum_reflux.r_min_flow
    )
    assert result.operating_reflux.r_operating == pytest.approx(
        1.5 * result.minimum_reflux.r_min_effective,
    )
    assert all(
        flow > 0.0
        for flow in (
            result.internal_flows_at_operating_reflux.liquid_rectifying_kmol_h,
            result.internal_flows_at_operating_reflux.vapor_rectifying_kmol_h,
            result.internal_flows_at_operating_reflux.liquid_stripping_kmol_h,
            result.internal_flows_at_operating_reflux.vapor_stripping_kmol_h,
        )
    )
    assert result.minimum_reflux.r_min_effective == pytest.approx(
        5.1220557325,
        abs=1e-8,
    )
    assert result.minimum_reflux.controlling_constraint.value == (
        "rectifying_tangency"
    )
    assert result.operating_reflux.r_operating == pytest.approx(
        7.6830835987,
        abs=1e-8,
    )
    flows = result.internal_flows_at_operating_reflux
    assert (
        flows.liquid_rectifying_kmol_h,
        flows.vapor_rectifying_kmol_h,
        flows.liquid_stripping_kmol_h,
        flows.vapor_stripping_kmol_h,
    ) == pytest.approx(
        (460.9850159226, 520.9850159226, 460.5504452582, 420.5504452582),
        abs=1e-8,
    )
    assert all(abs(stage.residual) <= 1e-8 for stage in result.stages)
    assert all(
        stage.equilibrium_y == pytest.approx(stage.start_y, abs=1e-8)
        for stage in result.stages
    )
    for stage in result.stages[:-1]:
        line = (
            result.operating_lines.rectifying
            if stage.operating_line == "LOZE"
            else result.operating_lines.stripping
        )
        assert stage.operating_y == pytest.approx(
            line.y(stage.equilibrium_x),
            abs=1e-8,
        )
    assert result.stages[-1].equilibrium_x <= inputs.bottoms_x_a + 1e-6
    assert sum(stage.is_reboiler for stage in result.stages) == 1
    assert sum(stage.is_feed_stage for stage in result.stages) == 1
    assert result.net == 3
    assert result.npt == 2
    assert result.feed_stage == 2


def test_direct_request_with_incomplete_properties_is_controlled(use_case) -> None:
    invalid = replace(make_inputs(), component_1="ethane")

    with pytest.raises(PropertyNotAvailableError):
        use_case.execute(invalid)


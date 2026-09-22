from dataclasses import FrozenInstanceError

import pytest

from destilacion_playstore.domain.components.models import (
    AntoineParameters,
    Component,
    PairCapabilities,
    VanLaarPair,
)


def test_component_is_immutable() -> None:
    component = Component(12, "benzene", "benceno", "benzene", "C6H6")

    with pytest.raises(FrozenInstanceError):
        component.slug = "changed"  # type: ignore[misc]


def test_antoine_parameters_preserve_database_units() -> None:
    parameters = AntoineParameters(
        component_id=12,
        a=13.7819,
        b=2726.81,
        c=217.572,
        t_min_c=6.0,
        t_max_c=104.0,
        normal_boiling_point_c=80.0,
        delta_h_vap_normal_kj_mol=30.72,
        source_adapted=False,
    )

    assert parameters.t_min_c == 6.0
    assert parameters.delta_h_vap_normal_kj_mol == 30.72


def test_van_laar_pair_records_requested_orientation() -> None:
    pair = VanLaarPair(21, 50, 1.6798, 0.9227, False)

    assert pair.component_1_id == 21
    assert pair.component_2_id == 50
    assert pair.reversed_from_storage is False


def test_pair_capabilities_distinguish_ideal_and_nonideal() -> None:
    capabilities = PairCapabilities(
        binary_pair_valid=True,
        component_1_has_antoine=True,
        component_2_has_antoine=True,
        component_1_has_full_thermophysical=True,
        component_2_has_full_thermophysical=True,
        van_laar_available=False,
    )

    assert capabilities.ideal_equilibrium_available is True
    assert capabilities.nonideal_equilibrium_available is False
    assert capabilities.mccabe_ideal_full_available is True
    assert capabilities.mccabe_nonideal_full_available is False

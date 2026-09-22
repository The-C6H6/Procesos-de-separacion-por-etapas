from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Component:
    id: int
    slug: str
    name_es: str
    name_en: str
    formula: str | None


@dataclass(frozen=True, slots=True)
class AntoineParameters:
    component_id: int
    a: float
    b: float
    c: float
    t_min_c: float
    t_max_c: float
    normal_boiling_point_c: float
    delta_h_vap_normal_kj_mol: float
    source_adapted: bool


@dataclass(frozen=True, slots=True)
class ThermophysicalProperties:
    component_id: int
    cp_liquid_kj_kmol_k: float
    cp_vapor_kj_kmol_k: float
    delta_h_vap_kj_kmol: float | None
    molar_mass_g_mol: float


@dataclass(frozen=True, slots=True)
class VanLaarPair:
    component_1_id: int
    component_2_id: int
    a12: float
    a21: float
    reversed_from_storage: bool


@dataclass(frozen=True, slots=True)
class ComponentCapabilities:
    ideal_equilibrium_available: bool
    feed_enthalpy_available: bool
    mccabe_full_available: bool


@dataclass(frozen=True, slots=True)
class PairCapabilities:
    binary_pair_valid: bool
    component_1_has_antoine: bool
    component_2_has_antoine: bool
    component_1_has_full_thermophysical: bool
    component_2_has_full_thermophysical: bool
    van_laar_available: bool

    @property
    def ideal_equilibrium_available(self) -> bool:
        return (
            self.binary_pair_valid
            and self.component_1_has_antoine
            and self.component_2_has_antoine
        )

    @property
    def nonideal_equilibrium_available(self) -> bool:
        return self.ideal_equilibrium_available and self.van_laar_available

    @property
    def mccabe_ideal_full_available(self) -> bool:
        return (
            self.ideal_equilibrium_available
            and self.component_1_has_full_thermophysical
            and self.component_2_has_full_thermophysical
        )

    @property
    def mccabe_nonideal_full_available(self) -> bool:
        return self.mccabe_ideal_full_available and self.van_laar_available

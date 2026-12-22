from dataclasses import replace

import pytest

from destilacion_playstore.features.hunter_nash.domain.models import (
    ComponentKey,
    ComponentNames,
    ComponentRoleMap,
    ExperimentalTieLine,
    TernaryComposition,
    TernaryEquilibriumSystem,
    TernarySystemInputs,
    TieLineOrderingAudit,
)
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)


@pytest.fixture
def smooth_ternary_inputs() -> TernarySystemInputs:
    tie_lines = tuple(
        ExperimentalTieLine(
            extract=TernaryComposition(0.05 + index * 0.05, 0.90 - index * 0.05, 0.05),
            raffinate=TernaryComposition(0.10 + index * 0.10, 0.05, 0.85 - index * 0.10),
        )
        for index in range(3)
    )
    return TernarySystemInputs(
        names=ComponentNames("A", "B", "C"),
        roles=ComponentRoleMap(ComponentKey.A, ComponentKey.B, ComponentKey.C),
        solubility_points=tuple(
            point
            for line in tie_lines
            for point in (line.extract, line.raffinate)
        ) + (TernaryComposition(0.25, 0.4, 0.35),),
        tie_lines=tie_lines,
    )


@pytest.fixture
def shuffled_ternary_system(smooth_ternary_inputs) -> TernaryEquilibriumSystem:
    return TernaryEquilibriumSystem(
        inputs=smooth_ternary_inputs,
        ordered_tie_lines=tuple(reversed(smooth_ternary_inputs.tie_lines)),
        ordering_audit=TieLineOrderingAudit(
            original_to_ordered_indices=(2, 1, 0),
            parameters=(0.0, 0.5, 1.0),
            ordered_tie_lines=tuple(reversed(smooth_ternary_inputs.tie_lines)),
            direction="reverse",
            joint_distances=(0.2, 0.2),
            source_row_indices=(2, 1, 0),
        ),
        plait_point=None,
        warnings=(),
    )


@pytest.fixture(params=[("A", "B", "C"), ("B", "C", "A"), ("C", "A", "B")])
def role_permutation(request):
    return request.param


@pytest.fixture
def part2_academic_inputs() -> TernarySystemInputs:
    """Part 2, p. 2: chloroform/acetic acid/water mass-fraction data."""
    percentages = (
        ((99.01, 0.00, 0.99), (0.84, 0.00, 99.16)),
        ((91.85, 6.77, 1.38), (1.21, 25.10, 73.69)),
        ((80.00, 17.72, 2.28), (7.30, 44.12, 48.58)),
        ((70.13, 25.75, 4.12), (15.11, 50.18, 34.71)),
        ((67.15, 27.65, 5.20), (18.33, 50.56, 31.11)),
        ((59.99, 32.08, 7.93), (25.20, 49.41, 25.39)),
        ((55.81, 34.61, 9.58), (28.85, 47.87, 23.28)),
    )
    return TernarySystemInputs(
        names=ComponentNames("CHCl3", "acetic acid", "water"),
        roles=ComponentRoleMap(ComponentKey.B, ComponentKey.C, ComponentKey.A),
        solubility_points=tuple(
            TernaryComposition(*(value / 100 for value in composition))
            for pair in percentages
            for composition in pair
        ) + (TernaryComposition(0.4233, 0.4124, 0.1643),),
        tie_lines=tuple(
            ExperimentalTieLine(
                extract=TernaryComposition(*(value / 100 for value in extract)),
                raffinate=TernaryComposition(*(value / 100 for value in raffinate)),
            )
            for raffinate, extract in percentages
        ),
        explicit_plait_point=TernaryComposition(0.4233, 0.4124, 0.1643),
    )


@pytest.fixture
def part3_academic_inputs() -> TernarySystemInputs:
    """Part 3, p. 2: acetone/TCE/water paired extract and raffinate data."""
    endpoints = (
        ((0.60, 0.27, 0.13), (0.55, 0.10, 0.35)),
        ((0.50, 0.46, 0.04), (0.50, 0.07, 0.43)),
        ((0.40, 0.57, 0.03), (0.40, 0.03, 0.57)),
        ((0.30, 0.68, 0.02), (0.30, 0.02, 0.68)),
        ((0.20, 0.785, 0.015), (0.20, 0.01, 0.79)),
        ((0.10, 0.89, 0.01), (0.10, 0.005, 0.895)),
    )
    return TernarySystemInputs(
        names=ComponentNames("acetone", "TCE", "water"),
        roles=ComponentRoleMap(ComponentKey.A, ComponentKey.B, ComponentKey.C),
        solubility_points=tuple(
            TernaryComposition(*composition)
            for pair in endpoints
            for composition in pair
        ) + (TernaryComposition(0.575, 0.185, 0.24),),
        tie_lines=tuple(
            ExperimentalTieLine(
                extract=TernaryComposition(*extract),
                raffinate=TernaryComposition(*raffinate),
            )
            for extract, raffinate in endpoints
        ),
        explicit_plait_point=TernaryComposition(0.575, 0.185, 0.24),
    )


@pytest.fixture
def measured_part3_model(part3_academic_inputs):
    pairs = (
        (
            (0.56, 0.37180346167781364, 0.0681965383221863),
            (0.44, 0.041479478735121, 0.518520521264879),
        ),
        ((0.40, 0.57, 0.03), (0.29, 0.01896971068922984, 0.6910302893107702)),
        (
            (0.18, 0.806, 0.014),
            (0.12, 0.005641851367580186, 0.8743581486324198),
        ),
    )
    corrected = replace(
        part3_academic_inputs,
        solubility_points=part3_academic_inputs.solubility_points[:-1],
        tie_lines=tuple(
            ExperimentalTieLine(TernaryComposition(*extract), TernaryComposition(*raffinate))
            for extract, raffinate in pairs
        ),
        explicit_plait_point=None,
    )
    return TernaryEquilibriumModel(build_equilibrium_system(corrected))

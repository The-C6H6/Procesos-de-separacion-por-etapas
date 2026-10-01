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

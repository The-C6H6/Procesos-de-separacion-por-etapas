from dataclasses import replace

from destilacion_playstore.features.hunter_nash.domain.equilibrium import build_equilibrium_system
from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    CartesianPoint,
    CandidateStatus,
    ComponentKey,
    ComponentNames,
    ComponentRoleMap,
    ExperimentalTieLine,
    HunterNashInputs,
    HunterNashResult,
    HunterNashStage,
    MinimumSolventCandidate,
    MinimumSolventResult,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.equilibrium import TernaryEquilibriumModel
from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage
from destilacion_playstore.features.hunter_nash.presentation.procedure import (
    build_pdf_procedure,
    build_procedure,
)


def named_model(inputs):
    def relabel(composition):
        return TernaryComposition(composition.c, composition.a, composition.b)

    tie_lines = tuple(
        ExperimentalTieLine(relabel(line.extract), relabel(line.raffinate))
        for line in inputs.tie_lines
    )
    relabeled = replace(
        inputs,
        names=ComponentNames("Acetona", "TCE", "Agua"),
        roles=ComponentRoleMap(ComponentKey.B, ComponentKey.C, ComponentKey.A),
        tie_lines=tie_lines,
        solubility_points=tuple(relabel(point) for point in inputs.solubility_points),
        explicit_plait_point=(
            relabel(inputs.explicit_plait_point)
            if inputs.explicit_plait_point is not None
            else None
        ),
    )
    return TernaryEquilibriumModel(
        build_equilibrium_system(relabeled)
    )


def hunter_nash_result(system):
    first, second = system.ordered_tie_lines[:2]
    point = CartesianPoint(1.05, -0.03)
    stages = (
        HunterNashStage(
            1,
            first.extract,
            first.raffinate,
            tie_line_origin=TieLineOrigin.EXTRAPOLATED,
            tie_line_parameter=1.1,
            next_extract=second.extract,
            operating_point=point,
            operating_line_parameter=1.4,
            geometric_residual=0.0001,
            equilibrium_residual=0.0002,
            is_final=False,
        ),
        HunterNashStage(
            2,
            second.extract,
            second.raffinate,
            tie_line_origin=TieLineOrigin.EXPERIMENTAL,
            tie_line_parameter=0.5,
            equilibrium_residual=0.0003,
        ),
    )
    candidate = MinimumSolventCandidate(
        CandidateStatus.APPLICABLE,
        first.extract,
        TernaryComposition(0.3, 0.3, 0.4),
        250.0,
        0.0,
    )
    return HunterNashResult(
        HunterNashInputs(
            100.0,
            TernaryComposition(0.4, 0.3, 0.3),
            SolventMode.DIRECT,
            300.0,
            TernaryComposition(0.0, 0.0, 1.0),
            0.2,
        ),
        system,
        TernaryComposition(0.2, 0.2, 0.6),
        MinimumSolventResult((candidate,), 250.0, 0),
        300.0,
        TernaryComposition(0.3, 0.2, 0.5),
        first.extract,
        stages,
        point,
        ("Controlled extrapolation was used.",),
        0.001,
        (0.001, -0.001, 0.0),
    )


def test_single_stage_procedure_covers_common_equilibrium_provenance_and_balances(smooth_ternary_inputs):
    model = named_model(smooth_ternary_inputs)
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, 0.25)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, 0.25)
    result = solve_single_stage(
        model,
        SingleStageInputs(100.0, extract, 100.0, raffinate),
    )

    procedure = build_procedure(result)

    for section in (
        "## Sistema común",
        "## Orden experimental",
        "## Punto de pliegue",
        "## Interpolación y extrapolación",
        "## Balance de materia de una etapa",
    ):
        assert section in procedure
    assert "Acetona" in procedure and "TCE" in procedure and "Agua" in procedure
    assert "Soluto: **B**" in procedure
    assert "captura" in procedure and "porcentajes" in procedure
    assert "fracciones físicas" in procedure and "x_A+x_B+x_C=1" in procedure
    assert "regla de la palanca" in procedure
    assert "flujos ya calculados" in procedure
    assert "interpolada" in procedure
    assert "experimental" in procedure
    assert "kg/h" in procedure
    assert f"{result.global_balance_residual:.6f}" in procedure


def test_hunter_nash_screen_and_pdf_procedures_include_full_academic_audit(smooth_ternary_inputs):
    model = named_model(smooth_ternary_inputs)
    result = hunter_nash_result(model.system)

    screen = build_procedure(result)
    pdf = build_pdf_procedure(result)

    for output in (screen, pdf):
        for section in (
            "## Sistema común",
            "## Orden experimental",
            "## Punto de pliegue",
            "## Interpolación y extrapolación",
            "## Candidato de alimentación; selector físico pendiente",
            "## Construcción balanceada de M y E1",
            "## Construcción objetivo",
            "## Punto externo y diferencia",
            "## Etapas enteras balanceadas",
            "## Conteo de etapas enteras",
            "## Auditoría global almacenada",
        ):
            assert section in output
        assert "Soluto: **B**" in output
        assert "Smin" in output
        assert "E_1" in output and "P" in output and "RN" in output
        assert "Etapa 1" in output and "Etapa 2" in output
        assert "2 etapas" in output
        assert "experimental" in output and "extrapolada" in output
        assert "Se utilizó extrapolación controlada." in output
        assert "1.000e-03" in output
        assert "selector físico pendiente" in output
        assert "RN objetivo" in output and "RN alcanzado" in output
        assert "P balanceado almacenado (coordenadas cartesianas" in output
        assert "continuación lineal terminal" not in output.lower()

    assert "visibilidad académica completa" in pdf


def test_hunter_nash_procedure_does_not_assign_target_to_e1_or_operating_point(smooth_ternary_inputs):
    model = named_model(smooth_ternary_inputs)
    result = hunter_nash_result(model.system)
    procedure = build_procedure(result)
    achieved = "A={:.4f}, B={:.4f}, C={:.4f}".format(*result.achieved_raffinate.as_tuple())
    target = "A={:.4f}, B={:.4f}, C={:.4f}".format(*result.target_raffinate.as_tuple())
    assert f"RN alcanzado: {achieved}" in procedure
    assert f"RN objetivo: {target}" in procedure
    assert f"refinado alcanzado: {target}" not in procedure


def test_procedure_separates_solubility_curve_and_original_tie_line_audits(smooth_ternary_inputs):
    model = named_model(smooth_ternary_inputs)
    result = hunter_nash_result(model.system)

    procedure = build_procedure(result)
    binodal = result.system.binodal_ordering_audit
    projection = result.system.tie_line_projection_audit[0]

    assert "## Curva de solubilidad experimental" in procedure
    assert "## Líneas de reparto experimentales" in procedure
    assert "Orientación determinista" in procedure
    assert "split" in procedure.lower() or "división de ramas" in procedure.lower()
    assert binodal.direction in procedure
    assert str(binodal.split_index) in procedure
    assert f"{projection.extract_residual:.6g}" in procedure
    assert f"{projection.raffinate_residual:.6g}" in procedure


def test_projection_audit_rows_keep_original_indices_after_tie_line_reordering(
    smooth_ternary_inputs,
):
    shuffled_inputs = replace(
        smooth_ternary_inputs,
        tie_lines=tuple(reversed(smooth_ternary_inputs.tie_lines)),
    )
    system = named_model(shuffled_inputs).system
    source_indices = system.ordering_audit.source_row_indices
    assert source_indices != tuple(range(len(shuffled_inputs.tie_lines)))

    procedure = build_procedure(hunter_nash_result(system))
    for source_index, projection in zip(
        source_indices, system.tie_line_projection_audit, strict=True
    ):
        expected = (
            f"- Fila {source_index + 1}: parámetros Extracto/Refinado = "
            f"{projection.extract_parameter:.6g}/{projection.raffinate_parameter:.6g}; "
            f"residuos = {projection.extract_residual:.6g}/{projection.raffinate_residual:.6g}."
        )
        assert expected in procedure

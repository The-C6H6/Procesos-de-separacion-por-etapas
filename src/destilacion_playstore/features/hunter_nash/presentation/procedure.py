"""Academic Markdown procedure built solely from stored ternary results."""

from destilacion_playstore.features.hunter_nash.domain.models import (
    CandidateStatus,
    ComponentKey,
    ComponentRole,
    HunterNashResult,
    MinimumSolventResult,
    SingleStageResult,
    TernaryComposition,
    TernaryEquilibriumSystem,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
)


_ORIGIN_LABELS = {
    TieLineOrigin.EXPERIMENTAL: "experimental",
    TieLineOrigin.INTERPOLATED: "interpolada",
    TieLineOrigin.EXTRAPOLATED: "extrapolada",
}
_ROLE_LABELS = {
    ComponentRole.SOLUTE: "Soluto",
    ComponentRole.EXTRACTION_SOLVENT: "Solvente de extracción",
    ComponentRole.CARRIER: "Portador",
}
_WARNING_TRANSLATIONS = {
    "Plait-point estimate is unreliable; terminal continuation is unavailable":
        "La estimación del punto de pliegue no es confiable; la continuación terminal no está disponible.",
    "One or more equilibrium tie lines were obtained by controlled extrapolation.":
        "Una o más líneas de reparto del escalonamiento se obtuvieron mediante extrapolación controlada.",
    "Controlled extrapolation was used.": "Se utilizó extrapolación controlada.",
}


def _composition(value: TernaryComposition) -> str:
    return "A={:.4f}, B={:.4f}, C={:.4f}".format(*value.as_tuple())


def _role_name(system: TernaryEquilibriumSystem, role: ComponentRole) -> str:
    return system.inputs.roles.key_for(role).value


def _common_sections(system: TernaryEquilibriumSystem) -> tuple[str, ...]:
    inputs = system.inputs
    names = inputs.names.as_tuple()
    role_lines = tuple(
        f"- {_ROLE_LABELS[role]}: **{_role_name(system, role)}** ({names[ord(_role_name(system, role)) - ord('A')]})"
        for role in ComponentRole
    )
    common = [
        "## Sistema común",
        f"Componentes originales del diagrama: A = **{names[0]}**, B = **{names[1]}**, C = **{names[2]}**.",
        "Roles asignados sin reordenar las coordenadas originales A/B/C:",
        *role_lines,
        "La captura de composiciones se expresa en porcentajes y se normaliza a fracciones físicas en orden A/B/C, "
        "de modo que $x_A+x_B+x_C=1$.",
        f"Se capturaron **{len(inputs.solubility_points)}** puntos de solubilidad y "
        f"**{len(inputs.tie_lines)}** líneas de reparto completas.",
        "Datos experimentales separados por tipo de medición:",
        "## Curva de solubilidad experimental",
        "Los puntos A/B/C se muestran en el orden de captura:",
    ]
    for index, point in enumerate(inputs.solubility_points, start=1):
        common.append(
            f"- Punto {index}: ({_composition(point)})."
        )

    binodal_audit = system.binodal_ordering_audit
    if binodal_audit is not None:
        source_rows = tuple(index + 1 for index in binodal_audit.source_row_indices)
        common.extend((
            f"Orientación determinista de la curva: **{binodal_audit.direction}**; "
            f"filas de captura ordenadas: {source_rows}.",
            f"División de ramas registrada en el índice {binodal_audit.split_index}: "
            f"{len(binodal_audit.extract_branch_points)} puntos en extracto y "
            f"{len(binodal_audit.raffinate_branch_points)} en refinado.",
            f"Continuación terminal confiable: {'sí' if system.plait_continuation_reliable else 'no'}; "
            f"parámetro de cierre almacenado: {system.plait_closure_parameter!r}.",
        ))
        if binodal_audit.warnings:
            common.append("Advertencias de la curva: " + " ".join(_WARNING_TRANSLATIONS.get(item, item) for item in binodal_audit.warnings))

    common.extend((
        "## Líneas de reparto experimentales",
        "Se conservan los pares originales Extracto–Refinado en el orden de captura:",
    ))
    for index, tie in enumerate(inputs.tie_lines, start=1):
        common.append(
            f"- Fila {index}: extracto ({_composition(tie.extract)}); "
            f"refinado ({_composition(tie.raffinate)})."
        )

    audit = system.ordering_audit
    source_indices = audit.source_row_indices or audit.original_to_ordered_indices
    source_rows = tuple(index + 1 for index in source_indices)
    common.extend((
        "## Orden experimental",
        f"Orientación determinista: **{audit.direction}**. "
        f"Filas de origen en orden de equilibrio (numeración desde uno): {source_rows}.",
        "El orden conserva cada par extracto–refinado como una sola observación.",
    ))
    if audit.warnings:
        common.append("Advertencias de ordenamiento: " + " ".join(_WARNING_TRANSLATIONS.get(item, item) for item in audit.warnings))

    if system.tie_line_projection_audit:
        common.append("Auditoría almacenada de proyección de extremos a las ramas:")
        source_indices = (
            system.ordering_audit.source_row_indices
            or system.ordering_audit.original_to_ordered_indices
        )
        if len(source_indices) == len(system.tie_line_projection_audit):
            projection_rows = zip(
                source_indices, system.tie_line_projection_audit, strict=True
            )
        else:
            projection_rows = (
                (inputs.tie_lines.index(projection.tie_line), projection)
                for projection in system.tie_line_projection_audit
            )
        for source_index, projection in projection_rows:
            common.append(
                f"- Fila {source_index + 1}: parámetros Extracto/Refinado = "
                f"{projection.extract_parameter:.6g}/{projection.raffinate_parameter:.6g}; "
                f"residuos = {projection.extract_residual:.6g}/{projection.raffinate_residual:.6g}."
            )

    plait = system.plait_point
    common.append("## Punto de pliegue")
    if plait is None:
        common.append("No se obtuvo un punto de pliegue para el conjunto experimental.")
    else:
        origin = "experimental" if plait.origin.value == "experimental" else "estimado"
        residual = "no aplica" if plait.residual is None else f"{plait.residual:.6g}"
        common.append(
            f"Origen: **{origin}**; composición: {_composition(plait.composition)}; "
            f"residuo registrado: {residual}."
        )
        common.append(
            "Continuación terminal confiable: "
            + ("sí." if system.plait_continuation_reliable else "no; no debe extenderse la binodal hacia ese extremo.")
        )

    common.extend((
        "## Interpolación y extrapolación",
        "Dentro del intervalo experimental se usa interpolación paramétrica PCHIP. La correspondencia medida puede "
        "continuar sobre las ramas PCHIP medidas; cada resultado conserva su procedencia.",
    ))
    common.extend(
        f"- Línea de reparto de la fila {index}: **experimental**."
        for index, _ in enumerate(system.inputs.tie_lines, start=1)
    )
    return tuple(common)


def _balance_lines(
    global_residual: float,
    component_residuals: tuple[float, float, float],
) -> tuple[str, ...]:
    return (
        f"Residuo del balance global: {global_residual:.6f} kg/h.",
        "Residuos por componente (A, B, C): "
        + ", ".join(f"{value:.6f} kg/h" for value in component_residuals)
        + ".",
    )


def _single_stage_procedure(result: SingleStageResult) -> tuple[str, ...]:
    inputs = result.inputs
    tie = result.equilibrium_line
    return (
        "## Balance de materia de una etapa",
        "La mezcla se calcula con el balance ponderado $M=(Fz_F+Sz_S)/(F+S)$; "
        "las fases E y R reutilizan la línea de reparto ya resuelta.",
        "La regla de la palanca sobre la línea de reparto determina las cantidades de extracto y refinado; "
        "se presentan los flujos ya calculados sin recalcular el resultado.",
        f"F = {inputs.feed_flow_kg_h:.4f} kg/h; composición: {_composition(inputs.feed)}.",
        f"S = {inputs.solvent_flow_kg_h:.4f} kg/h; composición: {_composition(inputs.solvent)}.",
        f"M: {_composition(result.mixture)}.",
        f"E: {_composition(tie.extract)}; flujo = {result.extract_flow_kg_h:.4f} kg/h.",
        f"R: {_composition(tie.raffinate)}; flujo = {result.raffinate_flow_kg_h:.4f} kg/h.",
        f"Procedencia de E–R: **{_ORIGIN_LABELS[tie.origin]}**; parámetro = {tie.parameter!s}.",
        *_balance_lines(result.global_balance_residual, result.component_balance_residuals),
        *_warning_lines((*result.system.warnings, *result.warnings, *tie.warnings)),
    )


def _minimum_solvent_lines(minimum: MinimumSolventResult) -> tuple[str, ...]:
    candidate = minimum.candidates[minimum.controlling_candidate_index]
    lines = [
        "## Candidato de alimentación; selector físico pendiente",
        f"Flujo almacenado del candidato de alimentación: {minimum.controlling_kg_h:.6f} kg/h. "
        "Este valor no certifica el mínimo global físico Smin.",
        "La construcción metodológica busca Mmin en la intersección F–S con Emax–RN y usa "
        "S/F = |F−Mmin|/|Mmin−S|; esta capa de presentación no resuelve una intersección nueva.",
        f"Candidato controlador registrado #{minimum.controlling_candidate_index + 1}; "
        f"Mmin = {_composition(candidate.mixture)}; Emax = {_composition(candidate.extract)}.",
    ]
    for index, candidate in enumerate(minimum.candidates, start=1):
        if candidate.status is CandidateStatus.APPLICABLE:
            lines.append(
                f"- Candidato {index}: aplicable; flujo = {candidate.solvent_flow_kg_h:.6f} kg/h; "
                f"residuo = {candidate.residual_kg_h:.3e} kg/h; "
                f"extracto = {_composition(candidate.extract)}; mezcla = {_composition(candidate.mixture)}."
            )
        else:
            reason = candidate.rejection_reason.value if candidate.rejection_reason else "sin detalle"
            lines.append(f"- Candidato {index}: rechazado ({reason}).")
    lines.extend(minimum.warnings)
    return tuple(lines)


def _hunter_nash_procedure(result: HunterNashResult) -> tuple[str, ...]:
    inputs = result.inputs
    mode = "directo" if inputs.solvent_mode.value == "direct" else "múltiplo del candidato provisional"
    solute_key = result.system.inputs.roles.key_for(ComponentRole.SOLUTE).value
    threshold = max(
        BALANCE_ABS_TOL_KG_H,
        BALANCE_REL_TOL * (inputs.feed_flow_kg_h + result.operating_solvent_kg_h),
    )
    parts = [
        "## Entradas y solvente operativo",
        f"Alimentación F = {inputs.feed_flow_kg_h:.4f} kg/h; composición: {_composition(inputs.feed)}.",
        f"Solvente operativo ({mode}) = {result.operating_solvent_kg_h:.4f} kg/h; "
        f"composición: {_composition(inputs.solvent)}.",
        *_minimum_solvent_lines(result.minimum_solvent),
        "## Construcción balanceada de M y E1",
        "M usa el balance ponderado almacenado de F y S. E1 y RN se toman de la cascada balanceada.",
        f"M: {_composition(result.mixture)}; operandos F = {inputs.feed_flow_kg_h:.4f} kg/h y "
        f"S = {result.operating_solvent_kg_h:.4f} kg/h.",
        f"Balance ponderado: M = (F zF + S zS)/(F + S) = {_composition(result.mixture)}.",
        f"E1 balanceado: {_composition(result.first_extract)}.",
        f"RN objetivo: {_composition(result.target_raffinate)}; fracción objetivo del soluto = "
        f"{inputs.target_raffinate_solute_fraction:.5f}.",
        f"RN alcanzado: {_composition(result.achieved_raffinate)}; es el refinado de la última etapa completa.",
    ]
    if result.design_construction is None:
        parts.extend(("## Construcción objetivo", "La construcción objetivo no está disponible en el resultado almacenado."))
    else:
        construction = result.design_construction
        parts.extend((
            "## Construcción objetivo",
            f"E1 objetivo: {_composition(construction.first_extract)}.",
            f"P objetivo (coordenadas cartesianas): x={construction.operating_point.x:.6f}, "
            f"y={construction.operating_point.y:.6f}.",
            f"RN objetivo de la construcción: {_composition(construction.target_raffinate)}.",
        ))
    parts.extend((
        "## Punto externo y diferencia",
        f"P balanceado almacenado (coordenadas cartesianas, no composición ternaria): "
        f"x={result.operating_point.x:.6f}, y={result.operating_point.y:.6f}.",
        f"E1 balanceado: {_composition(result.first_extract)}; RN alcanzado: {_composition(result.achieved_raffinate)}.",
        f"Tolerancia de balance compartida: {threshold:.3e} kg/h.",
        "## Etapas enteras balanceadas",
    ))
    for stage in result.stages:
        origin = _ORIGIN_LABELS[stage.tie_line_origin]
        parts.extend((
            f"### Etapa {stage.number}",
            f"Equilibrio E_{stage.number}: {_composition(stage.extract)} → "
            f"R_{stage.number}: {_composition(stage.raffinate)}.",
            f"Línea de reparto: **{origin}**; parámetro = {stage.tie_line_parameter:.6f}; "
            f"residuo de equilibrio = {stage.equilibrium_residual:.3e}.",
        ))
        if stage.extract_flow_kg_h is not None and stage.raffinate_flow_kg_h is not None:
            parts.append(
                f"Flujos: E = {stage.extract_flow_kg_h:.4f} kg/h; "
                f"R = {stage.raffinate_flow_kg_h:.4f} kg/h."
            )
            parts.append(
                "Residuos de balance A/B/C: "
                + ", ".join(f"{value:.3e} kg/h" for value in stage.residuals_kg_h)
                + f"; global = {stage.global_balance_residual_kg_h:.3e} kg/h."
            )
        if not stage.is_final:
            parts.extend((
                f"Construcción operativa: R_{stage.number}–P–E_{stage.number + 1}; "
                f"siguiente extracto = {_composition(stage.next_extract)}.",
                f"P = ({stage.operating_point.x:.6f}, {stage.operating_point.y:.6f}); "
                f"parámetro de intersección = {stage.operating_line_parameter:.6f}; "
                f"residuo geométrico = {stage.geometric_residual:.3e}.",
            ))
    parts.extend((
        "## Conteo de etapas enteras",
        f"Se cuentan **{result.stage_count} etapas completas**. El conteo se detiene en la primera etapa cuyo refinado "
        "alcanza o cruza la fracción objetivo de soluto en R_N; no se interpola una fracción de etapa ni se informa "
        "un número fraccionario de etapas.",
        "## Auditoría global almacenada",
        f"Residuo global: {result.overall_global_balance_residual_kg_h:.3e} kg/h; residuos ABC: "
        + ", ".join(f"{value:.3e}" for value in result.overall_component_balance_residuals_kg_h)
        + " kg/h.",
        f"Umbral compartido: {threshold:.3e} kg/h.",
        *_warning_lines((*result.system.warnings, *result.minimum_solvent.warnings, *result.warnings)),
    ))
    return tuple(parts)


def _warning_lines(warnings: tuple[str, ...]) -> tuple[str, ...]:
    unique = tuple(dict.fromkeys(_WARNING_TRANSLATIONS.get(item, item) for item in warnings))
    if not unique:
        return ("Advertencias: ninguna.",)
    return ("Advertencias:", *(f"- {warning}" for warning in unique))


def build_procedure(result: SingleStageResult | HunterNashResult) -> str:
    """Build the complete on-screen Markdown procedure from a stored result."""
    common = _common_sections(result.system)
    if isinstance(result, SingleStageResult):
        return "\n\n".join((*common, *_single_stage_procedure(result)))
    if isinstance(result, HunterNashResult):
        return "\n\n".join((*common, *_hunter_nash_procedure(result)))
    raise TypeError("Procedure requires a stored single-stage or Hunter-Nash result")


def build_pdf_procedure(result: SingleStageResult | HunterNashResult) -> str:
    """Build canonical academic procedure text independent of screen switches."""
    return "\n\n".join((
        build_procedure(result),
        "## Capas de diagrama para el PDF",
        "Se incluye visibilidad académica completa: curva binodal, puntos experimentales, líneas de reparto, etiquetas "
        "y, para Hunter–Nash, las construcciones de escalonamiento pertinentes.",
    ))

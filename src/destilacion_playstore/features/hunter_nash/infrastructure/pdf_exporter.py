"""Academic PDF export from immutable, already-calculated ternary results."""

from __future__ import annotations

from dataclasses import dataclass, replace
from io import BytesIO
from unicodedata import normalize

from fpdf import FPDF

from destilacion_playstore.features.hunter_nash.domain.models import (
    HunterNashResult,
    SingleStageResult,
    TernaryEquilibriumSystem,
)
from destilacion_playstore.features.hunter_nash.presentation.chart_data import (
    ChartLine,
    ChartPoint,
    TernaryChartData,
    build_hunter_nash_chart_data,
    build_single_stage_chart_data,
)
from destilacion_playstore.features.hunter_nash.presentation.state import (
    DiagramOptions,
    DiagramView,
    ExtractionMode,
)
from destilacion_playstore.features.hunter_nash.domain.tolerances import (
    BALANCE_ABS_TOL_KG_H,
    BALANCE_REL_TOL,
    COORDINATE_TOL,
    GEOMETRIC_RESIDUAL_TOL,
)


@dataclass(frozen=True, slots=True)
class TernaryPdfReport:
    """Snapshot of the active result and its canonical academic presentation."""

    mode: ExtractionMode | str
    result: SingleStageResult | HunterNashResult
    procedure: str
    chart_data: TernaryChartData

    def __post_init__(self) -> None:
        mode = ExtractionMode(self.mode)
        expected = SingleStageResult if mode is ExtractionMode.SINGLE_STAGE else HunterNashResult
        if not isinstance(self.result, expected):
            raise ValueError("PDF mode does not match its active result")
        if not isinstance(self.procedure, str) or not self.procedure.strip():
            raise ValueError("PDF procedure must be present")
        if self.chart_data.component_names != self.result.system.inputs.names:
            raise ValueError("PDF chart data does not belong to the active result")
        object.__setattr__(self, "chart_data", _canonical_chart(self.result))
        object.__setattr__(self, "mode", mode)

    @property
    def system(self) -> TernaryEquilibriumSystem:
        return self.result.system

    @property
    def warnings(self) -> tuple[str, ...]:
        if isinstance(self.result, SingleStageResult):
            warnings = (
                *self.chart_data.warnings,
                *self.result.system.warnings,
                *self.result.warnings,
                *self.result.equilibrium_line.warnings,
            )
        else:
            warnings = (
                *self.chart_data.warnings,
                *self.result.system.warnings,
                *self.result.minimum_solvent.warnings,
                *self.result.warnings,
            )
        return tuple(dict.fromkeys(warnings))


def _canonical_chart(result: SingleStageResult | HunterNashResult) -> TernaryChartData:
    options = DiagramOptions(
        show_grid=True,
        show_experimental_points=True,
        show_tie_lines=True,
        show_labels=True,
        show_hunter_nash=True,
    )
    if isinstance(result, SingleStageResult):
        data = build_single_stage_chart_data(result, options)
        return replace(
            data,
            experimental_points=tuple(
                replace(point, label=None) for point in data.experimental_points
            ),
        )
    data = build_hunter_nash_chart_data(result.system, result, options)
    return replace(
        data,
        experimental_points=tuple(
            replace(point, label=None) for point in data.experimental_points
        ),
    )


def build_pdf_report(
    result: SingleStageResult | HunterNashResult,
    procedure: str,
) -> TernaryPdfReport:
    """Project stored result values into canonical PDF layers, including Smin."""
    if isinstance(result, SingleStageResult):
        mode = ExtractionMode.SINGLE_STAGE
    elif isinstance(result, HunterNashResult):
        mode = ExtractionMode.HUNTER_NASH
    else:
        raise TypeError("PDF export requires a stored single-stage or Hunter-Nash result")
    return TernaryPdfReport(mode, result, procedure, _canonical_chart(result))


def _plain(value: object) -> str:
    text = str(value)
    replacements = {
        "→": "->", "←": "<-", "↔": "<->", "–": "-", "—": "-",
        "·": " ", "≥": ">=", "≤": "<=", "₁": "1", "₂": "2",
        "ₙ": "N", "α": "alpha", "β": "beta", "λ": "lambda",
        "∩": " intersection ", "≈": "~", "−": "-", "×": "x", "²": "2", "³": "3",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return normalize("NFC", text).encode("latin-1", errors="ignore").decode("latin-1")


def _composition(composition) -> str:
    return "A={:.4f}  B={:.4f}  C={:.4f}".format(*composition.as_tuple())


def _write_lines(pdf: FPDF, lines: tuple[str, ...] | list[str]) -> None:
    for line in lines:
        line = _plain(line).replace("**", "").replace("$", "")
        if line.startswith("## "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 12)
            pdf.multi_cell(0, 7, line[3:], new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=9)
        elif line.startswith("### "):
            pdf.ln(1)
            pdf.set_font("Helvetica", "B", 10)
            pdf.multi_cell(0, 6, line[4:], new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=9)
        else:
            pdf.multi_cell(0, 4.5, line.replace("- ", "  - ", 1) if line.startswith("- ") else line, new_x="LMARGIN", new_y="NEXT")


def _result_lines(result: SingleStageResult | HunterNashResult) -> list[str]:
    solubility_table = [
        "## Curva de solubilidad experimental",
        "Fila | A % | B % | C %",
        *(
            f"{index} | {point.a * 100:.4f} | {point.b * 100:.4f} | {point.c * 100:.4f}"
            for index, point in enumerate(result.system.inputs.solubility_points, start=1)
        ),
    ]
    tie_line_table = [
        "## Líneas de reparto experimentales",
        "Fila | Extracto A/B/C | Refinado A/B/C",
        *(
            f"{index} | {_composition(tie.extract)} | {_composition(tie.raffinate)}"
            for index, tie in enumerate(result.system.inputs.tie_lines, start=1)
        ),
    ]
    if isinstance(result, SingleStageResult):
        return [
            *solubility_table,
            *tie_line_table,
            "## Resultados de una etapa",
            f"F = {result.inputs.feed_flow_kg_h:.4f} kg/h; composicion: {_composition(result.inputs.feed)}",
            f"S = {result.inputs.solvent_flow_kg_h:.4f} kg/h; composicion: {_composition(result.inputs.solvent)}",
            f"M: {_composition(result.mixture)}",
            "Corriente | Flujo kg/h | A | B | C",
            f"Extracto | {result.extract_flow_kg_h:.4f} | {_composition(result.equilibrium_line.extract)}",
            f"Refinado | {result.raffinate_flow_kg_h:.4f} | {_composition(result.equilibrium_line.raffinate)}",
            f"Origen del equilibrio: {result.equilibrium_line.origin.value}",
            f"Residuo global: {result.global_balance_residual:.6g} kg/h",
        ]
    raffinate_lines = (
        [f"R_N: {_composition(result.achieved_raffinate)}"]
        if result.target_raffinate == result.achieved_raffinate
        else [
            f"R_N objetivo: {_composition(result.target_raffinate)}",
            f"R_N alcanzado: {_composition(result.achieved_raffinate)}",
        ]
    )
    return [
        *solubility_table,
        *tie_line_table,
        "## Resultados Hunter-Nash",
        f"F = {result.inputs.feed_flow_kg_h:.4f} kg/h; composicion: {_composition(result.inputs.feed)}",
        f"S operativo = {result.operating_solvent_kg_h:.4f} kg/h; modo = {result.inputs.solvent_mode.value}; composicion: {_composition(result.inputs.solvent)}",
        f"Candidato de alimentación = {result.minimum_solvent.controlling_kg_h:.4f} kg/h; Smin físico pendiente",
        f"M: {_composition(result.mixture)}; E1: {_composition(result.first_extract)}",
        f"P: x={result.operating_point.x:.5f}, y={result.operating_point.y:.5f}",
        *raffinate_lines,
        "Etapa | E(A,B,C) | R(A,B,C) | E kg/h | R kg/h | Origen | Residuo equilibrio | Residuo balance",
        *(
            f"{stage.number} | {_composition(stage.extract)} | {_composition(stage.raffinate)} | {stage.extract_flow_kg_h} | {stage.raffinate_flow_kg_h} | {stage.tie_line_origin.value} | {stage.equilibrium_residual:.6g} | {stage.global_balance_residual_kg_h:.6g}"
            for stage in result.stages
        ),
        f"Numero de etapas completas: {result.stage_count}",
    ]


def _warning_section(report: TernaryPdfReport) -> list[str]:
    if not report.warnings:
        return ["## Advertencias", "Ninguna."]
    return ["## Advertencias", *(f"- {warning}" for warning in report.warnings)]


class _AcademicPdf(FPDF):
    def footer(self) -> None:
        self.set_y(-10)
        self.set_font("Helvetica", size=8)
        self.set_text_color(90, 100, 110)
        mode = getattr(self, "report_mode", ExtractionMode.HUNTER_NASH)
        title = "Hunter–Nash" if mode is ExtractionMode.HUNTER_NASH else "Etapa única"
        self.cell(0, 5, _plain(f"{title} | {self.page_no()}"), align="C")


def _heading(pdf: FPDF, value: str, level: int = 1) -> None:
    pdf.set_text_color(24, 74, 82)
    pdf.set_font("Helvetica", "B", 15 if level == 1 else 11)
    pdf.multi_cell(0, 7 if level == 1 else 5.5, _plain(value), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(35, 43, 50)
    pdf.set_font("Helvetica", size=8.5)


def _paragraph(pdf: FPDF, value: str, *, size: float = 8.5) -> None:
    pdf.set_font("Helvetica", size=size)
    pdf.multi_cell(0, 4.5, _plain(value), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)


def _table(pdf: FPDF, headers: tuple[str, ...], rows, widths: tuple[float, ...]) -> None:
    """Write wrapping rows that fit the page width and repeat headers after page breaks."""
    if len(headers) != len(widths):
        raise ValueError("Table column widths do not match headers")
    total_width = sum(widths)
    if total_width > pdf.epw:
        widths = tuple(width * pdf.epw / total_width for width in widths)

    def row_height(values: tuple[str, ...], line_height: float) -> float:
        heights = tuple(
            pdf.multi_cell(
                width - 2,
                line_height,
                _plain(value),
                dry_run=True,
                output="HEIGHT",
                padding=0,
            )
            for value, width in zip(values, widths, strict=True)
        )
        return max((float(height) for height in heights), default=line_height) + 2

    def write_row(values: tuple[str, ...], *, header: bool = False) -> None:
        height = row_height(values, 3.5 if header else 3.4)
        if pdf.get_y() + height > pdf.page_break_trigger:
            pdf.add_page()
            if not header:
                write_header()
        if height > pdf.page_break_trigger - pdf.t_margin:
            raise ValueError("PDF table row is taller than a page and cannot be rendered without clipping")
        y = pdf.get_y()
        x = pdf.l_margin
        for value, width in zip(values, widths, strict=True):
            pdf.set_xy(x, y)
            if header:
                pdf.set_fill_color(225, 239, 237)
                pdf.rect(x, y, width, height, style="DF")
            else:
                pdf.rect(x, y, width, height)
            pdf.set_xy(x + 1, y + 1)
            pdf.set_font("Helvetica", "B" if header else "", 7)
            pdf.multi_cell(
                width - 2,
                3.5 if header else 3.4,
                _plain(value),
                align="C" if header else "L",
                new_x="RIGHT",
                new_y="TOP",
                padding=0,
            )
            x += width
        pdf.set_xy(pdf.l_margin, y + height)
        pdf.set_font("Helvetica", size=7)

    def write_header() -> None:
        pdf.set_font("Helvetica", "B", 7)
        write_row(headers, header=True)

    write_header()
    for row in rows:
        values = tuple(str(value) for value in row)
        if len(values) != len(widths):
            raise ValueError("Table row does not match its headers")
        write_row(values)
    pdf.ln(2)


def _flow(value: float | None) -> str:
    return "no disponible" if value is None else f"{value:.4f}"


def _composition_row(value) -> str:
    return " / ".join(f"{item:.4f}" for item in value.as_tuple())


def _origin_label(value) -> str:
    return {"experimental": "experimental", "interpolated": "interpolada", "extrapolated": "extrapolada"}.get(value.value, value.value)


def _draw_figure(
    pdf: FPDF,
    renderer,
    data: TernaryChartData,
    caption: str,
    *,
    intro: tuple[tuple[str, str], ...] = (),
) -> None:
    landscape = data.options.view in (DiagramView.CONSTRUCTION, DiagramView.BALANCED)
    figure_size = (9.0, 5.4) if landscape else (5.4, 5.4)
    image = renderer(data, data.options, dpi=230, figure_size=figure_size)
    pdf.add_page(orientation="L" if landscape else "P")
    label, _, rest = caption.partition(". ")
    title, _, description = rest.partition(". ")
    _heading(pdf, f"{label}. {title}")
    if description:
        _paragraph(pdf, description)
    for heading, paragraph in intro:
        if heading:
            _heading(pdf, heading, 2)
        _paragraph(pdf, paragraph, size=7.5)
    aspect = figure_size[0] / figure_size[1]
    y = pdf.get_y() + 2
    available_height = max(20, pdf.page_break_trigger - y - 4)
    width = min(pdf.epw, available_height * aspect)
    x = pdf.l_margin + (pdf.epw - width) / 2
    pdf.image(BytesIO(image), x=x, y=y, w=width, h=width / aspect)


def _stage_operands(result: HunterNashResult, index: int):
    stage = result.stages[index]
    previous = result.stages[index - 1] if index else None
    following = result.stages[index + 1] if index + 1 < len(result.stages) else None
    r_flow = result.inputs.feed_flow_kg_h if previous is None else previous.raffinate_flow_kg_h
    r_comp = result.inputs.feed if previous is None else previous.raffinate
    e_flow = result.operating_solvent_kg_h if following is None else following.extract_flow_kg_h
    e_comp = result.inputs.solvent if following is None else following.extract
    return stage, r_flow, r_comp, e_flow, e_comp


def _academic_hunter_nash_chart(system, result, view: DiagramView) -> TernaryChartData:
    options = DiagramOptions(
        show_grid=True,
        show_experimental_points=True,
        show_tie_lines=True,
        show_labels=True,
        show_hunter_nash=True,
        view=view,
    )
    data = build_hunter_nash_chart_data(system, result, options)
    return replace(
        data,
        title="",
        experimental_points=tuple(replace(point, label=None) for point in data.experimental_points),
    )


def _write_hunter_nash(pdf: FPDF, report: TernaryPdfReport, renderer) -> None:
    result = report.result
    assert isinstance(result, HunterNashResult)
    inputs = result.inputs
    system = result.system
    names = system.inputs.names.as_tuple()
    roles = system.inputs.roles
    _heading(pdf, "A. Datos de entrada")
    _paragraph(pdf, f"Componentes A/B/C: {names[0]} / {names[1]} / {names[2]}.")
    _paragraph(pdf, f"Roles: soluto {roles.solute.value}; solvente de extracción {roles.extraction_solvent.value}; portador {roles.carrier.value}.")
    solvent_mode = "directo" if inputs.solvent_mode.value == "direct" else "múltiplo del candidato provisional"
    _paragraph(pdf, f"F = {inputs.feed_flow_kg_h:.4f} kg/h; zF = {_composition_row(inputs.feed)}. Solvente: {solvent_mode}; S operativo = {result.operating_solvent_kg_h:.4f} kg/h; zS = {_composition_row(inputs.solvent)}. RN objetivo = {_composition_row(result.target_raffinate)}.")

    _heading(pdf, "B. Datos experimentales")
    _heading(pdf, "Nodos medidos de solubilidad (fracciones A/B/C)", 2)
    solubility = ((i, *point.as_tuple()) for i, point in enumerate(system.inputs.solubility_points, 1))
    _table(pdf, ("Fila", "A", "B", "C"), ((i, f"{a:.4f}", f"{b:.4f}", f"{c:.4f}") for i, a, b, c in solubility), (14, 48, 48, 48))
    _heading(pdf, "Pares originales de líneas de reparto (fracciones A/B/C)", 2)
    _paragraph(pdf, "Se muestran las coordenadas guardadas de cada par; esta tabla no distingue entre mediciones directas y coordenadas inferidas.", size=7.5)
    tie_rows = ((i, _composition_row(tie.extract), _composition_row(tie.raffinate)) for i, tie in enumerate(system.inputs.tie_lines, 1))
    _table(pdf, ("Fila", "Extracto A/B/C", "Refinado A/B/C"), tie_rows, (14, 72, 72))

    for view, label, caption in (
        (DiagramView.EQUILIBRIUM, "C. Equilibrio", "Ramas y corrientes almacenadas; esta proyección no incluye una cascada."),
        (DiagramView.FEED_CANDIDATE, "D. Candidato de alimentación", "Valor candidato almacenado; el selector del mínimo físico global sigue pendiente."),
    ):
        data = _academic_hunter_nash_chart(system, result, view)
        if view is DiagramView.FEED_CANDIDATE:
            candidate = result.minimum_solvent.candidates[result.minimum_solvent.controlling_candidate_index]
            intro = [("D. Candidato de alimentación provisional", f"Flujo candidato = {candidate.solvent_flow_kg_h:.6f} kg/h; Smin físico pendiente, sin certificación global. Mmin = {_composition_row(candidate.mixture)}; Emax = {_composition_row(candidate.extract)}. Procedencia del equilibrio almacenado: {_origin_label(candidate.feed_tie_line.origin) if candidate.feed_tie_line else 'no disponible'}.")]
            if candidate.feed_tie_line is not None:
                intro.append(("", f"Extremos de la línea guardada: E = {_composition_row(candidate.feed_tie_line.extract)}; R = {_composition_row(candidate.feed_tie_line.raffinate)}."))
            intro.append(("", "Método: Mmin = (F–S) ∩ (Emax–RN); S/F = |F−Mmin|/|Mmin−S|. La presentación informa el candidato almacenado y no vuelve a resolver la intersección."))
            _draw_figure(pdf, renderer, data, f"{label}. {caption}", intro=tuple(intro))
        else:
            _draw_figure(pdf, renderer, data, f"{label}. {caption}")

    mode = "directo" if inputs.solvent_mode.value == "direct" else "múltiplo del candidato provisional"
    multiple = f"; multiplicador almacenado = {inputs.solvent_value:.6g} del candidato provisional" if inputs.solvent_mode.value != "direct" else ""
    if result.design_construction is None:
        design_summary = "No existe una construcción geométrica objetivo almacenada."
    else:
        design = result.design_construction
        design_summary = f"E1 objetivo = {_composition_row(design.first_extract)}; RN objetivo = {_composition_row(design.target_raffinate)}; P objetivo cartesiano = ({design.operating_point.x:.6f}, {design.operating_point.y:.6f})."
    data = _academic_hunter_nash_chart(system, result, DiagramView.CONSTRUCTION)
    _draw_figure(
        pdf,
        renderer,
        data,
        "E–G. Operación, mezcla y construcción.",
        intro=(
            ("E. Solvente operativo", f"Modo {mode}{multiple}; S = {result.operating_solvent_kg_h:.6f} kg/h. El flujo candidato de alimentación es {result.minimum_solvent.controlling_kg_h:.6f} kg/h; Smin físico pendiente, sin certificación global."),
            ("F. Mezcla por balance ponderado", f"M = (F zF + S zS)/(F + S); F = {inputs.feed_flow_kg_h:.6f} kg/h, S = {result.operating_solvent_kg_h:.6f} kg/h, M = {_composition_row(result.mixture)}."),
            ("G. Construcción objetivo E1", f"E1 es la intersección de M–RN objetivo con la rama extracto. {design_summary}"),
        ),
    )
    data = _academic_hunter_nash_chart(system, result, DiagramView.BALANCED)
    _draw_figure(
        pdf,
        renderer,
        data,
        "H–I. Punto externo y cascada.",
        intro=(
            ("H. Punto externo y diferencia", f"P = intersección(F–E1, S–RN alcanzado), punto de diferencia: ({result.operating_point.x:.6f}, {result.operating_point.y:.6f}). P balanceado es cartesiano, no una composición. E1 balanceado = {_composition_row(result.first_extract)}; RN alcanzado = {_composition_row(result.achieved_raffinate)}; RN objetivo = {_composition_row(result.target_raffinate)}."),
            ("I. Cascada balanceada", "Ei → Ri por equilibrio; Ri–P → E(i+1) por operación."),
        ),
    )

    pdf.add_page(orientation="P")
    _heading(pdf, "J–K. Etapas enteras balanceadas")
    _paragraph(pdf, f"Número almacenado de etapas completas: {result.stage_count}. Los flujos ausentes aparecen como no disponibles; no se estiman.")
    stage_rows = ((stage.number, _composition_row(stage.extract), _composition_row(stage.raffinate), _flow(stage.extract_flow_kg_h), _flow(stage.raffinate_flow_kg_h), _origin_label(stage.tie_line_origin)) for stage in result.stages)
    _table(pdf, ("Etapa", "Extracto A/B/C", "Refinado A/B/C", "E kg/h", "R kg/h", "Procedencia"), stage_rows, (13, 43, 43, 25, 25, 24))
    _heading(pdf, "L. Auditoría de balances")
    last = result.stages[-1]
    first = result.stages[0]
    _paragraph(pdf, f"Balance global: F + S = E1 + RN. Entrada = {inputs.feed_flow_kg_h + result.operating_solvent_kg_h:.6f} kg/h; salida = {_flow(first.extract_flow_kg_h)} + {_flow(last.raffinate_flow_kg_h)} kg/h. Residuo almacenado = {result.overall_global_balance_residual_kg_h:.3e} kg/h.")
    _paragraph(pdf, "Residuos ABC globales almacenados: " + ", ".join(f"{v:.3e}" for v in result.overall_component_balance_residuals_kg_h) + " kg/h.")
    if first.extract_flow_kg_h is not None and last.raffinate_flow_kg_h is not None:
        component_rows = []
        for label, feed_value, solvent_value, extract_value, raffinate_value, residual in zip(
            ("A", "B", "C"), inputs.feed.as_tuple(), inputs.solvent.as_tuple(),
            first.extract.as_tuple(), last.raffinate.as_tuple(),
            result.overall_component_balance_residuals_kg_h, strict=True,
        ):
            incoming = inputs.feed_flow_kg_h * feed_value + result.operating_solvent_kg_h * solvent_value
            outgoing = first.extract_flow_kg_h * extract_value + last.raffinate_flow_kg_h * raffinate_value
            component_rows.append((label, f"{incoming:.6f}", f"{outgoing:.6f}", f"{residual:.3e}"))
        _paragraph(pdf, "Por componente, residual = entradas − salidas. Los valores de entradas y salidas se suman desde los operandos almacenados.")
        _table(pdf, ("Componente A/B/C", "Entrada kg/h", "Salida kg/h", "Residual entradas−salidas kg/h"), component_rows, (30, 48, 48, 56))
    else:
        _paragraph(pdf, "Suma ABC global: no disponible porque faltan flujos almacenados de E1 o RN.")
    tolerance = max(BALANCE_ABS_TOL_KG_H, BALANCE_REL_TOL * (inputs.feed_flow_kg_h + result.operating_solvent_kg_h))
    _paragraph(pdf, f"Tolerancia compartida: max({BALANCE_ABS_TOL_KG_H:.1e}, {BALANCE_REL_TOL:.1e} × (F + S)) = {tolerance:.3e} kg/h.")
    _paragraph(pdf, f"Tolerancias de los residuos geométrico y de equilibrio: {GEOMETRIC_RESIDUAL_TOL:.1e} y {COORDINATE_TOL:.1e}, respectivamente; se muestran los residuos almacenados sin declarar aprobación a partir del redondeo.")
    audit_rows = []
    for index in range(len(result.stages)):
        stage, rin, _, ein, _ = _stage_operands(result, index)
        if rin is None or ein is None or stage.extract_flow_kg_h is None or stage.raffinate_flow_kg_h is None:
            totals = ("no disponible", "no disponible")
        else:
            totals = (f"{rin + ein:.4f}", f"{stage.extract_flow_kg_h + stage.raffinate_flow_kg_h:.4f}")
        audit_rows.append((stage.number, *totals, f"{stage.global_balance_residual_kg_h:.3e}", *(f"{x:.3e}" for x in stage.residuals_kg_h), "no disponible" if stage.equilibrium_residual is None else f"{stage.equilibrium_residual:.3e}", "no disponible" if stage.geometric_residual is None else f"{stage.geometric_residual:.3e}"))
    _table(pdf, ("Etapa", "Entrada kg/h", "Salida kg/h", "Global kg/h", "A kg/h", "B kg/h", "C kg/h", "Equil.", "Geom."), audit_rows, (12, 23, 23, 23, 19, 19, 19, 20, 20))
    for index in range(len(result.stages)):
        stage, rin, rcomp, ein, ecomp = _stage_operands(result, index)
        _heading(pdf, f"Operandos etapa {stage.number}", 2)
        geometry_residual = "no disponible" if stage.geometric_residual is None else f"{stage.geometric_residual:.3e}"
        r_label = "F" if index == 0 else f"R{stage.number - 1}"
        e_label = "S" if index + 1 == len(result.stages) else f"E{stage.number + 1}"
        _paragraph(pdf, f"Entradas {r_label}: {_flow(rin)} kg/h, {_composition_row(rcomp)}; {e_label}: {_flow(ein)} kg/h, {_composition_row(ecomp)}. Salidas E{stage.number}: {_flow(stage.extract_flow_kg_h)} kg/h; R{stage.number}: {_flow(stage.raffinate_flow_kg_h)} kg/h. Residuo de equilibrio={stage.equilibrium_residual:.3e}; geométrico={geometry_residual}.")
    warning_translations = {
        "Plait-point estimate is unreliable; terminal continuation is unavailable": "La estimación del punto de pliegue no es confiable; la continuación terminal no está disponible.",
        "One or more equilibrium tie lines were obtained by controlled extrapolation.": "Una o más líneas de reparto del escalonamiento son extrapoladas.",
        "Una o más líneas de reparto del escalonamiento son extrapoladas.": "Una o más líneas de reparto del escalonamiento son extrapoladas.",
        "Controlled extrapolation was used.": "Una o más líneas de reparto del escalonamiento son extrapoladas.",
    }
    warnings = tuple(dict.fromkeys(warning_translations.get(item, item) for item in report.warnings))
    _heading(pdf, "Advertencias registradas", 2)
    if warnings:
        for warning in warnings:
            _paragraph(pdf, "- " + warning)
    else:
        _paragraph(pdf, "Ninguna.")


def export_pdf(report: TernaryPdfReport) -> bytes:
    """Render stored academic results and their canonical figures without solving again."""
    if not isinstance(report, TernaryPdfReport):
        raise TypeError("Expected TernaryPdfReport")
    from destilacion_playstore.features.hunter_nash.presentation.chart_renderer import (
        render_ternary_chart,
    )

    pdf = _AcademicPdf(format="A4")
    pdf.report_mode = report.mode
    pdf.set_compression(False)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.set_title("Extracción líquido-líquido - " + report.mode.value)
    pdf.add_page()
    if isinstance(report.result, HunterNashResult):
        _write_hunter_nash(pdf, report, render_ternary_chart)
    else:
        image = render_ternary_chart(report.chart_data, report.chart_data.options, dpi=300)
        _heading(pdf, "Extracción líquido-líquido ternaria")
        _write_lines(pdf, ["## Modo activo: " + report.mode.value, *_result_lines(report.result), *_warning_section(report)])
        _write_lines(pdf, report.procedure.splitlines())
        pdf.add_page()
        _heading(pdf, "Diagrama ternario académico")
        pdf.image(BytesIO(image), x=27, w=156)
    return bytes(pdf.output())

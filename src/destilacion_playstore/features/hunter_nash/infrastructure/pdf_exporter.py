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
    ExtractionMode,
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
    candidate = result.minimum_solvent.candidates[
        result.minimum_solvent.controlling_candidate_index
    ]
    return replace(
        data,
        experimental_points=tuple(
            replace(point, label=None) for point in data.experimental_points
        ),
        process_points=(
            *data.process_points,
            ChartPoint("M min", candidate.mixture),
            ChartPoint("E max min", candidate.extract),
        ),
        operating_lines=(
            *data.operating_lines,
            ChartLine("F a M min (Smin)", result.inputs.feed, candidate.mixture),
            ChartLine("S a M min (Smin)", result.inputs.solvent, candidate.mixture),
            ChartLine("E max a M min (Smin)", candidate.extract, candidate.mixture),
            ChartLine("R_N objetivo a M min (Smin)", result.target_raffinate, candidate.mixture),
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
        "∩": " intersection ", "≈": "~", "²": "2", "³": "3",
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
        f"Smin = {result.minimum_solvent.controlling_kg_h:.4f} kg/h",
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


def export_pdf(report: TernaryPdfReport) -> bytes:
    """Render a self-contained academic PDF without recalculating the result."""
    if not isinstance(report, TernaryPdfReport):
        raise TypeError("Expected TernaryPdfReport")
    from destilacion_playstore.features.hunter_nash.presentation.chart_renderer import (
        render_ternary_chart,
    )

    image = render_ternary_chart(report.chart_data, report.chart_data.options, dpi=300)
    pdf = FPDF(format="A4")
    pdf.set_compression(False)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    pdf.set_title("Extraccion liquido-liquido - " + report.mode.value)
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 9, "Extraccion liquido-liquido ternaria")
    pdf.set_font("Helvetica", size=9)
    _write_lines(
        pdf,
        [
            "## Modo activo: " + report.mode.value,
            *_result_lines(report.result),
            *_warning_section(report),
        ],
    )
    _write_lines(pdf, report.procedure.splitlines())
    if pdf.get_y() > 140:
        pdf.add_page()
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Diagrama ternario academico", new_x="LMARGIN", new_y="NEXT")
    pdf.image(BytesIO(image), x=27, w=156)
    pdf.set_font("Helvetica", size=8)
    pdf.multi_cell(0, 4, _plain("Capas academicas: binodal, datos experimentales, lineas de reparto, puntos y construcciones del modo activo; independientes de las opciones de pantalla."), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())

from collections.abc import Iterable

from fpdf import FPDF

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.mccabe_thiele.domain.models import McCabeThieleResult
from destilacion_playstore.features.mccabe_thiele.presentation.chart_data import build_chart_data
from destilacion_playstore.features.mccabe_thiele.presentation.procedure import format_stage_section


MARGIN = 15
PLOT_LEFT = 30
PLOT_TOP = 42
PLOT_WIDTH = 160
PLOT_HEIGHT = 205


def _latin1(text: str) -> str:
    return text.replace("°", " grados ").replace("–", "-").replace("→", "->").encode("latin-1", errors="replace").decode("latin-1")


def _map_points(points: Iterable[tuple[float, float]], y_min: float, y_max: float) -> tuple[tuple[float, float], ...]:
    return tuple(
        (
            PLOT_LEFT + x * PLOT_WIDTH,
            PLOT_TOP + PLOT_HEIGHT - (y - y_min) * PLOT_HEIGHT / (y_max - y_min),
        )
        for x, y in points
    )


def _draw_axes(pdf: FPDF, x_title: str, y_title: str, y_min: float, y_max: float) -> None:
    pdf.set_draw_color(134, 158, 169)
    pdf.rect(PLOT_LEFT, PLOT_TOP, PLOT_WIDTH, PLOT_HEIGHT)
    pdf.set_font("Helvetica", size=7)
    for index in range(6):
        fraction = index / 5
        x = PLOT_LEFT + fraction * PLOT_WIDTH
        pdf.line(x, PLOT_TOP + PLOT_HEIGHT, x, PLOT_TOP + PLOT_HEIGHT + 2)
        pdf.set_xy(x - 5, PLOT_TOP + PLOT_HEIGHT + 3)
        pdf.cell(10, 4, f"{fraction:.1f}", align="C")
    for index in range(6):
        fraction = index / 5
        value = y_min + fraction * (y_max - y_min)
        y = PLOT_TOP + PLOT_HEIGHT - fraction * PLOT_HEIGHT
        pdf.line(PLOT_LEFT - 2, y, PLOT_LEFT, y)
        pdf.set_xy(MARGIN, y - 2)
        pdf.cell(13, 4, f"{value:.1f}", align="R")
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_xy(PLOT_LEFT, PLOT_TOP + PLOT_HEIGHT + 9)
    pdf.cell(PLOT_WIDTH, 5, x_title, align="C")
    pdf.set_xy(MARGIN, PLOT_TOP + PLOT_HEIGHT / 2)
    pdf.cell(13, 5, y_title, align="C")


def _draw_series(
    pdf: FPDF,
    points: Iterable[tuple[float, float]],
    *,
    y_min: float,
    y_max: float,
    color: tuple[int, int, int],
    markers: bool = False,
) -> None:
    mapped = _map_points(points, y_min, y_max)
    pdf.set_draw_color(*color)
    pdf.set_fill_color(*color)
    pdf.set_line_width(0.65)
    for start, end in zip(mapped, mapped[1:]):
        pdf.line(*start, *end)
    if markers:
        for x, y in mapped:
            pdf.ellipse(x - 0.6, y - 0.6, 1.2, 1.2, style="F")


def _table_header(pdf: FPDF, headers: tuple[str, ...], widths: tuple[int, ...]) -> None:
    pdf.set_x(MARGIN)
    pdf.set_fill_color(8, 124, 164)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 6)
    for header, width in zip(headers, widths, strict=True):
        pdf.cell(width, 7, header, border=1, fill=True, align="C")
    pdf.ln()
    pdf.set_text_color(23, 50, 64)
    pdf.set_font("Helvetica", size=6)


def _write_equilibrium_table(pdf: FPDF, result: McCabeThieleResult) -> None:
    headers, widths = ("x_A", "y_A", "T [C]"), (55, 55, 55)
    _table_header(pdf, headers, widths)
    for point in result.equilibrium_points:
        if pdf.will_page_break(7):
            pdf.add_page()
            _table_header(pdf, headers, widths)
        pdf.set_x(MARGIN)
        for value, width in zip((f"{point.x_a:.5f}", f"{point.y_a:.5f}", f"{point.temperature_c:.3f}"), widths, strict=True):
            pdf.cell(width, 7, value, border=1, align="R")
        pdf.ln()


def _write_stage_table(pdf: FPDF, result: McCabeThieleResult) -> None:
    headers = ("Etapa", "Seccion", "x inicio", "y inicio", "x eq", "y op", "Linea", "Residual")
    widths = (13, 24, 21, 21, 21, 21, 24, 20)
    _table_header(pdf, headers, widths)
    for step in result.stages:
        if pdf.will_page_break(7):
            pdf.add_page()
            _table_header(pdf, headers, widths)
        values = (str(step.stage_number), format_stage_section(step.section), f"{step.start_x:.5f}", f"{step.start_y:.5f}", f"{step.equilibrium_x:.5f}", f"{step.operating_y:.5f}", step.operating_line, f"{step.residual:.1e}")
        pdf.set_x(MARGIN)
        for value, width in zip(values, widths, strict=True):
            pdf.cell(width, 7, _latin1(value), border=1, align="C")
        pdf.ln()


def _write_mccabe_chart(pdf: FPDF, result: McCabeThieleResult) -> None:
    data = build_chart_data(result)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Diagrama McCabe-Thiele", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=8)
    pdf.cell(0, 5, "Morado: LA (linea de alimentacion)", new_x="LMARGIN", new_y="NEXT")
    _draw_axes(pdf, "x_A [-]", "y_A [-]", 0, 1)
    for points, color in (
        (data.equilibrium, (32, 201, 210)), (data.diagonal, (23, 50, 64)),
        (data.feed_line, (240, 163, 58)), (data.minimum_reflux, (122, 92, 166)),
        (data.rectifying, (8, 124, 164)), (data.stripping, (229, 57, 53)),
    ):
        _draw_series(pdf, ((point.x, point.y) for point in points), y_min=0, y_max=1, color=color)
    for segment in data.stage_segments:
        _draw_series(pdf, ((point.x, point.y) for point in segment.points), y_min=0, y_max=1, color=(20, 20, 20))


def _write_txy_chart(pdf: FPDF, result: McCabeThieleResult) -> None:
    data = build_chart_data(result)
    temperatures = [point.temperature_c for point in result.equilibrium_points]
    padding = max((max(temperatures) - min(temperatures)) * 0.04, 0.5)
    y_min, y_max = min(temperatures) - padding, max(temperatures) + padding
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Diagrama T-x-y", new_x="LMARGIN", new_y="NEXT")
    _draw_axes(pdf, "x_A, y_A [-]", "T [C]", y_min, y_max)
    _draw_series(pdf, ((point.x, point.y) for point in data.liquid_temperature), y_min=y_min, y_max=y_max, color=(32, 201, 210), markers=True)
    _draw_series(pdf, ((point.x, point.y) for point in data.vapor_temperature), y_min=y_min, y_max=y_max, color=(229, 57, 53), markers=True)


def _write_procedure(pdf: FPDF, procedure: str) -> None:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Procedimiento", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    for line in procedure.splitlines():
        pdf.multi_cell(0, 5, _latin1(line), new_x="LMARGIN", new_y="NEXT")


def export_pdf(result: McCabeThieleResult, procedure: str) -> bytes:
    try:
        pdf = FPDF(format="A4")
        pdf.set_margins(MARGIN, MARGIN, MARGIN)
        pdf.set_auto_page_break(auto=True, margin=MARGIN)
        pdf.add_page()
        pdf.set_text_color(23, 50, 64)
        pdf.set_font("Helvetica", "B", 19)
        pdf.cell(0, 11, "McCabe-Thiele", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=9)
        pdf.multi_cell(0, 5, _latin1(
            f"Sistema: {result.component_a.name_es} (A) + {result.component_b.name_es} (B)\n"
            f"Modelo: {result.inputs.equilibrium_kind.value}; P={result.inputs.pressure_kpa:.4f} kPa\n"
            f"Rmin={result.minimum_reflux.r_min_effective:.5f}; Rop={result.operating_reflux.r_operating:.5f}; q={result.feed_condition.q:.5f}\n"
            f"NET={result.net}; NPT={result.npt}; Plato de alimentacion={result.feed_stage}\n"
            f"D={result.distillate_flow_kmol_h:.4f} kmol/h; W={result.bottoms_flow_kmol_h:.4f} kmol/h"
        ), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Tabla de equilibrio", new_x="LMARGIN", new_y="NEXT")
        _write_equilibrium_table(pdf, result)
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Tabla auditable de etapas", new_x="LMARGIN", new_y="NEXT")
        _write_stage_table(pdf, result)
        _write_mccabe_chart(pdf, result)
        _write_txy_chart(pdf, result)
        _write_procedure(pdf, procedure)
        return bytes(pdf.output())
    except Exception as error:
        raise ExportError("No se pudo generar el PDF de McCabe-Thiele") from error


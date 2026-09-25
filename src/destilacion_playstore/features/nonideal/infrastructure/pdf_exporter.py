from collections.abc import Iterable

from fpdf import FPDF

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.nonideal.domain.models import (
    NonidealEquilibriumResult,
)
from destilacion_playstore.features.nonideal.domain.sampling import table_points


PAGE_MARGIN_MM = 15
PLOT_LEFT_MM = 32
PLOT_TOP_MM = 44
PLOT_WIDTH_MM = 158
PLOT_HEIGHT_MM = 205
TABLE_WIDTHS_MM = (15, 15, 21, 21, 18, 20, 20, 15, 15, 15)


def _latin1(text: str) -> str:
    replacements = {"°": " grados", "–": "-", "→": "->", "γ": "gamma"}
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _map_chart_points(
    points: Iterable[tuple[float, float]],
    *,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    left: float,
    top: float,
    width: float,
    height: float,
) -> tuple[tuple[float, float], ...]:
    return tuple(
        (
            left + (x - x_min) * width / (x_max - x_min),
            top + height - (y - y_min) * height / (y_max - y_min),
        )
        for x, y in points
    )


def _write_table_header(pdf: FPDF) -> None:
    headers = (
        "x_A",
        "x_B",
        "gamma_A",
        "gamma_B",
        "T [C]",
        "Psat_A",
        "Psat_B",
        "y_A",
        "y_B",
        "Residual",
    )
    pdf.set_x(PAGE_MARGIN_MM)
    pdf.set_fill_color(8, 124, 164)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 6)
    for width, header in zip(TABLE_WIDTHS_MM, headers, strict=True):
        pdf.cell(width, 8, header, border=1, fill=True, align="C")
    pdf.ln()
    pdf.set_text_color(23, 50, 64)
    pdf.set_font("Helvetica", size=6)


def _write_results_table(pdf: FPDF, result: NonidealEquilibriumResult) -> None:
    _write_table_header(pdf)
    for point in _table_points(result):
        if pdf.will_page_break(7):
            pdf.add_page()
            _write_table_header(pdf)
        values = (
            f"{point.x_a:.2f}",
            f"{point.x_b:.2f}",
            f"{point.gamma_a:.4f}",
            f"{point.gamma_b:.4f}",
            f"{point.temperature_c:.2f}",
            f"{point.psat_a_kpa:.2f}",
            f"{point.psat_b_kpa:.2f}",
            f"{point.y_a:.4f}",
            f"{point.y_b:.4f}",
            f"{point.residual_kpa:.1e}",
        )
        pdf.set_x(PAGE_MARGIN_MM)
        for width, value in zip(TABLE_WIDTHS_MM, values, strict=True):
            pdf.cell(width, 7, value, border=1, align="R")
        pdf.ln()


def _table_points(result: NonidealEquilibriumResult):
    return table_points(result)


def _draw_axes(
    pdf: FPDF,
    *,
    x_title: str,
    y_title: str,
    y_min: float,
    y_max: float,
    y_decimals: int,
) -> None:
    left, top = PLOT_LEFT_MM, PLOT_TOP_MM
    width, height = PLOT_WIDTH_MM, PLOT_HEIGHT_MM
    pdf.set_draw_color(134, 158, 169)
    pdf.set_line_width(0.25)
    pdf.rect(left, top, width, height)
    pdf.set_font("Helvetica", size=8)
    pdf.set_text_color(23, 50, 64)
    for index in range(6):
        fraction = index / 5
        x = left + fraction * width
        pdf.line(x, top + height, x, top + height + 2)
        pdf.set_xy(x - 5, top + height + 3)
        pdf.cell(10, 4, f"{fraction:.1f}", align="C")
    for index in range(5):
        fraction = index / 4
        value = y_min + fraction * (y_max - y_min)
        y = top + height - fraction * height
        pdf.line(left - 2, y, left, y)
        pdf.set_xy(left - 18, y - 2)
        pdf.cell(15, 4, f"{value:.{y_decimals}f}", align="R")
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_xy(left, top + height + 10)
    pdf.cell(width, 5, x_title, align="C")
    pdf.set_xy(PAGE_MARGIN_MM, top + height / 2)
    pdf.cell(15, 5, y_title, align="C")


def _draw_series(
    pdf: FPDF,
    points: Iterable[tuple[float, float]],
    *,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    color: tuple[int, int, int],
) -> None:
    mapped = _map_chart_points(
        points,
        x_min=x_min,
        x_max=x_max,
        y_min=y_min,
        y_max=y_max,
        left=PLOT_LEFT_MM,
        top=PLOT_TOP_MM,
        width=PLOT_WIDTH_MM,
        height=PLOT_HEIGHT_MM,
    )
    pdf.set_draw_color(*color)
    pdf.set_fill_color(*color)
    pdf.set_line_width(0.8)
    for start, end in zip(mapped, mapped[1:]):
        pdf.line(*start, *end)
    for x, y in mapped:
        pdf.ellipse(x - 0.8, y - 0.8, 1.6, 1.6, style="F")


def _write_xy_chart(pdf: FPDF, result: NonidealEquilibriumResult) -> None:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(23, 50, 64)
    pdf.cell(0, 10, "Diagrama x-y", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=8)
    pdf.cell(0, 5, "Cian: equilibrio | Grafito: y = x", new_x="LMARGIN", new_y="NEXT")
    _draw_axes(pdf, x_title="x_A [-]", y_title="y_A [-]", y_min=0, y_max=1, y_decimals=1)
    _draw_series(
        pdf,
        ((point.x_a, point.y_a) for point in result.points),
        x_min=0,
        x_max=1,
        y_min=0,
        y_max=1,
        color=(32, 201, 210),
    )
    _draw_series(
        pdf,
        ((0.0, 0.0), (1.0, 1.0)),
        x_min=0,
        x_max=1,
        y_min=0,
        y_max=1,
        color=(23, 50, 64),
    )


def _write_txy_chart(pdf: FPDF, result: NonidealEquilibriumResult) -> None:
    temperatures = [point.temperature_c for point in result.points]
    minimum, maximum = min(temperatures), max(temperatures)
    padding = max((maximum - minimum) * 0.04, 0.5)
    y_min, y_max = minimum - padding, maximum + padding
    liquid_points = sorted(result.points, key=lambda point: point.x_a)
    vapor_points = sorted(result.points, key=lambda point: point.y_a)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(23, 50, 64)
    pdf.cell(0, 10, "Diagrama T-x-y", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=8)
    pdf.cell(0, 5, "Cian: liquido x_A | Rojo: vapor y_A", new_x="LMARGIN", new_y="NEXT")
    _draw_axes(pdf, x_title="x_A, y_A [-]", y_title="T [grados C]", y_min=y_min, y_max=y_max, y_decimals=1)
    _draw_series(
        pdf,
        ((point.x_a, point.temperature_c) for point in liquid_points),
        x_min=0,
        x_max=1,
        y_min=y_min,
        y_max=y_max,
        color=(32, 201, 210),
    )
    _draw_series(
        pdf,
        ((point.y_a, point.temperature_c) for point in vapor_points),
        x_min=0,
        x_max=1,
        y_min=y_min,
        y_max=y_max,
        color=(229, 57, 53),
    )


def _write_procedure(pdf: FPDF, procedure: str) -> None:
    pdf.add_page()
    pdf.set_text_color(23, 50, 64)
    for raw_line in procedure.splitlines():
        line = raw_line.strip()
        if not line:
            pdf.ln(3)
            continue
        heading = line == "PROCEDIMIENTO DE CALCULO" or (
            len(line) > 2 and line[0].isdigit() and line[1:3] == ". "
        )
        pdf.set_font("Helvetica", "B" if heading else "", 15 if line == "PROCEDIMIENTO DE CALCULO" else 9)
        pdf.multi_cell(0, 5.5, _latin1(line), new_x="LMARGIN", new_y="NEXT")


def export_pdf(result: NonidealEquilibriumResult, procedure: str) -> bytes:
    try:
        pdf = FPDF(format="A4")
        pdf.set_margins(PAGE_MARGIN_MM, PAGE_MARGIN_MM, PAGE_MARGIN_MM)
        pdf.set_auto_page_break(auto=True, margin=PAGE_MARGIN_MM)
        pdf.add_page()
        pdf.set_text_color(23, 50, 64)
        pdf.set_font("Helvetica", "B", 19)
        pdf.cell(0, 11, "Equilibrio no ideal", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=9)
        pdf.multi_cell(
            0,
            5,
            _latin1(
                f"Seleccion: {result.selected_component_1.name_es} + {result.selected_component_2.name_es}\n"
                f"Orden: {result.component_a.name_es} (A) + {result.component_b.name_es} (B)\n"
                f"Presion: {result.pressure_kpa:.6g} kPa\n"
                f"A12={result.van_laar.a12:.8g}; A21={result.van_laar.a21:.8g}\n"
                f"Intervalo numerico de busqueda: {result.common_t_min_c:.3f} a "
                f"{result.common_t_max_c:.3f} grados C"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(3)
        _write_results_table(pdf, result)
        _write_xy_chart(pdf, result)
        _write_txy_chart(pdf, result)
        _write_procedure(pdf, procedure)
        return bytes(pdf.output())
    except Exception as error:
        raise ExportError("No se pudo generar el PDF") from error

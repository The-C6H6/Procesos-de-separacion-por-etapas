from pathlib import Path
from tempfile import TemporaryDirectory

from fpdf import FPDF
from PIL import Image

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.ideal.domain.models import IdealEquilibriumResult


PAGE_MARGIN_MM = 15
CONTENT_WIDTH_MM = 180
TABLE_WIDTHS_MM = (25, 35, 35, 25, 25, 35)


def _fit_image(
    pixel_width: int,
    pixel_height: int,
    max_width_mm: float = CONTENT_WIDTH_MM,
    max_height_mm: float = 230,
) -> tuple[float, float]:
    aspect_ratio = pixel_width / pixel_height
    if aspect_ratio >= max_width_mm / max_height_mm:
        width = max_width_mm
        height = width / aspect_ratio
    else:
        height = max_height_mm
        width = height * aspect_ratio
    return width, height


def _latin1(text: str) -> str:
    replacements = {"α": "alpha", "°": " grados", "–": "-", "→": "->"}
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _write_table_header(pdf: FPDF) -> None:
    headers = ("T [grados C]", "Psat A [kPa]", "Psat B [kPa]", "x_A [-]", "y_A [-]", "alpha [-]")
    pdf.set_x(PAGE_MARGIN_MM)
    pdf.set_fill_color(8, 124, 164)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8)
    for width, header in zip(TABLE_WIDTHS_MM, headers, strict=True):
        pdf.cell(width, 8, header, border=1, fill=True, align="C")
    pdf.ln()
    pdf.set_text_color(23, 50, 64)
    pdf.set_font("Helvetica", size=8)


def _write_results_table(pdf: FPDF, result: IdealEquilibriumResult) -> None:
    _write_table_header(pdf)
    for point in result.points:
        if pdf.will_page_break(7):
            pdf.add_page()
            pdf.set_font("Helvetica", "B", 14)
            pdf.cell(0, 9, "Tabla de equilibrio (continuacion)", new_x="LMARGIN", new_y="NEXT")
            _write_table_header(pdf)
        values = (
            f"{point.temperature_c:.3f}",
            f"{point.psat_a_kpa:.3f}",
            f"{point.psat_b_kpa:.3f}",
            f"{point.x_a:.5f}",
            f"{point.y_a:.5f}",
            f"{point.alpha:.5f}",
        )
        pdf.set_x(PAGE_MARGIN_MM)
        for width, value in zip(TABLE_WIDTHS_MM, values, strict=True):
            pdf.cell(width, 7, value, border=1, align="R")
        pdf.ln()


def _write_chart_page(pdf: FPDF, title: str, image_path: Path) -> None:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(23, 50, 64)
    pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
    with Image.open(image_path) as image:
        width, height = _fit_image(*image.size)
    x = (pdf.w - width) / 2
    pdf.image(image_path, x=x, y=35, w=width, h=height)


def _write_procedure(pdf: FPDF, procedure: str) -> None:
    pdf.add_page()
    pdf.set_text_color(23, 50, 64)
    for raw_line in procedure.splitlines():
        line = raw_line.strip()
        if not line:
            pdf.ln(3)
            continue
        is_heading = line == "PROCEDIMIENTO DE CALCULO" or (
            len(line) > 2 and line[0].isdigit() and line[1:3] == ". "
        )
        pdf.set_font("Helvetica", "B" if is_heading else "", 15 if line == "PROCEDIMIENTO DE CALCULO" else 10)
        pdf.multi_cell(0, 6, _latin1(line), new_x="LMARGIN", new_y="NEXT")


def export_pdf(
    result: IdealEquilibriumResult,
    procedure: str,
    xy_chart_png: bytes,
    txy_chart_png: bytes,
) -> bytes:
    if not xy_chart_png or not txy_chart_png:
        raise ExportError("Falta la captura de una gráfica")

    try:
        pdf = FPDF(format="A4")
        pdf.set_margins(PAGE_MARGIN_MM, PAGE_MARGIN_MM, PAGE_MARGIN_MM)
        pdf.set_auto_page_break(auto=True, margin=PAGE_MARGIN_MM)
        pdf.add_page()
        pdf.set_text_color(23, 50, 64)
        pdf.set_font("Helvetica", "B", 19)
        pdf.cell(0, 11, "Equilibrio ideal", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=10)
        pdf.multi_cell(
            0,
            6,
            _latin1(
                f"Sistema: {result.component_a.name_es} + {result.component_b.name_es}\n"
                f"Presion total: {result.pressure_kpa:.6g} kPa\n"
                f"Temperatura de ebullicion A: {result.boiling_a_c:.4f} grados C\n"
                f"Temperatura de ebullicion B: {result.boiling_b_c:.4f} grados C"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 9, "Resultados", new_x="LMARGIN", new_y="NEXT")
        _write_results_table(pdf, result)

        with TemporaryDirectory() as directory:
            xy_path = Path(directory) / "equilibrium_xy.png"
            txy_path = Path(directory) / "equilibrium_txy.png"
            xy_path.write_bytes(xy_chart_png)
            txy_path.write_bytes(txy_chart_png)
            _write_chart_page(pdf, "Diagrama x-y", xy_path)
            _write_chart_page(pdf, "Diagrama T-x-y", txy_path)

        _write_procedure(pdf, procedure)
        return bytes(pdf.output())
    except ExportError:
        raise
    except Exception as error:
        raise ExportError("No se pudo generar el PDF") from error

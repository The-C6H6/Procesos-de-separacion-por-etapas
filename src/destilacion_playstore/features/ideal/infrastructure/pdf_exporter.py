from pathlib import Path
from tempfile import TemporaryDirectory

from fpdf import FPDF

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.ideal.domain.models import IdealEquilibriumResult


def _latin1(text: str) -> str:
    replacements = {"α": "alpha", "°": " grados", "–": "-", "→": "->"}
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def export_pdf(
    result: IdealEquilibriumResult,
    procedure: str,
    xy_chart_png: bytes,
    txy_chart_png: bytes,
) -> bytes:
    if not xy_chart_png or not txy_chart_png:
        raise ExportError("Falta la captura de una gráfica")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "Equilibrio ideal", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(
        0,
        6,
        _latin1(
            f"Sistema: {result.component_a.name_es} + {result.component_b.name_es}\n"
            f"Presion: {result.pressure_kpa:.6g} kPa\n"
            f"T ebullicion A: {result.boiling_a_c:.4f} °C\n"
            f"T ebullicion B: {result.boiling_b_c:.4f} °C"
        ),
    )

    widths = (24, 34, 34, 24, 24, 24)
    headers = ("T [°C]", "PA° [kPa]", "PB° [kPa]", "xA", "yA", "alpha")
    pdf.set_font("Helvetica", "B", 8)
    for width, header in zip(widths, headers, strict=True):
        pdf.cell(width, 7, _latin1(header), border=1)
    pdf.ln()
    pdf.set_font("Helvetica", size=8)
    for point in result.points:
        values = (
            f"{point.temperature_c:.3f}",
            f"{point.psat_a_kpa:.3f}",
            f"{point.psat_b_kpa:.3f}",
            f"{point.x_a:.5f}",
            f"{point.y_a:.5f}",
            f"{point.alpha:.5f}",
        )
        for width, value in zip(widths, values, strict=True):
            pdf.cell(width, 6, value, border=1)
        pdf.ln()

    try:
        with TemporaryDirectory() as directory:
            xy_path = Path(directory) / "equilibrium_xy.png"
            txy_path = Path(directory) / "equilibrium_txy.png"
            xy_path.write_bytes(xy_chart_png)
            txy_path.write_bytes(txy_chart_png)
            for title, path in (("Diagrama x-y", xy_path), ("Diagrama T-x-y", txy_path)):
                pdf.add_page()
                pdf.set_font("Helvetica", "B", 14)
                pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
                pdf.image(path, x=15, w=180)

        pdf.add_page()
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 10, "Procedimiento", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=8)
        plain = procedure.replace("$", "").replace("#", "").replace("*", "")
        pdf.multi_cell(0, 4.5, _latin1(plain))
        return bytes(pdf.output())
    except Exception as error:
        raise ExportError("No se pudo generar el PDF") from error

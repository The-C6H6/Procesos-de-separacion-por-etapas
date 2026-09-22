from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.styles import Font, PatternFill

from destilacion_playstore.features.ideal.domain.models import IdealEquilibriumResult


HEADERS = (
    "T [°C]",
    "P_A° [kPa]",
    "P_B° [kPa]",
    "x_A [-]",
    "y_A [-]",
    "alpha [-]",
)


def _add_series(chart, title, x_values, y_values, color: str) -> None:
    series = Series(y_values, x_values, title=title)
    series.smooth = True
    series.marker.symbol = "circle"
    series.marker.size = 5
    series.graphicalProperties.line.solidFill = color
    series.marker.graphicalProperties.solidFill = color
    series.marker.graphicalProperties.line.solidFill = color
    chart.series.append(series)


def export_excel(result: IdealEquilibriumResult) -> bytes:
    workbook = Workbook()
    inputs = workbook.active
    inputs.title = "Entradas"
    calculation = workbook.create_sheet("Cálculo")

    input_values = {
        "A1": "Equilibrio ideal",
        "A2": "Presión [kPa]",
        "B2": result.pressure_kpa,
        "A3": "Componente A",
        "B3": result.component_a.name_es,
        "A4": "A_A",
        "B4": result.antoine_a.a,
        "A5": "B_A",
        "B5": result.antoine_a.b,
        "A6": "C_A",
        "B6": result.antoine_a.c,
        "D3": "Componente B",
        "E3": result.component_b.name_es,
        "D4": "A_B",
        "E4": result.antoine_b.a,
        "D5": "B_B",
        "E5": result.antoine_b.b,
        "D6": "C_B",
        "E6": result.antoine_b.c,
        "A12": "T ebullición A [°C]",
        "B12": "=B5/(B4-LN(B2))-B6",
        "A13": "T ebullición B [°C]",
        "B13": "=E5/(E4-LN(B2))-E6",
        "A14": "Paso nominal [°C]",
        "B14": result.nominal_step_c,
    }
    for cell, value in input_values.items():
        inputs[cell] = value

    for column, header in enumerate(HEADERS, 1):
        cell = calculation.cell(11, column, header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="087CA4")

    first_row = 12
    last_row = first_row + len(result.points) - 1
    for row in range(first_row, last_row + 1):
        calculation.cell(row, 1, "=MIN(Entradas!$B$12,Entradas!$B$13)" if row == first_row else f"=MIN(A{row - 1}+Entradas!$B$14,MAX(Entradas!$B$12,Entradas!$B$13))")
        calculation.cell(row, 2, f"=EXP(Entradas!$B$4-Entradas!$B$5/(A{row}+Entradas!$B$6))")
        calculation.cell(row, 3, f"=EXP(Entradas!$E$4-Entradas!$E$5/(A{row}+Entradas!$E$6))")
        calculation.cell(row, 4, f"=(Entradas!$B$2-C{row})/(B{row}-C{row})")
        calculation.cell(row, 5, f"=B{row}*D{row}/Entradas!$B$2")
        calculation.cell(row, 6, f"=B{row}/C{row}")

    calculation["H11"] = "x diagonal"
    calculation["I11"] = "y diagonal"
    calculation["H12"], calculation["I12"] = 0.0, 0.0
    calculation["H13"], calculation["I13"] = 1.0, 1.0

    xy_chart = ScatterChart()
    xy_chart.title = "Equilibrio x-y"
    xy_chart.x_axis.title = "x_A [-]"
    xy_chart.y_axis.title = "y_A [-]"
    xy_chart.scatterStyle = "smoothMarker"
    _add_series(xy_chart, "Equilibrio", Reference(calculation, min_col=4, min_row=first_row, max_row=last_row), Reference(calculation, min_col=5, min_row=first_row, max_row=last_row), "20C9D2")
    _add_series(xy_chart, "y = x", Reference(calculation, min_col=8, min_row=12, max_row=13), Reference(calculation, min_col=9, min_row=12, max_row=13), "173240")
    calculation.add_chart(xy_chart, "H16")

    txy_chart = ScatterChart()
    txy_chart.title = "Diagrama T-x-y"
    txy_chart.x_axis.title = "Composición de A [-]"
    txy_chart.y_axis.title = "T [°C]"
    txy_chart.scatterStyle = "smoothMarker"
    temperatures = Reference(calculation, min_col=1, min_row=first_row, max_row=last_row)
    _add_series(txy_chart, "Líquido x_A", Reference(calculation, min_col=4, min_row=first_row, max_row=last_row), temperatures, "087CA4")
    _add_series(txy_chart, "Vapor y_A", Reference(calculation, min_col=5, min_row=first_row, max_row=last_row), temperatures, "E53935")
    calculation.add_chart(txy_chart, "H32")

    workbook.calculation.calcMode = "auto"
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()

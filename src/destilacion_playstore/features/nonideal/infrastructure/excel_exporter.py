from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.styles import Font, PatternFill

from destilacion_playstore.features.nonideal.domain.models import (
    NonidealEquilibriumResult,
)


HEADERS = (
    "x_A [-]",
    "x_B [-]",
    "gamma_A [-]",
    "gamma_B [-]",
    "T [°C]",
    "P_A° [kPa]",
    "P_B° [kPa]",
    "y_A [-]",
    "y_B [-]",
    "Residual [kPa]",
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


def _write_inputs(sheet, result: NonidealEquilibriumResult) -> None:
    values = {
        "A1": "Equilibrio no ideal",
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
        "A7": "Tmin A [°C]",
        "B7": result.antoine_a.t_min_c,
        "A8": "Tmax A [°C]",
        "B8": result.antoine_a.t_max_c,
        "D3": "Componente B",
        "E3": result.component_b.name_es,
        "D4": "A_B",
        "E4": result.antoine_b.a,
        "D5": "B_B",
        "E5": result.antoine_b.b,
        "D6": "C_B",
        "E6": result.antoine_b.c,
        "D7": "Tmin B [°C]",
        "E7": result.antoine_b.t_min_c,
        "D8": "Tmax B [°C]",
        "E8": result.antoine_b.t_max_c,
        "A10": "A12",
        "B10": result.van_laar.a12,
        "A11": "A21",
        "B11": result.van_laar.a21,
        "A13": "Intervalo numérico de búsqueda [°C]",
        "B13": result.common_t_min_c,
        "C13": result.common_t_max_c,
        "A16": (
            "Nota: si cambia la presión o las constantes, debe regenerar "
            "el archivo para recalcular las raíces brentq."
        ),
    }
    for address, value in values.items():
        sheet[address] = value


def _write_calculation(sheet, result: NonidealEquilibriumResult) -> tuple[int, int]:
    for column, header in enumerate(HEADERS, 1):
        cell = sheet.cell(11, column, header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="087CA4")

    first_row = 12
    last_row = first_row + len(result.points) - 1
    for index, (row, point) in enumerate(
        zip(range(first_row, last_row + 1), result.points, strict=True)
    ):
        sheet.cell(row, 1, point.x_a)
        sheet.cell(row, 2, f"=1-A{row}")
        denominator = f"(Entradas!$B$10*A{row}+Entradas!$B$11*B{row})"
        sheet.cell(
            row,
            3,
            f"=EXP(Entradas!$B$10*(Entradas!$B$11*B{row}/{denominator})^2)",
        )
        sheet.cell(
            row,
            4,
            f"=EXP(Entradas!$B$11*(Entradas!$B$10*A{row}/{denominator})^2)",
        )
        if index == 0:
            temperature = "=Entradas!$E$5/(Entradas!$E$4-LN(Entradas!$B$2))-Entradas!$E$6"
        elif index == len(result.points) - 1:
            temperature = "=Entradas!$B$5/(Entradas!$B$4-LN(Entradas!$B$2))-Entradas!$B$6"
        else:
            temperature = point.temperature_c
        sheet.cell(row, 5, temperature)
        sheet.cell(row, 6, f"=EXP(Entradas!$B$4-Entradas!$B$5/(E{row}+Entradas!$B$6))")
        sheet.cell(row, 7, f"=EXP(Entradas!$E$4-Entradas!$E$5/(E{row}+Entradas!$E$6))")
        sheet.cell(row, 8, f"=C{row}*A{row}*F{row}/Entradas!$B$2")
        sheet.cell(row, 9, f"=D{row}*B{row}*G{row}/Entradas!$B$2")
        sheet.cell(row, 10, f"=C{row}*A{row}*F{row}+D{row}*B{row}*G{row}-Entradas!$B$2")
    return first_row, last_row


def _add_charts(
    sheet,
    first_row: int,
    last_row: int,
    result: NonidealEquilibriumResult,
) -> None:
    sheet["L11"], sheet["M11"] = "x diagonal", "y diagonal"
    sheet["L12"], sheet["M12"] = 0.0, 0.0
    sheet["L13"], sheet["M13"] = 1.0, 1.0

    sheet["N11"], sheet["O11"] = "x_A gráfico", "T líquido gráfico"
    sheet["Q11"], sheet["R11"] = "y_A gráfico", "T vapor gráfico"
    liquid_indices = sorted(
        range(len(result.points)),
        key=lambda index: result.points[index].x_a,
    )
    vapor_indices = sorted(
        range(len(result.points)),
        key=lambda index: result.points[index].y_a,
    )
    for output_row, source_index in enumerate(liquid_indices, first_row):
        source_row = first_row + source_index
        sheet.cell(output_row, 14, f"=A{source_row}")
        sheet.cell(output_row, 15, f"=E{source_row}")
    for output_row, source_index in enumerate(vapor_indices, first_row):
        source_row = first_row + source_index
        sheet.cell(output_row, 17, f"=H{source_row}")
        sheet.cell(output_row, 18, f"=E{source_row}")
    for column in ("N", "O", "Q", "R"):
        sheet.column_dimensions[column].hidden = True

    xy_chart = ScatterChart()
    xy_chart.title = "Equilibrio no ideal x-y"
    xy_chart.x_axis.title = "x_A [-]"
    xy_chart.y_axis.title = "y_A [-]"
    xy_chart.scatterStyle = "smoothMarker"
    _add_series(
        xy_chart,
        "Equilibrio",
        Reference(sheet, min_col=1, min_row=first_row, max_row=last_row),
        Reference(sheet, min_col=8, min_row=first_row, max_row=last_row),
        "20C9D2",
    )
    _add_series(
        xy_chart,
        "y = x",
        Reference(sheet, min_col=12, min_row=12, max_row=13),
        Reference(sheet, min_col=13, min_row=12, max_row=13),
        "173240",
    )
    sheet.add_chart(xy_chart, "L16")

    txy_chart = ScatterChart()
    txy_chart.title = "Diagrama T-x-y"
    txy_chart.x_axis.title = "x_A, y_A [-]"
    txy_chart.y_axis.title = "T [°C]"
    txy_chart.scatterStyle = "smoothMarker"
    txy_chart.visible_cells_only = False
    _add_series(
        txy_chart,
        "Líquido x_A",
        Reference(sheet, min_col=14, min_row=first_row, max_row=last_row),
        Reference(sheet, min_col=15, min_row=first_row, max_row=last_row),
        "20C9D2",
    )
    _add_series(
        txy_chart,
        "Vapor y_A",
        Reference(sheet, min_col=17, min_row=first_row, max_row=last_row),
        Reference(sheet, min_col=18, min_row=first_row, max_row=last_row),
        "E53935",
    )
    sheet.add_chart(txy_chart, "L32")


def export_excel(result: NonidealEquilibriumResult) -> bytes:
    workbook = Workbook()
    inputs = workbook.active
    inputs.title = "Entradas"
    calculation = workbook.create_sheet("Cálculo")
    _write_inputs(inputs, result)
    first_row, last_row = _write_calculation(calculation, result)
    _add_charts(calculation, first_row, last_row, result)
    workbook.calculation.calcMode = "auto"
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()

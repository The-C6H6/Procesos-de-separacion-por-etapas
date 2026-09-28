from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.styles import Font, PatternFill

from destilacion_playstore.features.mccabe_thiele.domain.models import McCabeThieleResult, RefluxMode
from destilacion_playstore.features.mccabe_thiele.presentation.chart_data import build_chart_data
from destilacion_playstore.features.mccabe_thiele.presentation.procedure import format_stage_section


def _series(chart, sheet, title: str, x_col: int, y_col: int, first: int, last: int, color: str) -> None:
    item = Series(
        Reference(sheet, min_col=y_col, min_row=first, max_row=last),
        Reference(sheet, min_col=x_col, min_row=first, max_row=last),
        title=title,
    )
    item.marker.symbol = "circle"
    item.marker.size = 4
    item.graphicalProperties.line.solidFill = color
    item.marker.graphicalProperties.solidFill = color
    item.marker.graphicalProperties.line.solidFill = color
    chart.series.append(item)


def _write_inputs(sheet, result: McCabeThieleResult) -> None:
    mode_formula = "=B22" if result.inputs.reflux_mode is RefluxMode.DIRECT else "=B21*B22"
    values = {
        "A1": "McCabe-Thiele", "A2": "Modelo", "B2": result.inputs.equilibrium_kind.value,
        "A3": "Componente A", "B3": result.component_a.name_es, "A4": "Componente B", "B4": result.component_b.name_es,
        "A5": "Presion [kPa]", "B5": result.inputs.pressure_kpa, "A6": "F [kmol/h]", "B6": result.inputs.feed_flow_kmol_h,
        "A7": "zF [-]", "B7": result.inputs.feed_z_a, "A8": "tF [C]", "B8": result.inputs.feed_temperature_c,
        "A9": "xD [-]", "B9": result.inputs.distillate_x_a, "A10": "xW [-]", "B10": result.inputs.bottoms_x_a,
        "A12": "Balance y condicion termica", "A14": "D [kmol/h]", "B14": "=B6*(B7-B10)/(B9-B10)",
        "A15": "W [kmol/h]", "B15": "=B6-B14", "A16": "HLF [kJ/kmol]", "B16": result.feed_condition.hlf_kj_kmol,
        "A17": "HVF [kJ/kmol]", "B17": result.feed_condition.hvf_kj_kmol, "A18": "HF [kJ/kmol]", "B18": result.feed_condition.hf_kj_kmol,
        "A19": "Fraccion vapor flash", "B19": result.feed_condition.flash.vapor_fraction if result.feed_condition.flash else None,
        "A20": "q [-]", "B20": "=(B17-B18)/(B17-B16)", "A21": "Rmin [-]", "B21": result.minimum_reflux.r_min_effective,
        "A22": "Reflujo ingresado", "B22": result.inputs.reflux_value, "A23": "Rop [-]", "B23": mode_formula,
        "A25": "Pendiente LOZE", "B25": "=B23/(B23+1)", "A26": "Intercepto LOZE", "B26": "=B9/(B23+1)",
        "A27": "Interseccion x", "B27": result.operating_lines.intersection_x, "A28": "Interseccion y", "B28": "=B25*B27+B26",
        "A29": "Pendiente LOZA", "B29": "=(B28-B10)/(B27-B10)", "A30": "Intercepto LOZA", "B30": "=B10*(1-B29)",
        "A32": "Tb [C]", "B32": result.feed_condition.bubble_temperature_c, "A33": "Tr [C]", "B33": result.feed_condition.dew_temperature_c,
    }
    for address, value in values.items():
        sheet[address] = value
    sheet["A35"] = "Las raices, el flash y las etapas se conservan como resultados numericos; el algebra directo usa formulas."


def _write_equilibrium(sheet, result: McCabeThieleResult) -> tuple[int, int]:
    headers = ("x_A [-]", "y_A [-]", "T [C]")
    for column, header in enumerate(headers, 1):
        sheet.cell(1, column, header)
    for row, point in enumerate(result.equilibrium_points, 2):
        sheet.cell(row, 1, point.x_a)
        sheet.cell(row, 2, point.y_a)
        sheet.cell(row, 3, point.temperature_c)
    first, last = 2, len(result.equilibrium_points) + 1
    liquid = sorted(result.equilibrium_points, key=lambda point: point.x_a)
    vapor = sorted(result.equilibrium_points, key=lambda point: point.y_a)
    sheet["F1"], sheet["G1"], sheet["H1"], sheet["I1"] = "x liquid", "T liquid", "y vapor", "T vapor"
    for row, (liquid_point, vapor_point) in enumerate(zip(liquid, vapor, strict=True), 2):
        sheet.cell(row, 6, liquid_point.x_a)
        sheet.cell(row, 7, liquid_point.temperature_c)
        sheet.cell(row, 8, vapor_point.y_a)
        sheet.cell(row, 9, vapor_point.temperature_c)
    return first, last


def _write_stages(sheet, result: McCabeThieleResult) -> None:
    headers = ("Etapa", "Seccion", "x inicio", "y inicio", "x equilibrio", "y equilibrio", "y operacion", "Linea", "Residual", "Alimentacion", "Final", "Rehervidor")
    for column, header in enumerate(headers, 1):
        sheet.cell(1, column, header)
    for row, step in enumerate(result.stages, 2):
        values = (step.stage_number, format_stage_section(step.section), step.start_x, step.start_y, step.equilibrium_x, step.equilibrium_y, step.operating_y, step.operating_line, step.residual, step.is_feed_stage, step.is_final, step.is_reboiler)
        for column, value in enumerate(values, 1):
            sheet.cell(row, column, value)


def _write_charts(sheet, result: McCabeThieleResult, first: int, last: int) -> None:
    data = build_chart_data(result)
    next_col = 11
    series_specs = [
        ("Equilibrio", data.equilibrium, "20C9D2"), ("Diagonal", data.diagonal, "173240"),
        ("LA", data.feed_line, "F0A33A"), ("Rmin", data.minimum_reflux, "7A5CA6"),
        ("LOZE", data.rectifying, "087CA4"), ("LOZA", data.stripping, "E53935"),
    ] + [(f"Etapa {segment.stage_number} {segment.orientation}", segment.points, "202020") for segment in data.stage_segments]
    ranges = []
    for title, points, color in series_specs:
        x_col, y_col = next_col, next_col + 1
        sheet.cell(1, x_col, f"{title} x")
        sheet.cell(1, y_col, f"{title} y")
        for row, point in enumerate(points, 2):
            sheet.cell(row, x_col, point.x)
            sheet.cell(row, y_col, point.y)
        ranges.append((title, x_col, y_col, 2, len(points) + 1, color))
        next_col += 2
    mccabe = ScatterChart()
    mccabe.title = "McCabe-Thiele"
    mccabe.x_axis.title = "x_A [-]"
    mccabe.y_axis.title = "y_A [-]"
    mccabe.visible_cells_only = False
    for spec in ranges:
        _series(mccabe, sheet, *spec)
    sheet.add_chart(mccabe, "K4")
    txy = ScatterChart()
    txy.title = "Diagrama T-x-y"
    txy.x_axis.title = "x_A, y_A [-]"
    txy.y_axis.title = "T [C]"
    txy.visible_cells_only = False
    _series(txy, sheet, "Liquido x_A", 6, 7, first, last, "20C9D2")
    _series(txy, sheet, "Vapor y_A", 8, 9, first, last, "E53935")
    sheet.add_chart(txy, "K20")
    for column in range(6, next_col):
        sheet.column_dimensions[sheet.cell(1, column).column_letter].hidden = True


def export_excel(result: McCabeThieleResult) -> bytes:
    workbook = Workbook()
    inputs = workbook.active
    inputs.title = "Entradas"
    equilibrium = workbook.create_sheet("Equilibrio")
    stages = workbook.create_sheet("Etapas")
    _write_inputs(inputs, result)
    first, last = _write_equilibrium(equilibrium, result)
    _write_stages(stages, result)
    _write_charts(equilibrium, result, first, last)
    for sheet in workbook:
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="087CA4")
    workbook.calculation.calcMode = "auto"
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


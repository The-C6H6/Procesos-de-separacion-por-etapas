from io import BytesIO
from dataclasses import replace

from openpyxl import load_workbook
from openpyxl.chart import ScatterChart

from destilacion_playstore.features.nonideal.infrastructure.excel_exporter import (
    export_excel,
)


def test_workbook_uses_values_for_brentq_and_formulas_for_direct_math(
    nonideal_result,
) -> None:
    workbook = load_workbook(BytesIO(export_excel(nonideal_result)), data_only=False)
    sheet = workbook["Cálculo"]

    assert sheet["A12"].value == 0.0
    assert sheet["A22"].value == 1.0
    assert isinstance(sheet["E13"].value, float)
    assert sheet["E12"].value.startswith("=")
    assert sheet["E22"].value.startswith("=")
    assert sheet["B13"].value == "=1-A13"
    assert sheet["C13"].value.startswith("=EXP(")
    assert sheet["D13"].value.startswith("=EXP(")
    assert sheet["F13"].value.startswith("=EXP(")
    assert sheet["H13"].value.startswith("=")
    assert sheet["J13"].value.startswith("=")


def test_workbook_has_headers_units_and_regeneration_note(nonideal_result) -> None:
    workbook = load_workbook(BytesIO(export_excel(nonideal_result)), data_only=False)
    inputs = workbook["Entradas"]
    calculation = workbook["Cálculo"]

    assert [calculation.cell(11, column).value for column in range(1, 11)] == [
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
    ]
    assert "regenerar" in inputs["A16"].value.lower()
    assert inputs["A13"].value == "Intervalo numérico de búsqueda [°C]"
    assert workbook.calculation.calcMode == "auto"
    assert workbook.calculation.fullCalcOnLoad is True


def test_workbook_has_two_native_smoothed_scatter_charts(nonideal_result) -> None:
    workbook = load_workbook(BytesIO(export_excel(nonideal_result)), data_only=False)
    charts = workbook["Cálculo"]._charts

    assert len(charts) == 2
    assert all(isinstance(chart, ScatterChart) for chart in charts)
    assert all(
        series.smooth is True and series.marker.symbol == "circle"
        for chart in charts
        for series in chart.series
    )
    assert charts[0].x_axis.title.tx.rich.p[0].r[0].t == "x_A [-]"
    assert charts[1].y_axis.title.tx.rich.p[0].r[0].t == "T [°C]"


def test_txy_chart_uses_independently_sorted_helpers_without_reordering_table(
    nonideal_result,
) -> None:
    points = list(nonideal_result.points)
    points[1] = replace(points[1], y_a=0.85)
    points[2] = replace(points[2], y_a=0.25)
    result = replace(nonideal_result, points=tuple(points))
    workbook = load_workbook(BytesIO(export_excel(result)), data_only=False)
    sheet = workbook["Cálculo"]

    assert [sheet.cell(row, 1).value for row in range(12, 23)] == [
        point.x_a for point in result.points
    ]
    liquid_indices = sorted(range(len(points)), key=lambda index: points[index].x_a)
    vapor_indices = sorted(range(len(points)), key=lambda index: points[index].y_a)
    assert [sheet.cell(row, 14).value for row in range(12, 23)] == [
        f"=A{12 + index}" for index in liquid_indices
    ]
    assert [sheet.cell(row, 15).value for row in range(12, 23)] == [
        f"=E{12 + index}" for index in liquid_indices
    ]
    assert [sheet.cell(row, 17).value for row in range(12, 23)] == [
        f"=H{12 + index}" for index in vapor_indices
    ]
    assert [sheet.cell(row, 18).value for row in range(12, 23)] == [
        f"=E{12 + index}" for index in vapor_indices
    ]


def test_special_pair_workbook_uses_all_one_hundred_and_one_points(
    dense_nonideal_result,
) -> None:
    workbook = load_workbook(
        BytesIO(export_excel(dense_nonideal_result)),
        data_only=False,
    )
    sheet = workbook["Cálculo"]

    assert [sheet.cell(row, 1).value for row in range(12, 113)] == [
        point.x_a for point in dense_nonideal_result.points
    ]
    assert sheet.cell(113, 1).value is None
    assert len(sheet._charts) == 2
    assert sheet._charts[1].visible_cells_only is False

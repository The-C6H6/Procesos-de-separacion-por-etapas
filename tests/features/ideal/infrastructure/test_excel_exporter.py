from io import BytesIO

from openpyxl import load_workbook
from openpyxl.chart import ScatterChart

from destilacion_playstore.features.ideal.infrastructure.excel_exporter import (
    export_excel,
)


def load_export(result):
    return load_workbook(BytesIO(export_excel(result)), data_only=False)


def test_workbook_contains_formula_table_and_recalculation(ideal_result) -> None:
    workbook = load_export(ideal_result)
    sheet = workbook["Cálculo"]

    assert [sheet.cell(11, column).value for column in range(1, 7)] == [
        "T [°C]",
        "P_A° [kPa]",
        "P_B° [kPa]",
        "x_A [-]",
        "y_A [-]",
        "alpha [-]",
    ]
    assert sheet["A12"].value.startswith("=MIN(")
    assert sheet["B12"].value.startswith("=EXP(")
    assert sheet["D12"].value.startswith("=(")
    assert sheet["F12"].value == "=B12/C12"
    assert workbook.calculation.fullCalcOnLoad is True
    assert workbook.calculation.forceFullCalc is True
    assert workbook.calculation.calcMode == "auto"


def test_workbook_has_exact_formula_rows_and_two_native_charts(ideal_result) -> None:
    sheet = load_export(ideal_result)["Cálculo"]
    last_row = 11 + len(ideal_result.points)

    assert sheet.cell(last_row, 1).data_type == "f"
    assert sheet.cell(last_row + 1, 1).value is None
    assert len(sheet._charts) == 2
    assert all(isinstance(chart, ScatterChart) for chart in sheet._charts)
    assert all(series.smooth for chart in sheet._charts for series in chart.ser)
    assert all(series.marker.symbol == "circle" for chart in sheet._charts for series in chart.ser)
    assert sheet._charts[0].x_axis.title is not None
    assert sheet._charts[1].y_axis.title is not None

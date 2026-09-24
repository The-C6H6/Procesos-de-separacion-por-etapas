from io import BytesIO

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

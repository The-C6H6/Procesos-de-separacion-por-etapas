from io import BytesIO

from openpyxl import load_workbook
from openpyxl.chart import ScatterChart
import pytest

from destilacion_playstore.features.mccabe_thiele.infrastructure.excel_exporter import export_excel


def test_workbook_is_hybrid_formula_driven_and_auditable(mccabe_result) -> None:
    workbook = load_workbook(BytesIO(export_excel(mccabe_result)), data_only=False)

    assert workbook.sheetnames == ["Entradas", "Equilibrio", "Etapas"]
    inputs = workbook["Entradas"]
    assert inputs["B14"].value.startswith("=")  # D
    assert inputs["B15"].value.startswith("=")  # W
    assert inputs["B20"].value.startswith("=")  # q
    assert inputs["B23"].value.startswith("=")  # Rop
    assert inputs["B25"].value.startswith("=")  # LOZE slope
    assert inputs["B29"].value.startswith("=")  # LOZA slope
    assert isinstance(workbook["Equilibrio"]["C2"].value, float)
    assert isinstance(workbook["Etapas"]["C2"].value, float)
    assert workbook.calculation.calcMode == "auto"


def test_workbook_contains_exactly_two_native_scatter_charts(mccabe_result) -> None:
    workbook = load_workbook(BytesIO(export_excel(mccabe_result)), data_only=False)
    charts = [chart for sheet in workbook for chart in sheet._charts]

    assert len(charts) == 2
    assert all(isinstance(chart, ScatterChart) for chart in charts)
    assert len(charts[0].series) >= 7
    assert len(charts[1].series) == 2
    assert all(series.marker.symbol == "circle" for chart in charts for series in chart.series)


def test_txy_helpers_are_independently_ordered_without_changing_table(mccabe_result) -> None:
    workbook = load_workbook(BytesIO(export_excel(mccabe_result)), data_only=False)
    sheet = workbook["Equilibrio"]
    first, last = 2, len(mccabe_result.equilibrium_points) + 1

    liquid = [sheet.cell(row, 6).value for row in range(first, last + 1)]
    vapor = [sheet.cell(row, 8).value for row in range(first, last + 1)]
    table_x = [sheet.cell(row, 1).value for row in range(first, last + 1)]

    assert liquid == pytest.approx(sorted(point.x_a for point in mccabe_result.equilibrium_points))
    assert vapor == pytest.approx(sorted(point.y_a for point in mccabe_result.equilibrium_points))
    assert table_x == pytest.approx([point.x_a for point in mccabe_result.equilibrium_points])

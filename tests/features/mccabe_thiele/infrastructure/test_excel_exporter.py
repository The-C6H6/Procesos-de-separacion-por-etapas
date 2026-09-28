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


def test_xy_chart_includes_its_hidden_helper_columns(mccabe_result) -> None:
    workbook = load_workbook(BytesIO(export_excel(mccabe_result)), data_only=False)
    sheet = workbook["Equilibrio"]
    xy_chart = sheet._charts[0]

    assert sheet.column_dimensions["K"].hidden is True
    assert xy_chart.visible_cells_only is False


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


def test_workbook_uses_la_and_spanish_stage_sections(mccabe_result) -> None:
    workbook = load_workbook(BytesIO(export_excel(mccabe_result)), data_only=False)
    equilibrium = workbook["Equilibrio"]
    stages = workbook["Etapas"]

    helper_headers = [cell.value for cell in equilibrium[1] if cell.value]
    visible_sections = [stages.cell(row, 2).value for row in range(2, len(mccabe_result.stages) + 2)]
    assert "LA x" in helper_headers
    assert not any("q-line" in str(value) for value in helper_headers)
    assert "Rectificación" in visible_sections
    assert "Transición de alimentación" in visible_sections
    assert "Agotamiento" in visible_sections

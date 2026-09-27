import flet as ft
import flet_charts as fch

from destilacion_playstore.features.mccabe_thiele.presentation.chart_data import build_chart_data
from destilacion_playstore.features.mccabe_thiele.presentation.charts import (
    build_expanded_chart_dialog,
    build_mccabe_chart,
    build_txy_chart,
)


def _chart(control: ft.Screenshot) -> fch.LineChart:
    assert isinstance(control.content, ft.Column)
    assert isinstance(control.content.controls[0], fch.LineChart)
    return control.content.controls[0]


def test_mccabe_chart_contains_all_named_series_and_stage_tooltips(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)
    screenshot = build_mccabe_chart(data)
    chart = _chart(screenshot)

    names = [series.data for series in chart.data_series]
    for expected in ("Equilibrio", "Diagonal", "LA", "Rmin", "LOZE", "LOZA"):
        assert expected in names
    assert "q-line" not in names
    assert any(str(name).startswith("Etapa 1") for name in names)
    assert (chart.min_x, chart.max_x, chart.min_y, chart.max_y) == (0, 1, 0, 1)

    stage_segments = {
        series.data: series
        for series in chart.data_series
        if str(series.data).startswith("Etapa ")
    }
    first_step = mccabe_result.stages[0]
    horizontal = stage_segments["Etapa 1 horizontal"]
    vertical = stage_segments["Etapa 1 vertical"]
    assert horizontal.points[0].show_tooltip is False
    assert horizontal.points[0].tooltip is not None
    assert horizontal.points[1].show_tooltip is True
    assert horizontal.points[1].tooltip.text == (
        f"Etapa {first_step.stage_number}\n"
        f"x = {first_step.equilibrium_x:.5f}\n"
        f"y = {first_step.equilibrium_y:.5f}"
    )
    assert "rectification" not in horizontal.points[1].tooltip.text
    assert all(point.show_tooltip is False for point in vertical.points)
    assert all(point.tooltip is not None for point in vertical.points)

    noninteractive_series = [
        series
        for series in chart.data_series
        if series.data in {"Equilibrio", "Diagonal", "LA", "Rmin", "LOZE", "LOZA"}
    ]
    assert all(
        point.tooltip is not None
        for series in noninteractive_series
        for point in series.points
    )

    characteristic = {
        series.data: series
        for series in chart.data_series
        if str(series.data).startswith("Punto ")
    }
    assert set(characteristic) == {"Punto Fondos", "Punto Alimentación", "Punto Destilado"}
    assert characteristic["Punto Fondos"].points[0].tooltip.text.startswith(
        "Fondos\nXw = "
    )
    assert characteristic["Punto Alimentación"].points[0].tooltip.text.startswith(
        "Alimentación\nXf = "
    )
    assert characteristic["Punto Destilado"].points[0].tooltip.text.startswith(
        "Destilado\nXd = "
    )

    names = [series.data for series in chart.data_series]
    for stage_number in range(1, mccabe_result.net + 1):
        assert names.index(f"Etapa {stage_number} vertical") < names.index(
            f"Etapa {stage_number} horizontal"
        )
    assert names.index("Etapa 1 horizontal") < names.index("Punto Fondos")


def test_txy_chart_has_temperature_and_composition_axes(mccabe_result) -> None:
    chart = _chart(build_txy_chart(build_chart_data(mccabe_result)))

    assert chart.bottom_axis.title.value == "x_A, y_A [-]"
    assert chart.left_axis.title.value == "T (°C)"
    assert chart.left_axis.show_labels is True
    assert len(chart.data_series) == 2


def test_expanded_dialog_reuses_same_projection_with_larger_chart(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)
    compact = build_mccabe_chart(data)
    dialog = build_expanded_chart_dialog(data)

    assert isinstance(dialog, ft.AlertDialog)
    assert dialog.content.data is data
    assert compact.data is data
    assert _chart(dialog.content).aspect_ratio < _chart(compact).aspect_ratio


def test_expanded_dialog_close_button_closes_the_dialog(mccabe_result) -> None:
    dialog = build_expanded_chart_dialog(build_chart_data(mccabe_result))
    dialog.open = True

    dialog.actions[0].on_click(None)

    assert dialog.open is False


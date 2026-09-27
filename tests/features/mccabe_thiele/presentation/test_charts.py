from types import SimpleNamespace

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
    chart_area = control.content.controls[0]
    if isinstance(chart_area, ft.Stack):
        assert isinstance(chart_area.controls[0], fch.LineChart)
        return chart_area.controls[0]
    assert isinstance(chart_area, fch.LineChart)
    return chart_area


def test_mccabe_chart_contains_all_named_series_and_stage_tooltips(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)
    screenshot = build_mccabe_chart(data)
    chart = _chart(screenshot)

    names = [series.data for series in chart.data_series]
    for expected in ("Equilibrio", "Diagonal", "LA", "Rmin", "LOZE", "LOZA"):
        assert expected in names
    assert "q-line" not in names
    assert names.count("Etapas") == 1
    assert not any(str(name).startswith("Etapa 1") for name in names)
    assert (chart.min_x, chart.max_x, chart.min_y, chart.max_y) == (0, 1, 0, 1)

    stage_series = next(series for series in chart.data_series if series.data == "Etapas")
    first_step = mccabe_result.stages[0]
    interactive_stage_points = [
        point for point in stage_series.points if point.show_tooltip
    ]
    assert len(interactive_stage_points) == mccabe_result.net
    assert interactive_stage_points[0].tooltip.text == (
        f"Etapa {first_step.stage_number}\n"
        f"x = {first_step.equilibrium_x:.5f}\n"
        f"y = {first_step.equilibrium_y:.5f}"
    )
    assert "rectification" not in interactive_stage_points[0].tooltip.text
    assert all(point.tooltip is not None for point in stage_series.points)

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

    characteristic = next(
        series
        for series in chart.data_series
        if series.data == "Puntos característicos"
    )
    assert len(characteristic.points) == 4
    assert all(point.show_tooltip is False for point in characteristic.points)
    assert characteristic.points[0].tooltip.text.startswith("Fondos\nXw = ")
    assert characteristic.points[1].tooltip.text.startswith("Intersección\nXi = ")
    assert characteristic.points[2].tooltip.text.startswith("Alimentación\nXf = ")
    assert characteristic.points[3].tooltip.text.startswith("Destilado\nXd = ")


def test_characteristic_points_show_a_controlled_hover_panel(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)
    screenshot = build_mccabe_chart(data)
    assert isinstance(screenshot.content.controls[0], ft.Stack)
    stack = screenshot.content.controls[0]
    chart = stack.controls[0]
    panel = stack.controls[1]
    characteristic_index = next(
        index
        for index, series in enumerate(chart.data_series)
        if series.data == "Puntos característicos"
    )

    chart.on_event(
        SimpleNamespace(
            type=fch.ChartEventType.POINTER_HOVER,
            spots=[SimpleNamespace(bar_index=characteristic_index, spot_index=1)],
        )
    )

    assert panel.visible is True
    assert panel.content.value == (
        "Intersección\n"
        f"Xi = {mccabe_result.operating_lines.intersection_x:.5f}\n"
        f"Yi = {mccabe_result.operating_lines.intersection_y:.5f}"
    )

    chart.on_event(
        SimpleNamespace(type=fch.ChartEventType.POINTER_EXIT, spots=[])
    )
    assert panel.visible is False


def test_minimum_reflux_intercept_shows_controlled_tooltip(mccabe_result) -> None:
    data = build_chart_data(mccabe_result)
    screenshot = build_mccabe_chart(data)
    stack = screenshot.content.controls[0]
    chart = stack.controls[0]
    panel = stack.controls[1]
    rmin_index = next(
        index
        for index, series in enumerate(chart.data_series)
        if series.data == "Rmin"
    )

    chart.on_event(
        SimpleNamespace(
            type=fch.ChartEventType.POINTER_HOVER,
            spots=[SimpleNamespace(bar_index=rmin_index, spot_index=0)],
        )
    )

    assert panel.visible is True
    assert panel.content.value == (
        f"b Rmin = {mccabe_result.minimum_reflux.minimum_line.intercept:.5f}"
    )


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


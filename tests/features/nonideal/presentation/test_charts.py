import flet as ft
import flet_charts as fch

from destilacion_playstore.features.nonideal.presentation.chart_data import (
    build_chart_data,
)
from destilacion_playstore.features.nonideal.presentation.charts import (
    build_txy_chart,
    build_xy_chart,
)


def _line_chart(screenshot: ft.Screenshot) -> fch.LineChart:
    assert isinstance(screenshot.content, ft.Column)
    chart = screenshot.content.controls[0]
    assert isinstance(chart, fch.LineChart)
    return chart


def test_xy_chart_has_complete_domain_grid_tooltips_and_legend(
    nonideal_result,
) -> None:
    screenshot = build_xy_chart(build_chart_data(nonideal_result))
    chart = _line_chart(screenshot)

    assert (chart.min_x, chart.max_x, chart.min_y, chart.max_y) == (0, 1, 0, 1)
    assert chart.horizontal_grid_lines is not None
    assert chart.vertical_grid_lines is not None
    assert all(
        point.tooltip is not None
        for series in chart.data_series
        for point in series.points
    )
    assert len(screenshot.content.controls) == 2


def test_txy_chart_has_explicit_temperature_labels_and_requested_axes(
    nonideal_result,
) -> None:
    screenshot = build_txy_chart(build_chart_data(nonideal_result))
    chart = _line_chart(screenshot)
    temperatures = [point.temperature_c for point in nonideal_result.points]

    assert chart.bottom_axis.title.value == "x_A, y_A [-]"
    assert chart.left_axis.title.value == "T (°C)"
    assert chart.left_axis.show_min is False
    assert chart.left_axis.show_max is False
    assert chart.left_axis.show_labels is True
    temperature_labels = [label.value for label in chart.left_axis.labels]
    assert temperature_labels
    assert all(value % 5 == 0 for value in temperature_labels)
    assert all(
        right - left == 5
        for left, right in zip(temperature_labels, temperature_labels[1:])
    )
    assert all(chart.min_y < value < chart.max_y for value in temperature_labels)
    assert chart.horizontal_grid_lines.interval == 5
    assert chart.min_y < min(temperatures)
    assert chart.max_y > max(temperatures)
    assert chart.data_series[0].color == "#20C9D2"
    assert chart.data_series[1].color == "#E53935"


def test_special_pair_charts_disable_curved_lines(dense_nonideal_result) -> None:
    data = build_chart_data(dense_nonideal_result)
    xy_chart = _line_chart(build_xy_chart(data))
    txy_chart = _line_chart(build_txy_chart(data))

    assert all(series.curved is False for series in xy_chart.data_series)
    assert all(series.curved is False for series in txy_chart.data_series)


def test_regular_pair_charts_keep_curved_equilibrium(nonideal_result) -> None:
    data = build_chart_data(nonideal_result)
    xy_chart = _line_chart(build_xy_chart(data))
    txy_chart = _line_chart(build_txy_chart(data))

    assert xy_chart.data_series[0].curved is True
    assert all(series.curved is True for series in txy_chart.data_series)

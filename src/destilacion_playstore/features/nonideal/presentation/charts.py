from __future__ import annotations

import math

import flet as ft

from destilacion_playstore.core.theme import GRAPHITE

from .chart_data import NonidealChartData, XYPoint


COMPOSITION_TICKS = tuple(index / 5 for index in range(6))
LIQUID_COLOR = "#20C9D2"
VAPOR_COLOR = "#E53935"
TEMPERATURE_TICK_INTERVAL_C = 5


def _axis_labels(values: tuple[float, ...], decimals: int = 1):
    import flet_charts as fch

    return [
        fch.ChartAxisLabel(value=value, label=f"{value:.{decimals}f}")
        for value in values
    ]


def _composition_axis(title: str) -> fch.ChartAxis:
    import flet_charts as fch

    return fch.ChartAxis(
        title=ft.Text(title),
        title_size=28,
        label_size=34,
        labels=_axis_labels(COMPOSITION_TICKS),
    )


def _temperature_ticks(y_min: float, y_max: float) -> tuple[float, ...]:
    first_tick = (
        math.floor(y_min / TEMPERATURE_TICK_INTERVAL_C) + 1
    ) * TEMPERATURE_TICK_INTERVAL_C
    return tuple(
        float(value)
        for value in range(
            first_tick,
            math.ceil(y_max),
            TEMPERATURE_TICK_INTERVAL_C,
        )
        if value < y_max
    )


def _series(
    points: tuple[XYPoint, ...],
    color: str,
    *,
    curved: bool = True,
) -> fch.LineChartData:
    import flet_charts as fch

    return fch.LineChartData(
        points=[
            fch.LineChartDataPoint(
                point.x,
                point.y,
                tooltip=fch.LineChartDataPointTooltip(
                    text=f"x={point.x:.3f}, y={point.y:.3f}"
                ),
            )
            for point in points
        ],
        color=color,
        curved=curved,
        stroke_width=2.5,
        point=fch.ChartCirclePoint(radius=3, color=color),
    )


def _legend_item(color: str, text: str) -> ft.Row:
    return ft.Row(
        controls=[
            ft.Container(width=28, height=4, bgcolor=color, border_radius=2),
            ft.Text(text, size=12),
        ],
        spacing=8,
        tight=True,
    )


def _legend(items: tuple[tuple[str, str], ...]) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[_legend_item(color, text) for color, text in items],
            spacing=20,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        bgcolor=ft.Colors.WHITE,
        padding=10,
        border=ft.Border.all(1, ft.Colors.GREY_300),
        border_radius=8,
    )


def build_xy_chart(data: NonidealChartData) -> ft.Screenshot:
    import flet_charts as fch

    chart = fch.LineChart(
        data_series=[
            _series(data.equilibrium, LIQUID_COLOR, curved=data.curved),
            _series(data.diagonal, GRAPHITE, curved=False),
        ],
        min_x=0,
        max_x=1,
        min_y=0,
        max_y=1,
        horizontal_grid_lines=fch.ChartGridLines(
            interval=0.1,
            color=ft.Colors.GREY_300,
            width=1,
        ),
        vertical_grid_lines=fch.ChartGridLines(
            interval=0.1,
            color=ft.Colors.GREY_300,
            width=1,
        ),
        bottom_axis=_composition_axis("x_A [-]"),
        left_axis=_composition_axis("y_A [-]"),
        aspect_ratio=1.45,
        margin=12,
    )
    return ft.Screenshot(
        content=ft.Column(
            controls=[
                chart,
                _legend(
                    (
                        (LIQUID_COLOR, "Curva de equilibrio"),
                        (GRAPHITE, "Diagonal y_A = x_A"),
                    )
                ),
            ],
            spacing=5,
        )
    )


def build_txy_chart(data: NonidealChartData) -> ft.Screenshot:
    import flet_charts as fch

    temperatures = [point.y for point in data.liquid_temperature]
    minimum = min(temperatures)
    maximum = max(temperatures)
    span = maximum - minimum
    padding = max(span * 0.04, 0.5)
    y_min = minimum - padding
    y_max = maximum + padding
    temperature_ticks = _temperature_ticks(y_min, y_max)
    chart = fch.LineChart(
        data_series=[
            _series(data.liquid_temperature, LIQUID_COLOR, curved=data.curved),
            _series(data.vapor_temperature, VAPOR_COLOR, curved=data.curved),
        ],
        min_x=0,
        max_x=1,
        min_y=y_min,
        max_y=y_max,
        horizontal_grid_lines=fch.ChartGridLines(
            interval=TEMPERATURE_TICK_INTERVAL_C,
            color=ft.Colors.GREY_300,
            width=1,
        ),
        vertical_grid_lines=fch.ChartGridLines(
            interval=0.1,
            color=ft.Colors.GREY_300,
            width=1,
        ),
        bottom_axis=_composition_axis("x_A, y_A [-]"),
        left_axis=fch.ChartAxis(
            title=ft.Text("T (°C)"),
            title_size=28,
            label_size=34,
            label_spacing=5,
            show_min=False,
            show_max=False,
            show_labels=True,
            labels=_axis_labels(temperature_ticks, decimals=0),
        ),
        aspect_ratio=1.45,
        margin=12,
    )
    return ft.Screenshot(
        content=ft.Column(
            controls=[
                chart,
                _legend(
                    (
                        (LIQUID_COLOR, "Líquido (x_A)"),
                        (VAPOR_COLOR, "Vapor (y_A)"),
                    )
                ),
            ],
            spacing=5,
        )
    )

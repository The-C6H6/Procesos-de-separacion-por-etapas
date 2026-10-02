from __future__ import annotations

import flet as ft

from destilacion_playstore.core.theme import GRAPHITE, PROCESS_BLUE

from .chart_data import IdealChartData, XYPoint


COMPOSITION_TICKS = tuple(index / 5 for index in range(6))


def _axis_labels(values: tuple[float, ...], decimals: int = 1):
    import flet_charts as fch

    return [
        fch.ChartAxisLabel(value=value, label=f"{value:.{decimals}f}")
        for value in values
    ]


def _composition_axis(title: str, *, label_size: int) -> fch.ChartAxis:
    import flet_charts as fch

    return fch.ChartAxis(
        title=ft.Text(title),
        title_size=28,
        label_size=label_size,
        labels=_axis_labels(COMPOSITION_TICKS),
    )


def _series(points: tuple[XYPoint, ...], color: str, *, curved: bool = True):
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


def build_xy_chart(data: IdealChartData) -> ft.Screenshot:
    import flet_charts as fch

    chart = fch.LineChart(
        data_series=[
            _series(data.equilibrium, "#20C9D2"),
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

        bottom_axis=_composition_axis("x_A [-]", label_size=34),
        left_axis=_composition_axis("y_A [-]", label_size=34),
        aspect_ratio=1.45,
        margin=12,
    
    )
    content = ft.Column(
            controls=[
               
                chart,
                 _xy_legend(),
            ],
            spacing=5,
        )
    
    return ft.Screenshot(content=content)


def build_txy_chart(data: IdealChartData) -> ft.Screenshot:
    import flet_charts as fch

    temperatures = [point.y for point in data.liquid_temperature]
    minimum = min(temperatures)
    maximum = max(temperatures)
    span = maximum - minimum
    padding = max(span * 0.04, 0.5)
    
    temperature_ticks = tuple(minimum + span * index / 4 for index in range(5))
    chart = fch.LineChart(
        data_series=[
            _series(data.liquid_temperature,  "#20C9D2"),
            _series(data.vapor_temperature, "#E53935"),
        ],
        min_x=0,
        max_x=1,
        horizontal_grid_lines=fch.ChartGridLines(
                interval=2.5,
                color=ft.Colors.GREY_300,
                width=1,
            ),
        
        vertical_grid_lines=fch.ChartGridLines(
                interval=0.1,
                color=ft.Colors.GREY_300,
                width=1,
            ),

        min_y=minimum - padding,
        max_y=maximum + padding,
        
        bottom_axis=_composition_axis("x_A, y_A [-]", label_size=34),
        left_axis=fch.ChartAxis(
            title=ft.Text("T (°C)"),
            title_size=28,
            label_size=34,
    label_spacing=5,
    show_min=False,
    show_max=False,
        ),
        aspect_ratio=1.45,
        margin=12,
    )


    content = ft.Column(
        controls=[
           
            chart,
             _txy_legend(),
        ],
        spacing=5,
    )

    return ft.Screenshot(content=content)











def _legend_item(color: str, text: str) -> ft.Row:
    return ft.Row(
        controls=[
            ft.Container(
                width=28,
                height=4,
                bgcolor=color,
                border_radius=2,
            ),
            ft.Text(text, size=12),
        ],
        spacing=8,
        tight=True,
    )


def _txy_legend() -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[
                _legend_item("#20C9D2", "Líquido (x_A)"),
                _legend_item("#E53935", "Vapor (y_A)"),
            ],
            spacing=20,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        bgcolor=ft.Colors.WHITE,
        padding=10,
        border=ft.Border.all(
            1,
            ft.Colors.GREY_300,
        ),
        border_radius=8,
    )



def _xy_legend() -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[
                _legend_item("#20C9D2", "Curva de equilibrio"),
                _legend_item(GRAPHITE, " Diagonal y_A = x_A"),
            ],
            spacing=20,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        bgcolor=ft.Colors.WHITE,
        padding=10,
        border=ft.Border.all(
            1,
            ft.Colors.GREY_300,
        ),
        border_radius=8,
    )

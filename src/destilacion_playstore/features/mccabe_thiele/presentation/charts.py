from __future__ import annotations

import math

import flet as ft

from destilacion_playstore.core.theme import GRAPHITE

from .chart_data import (
    CharacteristicPoint,
    McCabeChartData,
    StagePathPoint,
    XYPoint,
)


def _labels(values: tuple[float, ...], decimals: int = 1):
    import flet_charts as fch

    return [
        fch.ChartAxisLabel(value=value, label=f"{value:.{decimals}f}")
        for value in values
    ]


def _composition_axis(title: str) -> fch.ChartAxis:
    import flet_charts as fch

    return fch.ChartAxis(
        title=ft.Text(title),
        labels=_labels(tuple(index / 5 for index in range(6))),
        show_labels=True,
    )


def _series(
    name: str,
    points: tuple[XYPoint, ...],
    color: str,
    *,
    curved: bool = False,
    tooltip_prefix: str = "",
    show_tooltips: bool = True,
) -> fch.LineChartData:
    import flet_charts as fch

    return fch.LineChartData(
        data=name,
        points=[
            fch.LineChartDataPoint(
                point.x,
                point.y,
                tooltip=fch.LineChartDataPointTooltip(
                    text=f"{tooltip_prefix}x={point.x:.3f}, y={point.y:.3f}"
                ),
                show_tooltip=show_tooltips,
            )
            for point in points
        ],
        color=color,
        curved=curved,
        stroke_width=2.3,
        point=fch.ChartCirclePoint(radius=2.5, color=color),
    )


def _stage_path_series(points: tuple[StagePathPoint, ...]) -> fch.LineChartData:
    import flet_charts as fch

    color = "#061827"
    return fch.LineChartData(
        data="Etapas",
        points=[
            fch.LineChartDataPoint(
                path_point.point.x,
                path_point.point.y,
                tooltip=fch.LineChartDataPointTooltip(
                    text=(
                        f"Etapa {path_point.stage_number}\n"
                        f"x = {path_point.point.x:.5f}\n"
                        f"y = {path_point.point.y:.5f}"
                    )
                ),
                show_tooltip=path_point.stage_number is not None,
            )
            for path_point in points
        ],
        color=color,
        stroke_width=2.3,
        point=fch.ChartCirclePoint(radius=2.5, color=color),
    )


def _characteristic_points_series(
    points: tuple[CharacteristicPoint, ...],
) -> fch.LineChartData:
    import flet_charts as fch

    color = GRAPHITE
    return fch.LineChartData(
        data="Puntos característicos",
        points=[
            fch.LineChartDataPoint(
                point.point.x,
                point.point.y,
                tooltip=fch.LineChartDataPointTooltip(
                    text=_characteristic_text(point)
                ),
                show_tooltip=False,
            )
            for point in points
        ],
        color=color,
        stroke_width=2.3,
        point=fch.ChartCirclePoint(radius=4, color=color),
    )


def _characteristic_text(point: CharacteristicPoint) -> str:
    return (
        f"{point.label}\n"
        f"{point.x_name} = {point.point.x:.5f}\n"
        f"{point.y_name} = {point.point.y:.5f}"
    )


def _legend(names: tuple[tuple[str, str], ...]) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            controls=[
                ft.Row(
                    controls=[
                        ft.Container(width=18, height=3, bgcolor=color),
                        ft.Text(name, size=10),
                    ],
                    spacing=4,
                    tight=True,
                )
                for color, name in names
            ],
            wrap=True,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        padding=8,
    )


def build_mccabe_chart(
    data: McCabeChartData,
    *,
    expanded: bool = False,
) -> ft.Screenshot:
    import flet_charts as fch

    series = [
        _series(
            "Equilibrio",
            data.equilibrium,
            "#20C9D2",
            curved=True,
            show_tooltips=False,
        ),
        _series("Diagonal", data.diagonal, GRAPHITE, show_tooltips=False),
        _series("LA", data.feed_line, "#8C62C5", show_tooltips=False),
        _series("Rmin", data.minimum_reflux, "#F0A33A", show_tooltips=False),
        _series("LOZE", data.rectifying, "#087CA4", show_tooltips=False),
        _series("LOZA", data.stripping, "#D36C52", show_tooltips=False),
    ]
    minimum_reflux_series_index = next(
        index for index, item in enumerate(series) if item.data == "Rmin"
    )
    series.append(_stage_path_series(data.stage_path))
    series.append(_characteristic_points_series(data.characteristic_points))
    characteristic_series_index = len(series) - 1
    characteristic_tooltip = ft.Container(
        right=12,
        top=12,
        visible=False,
        bgcolor="#DCE9ED",
        border_radius=10,
        padding=10,
        content=ft.Text(color=GRAPHITE, size=12),
    )

    def handle_chart_event(event: fch.LineChartEvent) -> None:
        if event.type == fch.ChartEventType.POINTER_EXIT:
            characteristic_tooltip.visible = False
        else:
            selected_characteristic = next(
                (
                    spot
                    for spot in event.spots
                    if spot.bar_index == characteristic_series_index
                    and 0 <= spot.spot_index < len(data.characteristic_points)
                ),
                None,
            )
            selected_minimum_reflux = next(
                (
                    spot
                    for spot in event.spots
                    if spot.bar_index == minimum_reflux_series_index
                    and spot.spot_index == 0
                ),
                None,
            )
            characteristic_tooltip.visible = (
                selected_characteristic is not None
                or selected_minimum_reflux is not None
            )
            if selected_characteristic is not None:
                characteristic_tooltip.content.value = _characteristic_text(
                    data.characteristic_points[selected_characteristic.spot_index]
                )
            elif selected_minimum_reflux is not None:
                characteristic_tooltip.content.value = (
                    f"b Rmin = {data.minimum_reflux_intercept:.5f}"
                )
        try:
            characteristic_tooltip.page
        except RuntimeError:
            return
        characteristic_tooltip.update()

    chart = fch.LineChart(
        data_series=series,
        min_x=0,
        max_x=1,
        min_y=0,
        max_y=1,
        bottom_axis=_composition_axis("x_A [-]"),
        left_axis=_composition_axis("y_A [-]"),
        horizontal_grid_lines=fch.ChartGridLines(interval=0.1, color=ft.Colors.GREY_300),
        vertical_grid_lines=fch.ChartGridLines(interval=0.1, color=ft.Colors.GREY_300),
        aspect_ratio=1.05 if expanded else 1.45,
        margin=12,
        on_event=handle_chart_event,
    )
    control = ft.Screenshot(
        data=data,
        content=ft.Column(
            controls=[
                ft.Stack(controls=[chart, characteristic_tooltip]),
                _legend(
                    (
                        ("#20C9D2", "Equilibrio"),
                        (GRAPHITE, "Diagonal"),
                        ("#8C62C5", "LA"),
                        ("#F0A33A", "Rmin"),
                        ("#087CA4", "LOZE"),
                        ("#D36C52", "LOZA"),
                        ("#061827", "Etapas"),
                    )
                ),
            ],
            spacing=4,
        ),
    )
    return control


def build_txy_chart(data: McCabeChartData) -> ft.Screenshot:
    import flet_charts as fch

    temperatures = tuple(point.y for point in data.liquid_temperature)
    minimum = min(temperatures)
    maximum = max(temperatures)
    padding = max((maximum - minimum) * 0.05, 0.5)
    min_y = minimum - padding
    max_y = maximum + padding
    first_tick = math.ceil(min_y / 5) * 5
    ticks = tuple(
        float(value)
        for value in range(int(first_tick), math.ceil(max_y) + 1, 5)
        if min_y < value < max_y
    )
    chart = fch.LineChart(
        data_series=[
            _series("Líquido", data.liquid_temperature, "#20C9D2", curved=True),
            _series("Vapor", data.vapor_temperature, "#E53935", curved=True),
        ],
        min_x=0,
        max_x=1,
        min_y=min_y,
        max_y=max_y,
        bottom_axis=_composition_axis("x_A, y_A [-]"),
        left_axis=fch.ChartAxis(
            title=ft.Text("T (°C)"),
            labels=_labels(ticks, 0),
            show_labels=True,
            show_min=False,
            show_max=False,
            label_spacing=5,
        ),
        horizontal_grid_lines=fch.ChartGridLines(interval=5, color=ft.Colors.GREY_300),
        vertical_grid_lines=fch.ChartGridLines(interval=0.1, color=ft.Colors.GREY_300),
        aspect_ratio=1.45,
        margin=12,
    )
    return ft.Screenshot(data=data, content=ft.Column(controls=[chart], spacing=4))


def build_expanded_chart_dialog(data: McCabeChartData) -> ft.AlertDialog:
    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Diagrama McCabe–Thiele"),
        content=build_mccabe_chart(data, expanded=True),
    )

    def close_dialog(_) -> None:
        dialog.open = False
        if dialog.parent is not None:
            dialog.update()

    dialog.actions = [ft.Button("Cerrar", on_click=close_dialog)]
    return dialog

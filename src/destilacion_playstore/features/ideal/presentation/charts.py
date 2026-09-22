import flet as ft
import flet_charts as fch

from destilacion_playstore.core.theme import GRAPHITE, PROCESS_BLUE

from .chart_data import IdealChartData, XYPoint


def _series(points: tuple[XYPoint, ...], color: str, *, curved: bool = True):
    return fch.LineChartData(
        points=[fch.LineChartDataPoint(point.x, point.y) for point in points],
        color=color,
        curved=curved,
        stroke_width=2.5,
        point=fch.ChartCirclePoint(radius=3, color=color),
    )


def build_xy_chart(data: IdealChartData) -> ft.Screenshot:
    chart = fch.LineChart(
        data_series=[
            _series(data.equilibrium, "#20C9D2"),
            _series(data.diagonal, GRAPHITE, curved=False),
        ],
        min_x=0,
        max_x=1,
        min_y=0,
        max_y=1,
        bottom_axis=fch.ChartAxis(title=ft.Text("x_A [-]")),
        left_axis=fch.ChartAxis(title=ft.Text("y_A [-]")),
        height=300,
        expand=True,
    )
    return ft.Screenshot(content=chart)


def build_txy_chart(data: IdealChartData) -> ft.Screenshot:
    temperatures = [point.y for point in data.liquid_temperature]
    chart = fch.LineChart(
        data_series=[
            _series(data.liquid_temperature, PROCESS_BLUE),
            _series(data.vapor_temperature, "#E53935"),
        ],
        min_x=0,
        max_x=1,
        min_y=min(temperatures),
        max_y=max(temperatures),
        bottom_axis=fch.ChartAxis(title=ft.Text("Composición de A [-]")),
        left_axis=fch.ChartAxis(title=ft.Text("T [°C]")),
        height=300,
        expand=True,
    )
    return ft.Screenshot(content=chart)

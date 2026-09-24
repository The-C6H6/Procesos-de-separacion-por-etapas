import asyncio
from unittest.mock import Mock

import flet as ft
import flet_charts as fch

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.ideal.presentation.chart_data import build_chart_data
from destilacion_playstore.features.ideal.presentation.charts import (
    build_txy_chart,
    build_xy_chart,
)
from destilacion_playstore.features.ideal.presentation.view import IdealView


def chart_from(screenshot: ft.Screenshot) -> fch.LineChart:
    return next(
        control
        for control in screenshot.content.controls
        if isinstance(control, fch.LineChart)
    )


def test_chart_controls_have_required_series_axes_and_screenshots(ideal_result) -> None:
    data = build_chart_data(ideal_result)
    xy = build_xy_chart(data)
    txy = build_txy_chart(data)
    xy_chart = chart_from(xy)
    txy_chart = chart_from(txy)

    assert isinstance(xy, ft.Screenshot) and isinstance(xy.content, ft.Column)
    assert isinstance(txy, ft.Screenshot) and isinstance(txy.content, ft.Column)
    assert len(xy_chart.data_series) == 2
    assert len(txy_chart.data_series) == 2
    assert xy_chart.bottom_axis.title.value == "x_A [-]"
    assert txy_chart.left_axis.title.value == "T (°C)"


def test_user_selects_numbered_components_not_volatility_roles(ideal_result) -> None:
    use_case = Mock()
    use_case.list_components.return_value = (ideal_result.component_a, ideal_result.component_b)

    view = IdealView(use_case, on_back=lambda: None)

    assert view.component_a.label == "Componente 1"
    assert view.component_b.label == "Componente 2"


def test_charts_reserve_space_for_axes_and_use_readable_ticks(ideal_result) -> None:
    data = build_chart_data(ideal_result)
    xy = chart_from(build_xy_chart(data))
    txy = chart_from(build_txy_chart(data))

    for chart in (xy, txy):
        assert chart.aspect_ratio == 1.45
        assert chart.margin == 12
        assert chart.left_axis.label_size == 34
        assert chart.bottom_axis.label_size >= 34
    assert [label.value for label in xy.bottom_axis.labels] == [0, 0.2, 0.4, 0.6, 0.8, 1]
    assert [label.value for label in xy.left_axis.labels] == [0, 0.2, 0.4, 0.6, 0.8, 1]
    assert txy.bottom_axis.title.value == "x_A, y_A [-]"
    assert txy.left_axis.label_size == 34
    assert txy.left_axis.label_spacing == 5


def test_chart_tooltips_show_both_point_coordinates(ideal_result) -> None:
    data = build_chart_data(ideal_result)
    xy = chart_from(build_xy_chart(data))
    txy = chart_from(build_txy_chart(data))

    xy_point = xy.data_series[0].points[1]
    liquid_point = txy.data_series[0].points[1]
    vapor_point = txy.data_series[1].points[1]

    assert xy_point.tooltip.text == f"x={xy_point.x:.3f}, y={xy_point.y:.3f}"
    assert liquid_point.tooltip.text == (
        f"x={liquid_point.x:.3f}, y={liquid_point.y:.3f}"
    )
    assert vapor_point.tooltip.text == (
        f"x={vapor_point.x:.3f}, y={vapor_point.y:.3f}"
    )


def test_calculation_populates_result_and_input_change_makes_it_stale(ideal_result) -> None:
    use_case = Mock()
    use_case.list_components.return_value = (ideal_result.component_a, ideal_result.component_b)
    use_case.execute.return_value = ideal_result
    view = IdealView(use_case, on_back=lambda: None)
    view.component_a.value = "benzene"
    view.component_b.value = "toluene"
    view.pressure.value = "101.325"

    view.calculate()

    assert view.state.result is ideal_result
    assert view.export_pdf_button.disabled is False
    assert "79.9988" in view.summary.value
    view.pressure.value = "90"
    view.inputs_changed()
    assert view.state.is_stale
    assert view.export_pdf_button.disabled is True


def test_calculated_charts_are_centered_and_width_limited_on_large_screens(ideal_result) -> None:
    use_case = Mock()
    use_case.list_components.return_value = (ideal_result.component_a, ideal_result.component_b)
    use_case.execute.return_value = ideal_result
    view = IdealView(use_case, on_back=lambda: None)
    view.component_a.value = "benzene"
    view.component_b.value = "toluene"
    view.calculate()

    chart_rows = [control for control in view.results.controls if isinstance(control, ft.ResponsiveRow)]

    assert len(chart_rows) == 2
    assert all(row.alignment == ft.MainAxisAlignment.CENTER for row in chart_rows)
    assert all(row.controls[0].col["lg"] == 8 for row in chart_rows)


def test_expected_error_is_shown_without_traceback(ideal_result) -> None:
    use_case = Mock()
    use_case.list_components.return_value = (ideal_result.component_a, ideal_result.component_b)
    use_case.execute.side_effect = ValueError("Presión inválida")
    view = IdealView(use_case, on_back=lambda: None)
    view.component_a.value = "benzene"
    view.component_b.value = "toluene"
    view.pressure.value = "0"

    view.calculate()

    assert "Presión inválida" in view.error_banner.value
    assert "Traceback" not in view.error_banner.value


def test_export_actions_are_wired_when_controller_is_supplied(ideal_result) -> None:
    use_case = Mock()
    use_case.list_components.return_value = (ideal_result.component_a, ideal_result.component_b)
    controller = Mock()

    view = IdealView(use_case, on_back=lambda: None, export_controller=controller)

    assert view.export_pdf_button.on_click is not None
    assert view.export_excel_button.on_click is not None
    assert view.export_pdf_button.content == "Generar y compartir PDF"
    assert view.export_excel_button.content == "Generar y compartir Excel"


def test_export_button_is_disabled_while_native_share_is_open(ideal_result) -> None:
    use_case = Mock()
    use_case.list_components.return_value = (ideal_result.component_a, ideal_result.component_b)
    started = asyncio.Event()
    release = asyncio.Event()

    class Controller:
        async def export_excel_and_share(self, state):
            started.set()
            await release.wait()
            return Mock(message="Archivo compartido")

    view = IdealView(use_case, on_back=lambda: None, export_controller=Controller())
    view.state.accept_result(("benzene", "toluene", 101.325), ideal_result)
    view._sync_export_buttons()

    async def scenario():
        task = asyncio.create_task(view._export_excel(None))
        await started.wait()
        assert view.export_excel_button.disabled
        release.set()
        await task
        assert not view.export_excel_button.disabled

    asyncio.run(scenario())


def test_export_error_is_translated_to_user_message(ideal_result) -> None:
    use_case = Mock()
    use_case.list_components.return_value = (ideal_result.component_a, ideal_result.component_b)

    class Controller:
        async def export_excel_and_share(self, state):
            raise ExportError("No se pudo generar el archivo")

    view = IdealView(use_case, on_back=lambda: None, export_controller=Controller())
    view.state.accept_result(("benzene", "toluene", 101.325), ideal_result)
    view._sync_export_buttons()

    asyncio.run(view._export_excel(None))

    assert view.error_banner.value == "No se pudo generar el archivo"
    assert not view.export_excel_button.disabled

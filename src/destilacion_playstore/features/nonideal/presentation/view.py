from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.core.theme import LAB_PAPER, MIDNIGHT_COLUMN, PROCESS_BLUE
from destilacion_playstore.features.nonideal.application.calculate_nonideal_equilibrium import (
    CalculateNonidealEquilibrium,
)
from destilacion_playstore.features.nonideal.domain.sampling import table_points

from .chart_data import build_chart_data
from .charts import build_txy_chart, build_xy_chart
from .procedure import build_pdf_procedure, build_procedure
from .state import NonidealModuleState

if TYPE_CHECKING:
    from .export_controller import ExportController


class NonidealView:
    def __init__(
        self,
        use_case: CalculateNonidealEquilibrium,
        on_back: Callable[[], None],
        export_controller: "ExportController | None" = None,
        file_picker: object | None = None,
    ) -> None:
        self._use_case = use_case
        self._export_controller = export_controller
        self._file_picker = file_picker or ft.FilePicker()
        self.state = NonidealModuleState()
        first_options = [
            ft.DropdownOption(key=component.slug, text=component.name_es.title())
            for component in use_case.list_components()
        ]
        self.component_1 = ft.Dropdown(
            label="Componente 1",
            options=first_options,
            on_select=lambda _: self.component_1_changed(),
        )
        self.component_2 = ft.Dropdown(
            label="Componente 2",
            options=[],
            value=None,
            disabled=True,
            on_select=lambda _: self.inputs_changed(),
        )
        self.pressure = ft.TextField(
            label="Presión total",
            value="101.325",
            suffix="kPa",
            on_change=lambda _: self.inputs_changed(),
        )
        self.error_banner = ft.Text(color="#B3261E")
        self.summary = ft.Text("Configura el sistema y calcula el equilibrio.")
        self.results = ft.Column()
        self.table = ft.DataTable(columns=[], rows=[])
        self.xy_screenshot = None
        self.txy_screenshot = None
        self.export_pdf_button = ft.Button(
            "Generar y compartir PDF",
            disabled=True,
            on_click=self._export_pdf if export_controller else None,
        )
        self.export_excel_button = ft.Button(
            "Generar y compartir Excel",
            disabled=True,
            on_click=self._export_excel if export_controller else None,
        )
        self.save_export_button = ft.Button(
            "Guardar archivo",
            visible=False,
            on_click=self._save_pending_export if export_controller else None,
        )
        self.control = ft.Container(
            bgcolor=LAB_PAPER,
            expand=True,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    ft.Container(
                        bgcolor=MIDNIGHT_COLUMN,
                        padding=16,
                        content=ft.Row(
                            controls=[
                                ft.IconButton(
                                    ft.Icons.ARROW_BACK,
                                    on_click=lambda _: on_back(),
                                ),
                                ft.Text(
                                    "Equilibrio no ideal",
                                    color="#FFFFFF",
                                    size=22,
                                    weight=ft.FontWeight.BOLD,
                                ),
                            ]
                        ),
                    ),
                    self.component_1,
                    self.component_2,
                    self.pressure,
                    ft.Button(
                        "Calcular equilibrio",
                        bgcolor=PROCESS_BLUE,
                        color="#FFFFFF",
                        on_click=lambda _: self.calculate(),
                    ),
                    self.error_banner,
                    self.summary,
                    self.results,
                    ft.Row(
                        controls=[
                            self.export_pdf_button,
                            self.export_excel_button,
                        ]
                    ),
                    self.save_export_button,
                ],
            ),
        )

    def _signature(self) -> tuple[str, str, float]:
        return (
            self.component_1.value or "",
            self.component_2.value or "",
            float(self.pressure.value or "nan"),
        )

    def component_1_changed(self) -> None:
        selected = self.component_1.value
        compatible = (
            self._use_case.list_compatible_components(selected) if selected else ()
        )
        allowed = {component.slug for component in compatible}
        self.component_2.options = [
            ft.DropdownOption(key=component.slug, text=component.name_es.title())
            for component in compatible
        ]
        self.component_2.disabled = not compatible
        if self.component_2.value not in allowed:
            self.component_2.value = None
        self.inputs_changed()

    def inputs_changed(self) -> None:
        try:
            self.state.update_inputs(self._signature())
        except ValueError:
            self.state.is_stale = self.state.result is not None
        self._sync_export_buttons()

    def calculate(self) -> None:
        self.error_banner.value = ""
        try:
            signature = self._signature()
            if not signature[0] or not signature[1]:
                raise ValueError("Selecciona dos componentes compatibles")
            result = self._use_case.execute(*signature)
        except (ValueError, LookupError) as error:
            self.error_banner.value = str(error)
            self._sync_export_buttons()
            return

        self.state.accept_result(signature, result)
        self.summary.value = (
            f"A: {result.component_a.name_es} · B: {result.component_b.name_es} · "
            f"{len(result.points)} puntos"
        )
        chart_data = build_chart_data(result)
        self.xy_screenshot = build_xy_chart(chart_data)
        self.txy_screenshot = build_txy_chart(chart_data)
        chart_columns = {"xs": 12, "sm": 12, "md": 10, "lg": 8, "xl": 7}
        self.xy_screenshot.col = chart_columns
        self.txy_screenshot.col = chart_columns
        headers = (
            "x_A",
            "x_B",
            "gamma_A",
            "gamma_B",
            "T [°C]",
            "P_A°",
            "P_B°",
            "y_A",
            "y_B",
            "Residual",
        )
        self.table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(value)) for value in headers],
            rows=[
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(value))
                        for value in (
                            f"{point.x_a:.2f}",
                            f"{point.x_b:.2f}",
                            f"{point.gamma_a:.5f}",
                            f"{point.gamma_b:.5f}",
                            f"{point.temperature_c:.3f}",
                            f"{point.psat_a_kpa:.3f}",
                            f"{point.psat_b_kpa:.3f}",
                            f"{point.y_a:.5f}",
                            f"{point.y_b:.5f}",
                            f"{point.residual_kpa:.2e}",
                        )
                    ]
                )
                for point in table_points(result)
            ],
        )
        self.results.controls = [
            ft.Text("Gráficas", size=18, weight=ft.FontWeight.BOLD),
            ft.ResponsiveRow(
                controls=[self.xy_screenshot],
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            ft.ResponsiveRow(
                controls=[self.txy_screenshot],
                alignment=ft.MainAxisAlignment.CENTER,
            ),
            ft.Text("Tabla", size=18, weight=ft.FontWeight.BOLD),
            ft.Row(controls=[self.table], scroll=ft.ScrollMode.AUTO),
            ft.ExpansionTile(
                title=ft.Text("Ver procedimiento"),
                controls=[ft.Markdown(build_procedure(result))],
            ),
        ]
        self._sync_export_buttons()

    async def _export_excel(self, _) -> None:
        self._set_exporting(True)
        try:
            outcome = await self._export_controller.export_excel_and_share(self.state)
            self.error_banner.value = outcome.message
        except ExportError as error:
            self.error_banner.value = str(error)
        finally:
            self._set_exporting(False)

    async def _export_pdf(self, _) -> None:
        if self.state.result is None:
            return
        self._set_exporting(True)
        try:
            outcome = await self._export_controller.export_pdf_and_share(
                self.state,
                build_pdf_procedure(self.state.result),
            )
            self.error_banner.value = outcome.message
        except ExportError as error:
            self.error_banner.value = str(error)
        finally:
            self._set_exporting(False)

    async def _save_pending_export(self, _) -> None:
        try:
            await self._export_controller.save_pending_export(
                self.state,
                self._file_picker,
            )
        except ExportError as error:
            self.error_banner.value = str(error)

    def _set_exporting(self, exporting: bool) -> None:
        if exporting:
            self.export_pdf_button.disabled = True
            self.export_excel_button.disabled = True
        else:
            self._sync_export_buttons()

    def _sync_export_buttons(self) -> None:
        disabled = not self.state.can_export
        self.export_pdf_button.disabled = disabled
        self.export_excel_button.disabled = disabled
        self.save_export_button.visible = self.state.pending_export is not None

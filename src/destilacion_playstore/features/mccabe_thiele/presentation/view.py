from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING

import flet as ft

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.core.theme import LAB_PAPER, MIDNIGHT_COLUMN, PROCESS_BLUE
from destilacion_playstore.features.mccabe_thiele.application.calculate_mccabe_thiele import CalculateMcCabeThiele
from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeInputs,
    McCabeThieleResult,
    RefluxMode,
)

from .chart_data import build_chart_data
from .charts import build_expanded_chart_dialog, build_mccabe_chart, build_txy_chart
from .procedure import build_operating_line_markdowns, build_procedure
from .state import McCabeModuleState

if TYPE_CHECKING:
    from .export_controller import ExportController


INPUT_WIDTH = 340
INPUT_SPACING = 14
TAB_VIEW_HEIGHT = 620
MODEL_LABELS = {
    EquilibriumKind.IDEAL: "Ideal",
    EquilibriumKind.NONIDEAL: "No ideal",
}
REFLUX_LABELS = {
    RefluxMode.DIRECT: "Valor R",
    RefluxMode.MULTIPLE: "Múltiplo de Rmin",
}
THERMAL_STATE_LABELS = {
    "subcooled_liquid": "Líquido subenfriado",
    "saturated_liquid": "Líquido saturado",
    "two_phase": "Mezcla líquido-vapor",
    "saturated_vapor": "Vapor saturado",
    "superheated_vapor": "Vapor sobrecalentado",
}


def _input_section(
    title: str,
    controls: list[ft.Control],
    *,
    expanded: bool = False,
) -> ft.ExpansionTile:
    return ft.ExpansionTile(
        title=title,
        expanded=expanded,
        controls=[
            ft.Container(
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding(0, 12, 0, 20),
                content=ft.Column(
                    controls=controls,
                    spacing=INPUT_SPACING,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            )
        ],
    )


def _summary_card(label: str, value: str, *, columns: int = 4) -> ft.Container:
    return ft.Container(
        data=label,
        col={"xs": 6, "md": columns},
        bgcolor="#EAF5F7",
        border_radius=14,
        padding=14,
        content=ft.Column(
            spacing=5,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(label, size=12, color="#54707E"),
                ft.Text(value, size=18, weight=ft.FontWeight.BOLD),
            ],
        ),
    )


class McCabeThieleView:
    def __init__(
        self,
        use_case: CalculateMcCabeThiele,
        on_back: Callable[[], None],
        export_controller: "ExportController | None" = None,
        file_picker: object | None = None,
    ) -> None:
        self._use_case = use_case
        self._export_controller = export_controller
        self._file_picker = file_picker or ft.FilePicker()
        self.state = McCabeModuleState()
        self.chart_data = None
        self.model = ft.Dropdown(
            label="Modelo de equilibrio",
            value=EquilibriumKind.IDEAL.value,
            options=[ft.DropdownOption(key=item.value, text=MODEL_LABELS[item]) for item in EquilibriumKind],
            on_select=lambda _: self.model_changed(),
        )
        self.component_1 = ft.Dropdown(label="Componente 1", on_select=lambda _: self.component_1_changed())
        self.component_2 = ft.Dropdown(label="Componente 2", disabled=True, on_select=lambda _: self.inputs_changed())
        self.pressure = ft.TextField(label="Presión total", value="101.325", suffix="kPa", on_change=lambda _: self.inputs_changed())
        self.feed_flow = ft.TextField(label="F", value="100", suffix="kmol/h", on_change=lambda _: self.inputs_changed())
        self.feed_z = ft.TextField(label="zF", value="0.5", on_change=lambda _: self.inputs_changed())
        self.feed_temperature = ft.TextField(label="tF", value="90", suffix="°C", on_change=lambda _: self.inputs_changed())
        self.distillate_x = ft.TextField(label="xD", value="0.9", on_change=lambda _: self.inputs_changed())
        self.bottoms_x = ft.TextField(label="xW", value="0.1", on_change=lambda _: self.inputs_changed())
        self.reflux_mode = ft.Dropdown(
            label="Modo de reflujo",
            value=RefluxMode.MULTIPLE.value,
            options=[ft.DropdownOption(key=item.value, text=REFLUX_LABELS[item]) for item in RefluxMode],
            on_select=lambda _: self.reflux_mode_changed(),
        )
        self.reflux_value = ft.TextField(label="Múltiplo de Rmin", value="1.5", on_change=lambda _: self.inputs_changed())
        self.input_controls = (
            self.model,
            self.component_1,
            self.component_2,
            self.pressure,
            self.feed_flow,
            self.feed_z,
            self.feed_temperature,
            self.distillate_x,
            self.bottoms_x,
            self.reflux_mode,
            self.reflux_value,
        )
        for control in self.input_controls:
            control.width = INPUT_WIDTH
        self._refresh_first_options()
        self.input_sections = [
            _input_section(
                "1. Sistema y equilibrio",
                [self.model, self.component_1, self.component_2, self.pressure],
                expanded=True,
            ),
            _input_section(
                "2. Alimentación",
                [self.feed_flow, self.feed_z, self.feed_temperature],
            ),
            _input_section(
                "3. Productos y reflujo",
                [self.distillate_x, self.bottoms_x, self.reflux_mode, self.reflux_value],
            ),
        ]
        self.calculate_button = ft.Button(
            "Calcular McCabe–Thiele",
            bgcolor=PROCESS_BLUE,
            color="#FFFFFF",
            on_click=self.calculate,
        )
        self.loading_ring = ft.ProgressRing(width=22, height=22, stroke_width=2)
        self.loading_status = ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
            visible=False,
            controls=[
                self.loading_ring,
                ft.Text("Realizando c\u00e1lculos..."),
            ],
        )
        self.error_banner = ft.Text(color="#B3261E")
        self.summary_context = ft.Text("Completa las entradas y calcula el diseño.")
        self.summary_equations = ft.Column(
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.summary_cards: tuple[ft.Container, ...] = ()
        self.summary_internal_flow_cards: tuple[ft.Container, ...] = ()
        self.summary_internal_flows = ft.Column(spacing=10)
        self.summary = ft.Column(controls=[self.summary_context], spacing=12)
        self.equilibrium_table = ft.DataTable(columns=[], rows=[])
        self.stage_table = ft.DataTable(columns=[], rows=[])
        self.tab_bar = ft.TabBar(tabs=[ft.Tab(label=value) for value in ("Resumen", "McCabe", "T-x-y", "Tabla")])
        self.tab_view = ft.TabBarView(
            height=TAB_VIEW_HEIGHT,
            controls=[
                ft.Column(scroll=ft.ScrollMode.AUTO)
                for _ in range(4)
            ],
        )
        self.tabs = ft.Tabs(content=ft.Column(controls=[self.tab_bar, self.tab_view]), length=4, visible=False)
        self.procedure = ft.ExpansionTile(title="Ver procedimiento", controls=[])
        self.export_pdf_button = ft.Button("Exportar PDF", disabled=True, on_click=self._export_pdf if export_controller else None)
        self.export_excel_button = ft.Button("Exportar Excel", disabled=True, on_click=self._export_excel if export_controller else None)
        self.save_export_button = ft.Button("Guardar archivo", visible=False, on_click=self._save_pending_export if export_controller else None)
        self.control = ft.Container(
            bgcolor=LAB_PAPER,
            expand=True,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                controls=[
                    ft.Container(
                        bgcolor=MIDNIGHT_COLUMN,
                        padding=16,
                        content=ft.Row(controls=[ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda _: on_back()), ft.Text("McCabe–Thiele", color="#FFFFFF", size=22, weight=ft.FontWeight.BOLD)]),
                    ),
                    *self.input_sections,
                    self.calculate_button,
                    self.loading_status,
                    self.error_banner,
                    self.tabs,
                    self.procedure,
                    ft.Row(controls=[self.export_pdf_button, self.export_excel_button]),
                    self.save_export_button,
                ],
            ),
        )

    @property
    def kind(self) -> EquilibriumKind:
        return EquilibriumKind(self.model.value or EquilibriumKind.IDEAL.value)

    def _refresh_first_options(self) -> None:
        self.component_1.options = [
            ft.DropdownOption(key=item.slug, text=item.name_es.title())
            for item in self._use_case.list_components(self.kind)
        ]

    def model_changed(self) -> None:
        self.component_1.value = None
        self.component_2.value = None
        self.component_2.options = []
        self.component_2.disabled = True
        self._refresh_first_options()
        self.inputs_changed()

    def component_1_changed(self) -> None:
        compatible = self._use_case.list_compatible_components(self.kind, self.component_1.value) if self.component_1.value else ()
        allowed = {item.slug for item in compatible}
        self.component_2.options = [ft.DropdownOption(key=item.slug, text=item.name_es.title()) for item in compatible]
        self.component_2.disabled = not compatible
        if self.component_2.value not in allowed:
            self.component_2.value = None
        self.inputs_changed()

    def reflux_mode_changed(self) -> None:
        if self.reflux_mode.value == RefluxMode.DIRECT.value:
            self.reflux_value.label = "Valor R"
        else:
            self.reflux_value.label = "Múltiplo de Rmin"
        self.inputs_changed()

    def _inputs(self) -> McCabeInputs:
        if not self.component_1.value or not self.component_2.value:
            raise ValueError("Selecciona dos componentes compatibles")
        return McCabeInputs(
            self.component_1.value,
            self.component_2.value,
            self.kind,
            float(self.pressure.value or "nan"),
            float(self.feed_flow.value or "nan"),
            float(self.feed_z.value or "nan"),
            float(self.feed_temperature.value or "nan"),
            float(self.distillate_x.value or "nan"),
            float(self.bottoms_x.value or "nan"),
            RefluxMode(self.reflux_mode.value or RefluxMode.MULTIPLE.value),
            float(self.reflux_value.value or "nan"),
        )

    def inputs_changed(self) -> None:
        try:
            self.state.update_inputs(self._inputs())
        except (ValueError, TypeError):
            self.state.is_stale = self.state.result is not None
        self._sync_export_buttons()

    def calculate(self, _=None) -> Iterator[None]:
        if self.state.is_calculating:
            return

        input_disabled_states = tuple(
            control.disabled for control in self.input_controls
        )
        original_button_content = self.calculate_button.content
        self.state.is_calculating = True
        self.calculate_button.disabled = True
        self.calculate_button.content = "Calculando..."
        self.loading_status.visible = True
        for control in self.input_controls:
            control.disabled = True
        self.error_banner.value = ""
        yield

        try:
            inputs = self._inputs()
            result = self._use_case.execute(inputs)
        except (ValueError, LookupError) as error:
            self.error_banner.value = str(error)
        else:
            self._render_result(inputs, result)
        finally:
            self.state.is_calculating = False
            self.calculate_button.disabled = False
            self.calculate_button.content = original_button_content
            self.loading_status.visible = False
            for control, was_disabled in zip(
                self.input_controls,
                input_disabled_states,
                strict=True,
            ):
                control.disabled = was_disabled
            self._sync_export_buttons()

    def _render_result(
        self,
        inputs: McCabeInputs,
        result: McCabeThieleResult,
    ) -> None:
        self.state.accept_result(inputs, result)
        self.chart_data = build_chart_data(result)
        self.summary_context.value = (
            f"Modelo: {MODEL_LABELS[result.inputs.equilibrium_kind]}  ·  "
            f"{result.component_a.name_es.title()} (A) + {result.component_b.name_es.title()} (B)\n"
            f"P: {result.inputs.pressure_kpa:.4f} kPa  ·  "
            f"Tb: {result.feed_condition.bubble_temperature_c:.3f} °C  ·  "
            f"Tr: {result.feed_condition.dew_temperature_c:.3f} °C  ·  "
            f"Estado: {THERMAL_STATE_LABELS[result.feed_condition.thermal_state.value]}"
        )
        self.summary_cards = (
            _summary_card("Rmin", f"{result.minimum_reflux.r_min_effective:.4f}"),
            _summary_card("Rop", f"{result.operating_reflux.r_operating:.4f}"),
            _summary_card("q", f"{result.feed_condition.q:.4f}"),
            _summary_card("NET", str(result.net)),
            _summary_card("NPT", str(result.npt)),
            _summary_card("Plato alim.", str(result.feed_stage)),
            _summary_card("D", f"{result.distillate_flow_kmol_h:.3f} kmol/h", columns=6),
            _summary_card("W", f"{result.bottoms_flow_kmol_h:.3f} kmol/h", columns=6),
        )
        flows = result.internal_flows_at_operating_reflux
        self.summary_internal_flow_cards = (
            _summary_card(
                "L",
                f"{flows.liquid_rectifying_kmol_h:.3f} kmol/h",
                columns=6,
            ),
            _summary_card(
                "V",
                f"{flows.vapor_rectifying_kmol_h:.3f} kmol/h",
                columns=6,
            ),
            _summary_card(
                "L̄",
                f"{flows.liquid_stripping_kmol_h:.3f} kmol/h",
                columns=6,
            ),
            _summary_card(
                "V̄",
                f"{flows.vapor_stripping_kmol_h:.3f} kmol/h",
                columns=6,
            ),
        )
        self.summary_internal_flows.controls = [
            ft.Text("Flujos internos", size=16, weight=ft.FontWeight.BOLD),
            ft.ResponsiveRow(
                controls=list(self.summary_internal_flow_cards),
                spacing=10,
                run_spacing=10,
            ),
        ]
        self.summary_equations.controls = [
            ft.Container(
                bgcolor="#FFFFFF",
                border_radius=14,
                padding=14,
                content=ft.Markdown(markdown),
            )
            for markdown in build_operating_line_markdowns(result)
        ]
        self.summary.controls = [
            ft.Container(
                bgcolor="#FFFFFF",
                border_radius=14,
                padding=14,
                content=self.summary_context,
            ),
            ft.ResponsiveRow(controls=list(self.summary_cards), spacing=10, run_spacing=10),
            self.summary_internal_flows,
            self.summary_equations,
        ]
        self.equilibrium_table = ft.DataTable(
            expand=True,
            columns=[ft.DataColumn(ft.Text(value)) for value in ("x_A", "y_A", "T [°C]")],
            rows=[ft.DataRow(cells=[ft.DataCell(ft.Text(f"{point.x_a:.5f}")), ft.DataCell(ft.Text(f"{point.y_a:.5f}")), ft.DataCell(ft.Text(f"{point.temperature_c:.3f}"))]) for point in result.equilibrium_points],
        )
        self.stage_table = ft.DataTable(
            expand=True,
            columns=[
                ft.DataColumn(ft.Text(value))
                for value in ("Etapa", "x equilibrio", "y equilibrio")
            ],
            rows=[
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(str(step.stage_number))),
                        ft.DataCell(ft.Text(f"{step.equilibrium_x:.5f}")),
                        ft.DataCell(ft.Text(f"{step.equilibrium_y:.5f}")),
                    ]
                )
                for step in result.stages
            ],
        )
        self.table_wrappers = (
            ft.Container(content=self.equilibrium_table, expand=True),
            ft.Container(content=self.stage_table, expand=True),
        )
        self.tab_view.controls = [
            ft.Column(controls=[self.summary], scroll=ft.ScrollMode.AUTO),
            ft.Column(controls=[ft.Row(controls=[ft.Text("Diagrama McCabe–Thiele"), ft.IconButton(ft.Icons.FULLSCREEN, on_click=lambda _: self._open_expanded())]), build_mccabe_chart(self.chart_data)], scroll=ft.ScrollMode.AUTO),
            ft.Column(controls=[build_txy_chart(self.chart_data)], scroll=ft.ScrollMode.AUTO),
            ft.Column(
                controls=[
                    ft.Text("Equilibrio", weight=ft.FontWeight.BOLD),
                    self.table_wrappers[0],
                    ft.Text("Etapas", weight=ft.FontWeight.BOLD),
                    self.table_wrappers[1],
                ],
                scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        ]
        self.tabs.visible = True
        self.procedure.controls = [ft.Markdown(build_procedure(result))]
        self._sync_export_buttons()

    def build_expanded_dialog(self) -> ft.AlertDialog:
        if self.chart_data is None:
            raise ValueError("Calcula un resultado antes de ampliar la gráfica")
        return build_expanded_chart_dialog(self.chart_data)

    def _open_expanded(self) -> None:
        dialog = self.build_expanded_dialog()
        dialog.open = True
        if self.control.page is not None:
            self.control.page.show_dialog(dialog)

    async def _export_pdf(self, _) -> None:
        try:
            await self._export_controller.export_pdf_and_share(self.state)
        except ExportError as error:
            self.error_banner.value = str(error)
        finally:
            self._refresh_after_export()

    async def _export_excel(self, _) -> None:
        try:
            await self._export_controller.export_excel_and_share(self.state)
        except ExportError as error:
            self.error_banner.value = str(error)
        finally:
            self._refresh_after_export()

    async def _save_pending_export(self, _) -> None:
        await self._export_controller.save_pending_export(self.state, self._file_picker)

    def _sync_export_buttons(self) -> None:
        disabled = not self.state.can_export
        self.export_pdf_button.disabled = disabled
        self.export_excel_button.disabled = disabled
        self.save_export_button.visible = self.state.pending_export is not None

    def _refresh_after_export(self) -> None:
        self._sync_export_buttons()
        if self.control.page is not None:
            self.control.update()

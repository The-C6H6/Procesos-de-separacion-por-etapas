"""Android-first session view for one-stage and Hunter–Nash extraction."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from math import isfinite

import flet as ft

from destilacion_playstore.core.theme import (
    GRAPHITE,
    LAB_PAPER,
    MIDNIGHT_COLUMN,
    PROCESS_BLUE,
    VAPOR_CYAN,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    ComponentKey,
    ComponentNames,
    ComponentRoleMap,
    HunterNashResult,
    HunterNashInputs,
    SingleStageResult,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
    TernarySystemInputs,
)
from destilacion_playstore.features.hunter_nash.presentation.composition_controls import (
    CompositionEditor,
    SolubilityPointEditor,
)
from destilacion_playstore.features.hunter_nash.presentation.procedure import build_procedure
from destilacion_playstore.features.hunter_nash.presentation.state import (
    DiagramOptions,
    DiagramView,
    ExtractionMode,
    HunterNashModuleState,
)


def _section_controls(controls: list[ft.Control]) -> list[ft.Control]:
    return [
        ft.Container(
            padding=ft.Padding(0, 12, 0, 20),
            content=ft.Column(controls=controls, spacing=14),
        )
    ]


class HunterNashView:
    """Own the editable capture, prepared model, and mode-specific session UI."""

    def __init__(
        self,
        prepare_use_case,
        single_stage_use_case,
        hunter_nash_use_case,
        *,
        on_back: Callable[[], None],
        export_controller=None,
    ) -> None:
        self.prepare_use_case = prepare_use_case
        self.single_stage_use_case = single_stage_use_case
        self.hunter_nash_use_case = hunter_nash_use_case
        self.on_back = on_back
        self.export_controller = export_controller
        self._file_picker = ft.FilePicker()
        self.state = HunterNashModuleState()
        self._active_result = None
        self._chart_request_active = False
        self._chart_rerender_requested = False
        self._busy = False
        self._capture_revision = 0
        self.name_fields = [
            ft.TextField(label=f"Componente {key}", value=name, expand=True, on_change=lambda _: self._shared_changed())
            for key, name in zip(ComponentKey, ("Componente A", "Componente B", "Componente C"), strict=True)
        ]
        self.role_dropdowns = [
            ft.Dropdown(
                label=label,
                value=key.value,
                expand=True,
                options=[ft.dropdown.Option(item.value) for item in ComponentKey],
                on_select=lambda _: self._roles_changed(),
            )
            for label, key in zip(
                ("Soluto", "Solvente de extracción", "Portador"),
                (ComponentKey.A, ComponentKey.B, ComponentKey.C), strict=True,
            )
        ]
        self.tie_line_editor = ft.ExpansionTile(
            title="Datos experimentales",
            controls=_section_controls([]),
            expanded=True,
            bgcolor=LAB_PAPER,
            collapsed_bgcolor=LAB_PAPER,
            maintain_state=True,
        )
        self.composition_editor = CompositionEditor(on_change=self._shared_changed)
        self.solubility_editor = SolubilityPointEditor(on_change=self._shared_changed)
        self.solubility_section = ft.Column(
            [
                ft.Text("Curva de Solubilidad", size=15, weight=ft.FontWeight.BOLD, color=VAPOR_CYAN),
                ft.Text("Puntos experimentales que definen la curva binodal.", size=12, color=GRAPHITE),
                self.solubility_editor.control,
                ft.Row(
                    [ft.Container(expand=True, content=ft.Divider()), ft.Text("Pares de fases en equilibrio", size=12, color=GRAPHITE), ft.Container(expand=True, content=ft.Divider())],
                    spacing=8,
                ),
                ft.Text("Líneas de reparto", size=15, weight=ft.FontWeight.BOLD, color=PROCESS_BLUE),
                ft.Text("Cada línea relaciona un Extracto con su Refinado en equilibrio.", size=12, color=GRAPHITE),
                self.composition_editor.control,
            ],
            spacing=14,
        )
        self.tie_line_editor.controls = _section_controls([self.solubility_section])
        self.plait_point_fields = [
            ft.TextField(
                label=label,
                value="",
                expand=True,
                keyboard_type=ft.KeyboardType.NUMBER,
                read_only=index == 2,
                on_change=(lambda _: self._plait_point_changed()) if index < 2 else None,
            )
            for index, label in enumerate(("A %", "B %", "C %"))
        ]
        self.plait_point_error = ft.Text(size=11, color="#B42318")
        self.common_editor = ft.ExpansionTile(
            title="01 · Sistema ternario y equilibrio",
            expanded=True,
            maintain_state=True,
            controls=_section_controls([
                ft.Row(self.name_fields, spacing=12),
                ft.Row(self.role_dropdowns, spacing=12),
                ft.Text("Punto de pliegue: DATO OPCIONAL", size=12, color=GRAPHITE),
                ft.Row(self.plait_point_fields, spacing=12),
                self.plait_point_error,
                self.tie_line_editor,
            ]),
            bgcolor=LAB_PAPER,
            collapsed_bgcolor=LAB_PAPER,
        )
        self.feed_flow = self._field("Alimentación F", "100", suffix="kg/h", on_change=self._mode_inputs_changed)
        self.feed_a, self.feed_b, self.feed_c = self._composition_fields("Composición de F")
        self.solvent_flow = self._field("Solvente S", "100", suffix="kg/h", on_change=self._mode_inputs_changed)
        self.solvent_a, self.solvent_b, self.solvent_c = self._composition_fields("Composición de S")
        self._feed_controls = [
            self.feed_flow,
            ft.Text("F: % A / % B / % C", size=12, color=GRAPHITE),
            ft.Row([self.feed_a, self.feed_b, self.feed_c], spacing=12),
        ]
        self._solvent_composition_controls = [
            ft.Text("S: % A / % B / % C", size=12, color=GRAPHITE),
            ft.Row([self.solvent_a, self.solvent_b, self.solvent_c], spacing=12),
        ]
        self._single_stage_controls = [
            *self._feed_controls,
            self.solvent_flow,
            *self._solvent_composition_controls,
        ]
        self.single_stage_section = ft.ExpansionTile(
            title="02 · Una etapa",
            expanded=True,
            maintain_state=True,
            controls=_section_controls(self._single_stage_controls),
            bgcolor=LAB_PAPER,
            collapsed_bgcolor=LAB_PAPER,
        )
        self.target_solute = self._field("Soluto objetivo en refinado", "5", suffix="%", on_change=self._mode_inputs_changed)
        self.solvent_mode = ft.Dropdown(
            label="Solvente",
            value=SolventMode.DIRECT.value,
            options=[ft.dropdown.Option("direct", "Flujo directo"), ft.dropdown.Option("minimum_multiple", "Múltiplo de S mínimo")],
            on_select=lambda _: self._solvent_mode_changed(),
        )
        self.solvent_value = self._field("Valor S", "100", suffix="kg/h", on_change=self._mode_inputs_changed)
        self.hunter_nash_section = ft.ExpansionTile(
            title="03 · Hunter–Nash",
            expanded=False,
            maintain_state=True,
            controls=_section_controls([self.target_solute, self.solvent_mode, self.solvent_value]),
            bgcolor=LAB_PAPER,
            collapsed_bgcolor=LAB_PAPER,
        )
        self._mode_input_values = {}
        self._remember_mode_inputs(ExtractionMode.SINGLE_STAGE)
        self._remember_mode_inputs(ExtractionMode.HUNTER_NASH)
        self.mode_buttons = [
            ft.OutlinedButton("Una etapa", on_click=lambda _: self.select_mode(ExtractionMode.SINGLE_STAGE.value)),
            ft.OutlinedButton("Hunter–Nash", on_click=lambda _: self.select_mode(ExtractionMode.HUNTER_NASH.value)),
        ]
        self.calculate_button = ft.FilledButton("Calcular", on_click=self.calculate)
        self.status = ft.Text(color=GRAPHITE, size=12)
        self.result_summary = ft.Column(spacing=4)
        self.result_table = ft.Column(spacing=4)
        self.procedure = ft.ExpansionTile(title="Ver procedimiento", controls=_section_controls([]), maintain_state=True)
        self.diagram_switches = {
            "show_grid": ft.Switch(label="Cuadrícula", value=False, on_change=lambda e: self._option_changed(show_grid=e.control.value)),
            "show_experimental_points": ft.Switch(label="Puntos experimentales", value=False, on_change=lambda e: self._option_changed(show_experimental_points=e.control.value)),
            "show_tie_lines": ft.Switch(label="Líneas experimentales", value=False, on_change=lambda e: self._option_changed(show_tie_lines=e.control.value)),
            "show_labels": ft.Switch(label="Etiquetas", value=True, on_change=lambda e: self._option_changed(show_labels=e.control.value)),
            "show_hunter_nash": ft.Switch(label="Etapas Hunter–Nash", value=True, on_change=lambda e: self._option_changed(show_hunter_nash=e.control.value)),
        }
        self.diagram_switches["show_hunter_nash"].disabled = True
        self.diagram_view_dropdown = ft.Dropdown(
            label="Vista del diagrama",
            value=DiagramView.BALANCED.value,
            options=[
                ft.dropdown.Option(DiagramView.BALANCED.value, "Resultado balanceado"),
                ft.dropdown.Option(DiagramView.CONSTRUCTION.value, "Construcción con RN objetivo"),
                ft.dropdown.Option(DiagramView.FEED_CANDIDATE.value, "Candidato de alimentación"),
            ],
            dense=True,
            visible=False,
            disabled=True,
            on_select=self._diagram_view_changed,
        )
        self.diagram_options = ft.ExpansionTile(
            title="Opciones del diagrama",
            controls=_section_controls([
                ft.Text("Curva binodal · siempre visible", size=12, color=PROCESS_BLUE),
                ft.Column(list(self.diagram_switches.values()), spacing=8),
                self.diagram_view_dropdown,
            ]),
            maintain_state=True,
            bgcolor=LAB_PAPER,
            collapsed_bgcolor=LAB_PAPER,
        )
        self.diagram_busy = False
        self.diagram_button = ft.OutlinedButton("Ver diagrama ternario", on_click=self._diagram_clicked)
        self.export_buttons = [ft.OutlinedButton("Exportar PDF", disabled=True, on_click=self._export_pdf if export_controller else None)]
        self.save_pdf_button = ft.OutlinedButton("Guardar PDF", visible=False, on_click=self._save_pdf if export_controller else None)
        self.control = ft.Container(
            bgcolor=LAB_PAPER,
            expand=True,
            content=ft.Column(
                scroll=ft.ScrollMode.AUTO,
                spacing=12,
                controls=[
                    ft.Container(
                        bgcolor=MIDNIGHT_COLUMN,
                        padding=16,
                        content=ft.Row([
                            ft.IconButton(ft.Icons.ARROW_BACK, icon_color=VAPOR_CYAN, on_click=lambda _: self.on_back()),
                            ft.Column([
                                ft.Text("HUNTER–NASH", size=11, color=VAPOR_CYAN),
                                ft.Text("Extracción en diagrama ternario", size=19, weight=ft.FontWeight.BOLD, color="white"),
                            ], spacing=2),
                        ]),
                    ),
                    self.common_editor,
                    self.single_stage_section,
                    self.hunter_nash_section,
                    ft.Row(self.mode_buttons, spacing=12),
                    ft.Row([self.calculate_button, *self.export_buttons, self.save_pdf_button], spacing=12),
                    self.status,
                    self.result_summary,
                    self.result_table,
                    self.procedure,
                    ft.Text("Diagrama ternario", size=15, weight=ft.FontWeight.BOLD, color=GRAPHITE),
                    self.diagram_options,
                    self.diagram_button,
                ],
            ),
        )
        self.select_mode(ExtractionMode.SINGLE_STAGE.value)

    @staticmethod
    def _field(label: str, value: str, *, suffix: str | None = None, on_change=None) -> ft.TextField:
        return ft.TextField(label=label, value=value, suffix=suffix, keyboard_type=ft.KeyboardType.NUMBER, on_change=(lambda _: on_change()) if on_change else None)

    def _composition_fields(self, label: str):
        fields = [ft.TextField(label=f"{label} · {key} %", value=value, expand=True, keyboard_type=ft.KeyboardType.NUMBER) for key, value in zip("ABC", ("50", "0", "50"), strict=True)]
        def changed(_):
            self._update_percentage_complement(fields)
            self._mode_inputs_changed()
        fields[0].on_change = changed
        fields[1].on_change = changed
        fields[2].read_only = True
        return fields

    @staticmethod
    def _update_percentage_complement(fields) -> None:
        try:
            fields[2].value = f"{100 - float(fields[0].value) - float(fields[1].value):.2f}"
        except (TypeError, ValueError):
            fields[2].value = ""

    def _roles(self) -> ComponentRoleMap:
        keys = tuple(ComponentKey(dropdown.value) for dropdown in self.role_dropdowns)
        if len(set(keys)) != 3:
            raise ValueError("Asigna un componente distinto a cada rol.")
        return ComponentRoleMap(*keys)

    def _names(self) -> ComponentNames:
        values = tuple(field.value.strip() for field in self.name_fields)
        if not all(values):
            raise ValueError("Escribe el nombre de los tres componentes.")
        return ComponentNames(*values)

    def _percentage_composition(self, fields) -> TernaryComposition:
        values = tuple(float(field.value) / 100 for field in fields)
        return TernaryComposition(*values)

    def _common_inputs(self) -> TernarySystemInputs:
        capture = self.composition_editor.capture()
        solubility_points = self.solubility_editor.capture()
        if len(capture.tie_lines) < 3:
            raise ValueError("Se necesitan al menos tres líneas de reparto válidas.")
        if len(solubility_points) < 3:
            raise ValueError("Se necesitan al menos tres puntos de solubilidad válidos.")
        point = None
        a_text, b_text = (field.value.strip() for field in self.plait_point_fields[:2])
        if a_text or b_text:
            self._update_plait_point()
            if self.plait_point_error.value:
                raise ValueError(self.plait_point_error.value)
            a, b = float(a_text) / 100, float(b_text) / 100
            point = TernaryComposition(a, b, 1 - a - b)
        return TernarySystemInputs(
            self._names(), self._roles(), capture.tie_lines, point,
            solubility_points=solubility_points,
        )

    def _update_plait_point(self) -> None:
        a, b, c = self.plait_point_fields
        a_text, b_text = a.value.strip(), b.value.strip()
        if not a_text and not b_text:
            c.value = ""
            self.plait_point_error.value = ""
            return
        if not a_text or not b_text:
            c.value = ""
            self.plait_point_error.value = "Completa los valores de A y B para indicar el punto de pliegue."
            return
        try:
            first, second = float(a_text), float(b_text)
            complement = 100.0 - first - second
            if (
                not isfinite(first)
                or not isfinite(second)
                or first < 0
                or second < 0
                or first > 100
                or second > 100
                or complement < 0
            ):
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            c.value = ""
            self.plait_point_error.value = "Usa valores numéricos finitos de A y B entre 0 y 100 cuya suma no supere 100 %."
            return
        c.value = f"{complement:.2f}"
        self.plait_point_error.value = ""

    def _plait_point_changed(self) -> None:
        self._update_plait_point()
        self._shared_changed()

    def _shared_changed(self) -> None:
        self._capture_revision += 1
        try:
            capture = (self.solubility_editor.capture(), self.composition_editor.capture())
            editor_signature = (
                tuple((row.a.value, row.b.value) for row in self.solubility_editor.rows),
                tuple((row.extract_a.value, row.extract_b.value, row.raffinate_a.value, row.raffinate_b.value) for row in self.composition_editor.rows),
            )
            self.state.update_shared_capture(
                capture,
                signature=(self._capture_revision, editor_signature, tuple(field.value for field in self.name_fields), tuple(d.value for d in self.role_dropdowns), tuple(field.value for field in self.plait_point_fields)),
            )
        except Exception:
            self.state.update_shared_capture(None, signature=(self._capture_revision,))
        self._active_result = None
        self._clear_results()
        self._refresh_stepping_switch()

    def _roles_changed(self) -> None:
        selected = [dropdown.value for dropdown in self.role_dropdowns]
        if len(set(selected)) != 3:
            for dropdown in self.role_dropdowns:
                dropdown.error_text = "Cada rol requiere un componente distinto."
        else:
            for dropdown in self.role_dropdowns:
                dropdown.error_text = None
        self._shared_changed()

    def _mode_inputs_changed(self) -> None:
        self._remember_mode_inputs(self.state.active_mode)
        self.state.update_mode_signature(self.state.active_mode, self._mode_input_signature(self.state.active_mode))
        self._active_result = self.state.active_result
        self._clear_results()
        self._refresh_stepping_switch()

    def _mode_values(self, mode: ExtractionMode):
        fields = [self.feed_flow, self.feed_a, self.feed_b, self.solvent_a, self.solvent_b]
        if mode is ExtractionMode.HUNTER_NASH:
            fields.extend((self.solvent_mode, self.solvent_value, self.target_solute))
        else:
            fields.append(self.solvent_flow)
        return tuple(field.value for field in fields)

    def _remember_mode_inputs(self, mode: ExtractionMode) -> None:
        self._mode_input_values[mode] = self._mode_values(mode)

    def _restore_mode_inputs(self, mode: ExtractionMode) -> None:
        values = self._mode_input_values.get(mode)
        if not values:
            return
        fields = [self.feed_flow, self.feed_a, self.feed_b, self.solvent_a, self.solvent_b]
        if mode is ExtractionMode.HUNTER_NASH:
            fields.extend((self.solvent_mode, self.solvent_value, self.target_solute))
        else:
            fields.append(self.solvent_flow)
        for field, value in zip(fields, values, strict=True):
            field.value = value
        self._update_percentage_complement([self.feed_a, self.feed_b, self.feed_c])
        self._update_percentage_complement([self.solvent_a, self.solvent_b, self.solvent_c])

    def _mode_input_signature(self, mode: ExtractionMode):
        return self._mode_input_values.get(mode, self._mode_values(mode))

    def select_mode(self, mode: str) -> None:
        target = ExtractionMode(mode)
        self._remember_mode_inputs(self.state.active_mode)
        self.state.switch_mode(target)
        self._restore_mode_inputs(target)
        self.single_stage_section.expanded = target is ExtractionMode.SINGLE_STAGE
        self.hunter_nash_section.expanded = target is ExtractionMode.HUNTER_NASH
        if target is ExtractionMode.HUNTER_NASH:
            self.single_stage_section.controls = _section_controls([ft.Text("Entradas activas en Hunter–Nash.", size=12, color=GRAPHITE)])
            self.hunter_nash_section.controls = _section_controls([
                *self._feed_controls,
                *self._solvent_composition_controls,
                self.target_solute,
                self.solvent_mode,
                self.solvent_value,
            ])
        else:
            self.single_stage_section.controls = _section_controls(self._single_stage_controls)
            self.hunter_nash_section.controls = _section_controls([self.target_solute, self.solvent_mode, self.solvent_value])
        self.mode_buttons[0].style = ft.ButtonStyle(
            bgcolor=PROCESS_BLUE if target is ExtractionMode.SINGLE_STAGE else LAB_PAPER,
            color="white" if target is ExtractionMode.SINGLE_STAGE else GRAPHITE,
        )
        self.mode_buttons[1].style = ft.ButtonStyle(
            bgcolor=PROCESS_BLUE if target is ExtractionMode.HUNTER_NASH else LAB_PAPER,
            color="white" if target is ExtractionMode.HUNTER_NASH else GRAPHITE,
        )
        self._active_result = self.state.active_result
        self._refresh_stepping_switch()
        self._clear_results()
        if self._active_result is not None:
            self._render_result(self._active_result)

    def _clear_results(self) -> None:
        self.result_summary.controls = []
        self.result_table.controls = []
        self.procedure.controls = _section_controls([])
        self.state.set_diagram_options(self.state.diagram_options)
        self._sync_export_controls()

    def _refresh_stepping_switch(self) -> None:
        valid_hunter_nash_result = (
            self.state.active_mode is ExtractionMode.HUNTER_NASH
            and self.state.active_result is not None
        )
        self.diagram_switches["show_hunter_nash"].disabled = not valid_hunter_nash_result
        self.diagram_view_dropdown.visible = self.state.active_mode is ExtractionMode.HUNTER_NASH
        self.diagram_view_dropdown.disabled = not valid_hunter_nash_result

    def _solvent_mode_changed(self) -> None:
        if self.solvent_mode.value == SolventMode.DIRECT.value:
            self.solvent_value.label = "Valor S"
            self.solvent_value.suffix = "kg/h"
        else:
            self.solvent_value.label = "Múltiplo S/Smin"
            self.solvent_value.suffix = "S/Smin"
        self._mode_inputs_changed()

    def _calculate_single(self):
        inputs = SingleStageInputs(
            float(self.feed_flow.value), self._percentage_composition((self.feed_a, self.feed_b, self.feed_c)),
            float(self.solvent_flow.value), self._percentage_composition((self.solvent_a, self.solvent_b, self.solvent_c)),
        )
        self._remember_mode_inputs(ExtractionMode.SINGLE_STAGE)
        self.state.update_mode_signature(ExtractionMode.SINGLE_STAGE, self._mode_input_signature(ExtractionMode.SINGLE_STAGE))
        return self.single_stage_use_case.execute(self.state.model, inputs)

    def _calculate_hunter_nash(self):
        solvent = self._percentage_composition((self.solvent_a, self.solvent_b, self.solvent_c))
        inputs = HunterNashInputs(
            float(self.feed_flow.value), self._percentage_composition((self.feed_a, self.feed_b, self.feed_c)),
            SolventMode(self.solvent_mode.value), float(self.solvent_value.value), solvent, float(self.target_solute.value) / 100,
        )
        self._remember_mode_inputs(ExtractionMode.HUNTER_NASH)
        self.state.update_mode_signature(ExtractionMode.HUNTER_NASH, self._mode_input_signature(ExtractionMode.HUNTER_NASH))
        return self.hunter_nash_use_case.execute(self.state.model, inputs)

    def calculate(self, _=None):
        if self._busy:
            return
        self._busy = True
        self.calculate_button.disabled = True
        self.status.value = "Preparando el equilibrio…"
        yield self.status
        try:
            common = self._common_inputs()
            if self.state.model is None or self.state.raw_capture != common:
                self.state.update_shared_capture(common, signature=(self._capture_revision, common))
                self.state.accept_shared_model(self.prepare_use_case.execute(common))
            result = self._calculate_single() if self.state.active_mode is ExtractionMode.SINGLE_STAGE else self._calculate_hunter_nash()
            self.state.store_result(self.state.active_mode, result)
            self._active_result = result
            self._render_result(result)
            self._refresh_stepping_switch()
            self.status.value = "Cálculo completado."
        except Exception as error:
            self._active_result = self.state.active_result
            self.status.value = str(error)
            self._restore_state()
        finally:
            self._busy = False
            self.calculate_button.disabled = False

    def _render_result(self, result) -> None:
        heading = ft.Text(
            "Resultado · " + ("Hunter–Nash" if isinstance(result, HunterNashResult) else "Una etapa"),
            weight=ft.FontWeight.BOLD,
            color=PROCESS_BLUE,
        )
        if isinstance(result, SingleStageResult):
            self.result_summary.controls = [
                heading,
                ft.Text(f"Mezcla M: {self._format_composition(result.mixture)}"),
                ft.Text(f"Extracto: {result.extract_flow_kg_h:.3f} kg/h · Refinado: {result.raffinate_flow_kg_h:.3f} kg/h"),
            ]
            feed_flow = result.inputs.feed_flow_kg_h
            solvent_flow = result.inputs.solvent_flow_kg_h
            phases = (
                ("F", feed_flow, result.inputs.feed),
                ("S", solvent_flow, result.inputs.solvent),
                ("M", feed_flow + solvent_flow, result.mixture),
                ("E", result.extract_flow_kg_h, result.equilibrium_line.extract),
                ("R", result.raffinate_flow_kg_h, result.equilibrium_line.raffinate),
            )
            rows = [
                ft.DataRow(cells=[
                    ft.DataCell(ft.Text(label)),
                    ft.DataCell(ft.Text(f"{flow:.3f}")),
                    *(ft.DataCell(ft.Text(f"{value:.4f}")) for value in composition.as_tuple()),
                ])
                for label, flow, composition in phases
            ]
            columns = [ft.DataColumn(ft.Text(label)) for label in ("Corriente", "Flujo kg/h", "A", "B", "C")]
            audit_table = ft.DataTable(
                columns=[ft.DataColumn(ft.Text("Auditoría")), ft.DataColumn(ft.Text("Residuo kg/h"))],
                rows=[
                    ft.DataRow(cells=[ft.DataCell(ft.Text("Global")), ft.DataCell(ft.Text(f"{result.global_balance_residual:.6f}"))]),
                    *[
                        ft.DataRow(cells=[ft.DataCell(ft.Text(f"Componente {key}")), ft.DataCell(ft.Text(f"{residual:.6f}"))])
                        for key, residual in zip("ABC", result.component_balance_residuals, strict=True)
                    ],
                ],
            )
            table_content = [ft.DataTable(columns=columns, rows=rows, column_spacing=14, data_row_min_height=34), ft.Text("Auditoría de balance", weight=ft.FontWeight.BOLD), audit_table]
        elif isinstance(result, HunterNashResult):
            self.result_summary.controls = [
                heading,
                ft.Text(f"Etapas teóricas: {result.stage_count}", size=18, weight=ft.FontWeight.BOLD),
                ft.Text(f"S mínimo: {result.minimum_solvent.controlling_kg_h:.3f} kg/h · S operativo: {result.operating_solvent_kg_h:.3f} kg/h"),
                ft.Text(f"Punto de mezcla M: {self._format_composition(result.mixture)}"),
                ft.Text(f"Extracto E1: {self._format_composition(result.first_extract)}"),
                *(
                    [ft.Text(f"R_N: {self._format_composition(result.achieved_raffinate)}")]
                    if result.target_raffinate == result.achieved_raffinate
                    else [
                        ft.Text(f"R_N objetivo: {self._format_composition(result.target_raffinate)}"),
                        ft.Text(f"R_N alcanzado: {self._format_composition(result.achieved_raffinate)}"),
                    ]
                ),
                ft.Text(f"Punto de operación P: x={result.operating_point.x:.4f}, y={result.operating_point.y:.4f}"),
            ]
            labels = (
                "Etapa", "E A", "E B", "E C", "R A", "R B", "R C", "E kg/h", "R kg/h",
                "Origen", "Residuo equilibrio", "Residuo geométrico", "Residuo global",
                "Residuo A", "Residuo B", "Residuo C",
            )
            rows = [
                ft.DataRow(cells=[
                    ft.DataCell(ft.Text(str(stage.number))),
                    *(ft.DataCell(ft.Text(f"{value:.4f}")) for value in (*stage.extract.as_tuple(), *stage.raffinate.as_tuple())),
                    ft.DataCell(ft.Text("—" if stage.extract_flow_kg_h is None else f"{stage.extract_flow_kg_h:.3f}")),
                    ft.DataCell(ft.Text("—" if stage.raffinate_flow_kg_h is None else f"{stage.raffinate_flow_kg_h:.3f}")),
                    ft.DataCell(ft.Text(stage.tie_line_origin.value)),
                    ft.DataCell(ft.Text(f"{stage.equilibrium_residual:.6f}")),
                    ft.DataCell(ft.Text("—" if stage.geometric_residual is None else f"{stage.geometric_residual:.6f}")),
                    ft.DataCell(ft.Text(f"{stage.global_balance_residual_kg_h:.6f}")),
                    *(ft.DataCell(ft.Text(f"{value:.6f}")) for value in stage.residuals_kg_h),
                ])
                for stage in result.stages
            ]
            columns = [ft.DataColumn(ft.Text(label)) for label in labels]
            table_content = [ft.DataTable(columns=columns, rows=rows, column_spacing=14, data_row_min_height=34)]
        else:
            self.result_summary.controls = [heading]
            rows, columns = [], [ft.DataColumn(ft.Text("Resultado"))]
            table_content = [ft.DataTable(columns=columns, rows=rows, column_spacing=14, data_row_min_height=34)]
        self.result_table.controls = [ft.ExpansionTile(
            title="Tabla de resultados",
            controls=_section_controls([ft.Row(scroll=ft.ScrollMode.AUTO, controls=[ft.Column(table_content, spacing=8)])]),
            maintain_state=True,
            bgcolor=LAB_PAPER,
        )]
        self.procedure.controls = _section_controls([ft.Markdown(build_procedure(result), selectable=True)])
        self._sync_export_controls()

    def _sync_export_controls(self) -> None:
        self.export_buttons[0].disabled = not self.state.can_export or self.export_controller is None
        self.save_pdf_button.visible = self.state.pending_pdf_fallback is not None

    async def _export_pdf(self, _) -> None:
        try:
            outcome = await self.export_controller.export_pdf_and_share(self.state)
            self.status.value = outcome.message
        except Exception as error:
            self.status.value = str(error)
        finally:
            self._sync_export_controls()
            self.control.update()

    async def _save_pdf(self, _) -> None:
        try:
            await self.export_controller.save_pending_pdf(self.state, self._file_picker)
            self.status.value = "PDF guardado."
        except Exception as error:
            self.status.value = str(error)
        finally:
            self._sync_export_controls()
            self.control.update()

    @staticmethod
    def _format_composition(composition: TernaryComposition) -> str:
        return "A={:.4f} · B={:.4f} · C={:.4f}".format(*composition.as_tuple())

    def _restore_state(self) -> None:
        self.calculate_button.disabled = False
        self.diagram_button.disabled = False

    def _option_changed(self, **changes) -> None:
        current = self.state.diagram_options
        values = {name: getattr(current, name) for name in DiagramOptions.__dataclass_fields__}
        values.update(changes)
        self.state.set_diagram_options(DiagramOptions(**values))

    async def _diagram_view_changed(self, event) -> None:
        self._option_changed(view=DiagramView(event.control.value))
        if self._chart_request_active:
            self._chart_rerender_requested = True
            return
        await self.request_diagram()

    async def _diagram_clicked(self, _=None):
        await self.request_diagram()

    async def request_diagram(self) -> None:
        if self._chart_request_active:
            return
        chart_key = self.state.chart_cache_key
        mode = self.state.active_mode
        result = self.state.active_result
        options = self.state.diagram_options
        model = self.state.model
        if chart_key is None or result is None or result is not self._active_result:
            return
        cached_image = self.state.cached_chart_image
        if cached_image is not None:
            self._show_diagram(cached_image)
            return
        self._chart_request_active = True
        self.diagram_button.disabled = True
        self.diagram_busy = True
        self.status.value = "Dibujando diagrama…"
        try:
            from destilacion_playstore.features.hunter_nash.presentation.chart_data import (
                build_hunter_nash_chart_data,
                build_single_stage_chart_data,
            )
            from destilacion_playstore.features.hunter_nash.presentation.chart_renderer import render_ternary_chart

            if mode is ExtractionMode.SINGLE_STAGE:
                chart_data = build_single_stage_chart_data(result, options)
            else:
                chart_data = build_hunter_nash_chart_data(
                    model.system, result, options
                )
            image = await asyncio.to_thread(render_ternary_chart, chart_data, options)
            if (
                self.state.chart_cache_key != chart_key
                or self.state.active_result is not result
                or self._active_result is not result
            ):
                return
            self.state.cache_chart_image(image)
            self.status.value = "Diagrama listo."
            self._show_diagram(image)
        except Exception as error:
            self.status.value = f"No se pudo dibujar el diagrama: {error}"
            self._restore_state()
        finally:
            self._chart_request_active = False
            self.diagram_busy = False
            self.diagram_button.disabled = False
            if self._chart_rerender_requested:
                self._chart_rerender_requested = False
                await self.request_diagram()

    def _show_diagram(self, image: bytes) -> None:
        viewer = ft.InteractiveViewer(
            content=ft.Image(src=image, fit=ft.BoxFit.CONTAIN),
            min_scale=0.6,
            max_scale=5,
            boundary_margin=ft.Margin.all(80),
            pan_enabled=True,
            scale_enabled=True,
            trackpad_scroll_causes_scale=True,
        )
        reset = ft.TextButton("Restablecer zoom")
        close = ft.TextButton("Cerrar")
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Diagrama de equilibrio ternario"),
            content=ft.Container(width=320, height=380, content=viewer),
            actions=[reset, close],
        )
        reset.on_click = lambda _: viewer.reset()
        close.on_click = lambda _: self._close_dialog(dialog)
        page = self._attached_page()
        if page is not None:
            page.show_dialog(dialog)

    def _close_dialog(self, dialog) -> None:
        page = self._attached_page()
        if page is not None:
            page.pop_dialog()

    def _attached_page(self):
        try:
            return self.control.page
        except RuntimeError:
            return None

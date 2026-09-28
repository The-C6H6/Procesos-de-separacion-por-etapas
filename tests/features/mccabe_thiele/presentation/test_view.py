from dataclasses import replace
from threading import Event

import flet as ft
import pytest

from destilacion_playstore.features.mccabe_thiele.application.calculate_mccabe_thiele import CalculateMcCabeThiele
from destilacion_playstore.features.mccabe_thiele.domain.models import InternalFlows
from destilacion_playstore.features.mccabe_thiele.presentation.view import McCabeThieleView
from destilacion_playstore.infrastructure.database.component_repository import ComponentRepository
from destilacion_playstore.infrastructure.database.connection import get_connection
from destilacion_playstore.infrastructure.database.interaction_repository import InteractionRepository
from destilacion_playstore.infrastructure.database.property_repository import PropertyRepository


def build_view():
    connection = get_connection()
    components = ComponentRepository(connection)
    view = McCabeThieleView(
        CalculateMcCabeThiele(
            components,
            PropertyRepository(connection, components),
            InteractionRepository(connection, components),
        ),
        on_back=lambda: None,
    )
    return view, connection


def configure_valid(view) -> None:
    view.component_1.value = "benzene"
    view.component_1_changed()
    view.component_2.value = "toluene"
    view.pressure.value = "101.325"
    view.feed_flow.value = "100"
    view.feed_z.value = "0.5"
    view.feed_temperature.value = "92.0329807189"
    view.distillate_x.value = "0.9"
    view.bottoms_x.value = "0.1"
    view.reflux_value.value = "1.5"


def run_calculation(view) -> None:
    for _ in view.calculate():
        pass


class BlockingExecute:
    def __init__(self, result) -> None:
        self.result = result
        self.calls = 0
        self.release = Event()

    def __call__(self, _inputs):
        self.calls += 1
        if not self.release.wait(timeout=2):
            raise TimeoutError("The controlled calculation was not released")
        return self.result


def test_view_has_three_input_sections_and_one_calculate_button() -> None:
    view, connection = build_view()

    assert len(view.input_sections) == 3
    assert all(isinstance(section, ft.ExpansionTile) for section in view.input_sections)
    assert view.calculate_button.content == "Calcular McCabe–Thiele"
    assert all(view.calculate_button not in section.controls for section in view.input_sections)
    connection.close()


def test_input_sections_use_uniform_centered_fields_with_clear_spacing() -> None:
    view, connection = build_view()
    expected_controls = (
        view.model,
        view.component_1,
        view.component_2,
        view.pressure,
        view.feed_flow,
        view.feed_z,
        view.feed_temperature,
        view.distillate_x,
        view.bottoms_x,
        view.reflux_mode,
        view.reflux_value,
    )

    assert all(control.width == 340 for control in expected_controls)
    for section in view.input_sections:
        assert len(section.controls) == 1
        wrapper = section.controls[0]
        assert isinstance(wrapper, ft.Container)
        assert wrapper.alignment == ft.Alignment.CENTER
        assert wrapper.padding.top == 12
        assert wrapper.padding.bottom == 20
        assert isinstance(wrapper.content, ft.Column)
        assert wrapper.content.spacing == 14
        assert wrapper.content.horizontal_alignment == ft.CrossAxisAlignment.CENTER
    connection.close()


def test_model_and_first_component_refresh_dependent_dropdown() -> None:
    view, connection = build_view()
    view.component_1.value = "benzene"
    view.component_1_changed()
    assert any(option.key == "toluene" for option in view.component_2.options)

    view.component_2.value = "toluene"
    view.model.value = "nonideal"
    view.model_changed()
    assert view.component_2.value is None
    connection.close()


def test_reflux_mode_updates_the_single_value_field() -> None:
    view, connection = build_view()

    view.reflux_mode.value = "direct"
    view.reflux_mode_changed()
    assert view.reflux_value.label == "Valor R"

    view.reflux_mode.value = "multiple"
    view.reflux_mode_changed()
    assert view.reflux_value.label == "Múltiplo de Rmin"
    connection.close()


def test_dropdown_options_are_fully_localized_in_spanish() -> None:
    view, connection = build_view()

    assert [option.text for option in view.model.options] == ["Ideal", "No ideal"]
    assert [option.text for option in view.reflux_mode.options] == [
        "Valor R",
        "Múltiplo de Rmin",
    ]
    connection.close()


def test_successful_calculation_builds_four_tabs_and_summary() -> None:
    view, connection = build_view()
    configure_valid(view)

    run_calculation(view)

    assert view.state.result is not None
    assert [tab.label for tab in view.tab_bar.tabs] == ["Resumen", "McCabe", "T-x-y", "Tabla"]
    assert "Modelo: Ideal" in view.summary_context.value
    assert "Líquido saturado" in view.summary_context.value
    assert "saturated_liquid" not in view.summary_context.value
    assert {card.data for card in view.summary_cards} == {
        "Rmin", "Rop", "q", "NET", "NPT", "Plato alim.", "D", "W"
    }
    assert all(card.border_radius == 14 for card in view.summary_cards)
    assert isinstance(view.summary_equations, ft.Column)
    assert view.summary_equations.horizontal_alignment == ft.CrossAxisAlignment.STRETCH
    assert len(view.summary_equations.controls) == 3
    for label, block in zip(("LOZE", "LOZA", "LA"), view.summary_equations.controls):
        assert isinstance(block, ft.Container)
        assert block.border_radius == 14
        assert isinstance(block.content, ft.Markdown)
        assert f"**{label}:**" in block.content.value
    assert view.equilibrium_table.rows
    assert view.stage_table.rows
    connection.close()


def test_summary_displays_stored_operating_internal_flows() -> None:
    view, connection = build_view()
    configure_valid(view)
    execute = view._use_case.execute
    stored_flows = InternalFlows(11.111, 22.222, 33.333, 44.444)
    view._use_case.execute = lambda inputs: replace(
        execute(inputs),
        internal_flows_at_operating_reflux=stored_flows,
    )

    run_calculation(view)

    assert view.summary_internal_flows.controls[0].value == "Flujos internos"
    cards = view.summary_internal_flow_cards
    assert [card.data for card in cards] == ["L", "V", "L̄", "V̄"]
    assert [card.col for card in cards] == [
        {"xs": 6, "md": 6},
        {"xs": 6, "md": 6},
        {"xs": 6, "md": 6},
        {"xs": 6, "md": 6},
    ]
    assert [card.content.controls[1].value for card in cards] == [
        "11.111 kmol/h",
        "22.222 kmol/h",
        "33.333 kmol/h",
        "44.444 kmol/h",
    ]
    assert view.summary.controls[2] is view.summary_internal_flows
    assert view.summary.controls[3] is view.summary_equations
    connection.close()


def test_result_tab_view_has_bounded_height_and_scrollable_pages() -> None:
    view, connection = build_view()
    configure_valid(view)

    run_calculation(view)

    assert view.tab_view.height == 620
    assert all(page.scroll == ft.ScrollMode.AUTO for page in view.tab_view.controls)
    connection.close()


def test_result_tables_expand_to_the_available_width() -> None:
    view, connection = build_view()
    configure_valid(view)

    run_calculation(view)

    assert view.equilibrium_table.expand is True
    assert all(wrapper.expand is True for wrapper in view.table_wrappers)
    assert view.stage_table.expand is True
    assert view.stage_table.width is None
    assert view.table_wrappers[1].content is view.stage_table
    assert not hasattr(view, "stage_scroll")
    connection.close()


def test_stage_table_shows_only_equilibrium_compositions() -> None:
    view, connection = build_view()
    configure_valid(view)

    run_calculation(view)

    assert [column.label.value for column in view.stage_table.columns] == [
        "Etapa",
        "x equilibrio",
        "y equilibrio",
    ]
    assert all(len(row.cells) == 3 for row in view.stage_table.rows)
    first_step = view.state.result.stages[0]
    first_row = view.stage_table.rows[0]
    assert [cell.content.value for cell in first_row.cells] == [
        str(first_step.stage_number),
        f"{first_step.equilibrium_x:.5f}",
        f"{first_step.equilibrium_y:.5f}",
    ]
    assert first_row.cells[2].content.value != f"{first_step.operating_y:.5f}"
    connection.close()


def test_invalid_numeric_text_is_controlled_and_disables_exports() -> None:
    view, connection = build_view()
    configure_valid(view)
    view.pressure.value = "101,325"

    run_calculation(view)

    assert view.error_banner.value
    assert not view.state.can_export
    assert view.export_pdf_button.disabled
    assert view.export_excel_button.disabled
    connection.close()


def test_changing_input_marks_result_stale() -> None:
    view, connection = build_view()
    configure_valid(view)
    run_calculation(view)
    view.pressure.value = "90"
    view.inputs_changed()

    assert view.state.is_stale
    assert view.export_pdf_button.disabled
    connection.close()


def test_expanded_dialog_uses_current_chart_data() -> None:
    view, connection = build_view()
    configure_valid(view)
    run_calculation(view)

    dialog = view.build_expanded_dialog()

    assert isinstance(dialog, ft.AlertDialog)
    assert dialog.content.data is view.chart_data
    connection.close()


def test_calculation_stays_responsive_and_blocks_duplicate_execution() -> None:
    view, connection = build_view()
    configure_valid(view)
    result = view._use_case.execute(view._inputs())
    controlled_execute = BlockingExecute(result)
    view._use_case.execute = controlled_execute
    original_button_content = view.calculate_button.content

    calculation = view.calculate()
    next(calculation)

    assert view.state.is_calculating
    assert view.calculate_button.disabled
    assert view.calculate_button.content == "Calculando..."
    assert view.loading_status.visible
    assert view.loading_status.controls[1].value == "Realizando c\u00e1lculos..."
    assert all(control.disabled for control in view.input_controls)
    assert controlled_execute.calls == 0

    run_calculation(view)
    assert controlled_execute.calls == 0

    controlled_execute.release.set()
    with pytest.raises(StopIteration):
        next(calculation)
    assert controlled_execute.calls == 1

    assert not view.state.is_calculating
    assert not view.calculate_button.disabled
    assert view.calculate_button.content == original_button_content
    assert not view.loading_status.visible
    assert all(not control.disabled for control in view.input_controls)
    assert view.tabs.visible
    assert view.state.result is result
    connection.close()


def test_controlled_calculation_error_restores_the_interface() -> None:
    view, connection = build_view()
    configure_valid(view)

    def raise_controlled_error(_inputs):
        raise ValueError("Error controlado")

    view._use_case.execute = raise_controlled_error

    run_calculation(view)

    assert view.error_banner.value == "Error controlado"
    assert not view.state.is_calculating
    assert not view.calculate_button.disabled
    assert not view.loading_status.visible
    assert all(not control.disabled for control in view.input_controls)
    connection.close()


def test_unexpected_calculation_error_does_not_leave_interface_locked() -> None:
    view, connection = build_view()
    configure_valid(view)

    def raise_unexpected_error(_inputs):
        raise RuntimeError("Unexpected failure")

    view._use_case.execute = raise_unexpected_error

    with pytest.raises(RuntimeError, match="Unexpected failure"):
        run_calculation(view)

    assert not view.state.is_calculating
    assert not view.calculate_button.disabled
    assert not view.loading_status.visible
    assert all(not control.disabled for control in view.input_controls)
    connection.close()

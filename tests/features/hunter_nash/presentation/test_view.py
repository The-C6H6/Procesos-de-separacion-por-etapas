import asyncio
from types import SimpleNamespace
import pytest

import flet as ft

from destilacion_playstore.features.hunter_nash.presentation.view import HunterNashView
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    CartesianPoint,
    BinodalBranch,
    CandidateStatus,
    HunterNashInputs,
    HunterNashResult,
    HunterNashStage,
    MinimumSolventCandidate,
    MinimumSolventResult,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage


class _UseCase:
    def __init__(self, result=None):
        self.calls = []
        self.result = result

    def execute(self, *args):
        self.calls.append(args)
        return self.result


def _populate_solubility(view):
    for row, (a, b) in zip(view.solubility_editor.rows, ((15, 20), (25, 20), (35, 20)), strict=True):
        row.a.value, row.b.value = str(a), str(b)
        row.b.on_change(None)


def test_view_keeps_common_capture_when_modes_change_and_exposes_pdf_only() -> None:
    prepare, single, hunter = _UseCase(object()), _UseCase(), _UseCase()
    view = HunterNashView(prepare, single, hunter, on_back=lambda: None)

    assert len(view.composition_editor.rows) == 3
    assert len(view.mode_buttons) == 2
    assert all("PDF" in button.content for button in view.export_buttons)
    assert not view.export_controller
    view.composition_editor.rows[0].extract_a.value = "21"
    view.solubility_editor.rows[0].a.value = "21"
    view.select_mode("hunter_nash")
    assert view.composition_editor.rows[0].extract_a.value == "21"
    assert view.solubility_editor.rows[0].a.value == "21"
    assert view.state.active_mode.value == "hunter_nash"


def test_diagram_request_runs_renderer_in_worker_and_caches_png(monkeypatch) -> None:
    prepare, single, hunter = _UseCase(object()), _UseCase(), _UseCase()
    view = HunterNashView(prepare, single, hunter, on_back=lambda: None)
    calls = []

    async def fake_thread(function, *args):
        calls.append((function.__name__, args))
        return b"png"

    monkeypatch.setattr(asyncio, "to_thread", fake_thread)
    chart_data = __import__("destilacion_playstore.features.hunter_nash.presentation.chart_data", fromlist=["*"])
    monkeypatch.setattr(chart_data, "build_single_stage_chart_data", lambda result, options: object())
    view.state.update_shared_capture(object(), signature="shared")
    view.state.accept_shared_model(SimpleNamespace(system=object()))
    view.state.switch_mode("single_stage")
    view.state.update_mode_signature(view.state.active_mode, "mode")
    view.state.store_result(view.state.active_mode, object())
    view._active_result = view.state.active_result
    asyncio.run(view.request_diagram())

    assert calls[0][0] == "render_ternary_chart"
    assert view.state.cached_chart_image == b"png"
    asyncio.run(view.request_diagram())
    assert len(calls) == 1
    view._option_changed(show_grid=True)
    assert view.state.cached_chart_image is None
    asyncio.run(view.request_diagram())
    assert len(calls) == 2


def test_diagram_request_blocks_duplicates_and_restores_controls_after_failure(monkeypatch) -> None:
    async def scenario():
        view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
        chart_data = __import__("destilacion_playstore.features.hunter_nash.presentation.chart_data", fromlist=["*"])
        monkeypatch.setattr(chart_data, "build_single_stage_chart_data", lambda result, options: object())
        view.state.update_shared_capture(object(), signature="shared")
        view.state.accept_shared_model(SimpleNamespace(system=object()))
        view.state.switch_mode("single_stage")
        view.state.update_mode_signature(view.state.active_mode, "mode")
        view.state.store_result(view.state.active_mode, object())
        view._active_result = view.state.active_result
        started, release = asyncio.Event(), asyncio.Event()
        calls = []

        async def slow_failure(function, *args):
            calls.append(function.__name__)
            started.set()
            await release.wait()
            raise RuntimeError("chart failed")

        monkeypatch.setattr(asyncio, "to_thread", slow_failure)
        first = asyncio.create_task(view.request_diagram())
        await started.wait()
        await view.request_diagram()
        assert calls == ["render_ternary_chart"]
        assert view.diagram_button.disabled
        release.set()
        await first
        assert not view.diagram_button.disabled
        assert not view.diagram_busy
        assert "chart failed" in view.status.value

    asyncio.run(scenario())


@pytest.mark.parametrize("change", ["options", "mode", "result"])
def test_diagram_render_discards_png_when_its_cache_key_changes(monkeypatch, change) -> None:
    async def scenario():
        view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
        chart_data = __import__("destilacion_playstore.features.hunter_nash.presentation.chart_data", fromlist=["*"])
        monkeypatch.setattr(chart_data, "build_single_stage_chart_data", lambda result, options: (result, options))
        view.state.update_shared_capture(object(), signature="shared")
        view.state.accept_shared_model(SimpleNamespace(system=object()))
        view.state.switch_mode("single_stage")
        view.state.update_mode_signature(view.state.active_mode, "mode")
        first_result = object()
        view.state.store_result(view.state.active_mode, first_result)
        view._active_result = first_result
        started, release = asyncio.Event(), asyncio.Event()
        shown = []
        view._show_diagram = shown.append

        async def slow_png(function, data, options):
            assert data == (first_result, options)
            started.set()
            await release.wait()
            return b"old-png"

        monkeypatch.setattr(asyncio, "to_thread", slow_png)
        request = asyncio.create_task(view.request_diagram())
        await started.wait()
        if change == "options":
            view._option_changed(show_grid=True)
        elif change == "mode":
            view.select_mode("hunter_nash")
        else:
            view.state.store_result(view.state.active_mode, object())
            view._active_result = view.state.active_result
        release.set()
        await request

        assert shown == []
        assert view.state.cached_chart_image is None

    asyncio.run(scenario())


def test_diagram_view_change_during_render_schedules_latest_view(monkeypatch) -> None:
    async def scenario():
        view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
        chart_data = __import__("destilacion_playstore.features.hunter_nash.presentation.chart_data", fromlist=["*"])
        monkeypatch.setattr(chart_data, "build_single_stage_chart_data", lambda result, options: options)
        view.state.update_shared_capture(object(), signature="shared")
        view.state.accept_shared_model(SimpleNamespace(system=object()))
        view.state.switch_mode("single_stage")
        view.state.update_mode_signature(view.state.active_mode, "mode")
        view.state.store_result(view.state.active_mode, object())
        view._active_result = view.state.active_result
        started, release = asyncio.Event(), asyncio.Event()
        renders, shown = [], []
        view._show_diagram = shown.append

        async def slow_first_render(function, data, options):
            renders.append(options.view.value)
            if len(renders) == 1:
                started.set()
                await release.wait()
                return b"stale-png"
            return b"latest-png"

        monkeypatch.setattr(asyncio, "to_thread", slow_first_render)
        first = asyncio.create_task(view.request_diagram())
        await asyncio.wait_for(started.wait(), timeout=2)
        view.diagram_view_dropdown.value = "construction"
        await view._diagram_view_changed(SimpleNamespace(control=view.diagram_view_dropdown))
        release.set()
        await first

        assert renders == ["balanced", "construction"]
        assert shown == [b"latest-png"]
        assert view.state.cached_chart_image == b"latest-png"

    asyncio.run(scenario())


def test_view_layout_contains_explicit_role_controls_and_no_database_dependency() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    assert len(view.role_dropdowns) == 3
    assert view.control.content.scroll == ft.ScrollMode.AUTO


def test_plait_point_capture_has_optional_label_and_three_fields_with_read_only_complement() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)

    controls = view.common_editor.controls[0].content.controls
    assert any(isinstance(control, ft.Text) and control.value == "Punto de pliegue: DATO OPCIONAL" for control in controls)
    assert len(view.plait_point_fields) == 3
    assert [field.label for field in view.plait_point_fields] == ["A %", "B %", "C %"]
    assert view.plait_point_fields[2].read_only


def test_plait_point_capture_calculates_valid_complement_and_clears_error() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    a, b, c = view.plait_point_fields
    a.value, b.value = "20", "30"

    view._update_plait_point()

    assert c.value == "50.00"
    assert view.plait_point_error.value == ""


@pytest.mark.parametrize("a_value,b_value", [("abc", "20"), ("inf", "20"), ("-1", "20"), ("101", "0"), ("80", "21")])
def test_plait_point_capture_rejects_invalid_values(a_value, b_value) -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    a, b, c = view.plait_point_fields
    a.value, b.value = a_value, b_value

    view._update_plait_point()

    assert c.value == ""
    assert view.plait_point_error.value


def test_plait_point_capture_allows_both_values_empty_for_estimation() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)

    view._update_plait_point()

    assert view.plait_point_fields[2].value == ""
    assert view.plait_point_error.value == ""


def test_plait_point_capture_clears_previous_error_when_values_are_deleted() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    a, b, c = view.plait_point_fields
    a.value, b.value = "80", "21"
    view._update_plait_point()
    assert view.plait_point_error.value

    a.value = b.value = ""
    view._update_plait_point()

    assert c.value == ""
    assert view.plait_point_error.value == ""


def test_plait_point_capture_rejects_a_single_missing_value() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    view.plait_point_fields[0].value = "20"

    view._update_plait_point()

    assert view.plait_point_fields[2].value == ""
    assert "completa" in view.plait_point_error.value.lower()


def test_common_inputs_normalizes_explicit_plait_point_or_uses_none() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    _populate_solubility(view)
    for row in view.composition_editor.rows:
        for field, value in zip((row.extract_a, row.extract_b, row.raffinate_a, row.raffinate_b), ("10", "20", "20", "10"), strict=True):
            field.value = value
    view.plait_point_fields[0].value, view.plait_point_fields[1].value = "20", "30"

    assert view._common_inputs().explicit_plait_point == TernaryComposition(0.2, 0.3, 0.5)

    view.plait_point_fields[0].value = view.plait_point_fields[1].value = ""
    assert view._common_inputs().explicit_plait_point is None


def test_common_inputs_captures_independent_solubility_and_tie_line_datasets() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    _populate_solubility(view)
    for row in view.composition_editor.rows:
        for field, value in zip((row.extract_a, row.extract_b, row.raffinate_a, row.raffinate_b), (10, 20, 20, 10), strict=True):
            field.value = str(value)

    inputs = view._common_inputs()

    assert inputs.solubility_points == tuple(row for row in view.solubility_editor.capture())
    assert len(inputs.tie_lines) == 3
    assert inputs.solubility_points[0] != inputs.tie_lines[0].extract


def test_common_inputs_rejects_fewer_than_three_valid_solubility_points() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    _populate_solubility(view)
    for row in view.composition_editor.rows:
        for field, value in zip((row.extract_a, row.extract_b, row.raffinate_a, row.raffinate_b), (10, 20, 20, 10), strict=True):
            field.value = str(value)
    view.solubility_editor.rows[0].a.value = "invalid"

    with pytest.raises(ValueError, match="tres puntos de solubilidad"):
        view._common_inputs()


@pytest.mark.parametrize("change", ["edit", "add", "delete"])
def test_solubility_changes_stale_both_modes_and_diagram_cache_without_clearing_capture(change) -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    _populate_solubility(view)
    view.state.update_shared_capture(object(), signature="shared")
    view.state.accept_shared_model(object())
    for mode, signature in (("single_stage", "single"), ("hunter_nash", "hunter")):
        view.state.update_mode_signature(mode, signature)
        view.state.store_result(mode, object())
    view.state.switch_mode("single_stage")
    view.state.cache_chart_image(b"diagram")
    view.state.set_pending_pdf_fallback(b"pdf")
    before = view.solubility_editor.capture()

    if change == "edit":
        view.solubility_editor.rows[0].a.value = "11"
        view.solubility_editor.rows[0].a.on_change(None)
    elif change == "add":
        view.solubility_editor.add_row()
    else:
        view.solubility_editor.add_row()
        view.solubility_editor.remove_row(3)

    assert view.state.result_for("single_stage") is None
    assert view.state.result_for("hunter_nash") is None
    assert view.state.model is None
    assert view.state.cached_chart_image is None
    assert view.state.pending_pdf_fallback is None
    if change == "edit":
        assert view.solubility_editor.capture() != before
    else:
        assert len(view.solubility_editor.rows) == (4 if change == "add" else 3)


def test_solubility_layout_precedes_tie_lines_with_structural_division() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    controls = view.solubility_section.controls
    labels = [control.value for control in controls if isinstance(control, ft.Text)]
    assert labels.index("Curva de Solubilidad") < labels.index("Líneas de reparto")
    assert labels.index("Puntos experimentales que definen la curva binodal.") < labels.index("Cada línea relaciona un Extracto con su Refinado en equilibrio.")
    assert any(isinstance(control, ft.Row) and any(isinstance(child, ft.Container) and isinstance(child.content, ft.Divider) for child in control.controls) for control in controls)
    assert not any(isinstance(control, ft.DataTable) for control in controls)


def test_plait_point_change_invalidates_shared_results() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    view.state.update_shared_capture(object(), signature="common")
    view.state.accept_shared_model(object())
    view.state.switch_mode("single_stage")
    view.state.update_mode_signature("single_stage", "single")
    view.state.store_result("single_stage", object())

    view.plait_point_fields[0].value = "12"
    view.plait_point_fields[0].on_change(None)

    assert view.state.result_for("single_stage") is None
    assert view.state.model is None


def test_input_sections_wrap_content_with_consistent_spacing_and_padding() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)

    for section in (view.common_editor, view.single_stage_section, view.hunter_nash_section):
        wrapper = section.controls[0]
        assert isinstance(wrapper, ft.Container)
        assert wrapper.padding == ft.Padding(0, 12, 0, 20)
        assert isinstance(wrapper.content, ft.Column)
        assert wrapper.content.spacing == 14

    assert view.name_fields[0] in view.common_editor.controls[0].content.controls[0].controls
    assert view.common_editor.controls[0].content.controls[0].spacing == 12
    assert view.common_editor.controls[0].content.controls[1].spacing == 12
    assert view.single_stage_section.controls[0].content.controls[2].spacing == 12
    assert view.control.content.spacing == 12
    assert view.control.content.controls[4].spacing == 12
    assert view.control.content.controls[5].spacing == 12
    switches = view.diagram_options.controls[0].content.controls[1]
    assert switches.spacing == 8
    assert not view.diagram_view_dropdown.visible
    view.select_mode("hunter_nash")
    assert view.diagram_view_dropdown.visible


def test_diagram_view_selection_invalidates_only_chart_cache_and_rerenders_stored_result(monkeypatch) -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    result = object()
    view.state.update_shared_capture(object(), signature="shared")
    view.state.accept_shared_model(object())
    view.state.update_mode_signature("hunter_nash", "inputs")
    view.state.switch_mode("hunter_nash")
    view.state.store_result("hunter_nash", result)
    view.state.cache_chart_image(b"old-chart")
    calls = []

    async def rerender():
        calls.append(view.state.active_result)

    monkeypatch.setattr(view, "request_diagram", rerender)
    view.diagram_view_dropdown.value = "construction"
    asyncio.run(view._diagram_view_changed(SimpleNamespace(control=view.diagram_view_dropdown)))

    assert view.state.diagram_options.view.value == "construction"
    assert view.state.active_result is result
    assert view.state.cached_chart_image is None
    assert calls == [result]


def test_mode_switch_restores_independent_input_values_and_common_change_stales_both(monkeypatch) -> None:
    monkeypatch.setattr("destilacion_playstore.features.hunter_nash.presentation.view.build_procedure", lambda _: "# procedimiento")
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    view.state.update_shared_capture(object(), signature="common")
    view.state.accept_shared_model(object())
    single, hunter = object(), object()
    for mode, signature, result in (("single_stage", "single", single), ("hunter_nash", "hunter", hunter)):
        view.state.update_mode_signature(mode, signature)
        view.state.store_result(mode, result)

    view.feed_flow.value = "125"
    view.select_mode("hunter_nash")
    view.feed_flow.value = "250"
    view.select_mode("single_stage")
    assert view.feed_flow.value == "125"
    assert view._active_result is single
    view.name_fields[0].on_change(None)
    assert view.state.result_for("single_stage") is None
    assert view.state.result_for("hunter_nash") is None


def test_sequential_calculations_reuse_model_and_preserve_both_mode_results(monkeypatch) -> None:
    prepared_model = object()
    prepare, single, hunter = _UseCase(prepared_model), _UseCase(object()), _UseCase(object())
    view = HunterNashView(prepare, single, hunter, on_back=lambda: None)
    _populate_solubility(view)
    monkeypatch.setattr(view, "_render_result", lambda _: None)
    for number, row in enumerate(view.composition_editor.rows):
        ea, eb = 5 + number * 5, 90 - number * 5
        ra = 10 + number * 10
        for field, value in zip(
            (row.extract_a, row.extract_b, row.raffinate_a, row.raffinate_b),
            (ea, eb, ra, 5),
            strict=True,
        ):
            field.value = str(value)

    def run_calculation():
        handler = view.calculate()
        next(handler)
        try:
            next(handler)
        except StopIteration:
            pass

    run_calculation()
    single_result = view.state.result_for("single_stage")
    common_model = view.state.model
    view.select_mode("hunter_nash")
    run_calculation()

    assert len(prepare.calls) == 1
    assert view.state.model is common_model is prepared_model
    assert view.state.result_for("single_stage") is single_result
    assert view.state.result_for("hunter_nash") is hunter.result
    assert hunter.calls[0][0] is common_model


@pytest.mark.parametrize("edit", ["common", "hunter_nash"])
def test_hunter_nash_stepping_switch_disables_as_soon_as_result_is_stale(edit) -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    view.state.update_shared_capture(object(), signature="common")
    view.state.accept_shared_model(object())
    view.state.switch_mode("hunter_nash")
    view.state.update_mode_signature(view.state.active_mode, "hn")
    view.state.store_result(view.state.active_mode, object())
    view._active_result = view.state.active_result
    view.diagram_switches["show_hunter_nash"].disabled = False

    if edit == "common":
        view.plait_point_fields[0].value = "10"
        view.plait_point_fields[0].on_change(None)
    else:
        view.target_solute.value = "5"
        view.target_solute.on_change(None)

    assert view.state.active_result is None
    assert view.diagram_switches["show_hunter_nash"].disabled


def test_hunter_nash_capture_uses_target_percent_and_one_operating_solvent_value() -> None:
    hunter = _UseCase(object())
    view = HunterNashView(_UseCase(), _UseCase(), hunter, on_back=lambda: None)
    view.select_mode("hunter_nash")
    view.target_solute.value = "5"
    view.solvent_value.value = "350"
    view._calculate_hunter_nash()
    inputs = hunter.calls[0][1]

    assert inputs.target_raffinate_solute_fraction == 0.05
    assert inputs.solvent_value == 350
    assert view.solvent_flow not in view.hunter_nash_section.controls
    assert view.solvent_value.label == "Valor S"
    assert view.solvent_value.suffix == "kg/h"
    view.solvent_mode.value = SolventMode.MINIMUM_MULTIPLE.value
    view._solvent_mode_changed()
    assert view.solvent_value.label == "Múltiplo S/Smin"
    assert view.solvent_value.suffix == "S/Smin"


def test_component_roles_are_one_to_one_but_not_bound_to_component_letters() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    view.role_dropdowns[0].value = "C"
    view.role_dropdowns[1].value = "A"
    view.role_dropdowns[2].value = "B"
    roles = view._roles()
    assert [roles.solute.value, roles.extraction_solvent.value, roles.carrier.value] == ["C", "A", "B"]

    view.role_dropdowns[2].value = "C"
    view._roles_changed()
    assert all(dropdown.error_text for dropdown in view.role_dropdowns)


def test_calculate_uses_synchronous_generator_loading_and_restores_controls(monkeypatch) -> None:
    prepare, single, hunter = _UseCase(object()), _UseCase(), _UseCase()
    single.execute = lambda *_: (_ for _ in ()).throw(ValueError("No converge"))
    view = HunterNashView(prepare, single, hunter, on_back=lambda: None)
    _populate_solubility(view)
    for row in view.composition_editor.rows:
        for field, value in zip((row.extract_a, row.extract_b, row.raffinate_a, row.raffinate_b), ("10", "20", "20", "10"), strict=True):
            field.value = value
        view.composition_editor._update_complement(row.extract_a, row.extract_b, row.extract_c, row.extract_error)
        view.composition_editor._update_complement(row.raffinate_a, row.raffinate_b, row.raffinate_c, row.raffinate_error)
    monkeypatch.setattr("destilacion_playstore.features.hunter_nash.presentation.view.build_procedure", lambda _: "# procedimiento")

    handler = view.calculate()
    next(handler)
    assert view._busy
    assert view.calculate_button.disabled
    try:
        next(handler)
    except StopIteration:
        pass

    assert not view._busy
    assert not view.calculate_button.disabled
    assert view.status.value == "No converge"


def test_enlarged_diagram_viewer_supports_pan_zoom_reset_and_close(monkeypatch) -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    page = SimpleNamespace(dialog=None, closed=False, show_dialog=lambda dialog: setattr(page, "dialog", dialog), pop_dialog=lambda: setattr(page, "closed", True))
    monkeypatch.setattr(view, "_attached_page", lambda: page)
    monkeypatch.setattr(ft, "AlertDialog", lambda **kwargs: SimpleNamespace(**kwargs))
    reset_calls = []
    monkeypatch.setattr(ft.InteractiveViewer, "reset", lambda self: reset_calls.append(self))

    view._show_diagram(b"png")
    dialog = page.dialog
    viewer = dialog.content.content
    assert viewer.pan_enabled and viewer.scale_enabled
    assert viewer.on_interaction_start is None
    assert viewer.on_interaction_update is None
    assert viewer.on_interaction_end is None
    assert viewer.tooltip is None
    dialog.actions[0].on_click(None)
    assert reset_calls == [viewer]
    dialog.actions[1].on_click(None)
    assert page.closed


def test_single_stage_result_renders_summary_responsive_table_and_procedure(smooth_ternary_inputs) -> None:
    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    extract = model.composition_at_parameter(BinodalBranch.EXTRACT, 0.25)
    raffinate = model.composition_at_parameter(BinodalBranch.RAFFINATE, 0.25)
    result = solve_single_stage(model, SingleStageInputs(100, extract, 100, raffinate))
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)

    view._render_result(result)

    assert "Mezcla M" in view.result_summary.controls[1].value
    result_table = view.result_table.controls[0]
    assert isinstance(result_table.controls[0].content.controls[0], ft.Row)
    tables = result_table.controls[0].content.controls[0].controls[0].controls
    stream_table, audit_table = tables[0], tables[2]
    assert len(stream_table.rows) == 5
    assert [column.label.value for column in stream_table.columns] == ["Corriente", "Flujo kg/h", "A", "B", "C"]
    assert audit_table.columns[1].label.value == "Residuo kg/h"
    assert len(audit_table.rows) == 4
    assert isinstance(view.procedure.controls[0].content.controls[0], ft.Markdown)


def _hunter_nash_result(system):
    tie = system.ordered_tie_lines[0]
    stage = HunterNashStage(
        number=1,
        extract=tie.extract,
        raffinate=tie.raffinate,
        tie_line_origin=TieLineOrigin.EXPERIMENTAL,
        tie_line_parameter=0.25,
        residuals_kg_h=(0.11, -0.22, 0.33),
        extract_flow_kg_h=12.5,
        raffinate_flow_kg_h=87.5,
        global_balance_residual_kg_h=0.44,
        equilibrium_residual=0.005,
    )
    candidate = MinimumSolventCandidate(
        CandidateStatus.APPLICABLE,
        tie.extract,
        TernaryComposition(0.3, 0.3, 0.4),
        250.0,
        0.0,
    )
    return HunterNashResult(
        inputs=HunterNashInputs(
            100.0,
            TernaryComposition(0.4, 0.3, 0.3),
            SolventMode.DIRECT,
            350.0,
            TernaryComposition(0.0, 0.0, 1.0),
            0.05,
        ),
        system=system,
        target_raffinate=TernaryComposition(0.2, 0.2, 0.6),
        minimum_solvent=MinimumSolventResult((candidate,), 250.0, 0),
        operating_solvent_kg_h=350.0,
        mixture=TernaryComposition(0.3, 0.2, 0.5),
        first_extract=tie.extract,
        stages=(stage,),
        operating_point=CartesianPoint(0.31, 0.27),
    )


def test_hunter_nash_render_shows_e1_p_and_stored_stage_flow_origin_and_residuals(smooth_ternary_inputs) -> None:
    result = _hunter_nash_result(build_equilibrium_system(smooth_ternary_inputs))
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)

    view._render_result(result)

    summary = " ".join(control.value for control in view.result_summary.controls if isinstance(control, ft.Text))
    assert "E1" in summary and "P" in summary
    assert "R_N objetivo" in summary
    assert "R_N alcanzado" in summary
    assert view._format_composition(result.achieved_raffinate) in summary
    assert view._format_composition(result.target_raffinate) in summary
    table = view.result_table.controls[0].controls[0].content.controls[0].controls[0].controls[0]
    labels = [column.label.value for column in table.columns]
    assert labels == [
        "Etapa", "E A", "E B", "E C", "R A", "R B", "R C", "E kg/h", "R kg/h",
        "Origen", "Residuo equilibrio", "Residuo geométrico", "Residuo global",
        "Residuo A", "Residuo B", "Residuo C",
    ]
    assert [cell.content.value for cell in table.rows[0].cells][7:] == [
        "12.500", "87.500", "experimental", "0.005000", "—", "0.440000",
        "0.110000", "-0.220000", "0.330000"
    ]


def test_hunter_nash_summary_shows_one_raffinate_when_objective_is_reached(smooth_ternary_inputs) -> None:
    from dataclasses import replace

    result = _hunter_nash_result(build_equilibrium_system(smooth_ternary_inputs))
    result = replace(result, target_raffinate=result.achieved_raffinate)
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)

    view._render_result(result)

    raffinate_lines = [
        control.value for control in view.result_summary.controls
        if isinstance(control, ft.Text) and "R_N" in control.value
    ]
    assert raffinate_lines == [f"R_N: {view._format_composition(result.achieved_raffinate)}"]

import asyncio
from types import SimpleNamespace

import flet as ft

from destilacion_playstore.features.hunter_nash.presentation.view import HunterNashView
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    BinodalBranch,
    SingleStageInputs,
)
from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage


class _UseCase:
    def __init__(self, result=None):
        self.calls = []
        self.result = result

    def execute(self, *args):
        self.calls.append(args)
        return self.result


def test_view_keeps_common_capture_when_modes_change_and_exposes_pdf_only() -> None:
    prepare, single, hunter = _UseCase(object()), _UseCase(), _UseCase()
    view = HunterNashView(prepare, single, hunter, on_back=lambda: None)

    assert len(view.composition_editor.rows) == 3
    assert len(view.mode_buttons) == 2
    assert all("PDF" in button.content for button in view.export_buttons)
    assert not view.export_controller
    view.composition_editor.rows[0].extract_a.value = "21"
    view.select_mode("hunter_nash")
    assert view.composition_editor.rows[0].extract_a.value == "21"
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


def test_view_layout_contains_explicit_role_controls_and_no_database_dependency() -> None:
    view = HunterNashView(_UseCase(), _UseCase(), _UseCase(), on_back=lambda: None)
    assert len(view.role_dropdowns) == 3
    assert view.control.content.scroll == ft.ScrollMode.AUTO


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
    assert isinstance(result_table.controls[0], ft.Row)
    assert len(result_table.controls[0].controls[0].rows) == 5
    assert isinstance(view.procedure.controls[0], ft.Markdown)

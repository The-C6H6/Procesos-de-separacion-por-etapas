import asyncio
from types import SimpleNamespace

import flet as ft
import pytest

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.hunter_nash.domain.models import (
    CandidateStatus,
    CartesianPoint,
    HunterNashInputs,
    HunterNashResult,
    HunterNashStage,
    SingleStageInputs,
    MinimumSolventCandidate,
    MinimumSolventResult,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage
from destilacion_playstore.features.hunter_nash.presentation.export_controller import ExportController
from destilacion_playstore.features.hunter_nash.presentation.state import ExtractionMode, HunterNashModuleState
from destilacion_playstore.features.hunter_nash.presentation.view import HunterNashView


def _current_state(result):
    state = HunterNashModuleState()
    state.update_shared_capture(object(), signature="shared")
    state.accept_shared_model(object())
    state.switch_mode(ExtractionMode.HUNTER_NASH)
    state.update_mode_signature(ExtractionMode.HUNTER_NASH, "hunter")
    state.store_result(ExtractionMode.HUNTER_NASH, result)
    return state


@pytest.fixture
def hunter_nash_result(shuffled_ternary_system):
    tie = shuffled_ternary_system.ordered_tie_lines[0]
    stage = HunterNashStage(
        number=1,
        extract=tie.extract,
        raffinate=tie.raffinate,
        tie_line_origin=TieLineOrigin.EXPERIMENTAL,
        tie_line_parameter=0.25,
        extract_flow_kg_h=12.5,
        raffinate_flow_kg_h=87.5,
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
        system=shuffled_ternary_system,
        target_raffinate=TernaryComposition(0.2, 0.2, 0.6),
        minimum_solvent=MinimumSolventResult((candidate,), 250.0, 0),
        operating_solvent_kg_h=350.0,
        mixture=TernaryComposition(0.3, 0.2, 0.5),
        first_extract=tie.extract,
        stages=(stage,),
        operating_point=CartesianPoint(0.31, 0.27),
    )


@pytest.fixture
def single_stage_result(smooth_ternary_inputs):
    model = TernaryEquilibriumModel(build_equilibrium_system(smooth_ternary_inputs))
    tie = smooth_ternary_inputs.tie_lines[0]
    return solve_single_stage(model, SingleStageInputs(100.0, tie.extract, 100.0, tie.raffinate))


class _Share:
    def __init__(self, status=ft.ShareResultStatus.SUCCESS):
        self.status = status
        self.files = None

    async def share_files(self, files, *, title):
        self.files = files
        return SimpleNamespace(status=self.status)


def test_export_rejects_missing_or_stale_active_result_even_if_other_mode_has_one(hunter_nash_result):
    controller = ExportController(share=_Share(), pdf_exporter=lambda _: b"%PDF-test")
    state = _current_state(hunter_nash_result)
    state.switch_mode(ExtractionMode.SINGLE_STAGE)
    state.update_mode_signature(ExtractionMode.SINGLE_STAGE, "single")
    state.store_result(ExtractionMode.SINGLE_STAGE, object())
    state.switch_mode(ExtractionMode.HUNTER_NASH)
    state.update_mode_signature(ExtractionMode.HUNTER_NASH, "edited")

    with pytest.raises(ExportError, match="vigente"):
        asyncio.run(controller.export_pdf_and_share(state))
    assert state.result_for(ExtractionMode.SINGLE_STAGE) is not None
    assert not state.can_export


def test_export_uses_native_share_pdf_name_and_preserves_fallback(hunter_nash_result, monkeypatch):
    share = _Share(ft.ShareResultStatus.DISMISSED)
    passed = []
    monkeypatch.setattr(ft.ShareFile, "from_bytes", lambda data, **kwargs: passed.append((data, kwargs)) or "share-file")
    controller = ExportController(share=share, pdf_exporter=lambda _: b"%PDF-test")
    state = _current_state(hunter_nash_result)

    outcome = asyncio.run(controller.export_pdf_and_share(state))

    assert outcome.shared is False
    assert "hunter_nash" in outcome.filename and outcome.filename.endswith(".pdf")
    assert passed == [(b"%PDF-test", {"mime_type": "application/pdf", "name": outcome.filename})]
    assert share.files == ["share-file"]
    assert state.pending_pdf_fallback == b"%PDF-test"
    assert state.can_export


def test_successful_native_share_does_not_preserve_a_fallback(hunter_nash_result, monkeypatch):
    monkeypatch.setattr(ft.ShareFile, "from_bytes", lambda data, **kwargs: "share-file")
    state = _current_state(hunter_nash_result)
    outcome = asyncio.run(ExportController(
        share=_Share(ft.ShareResultStatus.SUCCESS),
        pdf_exporter=lambda _: b"%PDF-valid",
    ).export_pdf_and_share(state))
    assert outcome.shared
    assert state.pending_pdf_fallback is None


def test_successful_export_preserves_fallback_owned_by_other_mode(
    hunter_nash_result, single_stage_result, monkeypatch
):
    async def scenario():
        state = _current_state(hunter_nash_result)
        state.set_pending_pdf_fallback(b"hunter-nash-fallback")
        state.switch_mode(ExtractionMode.SINGLE_STAGE)
        state.update_mode_signature(ExtractionMode.SINGLE_STAGE, "single")
        state.store_result(ExtractionMode.SINGLE_STAGE, single_stage_result)
        monkeypatch.setattr(ft.ShareFile, "from_bytes", lambda data, **kwargs: "share-file")

        outcome = await ExportController(
            share=_Share(ft.ShareResultStatus.SUCCESS),
            pdf_exporter=lambda _: b"%PDF-single-stage",
        ).export_pdf_and_share(state)

        assert outcome.shared
        state.switch_mode(ExtractionMode.HUNTER_NASH)
        assert state.pending_pdf_fallback == b"hunter-nash-fallback"

    asyncio.run(scenario())


def test_pending_pdf_can_be_saved_with_native_file_picker(hunter_nash_result):
    class Picker:
        async def save_file(self, **kwargs):
            self.kwargs = kwargs

    state = _current_state(hunter_nash_result)
    state.set_pending_pdf_fallback(b"%PDF-preserved")
    picker = Picker()
    asyncio.run(ExportController.save_pending_pdf(state, picker))
    assert picker.kwargs == {
        "file_name": "extraccion_hunter_nash.pdf",
        "src_bytes": b"%PDF-preserved",
    }
    assert state.pending_pdf_fallback is None


def test_duplicate_export_is_blocked_and_lock_is_released_after_error(hunter_nash_result, monkeypatch):
    async def scenario():
        state = _current_state(hunter_nash_result)
        controller = ExportController(share=_Share(), pdf_exporter=lambda _: b"%PDF")
        started, release = asyncio.Event(), asyncio.Event()

        async def delayed(function, *args):
            started.set()
            await release.wait()
            raise RuntimeError("renderer error")

        monkeypatch.setattr(asyncio, "to_thread", delayed)
        first = asyncio.create_task(controller.export_pdf_and_share(state))
        await started.wait()
        with pytest.raises(ExportError):
            await controller.export_pdf_and_share(state)
        release.set()
        with pytest.raises(ExportError, match="PDF"):
            await first
        assert not state._export_in_progress
        assert state.can_export

    asyncio.run(scenario())


@pytest.mark.parametrize("share_raises", [False, True])
def test_mode_switch_during_share_preserves_fallback_for_the_new_active_result(
    hunter_nash_result, single_stage_result, monkeypatch, share_raises
):
    async def scenario():
        state = _current_state(hunter_nash_result)
        state.switch_mode(ExtractionMode.SINGLE_STAGE)
        state.update_mode_signature(ExtractionMode.SINGLE_STAGE, "single")
        state.store_result(ExtractionMode.SINGLE_STAGE, single_stage_result)
        state.set_pending_pdf_fallback(b"single-stage-fallback")
        state.switch_mode(ExtractionMode.HUNTER_NASH)

        started, release = asyncio.Event(), asyncio.Event()

        class PendingShare:
            async def share_files(self, files, *, title):
                started.set()
                await release.wait()
                if share_raises:
                    raise RuntimeError("share failed")
                return SimpleNamespace(status=ft.ShareResultStatus.SUCCESS)

        monkeypatch.setattr(ft.ShareFile, "from_bytes", lambda data, **kwargs: "share-file")
        controller = ExportController(
            share=PendingShare(),
            pdf_exporter=lambda _: b"%PDF-hunter",
        )
        export_task = asyncio.create_task(controller.export_pdf_and_share(state))
        await started.wait()
        state.switch_mode(ExtractionMode.SINGLE_STAGE)
        release.set()

        with pytest.raises(ExportError, match="cambi"):
            await export_task
        assert state.active_result is single_stage_result
        assert state.pending_pdf_fallback == b"single-stage-fallback"
        assert not state._export_in_progress

    asyncio.run(scenario())


def test_mode_switch_during_save_does_not_clear_pending_fallback(
    hunter_nash_result, single_stage_result
):
    async def scenario():
        state = _current_state(hunter_nash_result)
        state.switch_mode(ExtractionMode.SINGLE_STAGE)
        state.update_mode_signature(ExtractionMode.SINGLE_STAGE, "single")
        state.store_result(ExtractionMode.SINGLE_STAGE, single_stage_result)
        state.set_pending_pdf_fallback(b"single-stage-fallback")
        started, release = asyncio.Event(), asyncio.Event()

        class PendingPicker:
            async def save_file(self, **kwargs):
                started.set()
                await release.wait()

        save_task = asyncio.create_task(
            ExportController.save_pending_pdf(state, PendingPicker())
        )
        await started.wait()
        state.switch_mode(ExtractionMode.HUNTER_NASH)
        release.set()
        with pytest.raises(ExportError, match="cambi"):
            await save_task
        state.switch_mode(ExtractionMode.SINGLE_STAGE)
        assert state.pending_pdf_fallback == b"single-stage-fallback"

    asyncio.run(scenario())


def test_replaced_fallback_survives_save_when_mode_changes_away_and_back(
    hunter_nash_result, single_stage_result
):
    async def scenario():
        state = _current_state(hunter_nash_result)
        state.switch_mode(ExtractionMode.SINGLE_STAGE)
        state.update_mode_signature(ExtractionMode.SINGLE_STAGE, "single")
        state.store_result(ExtractionMode.SINGLE_STAGE, single_stage_result)
        state.set_pending_pdf_fallback(b"single-stage-pdf")
        started, release = asyncio.Event(), asyncio.Event()

        class PendingPicker:
            async def save_file(self, **kwargs):
                assert kwargs["src_bytes"] == b"single-stage-pdf"
                started.set()
                await release.wait()

        save_task = asyncio.create_task(
            ExportController.save_pending_pdf(state, PendingPicker())
        )
        await started.wait()
        state.switch_mode(ExtractionMode.HUNTER_NASH)
        state.set_pending_pdf_fallback(b"replacement-hunter-pdf")
        state.switch_mode(ExtractionMode.SINGLE_STAGE)
        release.set()
        await save_task
        state.switch_mode(ExtractionMode.HUNTER_NASH)
        assert state.pending_pdf_fallback == b"replacement-hunter-pdf"

    asyncio.run(scenario())


def test_view_has_pdf_only_control_and_updates_active_export_availability():
    view = HunterNashView(object(), object(), object(), on_back=lambda: None)
    assert [button.content for button in view.export_buttons] == ["Exportar PDF"]
    assert not hasattr(view, "export_excel")
    assert view.export_buttons[0].disabled

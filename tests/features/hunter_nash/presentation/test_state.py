from dataclasses import dataclass

from destilacion_playstore.features.hunter_nash.presentation.state import (
    DiagramOptions,
    ExtractionMode,
    HunterNashModuleState,
)
import destilacion_playstore.features.hunter_nash.presentation.state as state_module


@dataclass(frozen=True)
class StoredResult:
    label: str


def prepared_state() -> HunterNashModuleState:
    state = HunterNashModuleState()
    state.update_shared_capture({"rows": 3}, signature=("shared", 1))
    state.accept_shared_model(object())
    state.update_mode_signature(ExtractionMode.SINGLE_STAGE, ("single", 1))
    state.update_mode_signature(ExtractionMode.HUNTER_NASH, ("cascade", 1))
    return state


def test_shared_edits_stale_both_results_but_keep_the_raw_capture() -> None:
    state = prepared_state()
    single = StoredResult("single")
    cascade = StoredResult("cascade")
    state.store_result(ExtractionMode.SINGLE_STAGE, single)
    state.store_result(ExtractionMode.HUNTER_NASH, cascade)

    prior_capture = state.raw_capture
    state.update_shared_capture({"rows": 4}, signature=("shared", 2))

    assert state.raw_capture == {"rows": 4}
    assert state.raw_capture is not prior_capture
    assert state.model is None
    assert state.result_for(ExtractionMode.SINGLE_STAGE) is None
    assert state.result_for(ExtractionMode.HUNTER_NASH) is None


def test_shared_edit_does_not_revalidate_old_results_when_signature_is_reused() -> None:
    state = prepared_state()
    state.store_result(ExtractionMode.SINGLE_STAGE, StoredResult("single"))
    state.store_result(ExtractionMode.HUNTER_NASH, StoredResult("cascade"))

    state.update_shared_capture({"rows": 3}, signature=("shared", 1))
    state.accept_shared_model(object())

    assert state.result_for(ExtractionMode.SINGLE_STAGE) is None
    assert state.result_for(ExtractionMode.HUNTER_NASH) is None


def test_mode_edit_stales_only_that_modes_result() -> None:
    state = prepared_state()
    single = StoredResult("single")
    cascade = StoredResult("cascade")
    state.store_result(ExtractionMode.SINGLE_STAGE, single)
    state.store_result(ExtractionMode.HUNTER_NASH, cascade)

    state.update_mode_signature(ExtractionMode.SINGLE_STAGE, ("single", 2))

    assert state.result_for(ExtractionMode.SINGLE_STAGE) is None
    assert state.result_for(ExtractionMode.HUNTER_NASH) is cascade


def test_mode_switch_preserves_both_captures_and_active_export_tracks_result() -> None:
    state = prepared_state()
    single = StoredResult("single")
    cascade = StoredResult("cascade")
    state.store_result(ExtractionMode.SINGLE_STAGE, single)
    state.store_result(ExtractionMode.HUNTER_NASH, cascade)

    state.switch_mode(ExtractionMode.HUNTER_NASH)
    assert state.raw_capture == {"rows": 3}
    assert state.result_for(ExtractionMode.SINGLE_STAGE) is single
    assert state.result_for(ExtractionMode.HUNTER_NASH) is cascade
    assert state.active_result is cascade
    assert state.can_export

    assert state.begin_export()
    assert not state.can_export
    assert not state.begin_export()
    state.finish_export()
    assert state.can_export

    state.update_mode_signature(ExtractionMode.HUNTER_NASH, ("cascade", 2))
    assert not state.can_export
    state.switch_mode(ExtractionMode.SINGLE_STAGE)
    assert state.can_export


def test_chart_cache_key_uses_active_result_identity_and_visual_options() -> None:
    state = prepared_state()
    result = StoredResult("single")
    state.store_result(ExtractionMode.SINGLE_STAGE, result)
    key = state.chart_cache_key

    assert key.mode is ExtractionMode.SINGLE_STAGE
    assert key.result_generation == 1
    assert key.options == DiagramOptions()

    state.cache_chart_image(b"single-chart")
    state.set_pending_pdf_fallback(b"single-pdf")
    assert state.cached_chart_image == b"single-chart"
    state.set_diagram_options(DiagramOptions(show_grid=True))
    assert state.cached_chart_image is None
    assert state.pending_pdf_fallback == b"single-pdf"
    assert state.active_result is result
    assert state.raw_capture == {"rows": 3}
    assert state.chart_cache_key.options.show_grid


def test_replacing_a_result_invalidates_its_chart_and_pending_pdf(monkeypatch) -> None:
    monkeypatch.setattr(state_module, "id", lambda _: 42, raising=False)
    state = prepared_state()
    result = StoredResult("single")
    state.store_result(ExtractionMode.SINGLE_STAGE, result)
    first_key = state.chart_cache_key
    state.cache_chart_image(b"old-chart")
    state.set_pending_pdf_fallback(b"old-pdf")

    replacement = StoredResult("replacement")
    state.store_result(ExtractionMode.SINGLE_STAGE, replacement)

    assert state.chart_cache_key.result_generation != first_key.result_generation
    assert state.active_result is replacement
    assert state.cached_chart_image is None
    assert state.pending_pdf_fallback is None


def test_cached_chart_and_pending_pdf_never_cross_active_modes() -> None:
    state = prepared_state()
    single = StoredResult("single")
    cascade = StoredResult("cascade")
    state.store_result(ExtractionMode.SINGLE_STAGE, single)
    state.store_result(ExtractionMode.HUNTER_NASH, cascade)

    state.cache_chart_image(b"single-chart")
    state.set_pending_pdf_fallback(b"single-pdf")
    assert state.cached_chart_image == b"single-chart"
    assert state.pending_pdf_fallback == b"single-pdf"

    state.switch_mode(ExtractionMode.HUNTER_NASH)
    assert state.cached_chart_image is None
    assert state.pending_pdf_fallback is None

    state.switch_mode(ExtractionMode.SINGLE_STAGE)
    assert state.cached_chart_image == b"single-chart"
    assert state.pending_pdf_fallback == b"single-pdf"
    state.update_mode_signature(ExtractionMode.SINGLE_STAGE, ("single", 2))
    assert state.cached_chart_image is None
    assert state.pending_pdf_fallback is None

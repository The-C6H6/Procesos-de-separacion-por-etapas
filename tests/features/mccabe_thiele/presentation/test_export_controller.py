import asyncio

import flet as ft
import pytest

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.mccabe_thiele.presentation.export_controller import ExportController
from destilacion_playstore.features.mccabe_thiele.presentation.state import McCabeModuleState


class FakeShare:
    def __init__(self, status):
        self.status = status
        self.calls = []

    async def share_files(self, files, **kwargs):
        self.calls.append((files, kwargs))
        return ft.ShareResult(self.status, self.status.value)


def ready_state(result):
    state = McCabeModuleState()
    state.accept_result(result.inputs, result)
    return state


@pytest.mark.parametrize(
    ("kind", "suffix", "mime", "expected"),
    [("excel", ".xlsx", "spreadsheetml.sheet", b"xlsx"), ("pdf", ".pdf", "application/pdf", b"pdf")],
)
def test_export_immediately_invokes_native_share(mccabe_result, kind, suffix, mime, expected) -> None:
    share = FakeShare(ft.ShareResultStatus.SUCCESS)
    controller = ExportController(share=share, excel_exporter=lambda _: b"xlsx", pdf_exporter=lambda *_: b"pdf")
    state = ready_state(mccabe_result)

    outcome = asyncio.run(controller.export_excel_and_share(state) if kind == "excel" else controller.export_pdf_and_share(state))

    shared = share.calls[0][0][0]
    assert shared.name.startswith("mccabe_thiele_") and shared.name.endswith(suffix)
    assert shared.data == expected
    assert mime in shared.mime_type
    assert outcome.shared


def test_dismissed_share_preserves_fallback_bytes(mccabe_result) -> None:
    state = ready_state(mccabe_result)
    controller = ExportController(share=FakeShare(ft.ShareResultStatus.DISMISSED), excel_exporter=lambda _: b"xlsx", pdf_exporter=lambda *_: b"pdf")

    outcome = asyncio.run(controller.export_excel_and_share(state))

    assert not outcome.shared
    assert state.pending_export == (outcome.filename, b"xlsx")


def test_unavailable_share_preserves_generated_fallback_bytes(mccabe_result) -> None:
    class UnavailableShare:
        async def share_files(self, files, **kwargs):
            raise RuntimeError("sharing unavailable")

    state = ready_state(mccabe_result)
    controller = ExportController(share=UnavailableShare(), excel_exporter=lambda _: b"xlsx", pdf_exporter=lambda *_: b"pdf")

    outcome = asyncio.run(controller.export_excel_and_share(state))

    assert not outcome.shared
    assert state.pending_export == (outcome.filename, b"xlsx")


def test_stale_result_is_rejected(mccabe_result) -> None:
    state = ready_state(mccabe_result)
    state.is_stale = True
    controller = ExportController(share=FakeShare(ft.ShareResultStatus.SUCCESS), excel_exporter=lambda _: b"xlsx", pdf_exporter=lambda *_: b"pdf")

    with pytest.raises(ExportError, match="nuevamente"):
        asyncio.run(controller.export_excel_and_share(state))

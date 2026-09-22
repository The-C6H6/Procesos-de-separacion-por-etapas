import asyncio

import flet as ft

from destilacion_playstore.features.ideal.presentation.export_controller import (
    ExportController,
)
from destilacion_playstore.features.ideal.presentation.state import IdealModuleState


class FakeShare:
    def __init__(self, status):
        self.status = status
        self.calls = []

    async def share_files(self, files, **kwargs):
        self.calls.append((files, kwargs))
        return ft.ShareResult(self.status, self.status.value)


class FakeScreenshot:
    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    async def capture(self, **kwargs):
        self.calls += 1
        return self.payload


def ready_state(result):
    state = IdealModuleState()
    state.accept_result(("benzene", "toluene", 101.325), result)
    return state


def test_excel_generation_immediately_invokes_native_share(ideal_result) -> None:
    share = FakeShare(ft.ShareResultStatus.SUCCESS)
    controller = ExportController(
        share=share,
        excel_exporter=lambda _: b"xlsx",
        pdf_exporter=lambda *_: b"pdf",
    )

    outcome = asyncio.run(controller.export_excel_and_share(ready_state(ideal_result)))

    shared = share.calls[0][0][0]
    assert shared.name.endswith(".xlsx")
    assert shared.data == b"xlsx"
    assert shared.mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert outcome.shared


def test_pdf_captures_both_charts_before_sharing(ideal_result) -> None:
    share = FakeShare(ft.ShareResultStatus.SUCCESS)
    captured = []
    controller = ExportController(
        share=share,
        excel_exporter=lambda _: b"xlsx",
        pdf_exporter=lambda result, procedure, xy, txy: captured.append((xy, txy)) or b"pdf",
    )
    xy, txy = FakeScreenshot(b"xy"), FakeScreenshot(b"txy")

    asyncio.run(controller.export_pdf_and_share(ready_state(ideal_result), "procedure", xy, txy))

    assert captured == [(b"xy", b"txy")]
    assert xy.calls == 1 and txy.calls == 1


def test_unavailable_share_preserves_generated_file(ideal_result) -> None:
    state = ready_state(ideal_result)
    controller = ExportController(
        share=FakeShare(ft.ShareResultStatus.UNAVAILABLE),
        excel_exporter=lambda _: b"xlsx",
        pdf_exporter=lambda *_: b"pdf",
    )

    outcome = asyncio.run(controller.export_excel_and_share(state))

    assert not outcome.shared
    assert state.pending_export is not None
    assert state.pending_export[1] == b"xlsx"

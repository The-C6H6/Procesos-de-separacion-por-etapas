import asyncio

import flet as ft
import pytest

from destilacion_playstore.core.exceptions import ExportError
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
    shared = share.calls[0][0][0]
    assert shared.name.endswith(".pdf")
    assert shared.data == b"pdf"
    assert shared.mime_type == "application/pdf"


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


def test_dismissed_share_preserves_generated_file(ideal_result) -> None:
    state = ready_state(ideal_result)
    controller = ExportController(
        share=FakeShare(ft.ShareResultStatus.DISMISSED),
        excel_exporter=lambda _: b"xlsx",
        pdf_exporter=lambda *_: b"pdf",
    )

    outcome = asyncio.run(controller.export_excel_and_share(state))

    assert not outcome.shared
    assert state.pending_export == (outcome.filename, b"xlsx")


def test_save_pending_export_uses_file_picker(ideal_result) -> None:
    state = ready_state(ideal_result)
    state.preserve_export("result.xlsx", b"xlsx")

    class Picker:
        def __init__(self):
            self.call = None

        async def save_file(self, **kwargs):
            self.call = kwargs

    picker = Picker()
    asyncio.run(ExportController.save_pending_export(state, picker))

    assert picker.call == {"file_name": "result.xlsx", "src_bytes": b"xlsx"}


def test_save_pending_export_maps_picker_failure(ideal_result) -> None:
    state = ready_state(ideal_result)
    state.preserve_export("result.xlsx", b"xlsx")

    class Picker:
        async def save_file(self, **kwargs):
            raise RuntimeError("picker failure")

    with pytest.raises(ExportError, match="guardar"):
        asyncio.run(ExportController.save_pending_export(state, Picker()))


@pytest.mark.parametrize("failure_source", ["exporter", "share"])
def test_export_failures_are_mapped_to_export_error(ideal_result, failure_source) -> None:
    class FailingShare:
        async def share_files(self, files, **kwargs):
            raise RuntimeError("platform failure")

    def exporter(_):
        if failure_source == "exporter":
            raise RuntimeError("workbook failure")
        return b"xlsx"

    controller = ExportController(
        share=FailingShare(),
        excel_exporter=exporter,
        pdf_exporter=lambda *_: b"pdf",
    )
    state = ready_state(ideal_result)

    with pytest.raises(ExportError, match="generar o compartir"):
        asyncio.run(controller.export_excel_and_share(state))

    assert not state.is_exporting

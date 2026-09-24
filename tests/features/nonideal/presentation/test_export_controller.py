import asyncio

import flet as ft
import pytest

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.nonideal.presentation.export_controller import (
    ExportController,
)
from destilacion_playstore.features.nonideal.presentation.state import (
    NonidealModuleState,
)


class FakeShare:
    def __init__(self, status):
        self.status = status
        self.calls = []

    async def share_files(self, files, **kwargs):
        self.calls.append((files, kwargs))
        return ft.ShareResult(self.status, self.status.value)


def ready_state(result):
    state = NonidealModuleState()
    state.accept_result(("acetone", "chloroform", 101.325), result)
    return state


def test_excel_immediately_invokes_native_share(nonideal_result) -> None:
    share = FakeShare(ft.ShareResultStatus.SUCCESS)
    controller = ExportController(
        share=share,
        excel_exporter=lambda _: b"xlsx",
        pdf_exporter=lambda *_: b"pdf",
    )

    outcome = asyncio.run(controller.export_excel_and_share(ready_state(nonideal_result)))

    shared = share.calls[0][0][0]
    assert shared.name.startswith("equilibrio_no_ideal_")
    assert shared.name.endswith(".xlsx")
    assert shared.data == b"xlsx"
    assert shared.mime_type.endswith("spreadsheetml.sheet")
    assert outcome.shared is True


@pytest.mark.parametrize(
    ("kind", "expected"),
    [("excel", b"xlsx"), ("pdf", b"pdf")],
)
def test_non_successful_share_preserves_exact_bytes(
    nonideal_result,
    kind,
    expected,
) -> None:
    state = ready_state(nonideal_result)
    controller = ExportController(
        share=FakeShare(ft.ShareResultStatus.DISMISSED),
        excel_exporter=lambda _: b"xlsx",
        pdf_exporter=lambda *_: b"pdf",
    )

    if kind == "excel":
        outcome = asyncio.run(controller.export_excel_and_share(state))
    else:
        outcome = asyncio.run(controller.export_pdf_and_share(state, "procedure"))

    assert outcome.shared is False
    assert state.pending_export == (outcome.filename, expected)


def test_save_pending_export_uses_file_picker(nonideal_result) -> None:
    state = ready_state(nonideal_result)
    state.preserve_export("result.xlsx", b"xlsx")

    class Picker:
        async def save_file(self, **kwargs):
            self.call = kwargs

    picker = Picker()
    asyncio.run(ExportController.save_pending_export(state, picker))

    assert picker.call == {"file_name": "result.xlsx", "src_bytes": b"xlsx"}


def test_stale_result_cannot_be_exported(nonideal_result) -> None:
    state = ready_state(nonideal_result)
    state.update_inputs(("acetone", "chloroform", 90.0))
    controller = ExportController(
        share=FakeShare(ft.ShareResultStatus.SUCCESS),
        excel_exporter=lambda _: b"xlsx",
        pdf_exporter=lambda *_: b"pdf",
    )

    with pytest.raises(ExportError, match="nuevamente"):
        asyncio.run(controller.export_excel_and_share(state))


def test_export_failure_resets_busy_state(nonideal_result) -> None:
    def fail(_):
        raise RuntimeError("failed")

    state = ready_state(nonideal_result)
    controller = ExportController(
        share=FakeShare(ft.ShareResultStatus.SUCCESS),
        excel_exporter=fail,
        pdf_exporter=lambda *_: b"pdf",
    )

    with pytest.raises(ExportError, match="generar o compartir"):
        asyncio.run(controller.export_excel_and_share(state))

    assert state.is_exporting is False

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import flet as ft

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.nonideal.domain.models import (
    NonidealEquilibriumResult,
)

from .state import NonidealModuleState


@dataclass(frozen=True, slots=True)
class ExportOutcome:
    shared: bool
    filename: str
    message: str


class ExportController:
    def __init__(
        self,
        *,
        share: Any,
        excel_exporter: Callable[[NonidealEquilibriumResult], bytes],
        pdf_exporter: Callable[[NonidealEquilibriumResult, str], bytes],
    ) -> None:
        self._share = share
        self._excel_exporter = excel_exporter
        self._pdf_exporter = pdf_exporter

    @staticmethod
    def _result(state: NonidealModuleState) -> NonidealEquilibriumResult:
        if not state.can_export or state.result is None:
            raise ExportError("Calcula nuevamente antes de exportar")
        return state.result

    async def _share_bytes(
        self,
        state: NonidealModuleState,
        filename: str,
        data: bytes,
        mime_type: str,
    ) -> ExportOutcome:
        shared_file = ft.ShareFile.from_bytes(data, mime_type=mime_type, name=filename)
        result = await self._share.share_files(
            [shared_file],
            title="Compartir resultado",
        )
        if result.status == ft.ShareResultStatus.SUCCESS:
            return ExportOutcome(True, filename, "Archivo compartido")
        state.preserve_export(filename, data)
        return ExportOutcome(
            False,
            filename,
            "Archivo generado; usa Guardar archivo para conservarlo",
        )

    @staticmethod
    async def save_pending_export(
        state: NonidealModuleState,
        file_picker: Any,
    ) -> None:
        if state.pending_export is None:
            raise ExportError("No hay un archivo pendiente para guardar")
        filename, data = state.pending_export
        try:
            await file_picker.save_file(file_name=filename, src_bytes=data)
        except Exception as error:
            raise ExportError("No se pudo guardar el archivo") from error

    async def export_excel_and_share(
        self,
        state: NonidealModuleState,
    ) -> ExportOutcome:
        result = self._result(state)
        state.is_exporting = True
        try:
            data = self._excel_exporter(result)
            filename = (
                f"equilibrio_no_ideal_{result.component_a.slug}_"
                f"{result.component_b.slug}.xlsx"
            )
            return await self._share_bytes(
                state,
                filename,
                data,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        except ExportError:
            raise
        except Exception as error:
            raise ExportError(
                "No se pudo generar o compartir el archivo"
            ) from error
        finally:
            state.is_exporting = False

    async def export_pdf_and_share(
        self,
        state: NonidealModuleState,
        procedure: str,
    ) -> ExportOutcome:
        result = self._result(state)
        state.is_exporting = True
        try:
            data = self._pdf_exporter(result, procedure)
            filename = (
                f"equilibrio_no_ideal_{result.component_a.slug}_"
                f"{result.component_b.slug}.pdf"
            )
            return await self._share_bytes(
                state,
                filename,
                data,
                "application/pdf",
            )
        except ExportError:
            raise
        except Exception as error:
            raise ExportError(
                "No se pudo generar o compartir el archivo"
            ) from error
        finally:
            state.is_exporting = False

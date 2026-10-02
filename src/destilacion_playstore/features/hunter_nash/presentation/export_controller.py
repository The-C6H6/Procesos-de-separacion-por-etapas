"""Asynchronous native PDF sharing for the current extraction result."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import flet as ft

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.hunter_nash.domain.models import (
    HunterNashResult,
    SingleStageResult,
)
from destilacion_playstore.features.hunter_nash.infrastructure.pdf_exporter import (
    build_pdf_report,
)
from destilacion_playstore.features.hunter_nash.presentation.procedure import (
    build_pdf_procedure,
)
from destilacion_playstore.features.hunter_nash.presentation.state import (
    ExtractionMode,
    HunterNashModuleState,
)


@dataclass(frozen=True, slots=True)
class ExportOutcome:
    shared: bool
    filename: str
    message: str


class ExportController:
    def __init__(self, *, share: Any, pdf_exporter: Callable[[Any], bytes]) -> None:
        self._share = share
        self._pdf_exporter = pdf_exporter

    @staticmethod
    def _ensure_snapshot(
        state: HunterNashModuleState,
        mode: ExtractionMode,
        result: SingleStageResult | HunterNashResult,
    ) -> None:
        if state.active_mode is not mode or state.active_result is not result:
            raise ExportError("El modo o resultado activo cambió durante la operación")

    async def export_pdf_and_share(self, state: HunterNashModuleState) -> ExportOutcome:
        if not state.begin_export():
            raise ExportError("Calcula un resultado vigente del modo activo antes de exportar")
        try:
            result = state.active_result
            if not isinstance(result, (SingleStageResult, HunterNashResult)):
                raise ExportError("Calcula un resultado vigente del modo activo antes de exportar")
            mode = state.active_mode
            expected_mode = (
                ExtractionMode.SINGLE_STAGE
                if isinstance(result, SingleStageResult)
                else ExtractionMode.HUNTER_NASH
            )
            if mode is not expected_mode:
                raise ExportError("El resultado no corresponde al modo activo")

            report = build_pdf_report(result, build_pdf_procedure(result))
            data = await asyncio.to_thread(self._pdf_exporter, report)
            self._ensure_snapshot(state, mode, result)
            if not isinstance(data, bytes) or not data.startswith(b"%PDF-"):
                raise ExportError("No se pudo generar un PDF válido")
            filename = f"extraccion_{mode.value}.pdf"
            shared_file = ft.ShareFile.from_bytes(
                data,
                mime_type="application/pdf",
                name=filename,
            )
            try:
                outcome = await self._share.share_files(
                    [shared_file],
                    title="Compartir resultado de extracción",
                )
            except Exception as error:
                self._ensure_snapshot(state, mode, result)
                state.set_pending_pdf_fallback(data)
                raise ExportError("No se pudo compartir el PDF; se conservó para guardarlo") from error
            self._ensure_snapshot(state, mode, result)
            if outcome.status is ft.ShareResultStatus.SUCCESS:
                if state.pending_pdf_fallback is not None:
                    state.clear_pending_pdf_fallback()
                return ExportOutcome(True, filename, "PDF compartido")
            state.set_pending_pdf_fallback(data)
            return ExportOutcome(False, filename, "PDF generado; puedes guardarlo desde la opción disponible")
        except ExportError:
            raise
        except Exception as error:
            raise ExportError("No se pudo generar o compartir el PDF") from error
        finally:
            state.finish_export()

    @staticmethod
    async def save_pending_pdf(state: HunterNashModuleState, file_picker: Any) -> None:
        mode = state.active_mode
        result = state.active_result
        data = state.pending_pdf_fallback
        if data is None or result is None:
            raise ExportError("No hay un PDF pendiente para guardar")
        try:
            await file_picker.save_file(
                file_name=f"extraccion_{mode.value}.pdf",
                src_bytes=data,
            )
            ExportController._ensure_snapshot(state, mode, result)
            if state.pending_pdf_fallback is data:
                state.clear_pending_pdf_fallback()
        except ExportError:
            raise
        except Exception as error:
            raise ExportError("No se pudo guardar el PDF") from error

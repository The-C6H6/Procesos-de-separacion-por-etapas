"""In-memory session state for the two ternary extraction modes."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Hashable


class ExtractionMode(StrEnum):
    SINGLE_STAGE = "single_stage"
    HUNTER_NASH = "hunter_nash"


class DiagramView(StrEnum):
    BALANCED = "balanced"
    CONSTRUCTION = "construction"
    FEED_CANDIDATE = "feed_candidate"
    EQUILIBRIUM = "equilibrium"


@dataclass(frozen=True, slots=True)
class DiagramOptions:
    show_grid: bool = False
    show_experimental_points: bool = False
    show_tie_lines: bool = False
    show_labels: bool = True
    show_hunter_nash: bool = True
    view: DiagramView = DiagramView.BALANCED


@dataclass(frozen=True, slots=True)
class ChartCacheKey:
    mode: ExtractionMode
    result_generation: int
    options: DiagramOptions


@dataclass(slots=True)
class _ModeSnapshot:
    signature: Hashable | None = None
    result: Any = None
    result_shared_signature: Hashable | None = None
    result_shared_revision: int | None = None
    result_mode_signature: Hashable | None = None
    result_generation: int | None = None


@dataclass(frozen=True, slots=True)
class _ResultKey:
    mode: ExtractionMode
    result_generation: int


class HunterNashModuleState:
    """Keep shared inputs and mode results for the lifetime of one app session."""

    def __init__(self) -> None:
        self.raw_capture: Any = None
        self.model: Any = None
        self.shared_signature: Hashable | None = None
        self._shared_revision = 0
        self._next_result_generation = 0
        self.active_mode = ExtractionMode.SINGLE_STAGE
        self.diagram_options = DiagramOptions()
        self._modes = {
            ExtractionMode.SINGLE_STAGE: _ModeSnapshot(),
            ExtractionMode.HUNTER_NASH: _ModeSnapshot(),
        }
        self._export_in_progress = False
        self._chart_cache: tuple[ChartCacheKey, bytes] | None = None
        self._pending_pdf: tuple[_ResultKey, bytes] | None = None

    def update_shared_capture(self, raw_capture: Any, *, signature: Hashable) -> None:
        """Keep the edited raw data and stale models/results until re-prepared."""
        self.raw_capture = raw_capture
        self.shared_signature = signature
        self._shared_revision += 1
        self.model = None

    def accept_shared_model(self, model: Any) -> None:
        if self.raw_capture is None or self.shared_signature is None:
            raise ValueError("Shared capture must be present before accepting its model")
        if model is None:
            raise ValueError("A prepared shared model is required")
        self.model = model

    def update_mode_signature(self, mode: ExtractionMode, signature: Hashable) -> None:
        self._modes[ExtractionMode(mode)].signature = signature

    def store_result(self, mode: ExtractionMode, result: Any) -> None:
        mode = ExtractionMode(mode)
        snapshot = self._modes[mode]
        if self.model is None or self.shared_signature is None or snapshot.signature is None:
            raise ValueError("Current shared and mode inputs are required before storing a result")
        snapshot.result = result
        self._next_result_generation += 1
        snapshot.result_generation = self._next_result_generation
        snapshot.result_shared_signature = self.shared_signature
        snapshot.result_shared_revision = self._shared_revision
        snapshot.result_mode_signature = snapshot.signature

    def switch_mode(self, mode: ExtractionMode) -> None:
        self.active_mode = ExtractionMode(mode)

    def result_for(self, mode: ExtractionMode) -> Any:
        snapshot = self._modes[ExtractionMode(mode)]
        if (
            snapshot.result is None
            or self.model is None
            or snapshot.result_shared_signature != self.shared_signature
            or snapshot.result_shared_revision != self._shared_revision
            or snapshot.result_mode_signature != snapshot.signature
        ):
            return None
        return snapshot.result

    @property
    def active_result(self) -> Any:
        return self.result_for(self.active_mode)

    @property
    def can_export(self) -> bool:
        return self.active_result is not None and not self._export_in_progress

    def begin_export(self) -> bool:
        if not self.can_export:
            return False
        self._export_in_progress = True
        return True

    def finish_export(self) -> None:
        self._export_in_progress = False

    @property
    def chart_cache_key(self) -> ChartCacheKey | None:
        result = self.active_result
        snapshot = self._modes[self.active_mode]
        if result is None or snapshot.result_generation is None:
            return None
        return ChartCacheKey(self.active_mode, snapshot.result_generation, self.diagram_options)

    def cache_chart_image(self, image: bytes) -> None:
        key = self.chart_cache_key
        if key is None:
            raise ValueError("A current active result is required before caching its chart")
        self._chart_cache = (key, image)

    @property
    def cached_chart_image(self) -> bytes | None:
        key = self.chart_cache_key
        if self._chart_cache is None or key != self._chart_cache[0]:
            return None
        return self._chart_cache[1]

    def set_diagram_options(self, options: DiagramOptions) -> None:
        if not isinstance(options, DiagramOptions):
            raise TypeError("Diagram options must be a DiagramOptions value")
        self.diagram_options = options
        self._chart_cache = None

    def set_pending_pdf_fallback(self, pdf_bytes: bytes) -> None:
        result = self.active_result
        snapshot = self._modes[self.active_mode]
        if result is None or snapshot.result_generation is None:
            raise ValueError("A current active result is required before caching its PDF")
        if not isinstance(pdf_bytes, bytes):
            raise TypeError("PDF fallback must be bytes")
        self._pending_pdf = (_ResultKey(self.active_mode, snapshot.result_generation), pdf_bytes)

    @property
    def pending_pdf_fallback(self) -> bytes | None:
        result = self.active_result
        snapshot = self._modes[self.active_mode]
        if result is None or snapshot.result_generation is None or self._pending_pdf is None:
            return None
        key = _ResultKey(self.active_mode, snapshot.result_generation)
        return self._pending_pdf[1] if self._pending_pdf[0] == key else None

    def clear_pending_pdf_fallback(self) -> None:
        self._pending_pdf = None

from dataclasses import dataclass

from destilacion_playstore.features.mccabe_thiele.domain.models import (
    McCabeInputs,
    McCabeThieleResult,
)


@dataclass(slots=True)
class McCabeModuleState:
    inputs: McCabeInputs | None = None
    result: McCabeThieleResult | None = None
    is_stale: bool = False
    is_calculating: bool = False
    is_exporting: bool = False
    pending_export: tuple[str, bytes] | None = None

    @property
    def can_export(self) -> bool:
        return self.result is not None and not self.is_stale and not self.is_exporting

    def accept_result(self, inputs: McCabeInputs, result: McCabeThieleResult) -> None:
        self.inputs = inputs
        self.result = result
        self.is_stale = False
        self.pending_export = None

    def update_inputs(self, inputs: McCabeInputs) -> None:
        if self.inputs is not None and inputs != self.inputs:
            self.is_stale = True
            self.pending_export = None

    def preserve_export(self, filename: str, data: bytes) -> None:
        self.pending_export = (filename, data)

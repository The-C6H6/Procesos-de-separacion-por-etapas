from dataclasses import replace

from destilacion_playstore.features.mccabe_thiele.presentation.state import McCabeModuleState


def test_state_exports_only_current_result(mccabe_inputs, mccabe_result) -> None:
    state = McCabeModuleState()
    state.accept_result(mccabe_inputs, mccabe_result)

    assert state.can_export
    state.update_inputs(replace(mccabe_inputs, pressure_kpa=90.0))
    assert state.is_stale
    assert not state.can_export


def test_state_blocks_export_while_exporting(mccabe_inputs, mccabe_result) -> None:
    state = McCabeModuleState()
    state.accept_result(mccabe_inputs, mccabe_result)
    state.is_exporting = True

    assert not state.can_export


def test_state_clears_pending_file_when_inputs_change(mccabe_inputs, mccabe_result) -> None:
    state = McCabeModuleState()
    state.accept_result(mccabe_inputs, mccabe_result)
    state.preserve_export("report.pdf", b"pdf")
    state.update_inputs(replace(mccabe_inputs, feed_z_a=0.45))

    assert state.pending_export is None


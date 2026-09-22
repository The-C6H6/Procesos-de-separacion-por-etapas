from destilacion_playstore.features.ideal.presentation.state import IdealModuleState


def test_input_change_marks_calculated_state_stale(ideal_result) -> None:
    state = IdealModuleState()
    state.accept_result(("benzene", "toluene", 101.325), ideal_result)

    state.update_inputs(("benzene", "toluene", 90.0))

    assert state.is_stale
    assert not state.can_export


def test_generated_file_is_preserved_for_fallback(ideal_result) -> None:
    state = IdealModuleState()
    state.accept_result(("benzene", "toluene", 101.325), ideal_result)

    state.preserve_export("equilibrio.xlsx", b"xlsx")

    assert state.pending_export == ("equilibrio.xlsx", b"xlsx")


def test_input_change_discards_pending_export(ideal_result) -> None:
    state = IdealModuleState()
    state.accept_result(("benzene", "toluene", 101.325), ideal_result)
    state.preserve_export("old.xlsx", b"old")

    state.update_inputs(("benzene", "toluene", 90.0))

    assert state.pending_export is None

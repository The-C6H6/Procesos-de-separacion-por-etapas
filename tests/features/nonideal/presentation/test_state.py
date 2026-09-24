from destilacion_playstore.features.nonideal.presentation.state import (
    NonidealModuleState,
)


def test_changed_input_stales_result_and_blocks_export(nonideal_result) -> None:
    state = NonidealModuleState()
    state.accept_result(("one", "two", 101.325), nonideal_result)

    state.update_inputs(("one", "two", 90.0))

    assert state.is_stale is True
    assert state.can_export is False


def test_non_successful_share_can_preserve_export(nonideal_result) -> None:
    state = NonidealModuleState()
    state.accept_result(("one", "two", 101.325), nonideal_result)

    state.preserve_export("result.xlsx", b"data")

    assert state.pending_export == ("result.xlsx", b"data")

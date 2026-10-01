from types import SimpleNamespace

import pytest

from destilacion_playstore.core.exceptions import TernaryEquilibriumError
from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    HunterNashInputs,
    SingleStageInputs,
    SolventMode,
    TernaryComposition,
)


def _prepared_case(smooth_ternary_inputs):
    system = build_equilibrium_system(smooth_ternary_inputs)
    model = TernaryEquilibriumModel(system)
    first = system.ordered_tie_lines[0]
    stage_inputs = SingleStageInputs(100.0, first.extract, 100.0, first.raffinate)
    column_inputs = HunterNashInputs(
        100.0,
        first.extract,
        SolventMode.DIRECT,
        100.0,
        first.raffinate,
        0.1,
    )
    return system, model, stage_inputs, column_inputs


def test_preparation_builds_one_shared_model_and_calculations_keep_system_audit(
    smooth_ternary_inputs, monkeypatch
):
    from destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash import (
        CalculateHunterNash,
    )
    from destilacion_playstore.features.hunter_nash.application.calculate_single_stage import (
        CalculateSingleStage,
    )
    from destilacion_playstore.features.hunter_nash.application.prepare_equilibrium import (
        PrepareTernaryEquilibrium,
    )

    calls = []
    original_build = build_equilibrium_system

    def observe_build(inputs):
        calls.append(inputs)
        return original_build(inputs)

    monkeypatch.setattr(
        "destilacion_playstore.features.hunter_nash.application.prepare_equilibrium.build_equilibrium_system",
        observe_build,
    )
    model = PrepareTernaryEquilibrium().execute(smooth_ternary_inputs)
    stage_line = model.system.ordered_tie_lines[0]
    stage_inputs = SingleStageInputs(100.0, stage_line.extract, 100.0, stage_line.raffinate)
    column_inputs = HunterNashInputs(
        100.0,
        TernaryComposition(0.4, 0.3, 0.3),
        SolventMode.DIRECT,
        250.0,
        TernaryComposition(0.0, 0.0, 1.0),
        0.2,
    )

    received_calls = []

    def calculate_stage(received_model, inputs):
        received_calls.append((received_model, inputs))
        return SimpleNamespace(system=received_model.system)

    def calculate_column(received_model, inputs):
        received_calls.append((received_model, inputs))
        return SimpleNamespace(system=received_model.system)

    monkeypatch.setattr(
        "destilacion_playstore.features.hunter_nash.application.calculate_single_stage.solve_single_stage",
        calculate_stage,
    )
    monkeypatch.setattr(
        "destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash.solve_hunter_nash",
        calculate_column,
    )

    stage_result = CalculateSingleStage().execute(model, stage_inputs)
    column_result = CalculateHunterNash().execute(model, column_inputs)

    assert calls == [smooth_ternary_inputs]
    assert isinstance(model, TernaryEquilibriumModel)
    assert [received_model for received_model, _ in received_calls] == [model, model]
    assert received_calls[0][1] is stage_inputs
    assert received_calls[1][1] is column_inputs
    assert stage_result.system is model.system
    assert column_result.system is model.system


def test_calculation_use_cases_propagate_domain_errors_unchanged(monkeypatch, smooth_ternary_inputs):
    from destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash import (
        CalculateHunterNash,
    )
    from destilacion_playstore.features.hunter_nash.application.calculate_single_stage import (
        CalculateSingleStage,
    )

    _, model, stage_inputs, column_inputs = _prepared_case(smooth_ternary_inputs)
    stage_error = TernaryEquilibriumError("stage domain error")
    column_error = TernaryEquilibriumError("column domain error")

    def fail_stage(received_model, received_inputs):
        assert received_model is model
        assert received_inputs is stage_inputs
        raise stage_error

    def fail_column(received_model, received_inputs):
        assert received_model is model
        assert received_inputs is column_inputs
        raise column_error

    monkeypatch.setattr(
        "destilacion_playstore.features.hunter_nash.application.calculate_single_stage.solve_single_stage",
        fail_stage,
    )
    monkeypatch.setattr(
        "destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash.solve_hunter_nash",
        fail_column,
    )

    with pytest.raises(TernaryEquilibriumError) as stage_raised:
        CalculateSingleStage().execute(model, stage_inputs)
    with pytest.raises(TernaryEquilibriumError) as column_raised:
        CalculateHunterNash().execute(model, column_inputs)

    assert stage_raised.value is stage_error
    assert column_raised.value is column_error


def test_application_use_cases_are_synchronous_and_have_no_ui_or_storage_dependencies():
    from pathlib import Path

    root = Path(__file__).resolve().parents[4]
    source = root / "src/destilacion_playstore/features/hunter_nash/application"
    all_source = "\n".join(path.read_text(encoding="utf-8") for path in source.glob("*.py"))
    forbidden = ("flet", "sqlite", "chart", "procedure", "export")

    assert not any(term in all_source.casefold() for term in forbidden)
    assert "async def" not in all_source

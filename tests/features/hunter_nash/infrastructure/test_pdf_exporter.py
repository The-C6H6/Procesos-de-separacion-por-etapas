from dataclasses import FrozenInstanceError, replace

import pytest

from destilacion_playstore.features.hunter_nash.domain.equilibrium import (
    TernaryEquilibriumModel,
    build_equilibrium_system,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    CandidateStatus,
    CartesianPoint,
    HunterNashInputs,
    HunterNashResult,
    HunterNashStage,
    MinimumSolventCandidate,
    MinimumSolventResult,
    PlaitPoint,
    PlaitPointOrigin,
    SolventMode,
    TernaryComposition,
    TieLineOrigin,
)
from destilacion_playstore.features.hunter_nash.domain.single_stage import solve_single_stage
from destilacion_playstore.features.hunter_nash.domain.models import SingleStageInputs
from destilacion_playstore.features.hunter_nash.presentation.chart_data import (
    build_hunter_nash_chart_data,
    build_single_stage_chart_data,
)
from destilacion_playstore.features.hunter_nash.presentation.procedure import build_pdf_procedure
from destilacion_playstore.features.hunter_nash.presentation.state import DiagramOptions
from destilacion_playstore.features.hunter_nash.infrastructure.pdf_exporter import (
    TernaryPdfReport,
    _result_lines,
    build_pdf_report,
    export_pdf,
)


def _report(result, mode):
    options = DiagramOptions(
        show_grid=False,
        show_experimental_points=False,
        show_tie_lines=False,
        show_labels=False,
        show_hunter_nash=False,
    )
    if mode == "single_stage":
        chart = build_single_stage_chart_data(result, options)
    else:
        chart = build_hunter_nash_chart_data(result.system, result, options)
    return TernaryPdfReport(mode, result, build_pdf_procedure(result), chart)


def _text(data):
    return data.decode("latin-1", errors="ignore")


@pytest.fixture
def single_stage_result(smooth_ternary_inputs):
    inputs = replace(
        smooth_ternary_inputs,
        explicit_plait_point=TernaryComposition(0.25, 0.50, 0.25),
    )
    model = TernaryEquilibriumModel(build_equilibrium_system(inputs))
    tie = smooth_ternary_inputs.tie_lines[0]
    return solve_single_stage(model, SingleStageInputs(100.0, tie.extract, 100.0, tie.raffinate))


@pytest.fixture
def hunter_nash_result(shuffled_ternary_system):
    system = replace(
        shuffled_ternary_system,
        plait_point=PlaitPoint(
            TernaryComposition(0.3, 0.3, 0.4),
            PlaitPointOrigin.ESTIMATED,
            0.01,
        ),
    )
    tie = system.ordered_tie_lines[0]
    stage = HunterNashStage(
        number=1,
        extract=tie.extract,
        raffinate=tie.raffinate,
        tie_line_origin=TieLineOrigin.EXPERIMENTAL,
        tie_line_parameter=0.25,
        extract_flow_kg_h=12.5,
        raffinate_flow_kg_h=87.5,
        equilibrium_residual=0.005,
    )
    candidate = MinimumSolventCandidate(
        CandidateStatus.APPLICABLE,
        tie.extract,
        TernaryComposition(0.3, 0.3, 0.4),
        250.0,
        0.0,
    )
    return HunterNashResult(
        inputs=HunterNashInputs(
            100.0,
            TernaryComposition(0.4, 0.3, 0.3),
            SolventMode.DIRECT,
            350.0,
            TernaryComposition(0.0, 0.0, 1.0),
            0.05,
        ),
        system=system,
        target_raffinate=TernaryComposition(0.2, 0.2, 0.6),
        minimum_solvent=MinimumSolventResult((candidate,), 250.0, 0),
        operating_solvent_kg_h=350.0,
        mixture=TernaryComposition(0.3, 0.2, 0.5),
        first_extract=tie.extract,
        stages=(stage,),
        operating_point=CartesianPoint(0.31, 0.27),
    )


def test_single_stage_pdf_has_common_data_active_result_and_canonical_diagram(single_stage_result):
    report = _report(single_stage_result, "single_stage")
    data = export_pdf(report)
    text = _text(data)

    assert data.startswith(b"%PDF-")
    assert "Sistema común" in text
    assert "Soluto" in text and "Solvente de extracción" in text
    assert "Datos experimentales" in text
    assert "Líneas de reparto experimentales" in text
    assert "Fila | Extracto A/B/C | Refinado A/B/C" in text
    assert "Punto de pliegue" in text
    assert "Origen: experimental" in text
    assert "Resultados de una etapa" in text
    assert "Resultados Hunter-Nash" not in text
    assert "Capas de diagrama para el PDF" in text
    assert report.chart_data.experimental_points
    assert report.chart_data.experimental_tie_lines
    assert len(report.chart_data.binodal_extract) >= 3
    with pytest.raises(FrozenInstanceError):
        report.mode = "hunter_nash"


def test_hunter_nash_pdf_has_only_active_result_and_smin_construction(hunter_nash_result):
    report = _report(hunter_nash_result, "hunter_nash")
    data = export_pdf(report)
    text = _text(data)

    assert data.startswith(b"%PDF-")
    assert "Hunter-Nash" in text
    assert "Origen: estimado" in text
    assert "Smin" in text or "mínimo" in text
    assert "Etapa 1" in text
    assert "R_N objetivo" in text
    assert "R_N alcanzado" in text
    assert "Una etapa" not in text
    assert report.chart_data.experimental_points
    assert report.chart_data.experimental_tie_lines
    candidate = hunter_nash_result.minimum_solvent.candidates[
        hunter_nash_result.minimum_solvent.controlling_candidate_index
    ]
    segments = {
        line.label: (line.start, line.end)
        for line in report.chart_data.operating_lines
        if line.label and "Smin" in line.label
    }
    expected = {
        "F a M min (Smin)": (hunter_nash_result.inputs.feed, candidate.mixture),
        "S a M min (Smin)": (hunter_nash_result.inputs.solvent, candidate.mixture),
        "E max a M min (Smin)": (candidate.extract, candidate.mixture),
        "R_N objetivo a M min (Smin)": (hunter_nash_result.target_raffinate, candidate.mixture),
    }
    assert {label: segments[label] for label in expected} == expected
    operational_lines = report.chart_data.operating_lines[:2]
    assert all(line.end == hunter_nash_result.achieved_raffinate for line in operational_lines)
    target_minimum_line = next(line for line in report.chart_data.operating_lines if "R_N" in line.label and "Smin" in line.label)
    assert target_minimum_line.start == hunter_nash_result.target_raffinate


def test_pdf_report_exposes_immutable_consistent_system_and_canonical_warnings(
    hunter_nash_result,
):
    system = replace(hunter_nash_result.system, warnings=("shared warning",))
    result = replace(hunter_nash_result, system=system, warnings=("result warning",))
    report = _report(result, "hunter_nash")

    assert report.system is result.system
    assert report.system.inputs.names == result.system.inputs.names
    assert report.warnings == ("shared warning", "result warning")
    with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
        report.system = system
    with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
        report.warnings = ()


def test_pdf_summary_does_not_repeat_coincident_target_and_achieved_raffinate(hunter_nash_result):
    result = replace(hunter_nash_result, target_raffinate=hunter_nash_result.achieved_raffinate)

    lines = _result_lines(result)

    assert f"R_N: A={result.achieved_raffinate.a:.4f}  B={result.achieved_raffinate.b:.4f}  C={result.achieved_raffinate.c:.4f}" in lines
    assert not any(line.startswith("R_N objetivo:") or line.startswith("R_N alcanzado:") for line in lines)


def test_pdf_has_independent_solubility_and_tie_line_tables(single_stage_result):
    lines = _result_lines(single_stage_result)
    text = "\n".join(lines)
    solubility_rows = [
        "{} | {:.4f} | {:.4f} | {:.4f}".format(
            index, point.a * 100, point.b * 100, point.c * 100
        )
        for index, point in enumerate(single_stage_result.system.inputs.solubility_points, start=1)
    ]

    assert "## Curva de solubilidad experimental" in text
    assert "## Líneas de reparto experimentales" in text
    assert "Fila | A % | B % | C %" in text
    assert "Fila | Extracto A/B/C | Refinado A/B/C" in text
    for row in solubility_rows:
        assert lines.count(row) == 1
    assert sum(row in lines for row in solubility_rows) == len(single_stage_result.system.inputs.solubility_points)


def test_pdf_lists_each_original_tie_line_once_after_solver_reorders_them(
    single_stage_result,
):
    inputs = replace(
        single_stage_result.system.inputs,
        tie_lines=tuple(reversed(single_stage_result.system.inputs.tie_lines)),
    )
    system = build_equilibrium_system(inputs)
    assert system.ordered_tie_lines != inputs.tie_lines
    model = TernaryEquilibriumModel(system)
    tie = inputs.tie_lines[0]
    result = solve_single_stage(
        model,
        SingleStageInputs(100.0, tie.extract, 100.0, tie.raffinate),
    )

    lines = _result_lines(result)
    tie_rows = [
        "{} | A={:.4f}  B={:.4f}  C={:.4f} | A={:.4f}  B={:.4f}  C={:.4f}".format(
            index,
            *tie_line.extract.as_tuple(),
            *tie_line.raffinate.as_tuple(),
        )
        for index, tie_line in enumerate(inputs.tie_lines, start=1)
    ]

    assert [lines.index(row) for row in tie_rows] == sorted(lines.index(row) for row in tie_rows)
    assert all(lines.count(row) == 1 for row in tie_rows)


def test_chart_procedure_and_pdf_report_consume_only_stored_result(
    monkeypatch, single_stage_result
):
    import destilacion_playstore.features.hunter_nash.domain.equilibrium as equilibrium
    import destilacion_playstore.features.hunter_nash.domain.hunter_nash as hunter_nash
    import destilacion_playstore.features.hunter_nash.domain.single_stage as single_stage
    from destilacion_playstore.features.hunter_nash.presentation.procedure import build_procedure

    def forbidden(*args, **kwargs):
        raise AssertionError("presentation must not rebuild or solve equilibrium")

    monkeypatch.setattr(equilibrium.TernaryEquilibriumModel, "__init__", forbidden)
    monkeypatch.setattr(single_stage, "solve_single_stage", forbidden)
    monkeypatch.setattr(hunter_nash, "solve_hunter_nash", forbidden)

    procedure = build_procedure(single_stage_result)
    chart = build_single_stage_chart_data(
        single_stage_result,
        DiagramOptions(show_experimental_points=True, show_tie_lines=True),
    )
    report = build_pdf_report(single_stage_result, procedure)

    assert "Curva de solubilidad experimental" in procedure
    assert chart.experimental_points
    assert report.chart_data.experimental_points


def test_pdf_includes_canonical_warning_for_extrapolated_hunter_nash_stage(
    hunter_nash_result,
):
    extrapolated_stage = replace(
        hunter_nash_result.stages[0],
        tie_line_origin=TieLineOrigin.EXTRAPOLATED,
    )
    result = replace(hunter_nash_result, stages=(extrapolated_stage,))
    report = build_pdf_report(result, build_pdf_procedure(result))

    expected_warning = "Una o más líneas de reparto del escalonamiento son extrapoladas."
    assert expected_warning in report.warnings
    assert expected_warning in _text(export_pdf(report))


def test_pdf_rejects_chart_data_for_a_different_mode(single_stage_result):
    chart = build_single_stage_chart_data(single_stage_result, DiagramOptions())
    with pytest.raises(ValueError, match="mode"):
        TernaryPdfReport("hunter_nash", single_stage_result, "procedure", chart)


def test_both_modes_write_temporary_pdf_artifacts_with_extractable_procedure(
    single_stage_result, hunter_nash_result
):
    from pathlib import Path
    import struct

    from destilacion_playstore.features.hunter_nash.presentation.chart_renderer import (
        render_ternary_chart,
    )

    artifacts = (
        build_pdf_report(single_stage_result, build_pdf_procedure(single_stage_result)),
        build_pdf_report(hunter_nash_result, build_pdf_procedure(hunter_nash_result)),
    )
    artifact_dir = Path(".tmp/pdfs")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    for report in artifacts:
        path = artifact_dir / f"{report.mode.value}.pdf"
        path.write_bytes(export_pdf(report))
        content = _text(path.read_bytes())
        assert path.read_bytes().startswith(b"%PDF-")
        assert "Sistema común" in content
        assert "Datos experimentales" in content
        assert "Capas de diagrama para el PDF" in content
        png_path = path.with_suffix(".png")
        png_path.write_bytes(
            render_ternary_chart(report.chart_data, report.chart_data.options, dpi=300)
        )
        png_data = png_path.read_bytes()
        assert png_data.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", png_data[16:24]) == (1620, 1620)

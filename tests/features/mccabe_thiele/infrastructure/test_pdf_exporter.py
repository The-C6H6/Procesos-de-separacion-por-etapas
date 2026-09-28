import pytest

from destilacion_playstore.features.mccabe_thiele.infrastructure import pdf_exporter
from destilacion_playstore.features.mccabe_thiele.infrastructure.pdf_exporter import export_pdf
from destilacion_playstore.features.mccabe_thiele.presentation.procedure import build_pdf_procedure


def test_pdf_is_vector_report_with_all_required_sections(mccabe_result) -> None:
    procedure = build_pdf_procedure(mccabe_result)

    payload = export_pdf(mccabe_result, procedure)

    assert payload.startswith(b"%PDF-")
    assert payload.count(b"/Type /Page") >= 5
    assert b"/Subtype /Image" not in payload
    assert all(
        heading in procedure
        for heading in (
            "Balance de materia",
            "Modelo de equilibrio",
            "Estado termico",
            "Reflujo minimo",
            "Escalonamiento",
        )
    )


def test_pdf_draws_complete_mccabe_and_txy_series(monkeypatch, mccabe_result) -> None:
    drawn: list[tuple[tuple[float, float], ...]] = []
    original = pdf_exporter._draw_series

    def capture(pdf, points, **kwargs):
        values = tuple(points)
        drawn.append(values)
        return original(pdf, values, **kwargs)

    monkeypatch.setattr(pdf_exporter, "_draw_series", capture)

    export_pdf(mccabe_result, build_pdf_procedure(mccabe_result))

    assert ((0.0, 0.0), (1.0, 1.0)) in drawn
    assert any(series[0][0] == pytest.approx(0.0) and series[-1][0] == pytest.approx(1.0) for series in drawn)
    assert len(drawn) >= 9


def test_pdf_omits_redundant_feed_line_color_caption(monkeypatch, mccabe_result) -> None:
    written_text: list[str] = []
    original = pdf_exporter.FPDF.cell

    def capture(pdf, *args, **kwargs):
        text = kwargs.get("text")
        if text is None and len(args) >= 3:
            text = args[2]
        if isinstance(text, str):
            written_text.append(text)
        return original(pdf, *args, **kwargs)

    monkeypatch.setattr(pdf_exporter.FPDF, "cell", capture)

    export_pdf(mccabe_result, build_pdf_procedure(mccabe_result))

    assert "Diagrama McCabe-Thiele" in written_text
    assert "Morado: LA (linea de alimentacion)" not in written_text


def test_pdf_writes_equilibrium_and_auditable_stage_rows(monkeypatch, mccabe_result) -> None:
    equilibrium_rows = []
    stage_rows = []
    original_equilibrium = pdf_exporter._write_equilibrium_table
    original_stages = pdf_exporter._write_stage_table

    def capture_equilibrium(pdf, result):
        equilibrium_rows.extend(result.equilibrium_points)
        return original_equilibrium(pdf, result)

    def capture_stages(pdf, result):
        stage_rows.extend(result.stages)
        return original_stages(pdf, result)

    monkeypatch.setattr(pdf_exporter, "_write_equilibrium_table", capture_equilibrium)
    monkeypatch.setattr(pdf_exporter, "_write_stage_table", capture_stages)

    export_pdf(mccabe_result, build_pdf_procedure(mccabe_result))

    assert equilibrium_rows == list(mccabe_result.equilibrium_points)
    assert stage_rows == list(mccabe_result.stages)


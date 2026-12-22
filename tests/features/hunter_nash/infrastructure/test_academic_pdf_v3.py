import pytest

from destilacion_playstore.features.hunter_nash.application.calculate_hunter_nash import (
    CalculateHunterNash,
)
from destilacion_playstore.features.hunter_nash.domain.models import (
    HunterNashInputs,
    SolventMode,
    TernaryComposition,
)
from destilacion_playstore.features.hunter_nash.infrastructure.pdf_exporter import (
    _AcademicPdf,
    _stage_operands,
    _plain,
    _table,
    build_pdf_report,
    export_pdf,
)
from destilacion_playstore.features.hunter_nash.infrastructure import pdf_exporter
from destilacion_playstore.features.hunter_nash.presentation.procedure import (
    build_pdf_procedure,
)
from destilacion_playstore.features.hunter_nash.presentation.state import (
    DiagramView,
)


@pytest.fixture(scope="module")
def direct_result():
    from ..conftest import (
        measured_part3_model,
        part3_academic_inputs,
    )

    model = measured_part3_model.__wrapped__(part3_academic_inputs.__wrapped__())
    inputs = HunterNashInputs(
        1000.0,
        TernaryComposition(0.45, 0.0, 0.55),
        SolventMode.DIRECT,
        350.0,
        TernaryComposition(0.0, 1.0, 0.0),
        0.10,
    )
    return CalculateHunterNash().execute(model, inputs)


def test_hunter_nash_report_uses_measured_result_and_stored_chart_projections(
    direct_result, monkeypatch
):
    result = direct_result

    def forbidden(*args, **kwargs):
        raise AssertionError("report presentation must use the stored result")

    monkeypatch.setattr(CalculateHunterNash, "execute", forbidden)
    procedure = build_pdf_procedure(result)
    report = build_pdf_report(result, procedure)

    assert report.chart_data.options.view is DiagramView.BALANCED
    assert report.chart_data.process_points
    assert report.chart_data.equilibrium_lines
    assert result.operating_solvent_kg_h == 350.0
    assert "350" in procedure
    assert "candidato de alimentación" in procedure.lower()
    assert "selector físico pendiente" in procedure.lower()
    assert "Smin efectivo" not in procedure
    assert "1.5 veces" not in procedure

    projected_views = []
    projected_data = []
    renderer_module = __import__(
        "destilacion_playstore.features.hunter_nash.presentation.chart_renderer",
        fromlist=["render_ternary_chart"],
    )
    original_renderer = renderer_module.render_ternary_chart

    def capture_view(data, options, **kwargs):
        projected_views.append(options.view)
        projected_data.append(data)
        return original_renderer(data, options, **kwargs)

    monkeypatch.setattr(renderer_module, "render_ternary_chart", capture_view)
    export_pdf(report)
    assert projected_views == [
        DiagramView.EQUILIBRIUM,
        DiagramView.FEED_CANDIDATE,
        DiagramView.CONSTRUCTION,
        DiagramView.BALANCED,
    ]
    for view, data in zip(projected_views, projected_data, strict=True):
        assert data.options.view is view
        coordinates = {
            point.coordinate
            for point in data.process_points
        }
        assert result.inputs.feed in coordinates
        assert result.inputs.solvent in coordinates
        assert data.title == ""
        assert data.experimental_points
        assert all(point.label is None for point in data.experimental_points)
        assert data.experimental_tie_lines
        if view is DiagramView.FEED_CANDIDATE:
            candidate = result.minimum_solvent.candidates[
                result.minimum_solvent.controlling_candidate_index
            ]
            assert candidate.mixture in coordinates
            assert candidate.extract in coordinates
            assert candidate.feed_tie_line is not None
            assert any(line.start == candidate.feed_tie_line.extract for line in data.equilibrium_lines)
        if view is DiagramView.CONSTRUCTION:
            assert result.design_construction.first_extract in coordinates
            assert result.design_construction.target_raffinate in coordinates
        if view is DiagramView.BALANCED:
            assert result.first_extract in coordinates
            assert result.achieved_raffinate in coordinates


def test_balance_audit_operands_follow_actual_stage_adjacency(direct_result):
    result = direct_result

    for index, stage in enumerate(result.stages):
        actual, r_flow, r_composition, e_flow, e_composition = _stage_operands(
            result, index
        )
        assert actual is stage
        if index == 0:
            assert r_flow == result.inputs.feed_flow_kg_h
            assert r_composition == result.inputs.feed
        else:
            previous = result.stages[index - 1]
            assert r_flow == previous.raffinate_flow_kg_h
            assert r_composition == previous.raffinate
        if index == len(result.stages) - 1:
            assert e_flow == result.operating_solvent_kg_h
            assert e_composition == result.inputs.solvent
        else:
            following = result.stages[index + 1]
            assert e_flow == following.extract_flow_kg_h
            assert e_composition == following.extract


def test_hunter_nash_pdf_has_bounded_sections_and_academic_balance_audit(direct_result):
    result = direct_result
    report = build_pdf_report(result, build_pdf_procedure(result))
    pdf = export_pdf(report)
    text = pdf.decode("latin-1", errors="ignore")

    assert pdf.startswith(b"%PDF-")
    assert text.count("/Type /Page") >= 5
    for heading in (
        "A. Datos de entrada",
        "Nodos medidos de solubilidad",
        "Pares originales de líneas de reparto",
        "Equilibrio",
        "Candidato de alimentación",
        "Solvente operativo",
        "Mezcla por balance ponderado",
        "Construcción objetivo",
        "Punto externo",
        "Cascada balanceada",
        "Auditoría de balances",
    ):
        assert heading in text
    assert "350.0000 kg/h" in text
    assert "Smin efectivo" not in text
    assert "RN alcanzado" in text
    assert "E1 objetivo" in text
    assert "P objetivo cartesiano" in text
    assert "Smin físico pendiente" in text
    assert "Capas de diagrama para el PDF" not in text
    assert f"{result.operating_point.x:.6f}" in text
    assert f"{result.operating_point.y:.6f}" in text

    for stage in result.stages:
        assert f"{stage.equilibrium_residual:.3e}" in text
        assert f"{stage.global_balance_residual_kg_h:.3e}" in text


def test_candidate_explanation_precedes_figure_without_text_image_overlap(
    direct_result, monkeypatch
):
    report = build_pdf_report(direct_result, build_pdf_procedure(direct_result))
    text_boxes = []
    image_boxes = []
    original_paragraph = pdf_exporter._paragraph
    original_image = _AcademicPdf.image

    def capture_paragraph(pdf, text, *, size=8.5):
        if "Flujo candidato" in str(text) or "Extremos de la l" in str(text) or "Mmin =" in str(text):
            pdf.set_font("Helvetica", size=size)
            block_height = pdf.multi_cell(
                0, 4.5, _plain(text), dry_run=True, output="HEIGHT"
            )
            text_boxes.append(
                (pdf.page, pdf.get_x(), pdf.get_y(), pdf.get_x() + pdf.epw, pdf.get_y() + float(block_height))
            )
        return original_paragraph(pdf, text, size=size)

    def capture_image(pdf, name, *args, **kwargs):
        image_boxes.append(
            (pdf.page, kwargs["x"], kwargs["y"], kwargs["x"] + kwargs["w"], kwargs["y"] + kwargs["h"])
        )
        return original_image(pdf, name, *args, **kwargs)

    monkeypatch.setattr(pdf_exporter, "_paragraph", capture_paragraph)
    monkeypatch.setattr(_AcademicPdf, "image", capture_image)
    export_pdf(report)

    assert text_boxes
    candidate_page = text_boxes[0][0]
    candidate_image = next(box for box in image_boxes if box[0] == candidate_page)
    for _, left, top, right, bottom in text_boxes:
        assert bottom <= candidate_image[2] or top >= candidate_image[4]


def test_hunter_nash_procedure_labels_candidate_and_keeps_residual_precision(direct_result):
    result = direct_result
    procedure = build_pdf_procedure(result)

    assert "candidato de alimentación" in procedure.lower()
    assert "selector físico pendiente" in procedure.lower()
    assert "S_{min}" not in procedure
    assert "RN objetivo" in procedure
    assert "RN alcanzado" in procedure
    assert "continuación lineal terminal" not in procedure.lower()
    assert "ramas PCHIP medidas" in procedure
    assert "notación científica" not in procedure.lower()
    for stage in result.stages:
        assert f"{stage.equilibrium_residual:.3e}" in procedure
        assert f"{stage.global_balance_residual_kg_h:.3e}" in procedure


def test_pdf_table_wraps_long_rows_and_repeats_headers_after_page_breaks():
    pdf = _AcademicPdf(format="A4")
    pdf.set_compression(False)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    long_value = "Measured composition and source provenance " * 18
    _table(
        pdf,
        ("Componente A/B/C", "Descripción y procedencia"),
        ((index, long_value) for index in range(45)),
        (38, 140),
    )
    payload = bytes(pdf.output())

    assert payload.count(b"/Type /Page") >= 4
    assert payload.count(b"Componente A/B/C") >= 4


def test_pdf_normalizes_unicode_minus_sign_for_helvetica():
    assert _plain("residual = entradas − salidas") == "residual = entradas - salidas"

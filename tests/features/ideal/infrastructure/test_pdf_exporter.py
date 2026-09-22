import pytest

from destilacion_playstore.features.ideal.infrastructure import pdf_exporter
from destilacion_playstore.features.ideal.infrastructure.pdf_exporter import export_pdf
from destilacion_playstore.features.ideal.presentation import procedure as procedure_module


def test_pdf_export_is_valid_and_contains_chart_pages(ideal_result) -> None:
    payload = export_pdf(
        ideal_result,
        procedure_module.build_pdf_procedure(ideal_result),
    )

    assert payload.startswith(b"%PDF-")
    assert payload.count(b"/Type /Page") >= 4


def test_pdf_procedure_is_plain_and_readable(ideal_result) -> None:
    procedure = procedure_module.build_pdf_procedure(ideal_result)

    assert "<br>" not in procedure
    assert "\\frac" not in procedure
    assert "$" not in procedure
    assert "Psat_A" in procedure
    assert "x_A = (P_total - Psat_B) / (Psat_A - Psat_B)" in procedure


def test_pdf_chart_mapping_keeps_full_domain_inside_plot() -> None:
    assert hasattr(pdf_exporter, "_map_chart_points")

    mapped = pdf_exporter._map_chart_points(
        ((0.0, 0.0), (0.5, 0.5), (1.0, 1.0)),
        x_min=0.0,
        x_max=1.0,
        y_min=0.0,
        y_max=1.0,
        left=30.0,
        top=50.0,
        width=150.0,
        height=180.0,
    )

    assert mapped[0] == pytest.approx((30.0, 230.0))
    assert mapped[1] == pytest.approx((105.0, 140.0))
    assert mapped[2] == pytest.approx((180.0, 50.0))

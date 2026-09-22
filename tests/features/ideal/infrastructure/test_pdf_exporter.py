import base64

import pytest

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.ideal.infrastructure import pdf_exporter
from destilacion_playstore.features.ideal.infrastructure.pdf_exporter import export_pdf
from destilacion_playstore.features.ideal.presentation import procedure as procedure_module
from destilacion_playstore.features.ideal.presentation.procedure import build_procedure


PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_pdf_export_is_valid_and_contains_chart_pages(ideal_result) -> None:
    payload = export_pdf(
        ideal_result,
        build_procedure(ideal_result),
        PNG_BYTES,
        PNG_BYTES,
    )

    assert payload.startswith(b"%PDF-")
    assert payload.count(b"/Type /Page") >= 2


@pytest.mark.parametrize("xy,txy", [(b"", PNG_BYTES), (PNG_BYTES, b"")])
def test_pdf_rejects_missing_chart_capture(ideal_result, xy, txy) -> None:
    with pytest.raises(ExportError, match="gráfica"):
        export_pdf(ideal_result, build_procedure(ideal_result), xy, txy)


def test_pdf_maps_corrupt_chart_capture_to_export_error(ideal_result) -> None:
    with pytest.raises(ExportError, match="PDF"):
        export_pdf(
            ideal_result,
            build_procedure(ideal_result),
            b"not-a-png",
            PNG_BYTES,
        )


def test_pdf_procedure_is_plain_and_readable(ideal_result) -> None:
    assert hasattr(procedure_module, "build_pdf_procedure")
    procedure = procedure_module.build_pdf_procedure(ideal_result)

    assert "<br>" not in procedure
    assert "\\frac" not in procedure
    assert "$" not in procedure
    assert "Psat_A" in procedure
    assert "x_A = (P_total - Psat_B) / (Psat_A - Psat_B)" in procedure


@pytest.mark.parametrize(
    ("pixel_width", "pixel_height", "expected"),
    [
        (1000, 750, (180.0, 135.0)),
        (800, 1200, (153.33333333333334, 230.0)),
    ],
)
def test_pdf_chart_size_always_fits_one_page(pixel_width, pixel_height, expected) -> None:
    assert hasattr(pdf_exporter, "_fit_image")
    width, height = pdf_exporter._fit_image(pixel_width, pixel_height)

    assert width == pytest.approx(expected[0])
    assert height == pytest.approx(expected[1])
    assert width <= 180
    assert height <= 230

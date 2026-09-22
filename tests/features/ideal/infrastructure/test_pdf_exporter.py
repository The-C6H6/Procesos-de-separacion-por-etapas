import base64

import pytest

from destilacion_playstore.core.exceptions import ExportError
from destilacion_playstore.features.ideal.infrastructure.pdf_exporter import export_pdf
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

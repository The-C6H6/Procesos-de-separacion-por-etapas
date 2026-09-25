from destilacion_playstore.features.nonideal.presentation.procedure import (
    build_pdf_procedure,
    build_procedure,
)


def test_markdown_procedure_contains_ordering_equations_and_endpoints(
    nonideal_result,
) -> None:
    text = build_procedure(nonideal_result)

    for fragment in (
        "Componente 1",
        "Componente A",
        "A_{12}",
        "A_{21}",
        "brentq",
        "intervalo numérico de búsqueda",
        "x_A=0",
        "x_A=1",
        "Residual",
    ):
        assert fragment in text
    assert "\x0c" not in text
    assert r"\frac{B}{T+C}" in text


def test_pdf_procedure_is_plain_and_readable(nonideal_result) -> None:
    text = build_pdf_procedure(nonideal_result)

    assert "PROCEDIMIENTO DE CALCULO" in text
    assert "<br>" not in text
    assert "\\frac" not in text
    assert "$" not in text
    assert "brentq" in text
    assert "intervalo numerico de busqueda" in text.lower()

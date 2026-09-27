from destilacion_playstore.features.mccabe_thiele.presentation.procedure import (
    build_operating_lines_markdown,
    build_pdf_procedure,
    build_procedure,
)


def test_procedure_contains_approved_steps_and_conventions(mccabe_result) -> None:
    procedure = build_procedure(mccabe_result)

    for heading in (
        "Balance de materia",
        "Modelo de equilibrio",
        "Temperaturas de burbuja y rocío",
        "Estado térmico",
        "Línea de alimentación",
        "Reflujo mínimo",
        "Líneas operativas",
        "Escalonamiento",
        "Convención de etapas",
    ):
        assert heading in procedure
    assert "NPT" in procedure and "NET - 1" in procedure
    assert "rehervidor" in procedure.lower()
    assert "Etapa 1" in procedure
    assert "Restricción controladora: **pinch de alimentación**" in procedure


def test_pdf_procedure_is_plain_readable_text(mccabe_result) -> None:
    procedure = build_pdf_procedure(mccabe_result)

    assert "Balance de materia" in procedure
    assert "\\frac" not in procedure
    assert "Restriccion controladora: pinch de alimentacion" in procedure


def test_operating_line_summary_contains_loze_loza_and_la_equations(mccabe_result) -> None:
    markdown = build_operating_lines_markdown(mccabe_result)

    assert "**LOZE:**\n\n$y =" in markdown
    assert "\n\n\n**LOZA:**\n\n$y =" in markdown
    assert "\n\n\n**LA:**\n\n$" in markdown
    assert "$y =" in markdown or "$x =" in markdown


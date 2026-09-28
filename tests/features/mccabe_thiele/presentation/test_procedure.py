from dataclasses import replace

import pytest

from destilacion_playstore.features.mccabe_thiele.domain.models import (
    MinimumRefluxConstraint,
    OperatingLine,
    RefluxMode,
    ThermalState,
)
from destilacion_playstore.features.mccabe_thiele.presentation.procedure import (
    build_operating_lines_markdown,
    build_pdf_procedure,
    build_procedure,
    format_thermal_state,
)


def test_procedure_contains_complete_steps_in_approved_order(mccabe_result) -> None:
    procedure = build_procedure(mccabe_result)

    headings = (
        "Modelo de equilibrio",
        "Balance de materia",
        "Temperaturas de burbuja y rocío",
        "Estado térmico y cálculo de q",
        "Línea de alimentación (LA)",
        "Reflujo mínimo, reflujo de operación y LOZE",
        "Línea operativa de agotamiento (LOZA)",
        "Flujos internos",
        "Escalonamiento McCabe–Thiele",
        "NET, NPT y condensador total",
    )
    positions = []
    for heading in headings:
        assert heading in procedure
        positions.append(procedure.index(heading))
    assert positions == sorted(positions)


def test_procedure_shows_equations_substitutions_and_stored_results(mccabe_result) -> None:
    procedure = build_procedure(mccabe_result)

    assert "D = 100.00000" in procedure
    assert "D = 50.000" in procedure
    assert "W = 100.00000 - 50.00000" in procedure
    assert "W = 50.000" in procedure
    assert "C_{p,f}" in procedure
    assert "146.60736" in procedure
    assert (
        "$$C_{p,f} = 146.60736\\;\\mathrm{kJ/(kmol\\cdot K)}$$"
        in procedure
    )
    assert "\\lambda_f" in procedure
    assert "31950.00000" in procedure
    assert "H_{v,f}" in procedure
    assert "h_f" in procedure
    assert "h_{l,f}" in procedure
    assert "q = 1.000000" in procedure
    assert "Estado térmico: **Líquido saturado**" in procedure
    assert "R_{min} = 0.869734" in procedure
    assert "R_{op} = 1.50000" in procedure
    assert "R_{op} = 1.304601" in procedure
    assert "m_{LOZE}" in procedure
    assert "b_{LOZE}" in procedure
    assert "m_{LOZA}" in procedure
    assert "b_{LOZA}" in procedure
    assert "L = 65.230" in procedure
    assert "V = 115.230" in procedure
    assert "$$\\bar{L} = 165.230\\;\\mathrm{kmol/h}$$" in procedure
    assert "$$\\bar{V} = 115.230\\;\\mathrm{kmol/h}$$" in procedure


def test_procedure_uses_vertical_feed_line_and_real_minimum_constraint(mccabe_result) -> None:
    procedure = build_procedure(mccabe_result)

    assert "La alimentación es líquido saturado; LA es vertical." in procedure
    assert "x = z_F" in procedure
    assert "x = 0.50000" in procedure
    assert "Restricción controladora: **Pinch de alimentación**" in procedure
    assert "x_{pinch} = 0.50000" in procedure
    assert "y_{pinch} = 0.71393" in procedure


def test_flow_controlled_minimum_does_not_invent_a_pinch(mccabe_result) -> None:
    minimum = replace(
        mccabe_result.minimum_reflux,
        controlling_constraint=(
            MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW
        ),
    )

    procedure = build_procedure(replace(mccabe_result, minimum_reflux=minimum))

    assert "Límite de flujo líquido de rectificación" in procedure
    assert "La cota se obtiene de la condición física L > 0." in procedure
    assert "L = R_{min}D > 0" in procedure
    assert "R_{min} > 0" in procedure
    assert "x_{pinch}" not in procedure


def test_procedure_lists_every_stage_without_internal_section_names(mccabe_result) -> None:
    procedure = build_procedure(mccabe_result)

    assert procedure.count("### Etapa ") == 10
    assert "### Etapa 10" in procedure
    assert "x_{equilibrio} = 0.77854" in procedure
    assert "y_{equilibrio} = 0.90000" in procedure
    assert "**Plato de alimentación**" in procedure
    assert "feed_transition" not in procedure
    assert "rectification" not in procedure
    assert "stripping" not in procedure
    assert "NET = 10" in procedure
    assert "NPT = 10 - 1" in procedure
    assert "NPT = 9" in procedure
    assert "Plato de alimentación = 4" in procedure


def test_procedure_math_lines_have_only_one_delimited_expression(mccabe_result) -> None:
    procedure = build_procedure(mccabe_result)

    for line in procedure.splitlines():
        delimiter_count = line.count("$")
        assert delimiter_count in {0, 2, 4}
        if delimiter_count == 4:
            assert line.startswith("$$")
            assert line.endswith("$$")
            assert "$" not in line[2:-2]


@pytest.mark.parametrize(
    ("state", "label"),
    [
        (ThermalState.SUBCOOLED_LIQUID, "Líquido subenfriado"),
        (ThermalState.SATURATED_LIQUID, "Líquido saturado"),
        (ThermalState.TWO_PHASE, "Mezcla líquido-vapor"),
        (ThermalState.SATURATED_VAPOR, "Vapor saturado"),
        (ThermalState.SUPERHEATED_VAPOR, "Vapor sobrecalentado"),
    ],
)
def test_thermal_states_are_presented_in_academic_spanish(state, label) -> None:
    assert format_thermal_state(state) == label


def test_regular_feed_line_shows_slope_intercept_development(mccabe_result) -> None:
    feed_condition = replace(mccabe_result.feed_condition, q=0.5)
    operating_lines = replace(
        mccabe_result.operating_lines,
        feed_line=OperatingLine("q-line", -1.0, 1.0),
    )

    procedure = build_procedure(
        replace(
            mccabe_result,
            feed_condition=feed_condition,
            operating_lines=operating_lines,
        )
    )

    assert "m_{LA} = \\frac{q}{q-1}" in procedure
    assert "m_{LA} = -1.00000" in procedure
    assert "b_{LA} = -\\frac{z_F}{q-1}" in procedure
    assert "b_{LA} = 1.00000" in procedure


def test_direct_reflux_is_identified_without_multiple_formula(mccabe_result) -> None:
    inputs = replace(
        mccabe_result.inputs,
        reflux_mode=RefluxMode.DIRECT,
        reflux_value=mccabe_result.operating_reflux.r_operating,
    )

    procedure = build_procedure(replace(mccabe_result, inputs=inputs))

    assert "Se introdujo directamente el reflujo de operación." in procedure
    assert "R_{op} = 1.304601" in procedure
    assert "R_{op} = 1.50000" not in procedure


def test_pdf_procedure_is_plain_readable_text(mccabe_result) -> None:
    procedure = build_pdf_procedure(mccabe_result)

    assert "Balance de materia" in procedure
    assert "\\frac" not in procedure
    assert "Restriccion controladora: pinch de alimentacion" in procedure
    assert "Estado=Liquido saturado" in procedure
    assert "saturated_liquid" not in procedure


def test_operating_line_summary_contains_loze_loza_and_la_equations(mccabe_result) -> None:
    markdown = build_operating_lines_markdown(mccabe_result)

    assert "**LOZE:**\n\n$y =" in markdown
    assert "\n\n\n**LOZA:**\n\n$y =" in markdown
    assert "\n\n\n**LA:**\n\n$" in markdown
    assert "$y =" in markdown or "$x =" in markdown


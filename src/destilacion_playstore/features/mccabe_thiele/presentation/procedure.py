from destilacion_playstore.features.mccabe_thiele.domain.models import (
    McCabeThieleResult,
    MinimumRefluxConstraint,
)


STAGE_SECTION_LABELS = {
    "rectification": "Rectificación",
    "feed_transition": "Transición de alimentación",
    "stripping": "Agotamiento",
}

MINIMUM_REFLUX_CONSTRAINT_LABELS = {
    MinimumRefluxConstraint.FEED_PINCH: "pinch de alimentación",
    MinimumRefluxConstraint.RECTIFYING_TANGENCY: "tangencia de rectificación",
    MinimumRefluxConstraint.STRIPPING_TANGENCY: "tangencia de agotamiento",
    MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW: (
        "flujo líquido de rectificación"
    ),
    MinimumRefluxConstraint.INTERNAL_RECTIFYING_VAPOR_FLOW: (
        "flujo de vapor de rectificación"
    ),
    MinimumRefluxConstraint.INTERNAL_STRIPPING_LIQUID_FLOW: (
        "flujo líquido de agotamiento"
    ),
    MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW: (
        "flujo de vapor de agotamiento"
    ),
    MinimumRefluxConstraint.GLOBAL_OPERATING_GEOMETRY: (
        "factibilidad geométrica global"
    ),
}


def format_stage_section(section: str) -> str:
    return STAGE_SECTION_LABELS.get(section, section)


def format_minimum_reflux_constraint(
    constraint: MinimumRefluxConstraint,
) -> str:
    return MINIMUM_REFLUX_CONSTRAINT_LABELS[constraint]


def _line_equation(
    name: str,
    slope: float | None,
    intercept: float | None,
    vertical_x: float | None = None,
) -> str:
    if vertical_x is not None:
        return f"**{name}:**\n\n$x = {vertical_x:.5f}$"
    sign = "+" if intercept is not None and intercept >= 0 else "-"
    return (
        f"**{name}:**\n\n"
        f"$y = {slope:.5f}x {sign} {abs(intercept or 0.0):.5f}$"
    )


def build_operating_line_markdowns(result: McCabeThieleResult) -> tuple[str, str, str]:
    lines = result.operating_lines
    return (
        _line_equation("LOZE", lines.rectifying.slope, lines.rectifying.intercept),
        _line_equation("LOZA", lines.stripping.slope, lines.stripping.intercept),
        _line_equation(
            "LA",
            lines.feed_line.slope,
            lines.feed_line.intercept,
            lines.feed_line.vertical_x,
        ),
    )


def build_operating_lines_markdown(result: McCabeThieleResult) -> str:
    return "\n\n\n".join(build_operating_line_markdowns(result))


def build_procedure(result: McCabeThieleResult) -> str:
    first = result.stages[0]
    controlling_constraint = format_minimum_reflux_constraint(
        result.minimum_reflux.controlling_constraint
    )
    return f"""## Modelo de equilibrio

Modelo: **{result.inputs.equilibrium_kind.value}**. A = {result.component_a.name_es}; B = {result.component_b.name_es}.

## Balance de materia

$$D=F\\frac{{z_F-x_W}}{{x_D-x_W}}={result.distillate_flow_kmol_h:.5f}\\;\\text{{kmol/h}}$$

$$W=F-D={result.bottoms_flow_kmol_h:.5f}\\;\\text{{kmol/h}}$$

## Temperaturas de burbuja y rocío

$T_b={result.feed_condition.bubble_temperature_c:.5f}^\\circ C$; $T_r={result.feed_condition.dew_temperature_c:.5f}^\\circ C$.

## Estado térmico

Estado: **{result.feed_condition.thermal_state.value}**; $q={result.feed_condition.q:.6f}$.

## Línea de alimentación

Se construye con la composición $z_F={result.inputs.feed_z_a:.5f}$ y el valor de $q$.

## Reflujo mínimo

$R_{{min}}={result.minimum_reflux.r_min_effective:.6f}$; $R_{{op}}={result.operating_reflux.r_operating:.6f}$.

Restricción controladora: **{controlling_constraint}**.

## Líneas operativas

LOZE y LOZA se intersectan en $({result.operating_lines.intersection_x:.6f}, {result.operating_lines.intersection_y:.6f})$.

## Escalonamiento

Etapa 1: $({first.start_x:.6f},{first.start_y:.6f}) \\rightarrow ({first.equilibrium_x:.6f},{first.equilibrium_y:.6f})$.

## Convención de etapas

NET = {result.net}. El rehervidor cuenta como etapa de equilibrio, pero no como plato físico. Por ello, **NPT = NET - 1 = {result.npt}**. Plato de alimentación: {result.feed_stage}.
"""


def build_pdf_procedure(result: McCabeThieleResult) -> str:
    controlling_constraint = format_minimum_reflux_constraint(
        result.minimum_reflux.controlling_constraint
    ).translate(str.maketrans("áéíóú", "aeiou"))
    return "\n".join(
        (
            "Balance de materia",
            f"D = {result.distillate_flow_kmol_h:.5f} kmol/h; W = {result.bottoms_flow_kmol_h:.5f} kmol/h.",
            "Modelo de equilibrio",
            f"{result.inputs.equilibrium_kind.value}: A={result.component_a.name_es}, B={result.component_b.name_es}.",
            "Temperaturas de burbuja y rocío",
            f"Tb={result.feed_condition.bubble_temperature_c:.5f} C; Tr={result.feed_condition.dew_temperature_c:.5f} C.",
            "Estado termico y linea de alimentacion",
            f"Estado={result.feed_condition.thermal_state.value}; q={result.feed_condition.q:.6f}.",
            "Reflujo minimo y lineas operativas",
            f"Rmin={result.minimum_reflux.r_min_effective:.6f}; Rop={result.operating_reflux.r_operating:.6f}.",
            f"Restriccion controladora: {controlling_constraint}.",
            "Escalonamiento y convencion de etapas",
            f"NET={result.net}; NPT=NET - 1={result.npt}; plato de alimentacion={result.feed_stage}; el rehervidor no es un plato fisico.",
        )
    )


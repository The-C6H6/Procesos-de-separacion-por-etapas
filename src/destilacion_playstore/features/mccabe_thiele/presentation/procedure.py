from destilacion_playstore.features.mccabe_thiele.domain.models import McCabeThieleResult


def build_procedure(result: McCabeThieleResult) -> str:
    first = result.stages[0]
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

$R_{{min}}={result.reflux.r_min:.6f}$; $R_{{op}}={result.reflux.r_operating:.6f}$.

## Líneas operativas

LOZE y LOZA se intersectan en $({result.operating_lines.intersection_x:.6f}, {result.operating_lines.intersection_y:.6f})$.

## Escalonamiento

Etapa 1: $({first.start_x:.6f},{first.start_y:.6f}) \\rightarrow ({first.equilibrium_x:.6f},{first.equilibrium_y:.6f})$.

## Convención de etapas

NET = {result.net}. El rehervidor cuenta como etapa de equilibrio, pero no como plato físico. Por ello, **NPT = NET - 1 = {result.npt}**. Plato de alimentación: {result.feed_stage}.
"""


def build_pdf_procedure(result: McCabeThieleResult) -> str:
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
            f"Rmin={result.reflux.r_min:.6f}; Rop={result.reflux.r_operating:.6f}.",
            "Escalonamiento y convencion de etapas",
            f"NET={result.net}; NPT=NET - 1={result.npt}; plato de alimentacion={result.feed_stage}; el rehervidor no es un plato fisico.",
        )
    )


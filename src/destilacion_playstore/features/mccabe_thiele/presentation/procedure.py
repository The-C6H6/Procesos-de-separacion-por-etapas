from destilacion_playstore.features.mccabe_thiele.domain.models import (
    EquilibriumKind,
    McCabeThieleResult,
    MinimumRefluxCandidateKind,
    MinimumRefluxCandidateStatus,
    MinimumRefluxConstraint,
    RefluxMode,
    ThermalState,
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
        "límite de flujo líquido de rectificación"
    ),
    MinimumRefluxConstraint.INTERNAL_RECTIFYING_VAPOR_FLOW: (
        "límite de flujo de vapor de rectificación"
    ),
    MinimumRefluxConstraint.INTERNAL_STRIPPING_LIQUID_FLOW: (
        "límite de flujo líquido de agotamiento"
    ),
    MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW: (
        "límite de flujo de vapor de agotamiento"
    ),
    MinimumRefluxConstraint.GLOBAL_OPERATING_GEOMETRY: (
        "factibilidad geométrica global"
    ),
}

EQUILIBRIUM_LABELS = {
    EquilibriumKind.IDEAL: "Ideal",
    EquilibriumKind.NONIDEAL: "No ideal",
}

THERMAL_STATE_LABELS = {
    ThermalState.SUBCOOLED_LIQUID: "Líquido subenfriado",
    ThermalState.SATURATED_LIQUID: "Líquido saturado",
    ThermalState.TWO_PHASE: "Mezcla líquido-vapor",
    ThermalState.SATURATED_VAPOR: "Vapor saturado",
    ThermalState.SUPERHEATED_VAPOR: "Vapor sobrecalentado",
}

GEOMETRIC_CONSTRAINT_KINDS = {
    MinimumRefluxConstraint.FEED_PINCH: MinimumRefluxCandidateKind.FEED_PINCH,
    MinimumRefluxConstraint.RECTIFYING_TANGENCY: (
        MinimumRefluxCandidateKind.RECTIFYING_TANGENCY
    ),
    MinimumRefluxConstraint.STRIPPING_TANGENCY: (
        MinimumRefluxCandidateKind.STRIPPING_TANGENCY
    ),
}

FLOW_CONSTRAINTS = {
    MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW,
    MinimumRefluxConstraint.INTERNAL_RECTIFYING_VAPOR_FLOW,
    MinimumRefluxConstraint.INTERNAL_STRIPPING_LIQUID_FLOW,
    MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW,
}


def format_stage_section(section: str) -> str:
    return STAGE_SECTION_LABELS.get(section, section)


def format_minimum_reflux_constraint(
    constraint: MinimumRefluxConstraint,
) -> str:
    return MINIMUM_REFLUX_CONSTRAINT_LABELS[constraint]


def format_thermal_state(state: ThermalState) -> str:
    return THERMAL_STATE_LABELS[state]


def _math(expression: str) -> str:
    if "=" in expression:
        left, right = expression.split("=", 1)
        expression = f"{left.rstrip()} = {right.lstrip()}"
    return f"$${expression}$$"


def _result(symbol: str, value: float, unit: str = "", precision: int = 5) -> str:
    math_symbol = {
        "λ_f": r"\lambda_f",
        "L̄": r"\bar{L}",
        "V̄": r"\bar{V}",
    }.get(symbol, symbol)
    math_unit = {
        "kJ/(kmol·K)": r"\;\mathrm{kJ/(kmol\cdot K)}",
        "kJ/kmol": r"\;\mathrm{kJ/kmol}",
        "kmol/h": r"\;\mathrm{kmol/h}",
        "°C": r"\;{}^\circ\mathrm{C}",
    }.get(unit, "")
    return _math(f"{math_symbol}={value:.{precision}f}{math_unit}")


def _flow_constraint_development(result: McCabeThieleResult) -> tuple[str, ...]:
    constraint = result.minimum_reflux.controlling_constraint
    limits = result.minimum_reflux.flow_limits
    inputs = result.inputs
    d_flow = result.distillate_flow_kmol_h
    q = result.feed_condition.q
    if constraint is MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW:
        return (
            _math(r"L = R_{min}D > 0"),
            _math(r"R_{min} > 0"),
            _result("R_{min,flujo}", limits.r_liquid_rectifying),
        )
    if constraint is MinimumRefluxConstraint.INTERNAL_RECTIFYING_VAPOR_FLOW:
        return (
            _math(r"V = (R_{min}+1)D > 0"),
            _math(r"R_{min} > -1"),
            _result("R_{min,flujo}", limits.r_vapor_rectifying),
        )
    if constraint is MinimumRefluxConstraint.INTERNAL_STRIPPING_LIQUID_FLOW:
        return (
            _math(r"\bar{L} = R_{min}D+qF > 0"),
            _math(r"R_{min} > -\frac{qF}{D}"),
            _math(
                f"R_{{min,flujo}}=-\\frac{{{q:.6f}"
                f"({inputs.feed_flow_kmol_h:.5f})}}{{{d_flow:.5f}}}"
            ),
            _result("R_{min,flujo}", limits.r_liquid_stripping),
        )
    return (
        _math(r"\bar{V} = (R_{min}+1)D-(1-q)F > 0"),
        _math(r"R_{min} > \frac{(1-q)F}{D}-1"),
        _math(
            f"R_{{min,flujo}}=\\frac{{(1-{q:.6f})"
            f"({inputs.feed_flow_kmol_h:.5f})}}{{{d_flow:.5f}}}-1"
        ),
        _result("R_{min,flujo}", limits.r_vapor_stripping),
    )


def _thermal_development(result: McCabeThieleResult) -> str:
    inputs = result.inputs
    feed = result.feed_condition
    audit = feed.audit
    props_a = result.thermophysical_a
    props_b = result.thermophysical_b
    z_a = inputs.feed_z_a
    z_b = 1.0 - z_a
    parts = [
        "### Capacidad calorífica de la alimentación",
        _math(r"C_{p,f}=z_F C_{p,L,A}+(1-z_F)C_{p,L,B}"),
        _math(
            f"C_{{p,f}}={z_a:.5f}({props_a.cp_liquid_kj_kmol_k:.5f})"
            f"+{z_b:.5f}({props_b.cp_liquid_kj_kmol_k:.5f})"
        ),
        _result(
            "C_{p,f}",
            audit.cp_liquid_feed_kj_kmol_k,
            "kJ/(kmol·K)",
        ),
        "### Calor latente de la alimentación",
        _math(r"\lambda_f=z_F\lambda_A+(1-z_F)\lambda_B"),
        _math(
            f"\\lambda_f={z_a:.5f}({props_a.delta_h_vap_kj_kmol:.5f})"
            f"+{z_b:.5f}({props_b.delta_h_vap_kj_kmol:.5f})"
        ),
        _result("λ_f", audit.latent_heat_feed_kj_kmol, "kJ/kmol"),
        "### Entalpía del vapor de referencia",
        _math(r"H_{v,f}=C_{p,V,f}T_{rocío}+\lambda_f"),
        _math(
            f"H_{{v,f}}={audit.cp_vapor_feed_kj_kmol_k:.5f}"
            f"({feed.dew_temperature_c:.5f})+{audit.latent_heat_feed_kj_kmol:.5f}"
        ),
        _result("H_{v,f}", feed.hvf_kj_kmol, "kJ/kmol"),
        "### Entalpía real de la alimentación",
    ]
    if feed.thermal_state is ThermalState.SUBCOOLED_LIQUID:
        parts.extend(
            (
                _math(r"h_f=C_{p,f}T_F"),
                _math(
                    f"h_f={audit.cp_liquid_feed_kj_kmol_k:.5f}"
                    f"({inputs.feed_temperature_c:.5f})"
                ),
            )
        )
    elif feed.thermal_state is ThermalState.SATURATED_LIQUID:
        parts.extend((_math(r"h_f=h_{l,f}"), _math(f"h_f={feed.hlf_kj_kmol:.5f}")))
    elif feed.thermal_state is ThermalState.TWO_PHASE:
        flash = feed.flash
        parts.extend(
            (
                _math(r"h_L=C_{p,L}T_F"),
                _math(
                    f"h_L={audit.flash_cp_liquid_kj_kmol_k:.5f}"
                    f"({inputs.feed_temperature_c:.5f})"
                ),
                _result("h_L", audit.flash_liquid_enthalpy_kj_kmol, "kJ/kmol"),
                _math(r"h_V=C_{p,V}T_F+\lambda_V"),
                _math(
                    f"h_V={audit.flash_cp_vapor_kj_kmol_k:.5f}"
                    f"({inputs.feed_temperature_c:.5f})"
                    f"+{audit.flash_latent_heat_kj_kmol:.5f}"
                ),
                _result("h_V", audit.flash_vapor_enthalpy_kj_kmol, "kJ/kmol"),
                _math(r"h_f=(1-\beta)h_L+\beta h_V"),
                _math(
                    f"h_f=(1-{flash.vapor_fraction:.5f})"
                    f"({audit.flash_liquid_enthalpy_kj_kmol:.5f})"
                    f"+{flash.vapor_fraction:.5f}"
                    f"({audit.flash_vapor_enthalpy_kj_kmol:.5f})"
                ),
            )
        )
    elif feed.thermal_state is ThermalState.SATURATED_VAPOR:
        parts.extend((_math(r"h_f=H_{v,f}"), _math(f"h_f={feed.hvf_kj_kmol:.5f}")))
    else:
        parts.extend(
            (
                _math(r"h_f=H_{v,f}+C_{p,V,f}(T_F-T_{rocío})"),
                _math(
                    f"h_f={feed.hvf_kj_kmol:.5f}"
                    f"+{audit.cp_vapor_feed_kj_kmol_k:.5f}"
                    f"({inputs.feed_temperature_c:.5f}-{feed.dew_temperature_c:.5f})"
                ),
            )
        )
    parts.extend(
        (
            _result("h_f", feed.hf_kj_kmol, "kJ/kmol"),
            "### Entalpía del líquido de referencia",
            _math(r"h_{l,f}=C_{p,f}T_{burbuja}"),
            _math(
                f"h_{{l,f}}={audit.cp_liquid_feed_kj_kmol_k:.5f}"
                f"({feed.bubble_temperature_c:.5f})"
            ),
            _result("h_{l,f}", feed.hlf_kj_kmol, "kJ/kmol"),
            "### Calidad térmica",
            _math(r"q=\frac{H_{v,f}-h_f}{H_{v,f}-h_{l,f}}"),
            _math(
                f"q=\\frac{{{feed.hvf_kj_kmol:.5f}-{feed.hf_kj_kmol:.5f}}}"
                f"{{{feed.hvf_kj_kmol:.5f}-{feed.hlf_kj_kmol:.5f}}}"
            ),
            _result("q", feed.q, precision=6),
            f"Estado térmico: **{format_thermal_state(feed.thermal_state)}**",
        )
    )
    return "\n\n".join(parts)


def _feed_line_development(result: McCabeThieleResult) -> str:
    line = result.operating_lines.feed_line
    q = result.feed_condition.q
    z_f = result.inputs.feed_z_a
    if line.vertical_x is not None:
        return "\n\n".join(
            (
                "La alimentación es líquido saturado; LA es vertical.",
                _math(r"x=z_F"),
                _math(f"x={line.vertical_x:.5f}"),
            )
        )
    sign = "+" if line.intercept >= 0.0 else "-"
    return "\n\n".join(
        (
            _math(r"m_{LA}=\frac{q}{q-1}"),
            _math(f"m_{{LA}}=\\frac{{{q:.6f}}}{{{q:.6f}-1}}"),
            _result("m_{LA}", line.slope),
            _math(r"b_{LA}=-\frac{z_F}{q-1}"),
            _math(f"b_{{LA}}=-\\frac{{{z_f:.5f}}}{{{q:.6f}-1}}"),
            _result("b_{LA}", line.intercept),
            "Ecuación de LA:",
            _math(r"y=m_{LA}x+b_{LA}"),
            _math(
                f"y={line.slope:.5f}x {sign} {abs(line.intercept):.5f}"
            ),
        )
    )


def _minimum_reflux_development(result: McCabeThieleResult) -> str:
    minimum = result.minimum_reflux
    constraint = minimum.controlling_constraint
    parts = [
        f"Restricción controladora: **{format_minimum_reflux_constraint(constraint).capitalize()}**",
    ]
    candidate_kind = GEOMETRIC_CONSTRAINT_KINDS.get(constraint)
    if candidate_kind is not None:
        candidates = tuple(
            candidate
            for candidate in minimum.candidates
            if candidate.kind is candidate_kind
            and candidate.status is MinimumRefluxCandidateStatus.APPLICABLE
        )
        if candidates:
            candidate = max(candidates, key=lambda item: item.r_value)
            point_name = "pinch" if constraint is MinimumRefluxConstraint.FEED_PINCH else "tangencia"
            parts.extend(
                (
                    f"Punto controlador de {point_name}:",
                    _math(f"x_{{{point_name}}}={candidate.x:.5f}"),
                    _math(f"y_{{{point_name}}}={candidate.y:.5f}"),
                )
            )
    elif constraint in FLOW_CONSTRAINTS:
        parts.append(
            "La cota se obtiene de la condición física "
            + {
                MinimumRefluxConstraint.INTERNAL_RECTIFYING_LIQUID_FLOW: "L > 0.",
                MinimumRefluxConstraint.INTERNAL_RECTIFYING_VAPOR_FLOW: "V > 0.",
                MinimumRefluxConstraint.INTERNAL_STRIPPING_LIQUID_FLOW: "L̄ > 0.",
                MinimumRefluxConstraint.INTERNAL_STRIPPING_VAPOR_FLOW: "V̄ > 0.",
            }[constraint]
        )
        parts.extend(_flow_constraint_development(result))
    else:
        parts.append(
            "La frontera se determinó mediante la factibilidad geométrica global "
            "de las líneas operativas."
        )
    parts.extend(
        (
            "Con el Rmin controlador se representa la recta mínima:",
            _math(r"b_{Rmin}=\frac{x_D}{R_{min}+1}"),
            _math(
                f"b_{{Rmin}}=\\frac{{{result.inputs.distillate_x_a:.5f}}}"
                f"{{{minimum.r_min_effective:.6f}+1}}"
            ),
            _result("b_{Rmin}", minimum.minimum_line.intercept),
            _math(r"R_{min}=\frac{x_D}{b_{Rmin}}-1"),
            _math(
                f"R_{{min}}=\\frac{{{result.inputs.distillate_x_a:.5f}}}"
                f"{{{minimum.minimum_line.intercept:.5f}}}-1"
            ),
            _result("R_{min}", minimum.r_min_effective, precision=6),
            "### Reflujo de operación",
        )
    )
    if result.inputs.reflux_mode is RefluxMode.MULTIPLE:
        parts.extend(
            (
                _math(r"R_{op}=\text{factor}\cdot R_{min}"),
                _math(
                    f"R_{{op}}={result.inputs.reflux_value:.5f}"
                    f"\\cdot {minimum.r_min_effective:.6f}"
                ),
            )
        )
    else:
        parts.append("Se introdujo directamente el reflujo de operación.")
    parts.append(_result("R_{op}", result.operating_reflux.r_operating, precision=6))
    line = result.operating_lines.rectifying
    sign = "+" if line.intercept >= 0.0 else "-"
    parts.extend(
        (
            "### Línea operativa de rectificación (LOZE)",
            _math(r"m_{LOZE}=\frac{R_{op}}{R_{op}+1}"),
            _math(
                f"m_{{LOZE}}=\\frac{{{result.operating_reflux.r_operating:.6f}}}"
                f"{{{result.operating_reflux.r_operating:.6f}+1}}"
            ),
            _result("m_{LOZE}", line.slope),
            _math(r"b_{LOZE}=\frac{x_D}{R_{op}+1}"),
            _math(
                f"b_{{LOZE}}=\\frac{{{result.inputs.distillate_x_a:.5f}}}"
                f"{{{result.operating_reflux.r_operating:.6f}+1}}"
            ),
            _result("b_{LOZE}", line.intercept),
            "Ecuación de LOZE:",
            _math(r"y=m_{LOZE}x+b_{LOZE}"),
            _math(f"y={line.slope:.5f}x {sign} {abs(line.intercept):.5f}"),
        )
    )
    return "\n\n".join(parts)


def _stripping_line_development(result: McCabeThieleResult) -> str:
    lines = result.operating_lines
    x_w = result.inputs.bottoms_x_a
    line = lines.stripping
    sign = "+" if line.intercept >= 0.0 else "-"
    return "\n\n".join(
        (
            "LOZA pasa por la intersección LA–LOZE y por el punto de fondos.",
            "Intersección LA–LOZE:",
            _math(f"x_i={lines.intersection_x:.5f}"),
            _math(f"y_i={lines.intersection_y:.5f}"),
            _math(r"m_{LOZA}=\frac{y_i-x_W}{x_i-x_W}"),
            _math(
                f"m_{{LOZA}}=\\frac{{{lines.intersection_y:.5f}-{x_w:.5f}}}"
                f"{{{lines.intersection_x:.5f}-{x_w:.5f}}}"
            ),
            _result("m_{LOZA}", line.slope),
            _math(r"b_{LOZA}=x_W-m_{LOZA}x_W"),
            _math(f"b_{{LOZA}}={x_w:.5f}-{line.slope:.5f}({x_w:.5f})"),
            _result("b_{LOZA}", line.intercept),
            "Ecuación de LOZA:",
            _math(r"y=m_{LOZA}x+b_{LOZA}"),
            _math(f"y={line.slope:.5f}x {sign} {abs(line.intercept):.5f}"),
        )
    )


def _internal_flows_development(result: McCabeThieleResult) -> str:
    inputs = result.inputs
    flows = result.internal_flows_at_operating_reflux
    r_op = result.operating_reflux.r_operating
    d_flow = result.distillate_flow_kmol_h
    return "\n\n".join(
        (
            "### Rectificación",
            _math(r"L=R_{op}D"),
            _math(f"L={r_op:.6f}({d_flow:.5f})"),
            _result("L", flows.liquid_rectifying_kmol_h, "kmol/h", 3),
            _math(r"V=(R_{op}+1)D"),
            _math(f"V=({r_op:.6f}+1)({d_flow:.5f})"),
            _result("V", flows.vapor_rectifying_kmol_h, "kmol/h", 3),
            "### Agotamiento",
            _math(r"\bar{L}=L+qF"),
            _math(
                f"\\bar{{L}}={flows.liquid_rectifying_kmol_h:.5f}"
                f"+{result.feed_condition.q:.6f}({inputs.feed_flow_kmol_h:.5f})"
            ),
            _result("L̄", flows.liquid_stripping_kmol_h, "kmol/h", 3),
            _math(r"\bar{V}=V-(1-q)F"),
            _math(
                f"\\bar{{V}}={flows.vapor_rectifying_kmol_h:.5f}"
                f"-(1-{result.feed_condition.q:.6f})({inputs.feed_flow_kmol_h:.5f})"
            ),
            _result("V̄", flows.vapor_stripping_kmol_h, "kmol/h", 3),
        )
    )


def _stages_development(result: McCabeThieleResult) -> str:
    parts = []
    for stage in result.stages:
        parts.extend(
            (
                f"### Etapa {stage.stage_number}",
                _math(f"x_{{equilibrio}}={stage.equilibrium_x:.5f}"),
                _math(f"y_{{equilibrio}}={stage.equilibrium_y:.5f}"),
            )
        )
        if stage.is_feed_stage:
            parts.append("**Plato de alimentación**")
        if stage.is_reboiler:
            parts.append("**Rehervidor: etapa de equilibrio, no plato físico.**")
    return "\n\n".join(parts)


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
    inputs = result.inputs
    feed = result.feed_condition
    return "\n\n".join(
        (
            "## Modelo de equilibrio",
            f"Modelo: **{EQUILIBRIUM_LABELS[inputs.equilibrium_kind]}**",
            f"Componente A: **{result.component_a.name_es.capitalize()}**",
            f"Componente B: **{result.component_b.name_es.capitalize()}**",
            f"P = {inputs.pressure_kpa:.3f} kPa",
            "## Balance de materia",
            _math(r"D=F\frac{z_F-x_W}{x_D-x_W}"),
            _math(
                f"D={inputs.feed_flow_kmol_h:.5f}"
                f"\\frac{{{inputs.feed_z_a:.5f}-{inputs.bottoms_x_a:.5f}}}"
                f"{{{inputs.distillate_x_a:.5f}-{inputs.bottoms_x_a:.5f}}}"
            ),
            _result("D", result.distillate_flow_kmol_h, "kmol/h", 3),
            _math(r"W = F - D"),
            _math(
                f"W={inputs.feed_flow_kmol_h:.5f}"
                f" - {result.distillate_flow_kmol_h:.5f}"
            ),
            _result("W", result.bottoms_flow_kmol_h, "kmol/h", 3),
            "## Temperaturas de burbuja y rocío",
            "Las temperaturas de burbuja y rocío pueden visualizarse en la gráfica T-x-y.",
            _result("Tburbuja", feed.bubble_temperature_c, "°C", 3),
            _result("Trocío", feed.dew_temperature_c, "°C", 3),
            "## Estado térmico y cálculo de q",
            _thermal_development(result),
            "## Línea de alimentación (LA)",
            _feed_line_development(result),
            "## Reflujo mínimo, reflujo de operación y LOZE",
            _minimum_reflux_development(result),
            "## Línea operativa de agotamiento (LOZA)",
            _stripping_line_development(result),
            "## Flujos internos",
            _internal_flows_development(result),
            "## Escalonamiento McCabe–Thiele",
            _stages_development(result),
            "## NET, NPT y condensador total",
            "Número de etapas teóricas:",
            _result("NET", result.net, precision=0),
            "Se utiliza condensador total, por lo que el condensador no se "
            "considera una etapa de equilibrio.",
            "El rehervidor sí se considera una etapa de equilibrio, pero no un plato físico.",
            _math(r"NPT = NET - 1"),
            _math(f"NPT = {result.net} - 1"),
            _result("NPT", result.npt, precision=0),
            f"**Plato de alimentación = {result.feed_stage}**",
        )
    )


def build_pdf_procedure(result: McCabeThieleResult) -> str:
    plain_translation = str.maketrans("áéíóúÁÉÍÓÚ", "aeiouAEIOU")
    controlling_constraint = format_minimum_reflux_constraint(
        result.minimum_reflux.controlling_constraint
    ).translate(plain_translation)
    thermal_state = format_thermal_state(
        result.feed_condition.thermal_state
    ).translate(plain_translation)
    return "\n".join(
        (
            "Balance de materia",
            f"D = {result.distillate_flow_kmol_h:.5f} kmol/h; W = {result.bottoms_flow_kmol_h:.5f} kmol/h.",
            "Modelo de equilibrio",
            f"{EQUILIBRIUM_LABELS[result.inputs.equilibrium_kind]}: "
            f"A={result.component_a.name_es}, B={result.component_b.name_es}.",
            "Temperaturas de burbuja y rocío",
            f"Tb={result.feed_condition.bubble_temperature_c:.5f} C; Tr={result.feed_condition.dew_temperature_c:.5f} C.",
            "Estado termico y linea de alimentacion",
            f"Estado={thermal_state}; q={result.feed_condition.q:.6f}.",
            "Reflujo minimo y lineas operativas",
            f"Rmin={result.minimum_reflux.r_min_effective:.6f}; Rop={result.operating_reflux.r_operating:.6f}.",
            f"Restriccion controladora: {controlling_constraint}.",
            "Escalonamiento y convencion de etapas",
            f"NET={result.net}; NPT=NET - 1={result.npt}; plato de alimentacion={result.feed_stage}; el rehervidor no es un plato fisico.",
        )
    )


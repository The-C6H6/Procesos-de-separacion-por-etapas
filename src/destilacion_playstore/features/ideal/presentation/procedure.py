from destilacion_playstore.features.ideal.domain.models import IdealEquilibriumResult


def build_pdf_procedure(result: IdealEquilibriumResult) -> str:
    example = result.points[len(result.points) // 2]
    return f"""PROCEDIMIENTO DE CALCULO

1. Datos de entrada
Sistema: {result.component_a.name_es} (A) + {result.component_b.name_es} (B)
Presion total: {result.pressure_kpa:.6g} kPa
Paso nominal de temperatura: {result.nominal_step_c:g} grados C

2. Constantes de Antoine
Componente A: A={result.antoine_a.a}, B={result.antoine_a.b}, C={result.antoine_a.c}
Componente B: A={result.antoine_b.a}, B={result.antoine_b.b}, C={result.antoine_b.c}
Ecuacion: ln(Psat) = A - B / (T + C)

3. Temperaturas de ebullicion
Teb_A = B_A / (A_A - ln(P_total)) - C_A = {result.boiling_a_c:.4f} grados C
Teb_B = B_B / (A_B - ln(P_total)) - C_B = {result.boiling_b_c:.4f} grados C

4. Equilibrio liquido-vapor
x_A = (P_total - Psat_B) / (Psat_A - Psat_B)
y_A = Psat_A * x_A / P_total
alpha = Psat_A / Psat_B

5. Iteracion representativa
T = {example.temperature_c:.4f} grados C
Psat_A = {example.psat_a_kpa:.4f} kPa
Psat_B = {example.psat_b_kpa:.4f} kPa
x_A = {example.x_a:.6f}
y_A = {example.y_a:.6f}
alpha = {example.alpha:.6f}
"""


def build_procedure(result: IdealEquilibriumResult) -> str:
    example = result.points[len(result.points) // 2]
    return rf"""## Procedimiento

**Sistema:** {result.component_a.name_es} (A) + {result.component_b.name_es} (B)<br>
**Presión total:** {result.pressure_kpa:.6g} kPa

### Constantes de Antoine

- A: $A={result.antoine_a.a}$, $B={result.antoine_a.b}$, $C={result.antoine_a.c}$
- B: $A={result.antoine_b.a}$, $B={result.antoine_b.b}$, $C={result.antoine_b.c}$

$$\ln(P^{{sat}})=A-\frac{{B}}{{T+C}}$$

### Temperaturas de ebullición

$$T_{{eb,A}}=\frac{{B_A}}{{A_A-\ln(P_T)}}-C_A={result.boiling_a_c:.4f}\ ^\circ C$$

$$T_{{eb,B}}=\frac{{B_B}}{{A_B-\ln(P_T)}}-C_B={result.boiling_b_c:.4f}\ ^\circ C$$

El intervalo se recorre con un paso nominal de {result.nominal_step_c:g} °C e incluye ambos extremos.

$$x_A=\frac{{P_T-P_B^{{sat}}}}{{P_A^{{sat}}-P_B^{{sat}}}}$$
$$y_A=\frac{{P_A^{{sat}}x_A}}{{P_T}}$$
$$\alpha=\frac{{P_A^{{sat}}}}{{P_B^{{sat}}}}$$

### Iteración de ejemplo

Para $T={example.temperature_c:.4f}\ ^\circ C$: $P_A^{{sat}}={example.psat_a_kpa:.4f}$ kPa,
$P_B^{{sat}}={example.psat_b_kpa:.4f}$ kPa, $x_A={example.x_a:.6f}$,
$y_A={example.y_a:.6f}$ y $\alpha={example.alpha:.6f}$.
"""

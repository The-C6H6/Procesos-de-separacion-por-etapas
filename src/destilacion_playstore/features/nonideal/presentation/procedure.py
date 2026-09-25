from destilacion_playstore.features.nonideal.domain.models import (
    NonidealEquilibriumResult,
)


def build_pdf_procedure(result: NonidealEquilibriumResult) -> str:
    example = result.points[len(result.points) // 2]
    return f"""PROCEDIMIENTO DE CALCULO

1. Seleccion y orden termodinamico
Componente 1: {result.selected_component_1.name_es}
Componente 2: {result.selected_component_2.name_es}
Componente A (mas volatil): {result.component_a.name_es}
Componente B (menos volatil): {result.component_b.name_es}
Presion total: {result.pressure_kpa:.6g} kPa

2. Antoine e intervalo numerico de busqueda
ln(Psat) = A - B / (T + C)
Intervalo numerico de busqueda: {result.common_t_min_c:.4f} a {result.common_t_max_c:.4f} grados C

3. Van Laar
A12 = {result.van_laar.a12:.8g}; A21 = {result.van_laar.a21:.8g}
ln(gamma_A) = A12 * (A21*x_B/(A12*x_A+A21*x_B))^2
ln(gamma_B) = A21 * (A12*x_A/(A12*x_A+A21*x_B))^2

4. Raiz interior
Cada temperatura interior se obtiene con brentq dentro del intervalo numerico de busqueda.
Ejemplo x_A={example.x_a:.1f}: T={example.temperature_c:.4f} grados C,
y_A={example.y_a:.6f}, residual={example.residual_kpa:.3e} kPa.

5. Extremos
x_A=0 usa la temperatura de ebullicion de B; x_A=1 usa la de A.
"""


def build_procedure(result: NonidealEquilibriumResult) -> str:
    example = result.points[len(result.points) // 2]
    return rf"""## Procedimiento

**Componente 1:** {result.selected_component_1.name_es}<br>
**Componente 2:** {result.selected_component_2.name_es}<br>
**Componente A (más volátil):** {result.component_a.name_es}<br>
**Componente B (menos volátil):** {result.component_b.name_es}<br>
**Presión total:** {result.pressure_kpa:.6g} kPa

### Antoine e intervalo numérico de búsqueda

$$\ln(P^{{sat}})=A-\frac{{B}}{{T+C}}$$

El intervalo numérico de búsqueda es
${result.common_t_min_c:.4f}\ ^\circ C \leq T \leq {result.common_t_max_c:.4f}\ ^\circ C$.

### Van Laar

$A_{{12}}={result.van_laar.a12:.8g}$ y $A_{{21}}={result.van_laar.a21:.8g}$.

$$\ln(\gamma_A)=A_{{12}}\left(\frac{{A_{{21}}x_B}}{{A_{{12}}x_A+A_{{21}}x_B}}\right)^2$$
$$\ln(\gamma_B)=A_{{21}}\left(\frac{{A_{{12}}x_A}}{{A_{{12}}x_A+A_{{21}}x_B}}\right)^2$$

### Raíz de saturación

Para cada composición interior, brentq resuelve:

$$\gamma_Ax_AP_A^{{sat}}+\gamma_Bx_BP_B^{{sat}}-P_T=0$$

Ejemplo: $x_A={example.x_a:.1f}$, $T={example.temperature_c:.4f}\ ^\circ C$,
$y_A={example.y_a:.6f}$. **Residual:** ${example.residual_kpa:.3e}$ kPa.

### Extremos

- $x_A=0$: temperatura de ebullición de B, $y_A=0$.
- $x_A=1$: temperatura de ebullición de A, $y_A=1$.
"""

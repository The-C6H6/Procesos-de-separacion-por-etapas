# Agente modular --- Equilibrio no ideal

## Objetivo

Implementar el equilibrio líquido-vapor binario no ideal utilizando
coeficientes de actividad, resolver numéricamente la temperatura de
saturación, generar tablas y gráficas, y permitir las exportaciones
definidas para la aplicación Flet.

## Ecuaciones

``` text
ln(Psat [kPa]) = A - B / (T[°C] + C)

gamma_A = exp(
    A_gamma /
    (1 + (A_gamma/B_gamma)*(x_A/(1 - x_A)))**2
)

gamma_B = exp(
    B_gamma /
    (1 + (B_gamma/A_gamma)*(x_B/(1 - x_B)))**2
)

f(T) =
    gamma_A*x_A*exp(A_A - B_A/(T + C_A))
    + gamma_B*x_B*exp(A_B - B_B/(T + C_B))
    - P_T
    = 0

y_A = (gamma_A * P_A0 * x_A) / P_T
```

## Significado de variables

-   `x_A`: composición de la fase líquida de A.
-   `y_A`: composición de la fase gaseosa de A.
-   `gamma`: coeficiente de actividad.
-   `T`: temperatura de saturación.
-   `A_A`, `B_A`, `C_A`: constantes de Antoine de A.
-   `A_B`, `B_B`, `C_B`: constantes de Antoine de B.
-   `A_gamma`: constante A para el cálculo de gamma.
-   `B_gamma`: constante B para el cálculo de gamma.
-   `P_T`: presión total del sistema; debe introducirse mediante
    `TextField`.
-   `P_A0`: presión de saturación de A.
-   `P_B0`: presión de saturación de B.

## Entradas de usuario

1.  Dos sustancias mediante `Dropdown`.
2.  Presión total del sistema mediante `TextField`.

## Datos desde SQLite

Buscar para ambas sustancias:

-   constantes de Antoine `A`, `B`, `C`;
-   temperaturas de ebullición;
-   constantes `A_gamma` y `B_gamma`.

Identificar como sustancia A aquella con menor punto de ebullición y
como B aquella con mayor punto de ebullición.

## Secuencia de cálculo

### 1. Iteración de composición

Iterar:

``` text
x_A = 0.0 ... 1.0
Δx_A = 0.1
```

para x_A = 0 simplemente hacer Y_A=0
para X_A = 1 simplemente hacer Y_A=1
Para esos extremos no hacer calculos.

Para cada valor:

``` text
x_B = 1 - x_A
```

### 2. Coeficientes de actividad

``` text
gamma_A = exp(
    A / (1 + (A/B)*(x_A/(1 - x_A)))**2
)

gamma_B = exp(
    B / (1 + (B/A)*(x_B/(1 - x_B)))**2
)
```

### 3. Temperatura de saturación

Resolver:

``` text
gamma_A*x_A*exp(A_A - B_A/(T + C_A))
+ gamma_B*x_B*exp(A_B - B_B/(T + C_B))
- P_T
= 0
```

Utilizar:

``` python
from scipy.optimize import brentq
```

### 4. Presiones de saturación

``` text
ln(Psat_A [kPa]) = A_A - B_A / (T[°C] + C_A)

ln(Psat_B [kPa]) = A_B - B_B / (T[°C] + C_B)
```

### 5. Composición de vapor

``` text
y_A = (gamma_A * P_A0 * x_A) / P_T
```

Caso indicado:

``` text
si x_A = 1:
    y_A = 1
```

Después:

``` text
y_B = 1 - y_A
```

## Tabla de resultados

Mostrar:

  Campo
  --------------
  `x_A`
  `x_B`
  `γ_A`
  `γ_B`
  `T [°C]`
  `P_A° [kPa]`
  `P_B° [kPa]`
  `y_A`
  `y_B`

## Gráficas

### Equilibrio x-y

Mostrar `x_A vs y_A`.

Añadir la recta:

``` text
y = x
```

desde `(0,0)` hasta `(1,1)`.

### Diagrama T-x-y

Mostrar:

``` text
T [°C] vs x_A, y_A
```

Según la especificación fuente:

-   curva `y_A`: roja;
-   curva `x_A`: azul;
-   mostrar leyenda.

## Interfaz y acciones

Debe haber tres acciones:

1.  **Procedimiento**: mostrar de forma retráctil el procedimiento y las
    fórmulas. Mostrar una sola iteración como ejemplo. Usar `Markdown`
    de Flet.
2.  **Exportar Excel**: incluir tabla y gráfico y permitir compartir el
    archivo desde Android.
3.  **Exportar PDF**: incluir tabla y gráfico, evitando cortes en la
    tabla, y permitir compartir desde Android.

## Tecnologías indicadas por la especificación

``` text
Excel: openpyxl
PDF: PyPDF2
Gráficas: flet-charts
Texto: Markdown de Flet
Resolución numérica: scipy.optimize.brentq
```

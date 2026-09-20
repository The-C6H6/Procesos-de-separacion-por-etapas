# Agente modular --- Equilibrio ideal

## Objetivo

Implementar el cálculo de equilibrio ideal de una mezcla binaria, su
tabla de resultados, las gráficas `x_A vs y_A` y `T vs x_A,y_A`, y las
exportaciones definidas para la aplicación Flet.

## Ecuaciones

``` text
ln(Psat [kPa]) = A - B / (T[°C] + C)

x_A = (P_T - P_B0) / (P_A0 - P_B0)

y_A = (P_A0 * x_A) / P_T

alpha = P_A0 / P_B0
```

## Significado de variables

-   `x_A`: composición de la fase líquida de A.
-   `y_A`: composición de la fase gaseosa de A.
-   `alpha`: coeficiente de volatilidad.
-   `P_T`: presión total del sistema; debe introducirse mediante un
    `TextField`.
-   `P_B0`: presión de saturación de la sustancia B.
-   `P_A0`: presión de saturación de la sustancia A.

## Entradas de usuario

1.  Dos sustancias seleccionadas mediante dos `Dropdown` con sustancias
    predeterminadas.
2.  Presión total del sistema mediante un `TextField`.

## Datos desde SQLite

A partir de las dos sustancias seleccionadas, buscar:

-   constantes `A`, `B` y `C` de Antoine;
-   temperaturas de ebullición de ambas sustancias.

Las temperaturas de ebullición se utilizan como límites inferior y
superior de la iteración.

## Secuencia de cálculo

### 1. Intervalo de temperatura

Comenzar en la menor temperatura de ebullición de las dos sustancias y
finalizar en la mayor.

Incremento:

``` text
ΔT = 5 °C
```

### 2. Para cada temperatura

Calcular la presión de saturación de A:

``` text
ln(Psat_A [kPa]) = A_A - B_A / (T[°C] + C_A)
```

Calcular la presión de saturación de B:

``` text
ln(Psat_B [kPa]) = A_B - B_B / (T[°C] + C_B)
```

Calcular:

``` text
x_A = (P_T - P_B0) / (P_A0 - P_B0)

y_A = (P_A0 * x_A) / P_T

alpha = P_A0 / P_B0
```

## Tabla de resultados

Mostrar:

  Campo
  --------------
  `t [°C]`
  `P_A° [kPa]`
  `P_B° [kPa]`
  `x_A`
  `y_A`
  `alpha`

## Gráficas

### Equilibrio x-y

Mostrar `x_A vs y_A`.

Añadir la recta de 45°:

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
-   incluir leyenda que identifique cada curva.

## Interfaz y acciones

Debe haber tres acciones:

1.  **Procedimiento**: mostrar de forma retráctil el procedimiento
    ordenado y las fórmulas. Mostrar una sola iteración como ejemplo
    para evitar exceso de texto. Usar `Markdown` de Flet para presentar
    adecuadamente las fórmulas.
2.  **Exportar Excel**: incluir tabla y gráfico. El archivo debe poder
    compartirse desde Android como una aplicación nativa de Flet.
3.  **Exportar PDF**: incluir tabla y gráfico, evitando que la tabla se
    corte. El archivo debe poder compartirse desde Android.

## Tecnologías indicadas por la especificación

``` text
Excel: openpyxl
PDF: PyPDF2
Gráficas: flet-charts
Texto: Markdown de Flet
```

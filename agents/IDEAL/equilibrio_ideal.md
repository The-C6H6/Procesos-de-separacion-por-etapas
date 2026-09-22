# Agente modular — Equilibrio ideal

## Objetivo

Implementar el cálculo de equilibrio ideal de una mezcla binaria, su
tabla de resultados, las gráficas `x_A vs y_A` y `T vs x_A,y_A`, y las
exportaciones definidas para la aplicación Flet.

El módulo debe utilizar SQLite como fuente de propiedades y respetar las
reglas generales definidas en el `AGENTS.md` raíz.


## Ecuaciones

La ecuación de Antoine utilizada por el proyecto es:

```text
ln(Psat [kPa]) = A - B / (T[°C] + C)
```

Para el equilibrio ideal binario:

```text
x_A = (P_T - P_B0) / (P_A0 - P_B0)

y_A = (P_A0 * x_A) / P_T

alpha = P_A0 / P_B0
```

donde:

```text
P_A0 = Psat_A(T)
P_B0 = Psat_B(T)
```


## Significado de variables

- `x_A`: composición de la fase líquida de A.
- `y_A`: composición de la fase gaseosa de A.
- `alpha`: volatilidad relativa.
- `P_T`: presión total del sistema.
- `P_A0`: presión de saturación de la sustancia A.
- `P_B0`: presión de saturación de la sustancia B.
- `Tboil_A`: temperatura de ebullición pura de A a la presión actual.
- `Tboil_B`: temperatura de ebullición pura de B a la presión actual.
- `t_min`: límite inferior de validez de Antoine.
- `t_max`: límite superior de validez de Antoine.


## Entradas de usuario

1. Dos sustancias seleccionadas como Componente 1 y Componente 2 mediante dos
   `Dropdown`.
2. Presión total del sistema mediante un `TextField`.

La presión debe introducirse en:

```text
kPa
```

Validar:

```text
P_T > 0
```

Las dos sustancias deben ser diferentes.

La aplicación asigna los roles después de consultar SQLite:

```text
A = componente con menor punto normal de ebullición
B = componente con mayor punto normal de ebullición
```

Si ambos valores son iguales, conservar el orden seleccionado. El usuario no
elige directamente los roles termodinámicos A y B.


## Datos desde SQLite

A partir de las dos sustancias seleccionadas, buscar:

- nombre;
- fórmula cuando esté disponible;
- constantes `A`, `B` y `C` de Antoine;
- límites de validez `t_min` y `t_max`.

No utilizar directamente la temperatura normal de ebullición almacenada
en la base de datos como límite del cálculo cuando la presión de operación
sea distinta de la presión normal.

Los campos:

```text
t_min
t_max
```

representan límites de validez de las constantes de Antoine.

No deben interpretarse como temperaturas de ebullición.

SQLite debe permanecer en modo de solo lectura.


## Temperaturas de ebullición a la presión del sistema

La ecuación de Antoine utilizada es:

```text
ln(Psat [kPa]) = A - B/(T[°C] + C)
```

Para un componente puro en su temperatura de ebullición:

```text
Psat = P_T
```

Entonces:

```text
ln(P_T) = A - B/(Tboil + C)
```

Despejando:

```text
Tboil(P_T) = B/(A - ln(P_T)) - C
```

Calcular para ambas sustancias:

```text
Tboil_A = B_A/(A_A - ln(P_T)) - C_A

Tboil_B = B_B/(A_B - ln(P_T)) - C_B
```

Validar:

```text
P_T > 0

A_A - ln(P_T) != 0
A_B - ln(P_T) != 0
```

Los intervalos registrados deben mostrarse como metadatos, pero por instrucción
explícita del proyecto no bloquean el cálculo ideal. Utilizar las constantes
almacenadas aunque `Tboil` quede fuera de:

```text
t_min_A <= Tboil_A <= t_max_A

t_min_B <= Tboil_B <= t_max_B
```

No detener el cálculo por esta condición.


## Secuencia de cálculo

### 1. Calcular temperaturas de ebullición puras

Calcular:

```text
Tboil_A(P_T)
Tboil_B(P_T)
```

usando la presión introducida por el usuario.


### 2. Intervalo de temperatura

Definir:

```text
T_inicio = min(Tboil_A, Tboil_B)

T_fin = max(Tboil_A, Tboil_B)
```

Iterar desde:

```text
T_inicio
```

hasta:

```text
T_fin
```

con incremento base:

```text
ΔT = 5 °C
```

Incluir explícitamente ambos extremos:

```text
T_inicio
T_fin
```

aunque el incremento de `5 °C` no coincida exactamente con `T_fin`.

No sustituir `T_inicio` y `T_fin` por temperaturas normales de ebullición
cuando `P_T` sea diferente.


### 3. Para cada temperatura

Calcular la presión de saturación de A:

```text
ln(Psat_A [kPa]) = A_A - B_A / (T[°C] + C_A)
```

equivalentemente:

```text
Psat_A = exp(
    A_A - B_A/(T + C_A)
)
```

Calcular la presión de saturación de B:

```text
ln(Psat_B [kPa]) = A_B - B_B / (T[°C] + C_B)
```

equivalentemente:

```text
Psat_B = exp(
    A_B - B_B/(T + C_B)
)
```

Después:

```text
P_A0 = Psat_A
P_B0 = Psat_B
```


### 4. Composición líquida

Calcular:

```text
x_A = (P_T - P_B0) / (P_A0 - P_B0)
```

Validar:

```text
P_A0 - P_B0 != 0
```

Aceptar únicamente valores físicos:

```text
0 <= x_A <= 1
```

Si por error numérico el resultado se encuentra apenas fuera del intervalo,
puede utilizarse una tolerancia pequeña.

No ocultar desviaciones grandes mediante recorte automático.


### 5. Composición de vapor

Calcular:

```text
y_A = (P_A0 * x_A) / P_T
```

Validar:

```text
0 <= y_A <= 1
```

con tolerancia numérica cuando corresponda.


### 6. Volatilidad relativa

Calcular:

```text
alpha = P_A0 / P_B0
```

Validar:

```text
P_B0 > 0
```


## Extremos del equilibrio

El intervalo construido mediante:

```text
Tboil_A(P_T)
Tboil_B(P_T)
```

debe contener los extremos físicos de la curva.

Cuando corresponda numéricamente:

```text
x_A = 0
y_A = 0
```

y:

```text
x_A = 1
y_A = 1
```

No forzar estos valores en puntos interiores de la iteración.

Los extremos pueden añadirse explícitamente al conjunto de resultados si el
incremento de temperatura no los reproduce exactamente debido a redondeo.


## Tabla de resultados

Mostrar:

| Campo |
|---|
| `T [°C]` |
| `P_A° [kPa]` |
| `P_B° [kPa]` |
| `x_A` |
| `y_A` |
| `alpha` |

Conservar los resultados numéricos en una estructura reutilizable.

No recalcular la tabla únicamente para:

- graficar;
- mostrar el procedimiento;
- exportar PDF;
- exportar Excel.


## Gráficas

### Equilibrio x-y

Mostrar:

```text
x_A vs y_A
```

Añadir la recta de 45°:

```text
y = x
```

desde:

```text
(0,0)
```

hasta:

```text
(1,1)
```


### Diagrama T-x-y

Mostrar:

```text
T [°C] vs x_A, y_A
```

Según la especificación fuente:

- curva `y_A`: roja;
- curva `x_A`: azul;
- incluir leyenda que identifique cada curva.

La gráfica debe generarse a partir de los resultados numéricos ya calculados.

La gráfica no debe utilizarse como fuente de valores para otros cálculos.


## Procedimiento mostrado al usuario

Debe existir una acción:

```text
Ver procedimiento
```

o equivalente.

Mostrar de forma retráctil:

1. presión del sistema;
2. constantes de Antoine utilizadas;
3. cálculo de `Tboil_A(P_T)`;
4. cálculo de `Tboil_B(P_T)`;
5. intervalo de temperatura;
6. ecuación de Antoine;
7. cálculo de `x_A`;
8. cálculo de `y_A`;
9. cálculo de `alpha`;
10. una sola iteración completa como ejemplo.

No mostrar todas las iteraciones completas si eso genera demasiado texto.

Utilizar:

```python
ft.Markdown
```

para presentar el procedimiento.

Utilizar LaTeX cuando sea útil para representar adecuadamente las fórmulas.


## Exportar Excel

Debe existir una acción:

```text
Exportar Excel
```

Utilizar:

```text
openpyxl
```

El archivo debe incluir, cuando corresponda:

- sustancias seleccionadas;
- presión;
- constantes de Antoine;
- `Tboil_A`;
- `Tboil_B`;
- tabla de resultados;
- gráfica.

El archivo debe poder compartirse desde Android.

No recalcular el equilibrio para generar el archivo.


## Exportar PDF

Debe existir una acción:

```text
Exportar PDF
```

Utilizar la herramienta de generación de PDF definida por el `AGENTS.md`
raíz.

El archivo debe incluir, cuando corresponda:

- datos de entrada;
- presión;
- sustancias;
- constantes utilizadas;
- temperaturas de ebullición a la presión del sistema;
- tabla;
- gráfica;
- procedimiento resumido.

Evitar que las tablas se corten de forma ilegible.

El archivo debe poder compartirse desde Android.

No recalcular el equilibrio durante la exportación.


## Validaciones mínimas

Validar:

```text
sustancia_A != sustancia_B

P_T > 0

constantes de Antoine disponibles

A - ln(P_T) != 0

Tboil dentro del rango de validez de Antoine

P_A0 > 0

P_B0 > 0

P_A0 - P_B0 != 0

0 <= x_A <= 1

0 <= y_A <= 1
```

Utilizar tolerancias para comparaciones de punto flotante cuando sea
necesario.

No mostrar traceback técnico al usuario.


## Pruebas mínimas

Crear pruebas para:

```text
1. cálculo de Psat mediante Antoine;
2. cálculo de Tboil_A(P_T);
3. cálculo de Tboil_B(P_T);
4. P_T = 101.325 kPa;
5. presión distinta de 101.325 kPa;
6. presión inválida;
7. sustancias repetidas;
8. constantes de Antoine faltantes;
9. Tboil fuera del rango de validez;
10. cálculo de x_A;
11. cálculo de y_A;
12. cálculo de alpha;
13. extremos (0,0) y (1,1);
14. generación de tabla;
15. reutilización de resultados para las gráficas.
```

Para:

```text
P_T = 101.325 kPa
```

las temperaturas calculadas mediante Antoine deben ser razonablemente
consistentes con las temperaturas normales de ebullición disponibles,
dentro de la precisión de las constantes utilizadas.


## Tecnologías indicadas por la especificación

```text
Interfaz: Flet
Base de datos: SQLite
Excel: openpyxl
Gráficas: flet-charts
Texto y fórmulas: ft.Markdown + LaTeX
Resolución de rutas: pathlib
```


## Resultado esperado

El flujo del módulo ideal debe quedar:

```text
Usuario selecciona A y B
        ↓
Usuario introduce P_T
        ↓
SQLite
        ↓
A, B, C, t_min, t_max
        ↓
Tboil_A(P_T)
Tboil_B(P_T)
        ↓
intervalo de temperatura
        ↓
Psat_A(T)
Psat_B(T)
        ↓
x_A
y_A
alpha
        ↓
tabla
        ↓
gráfica x-y
gráfica T-x-y
        ↓
procedimiento
        ↓
PDF / Excel / compartir
```

La presión introducida por el usuario debe utilizarse de forma consistente
en todo el cálculo.

No utilizar temperaturas normales de ebullición como límites cuando la
presión del sistema sea diferente.

**#** **Agente modular — Completar FUG: Gilliland + eficiencia de platos + Kirkbride**

**##** **Contexto obligatorio**

Esta fase debe integrarse en el repositorio existente:

\`The-C6H6/FUG-Destilacion\`

Utiliza el servidor MCP de GitHub y revisa antes de modificar código:

\- \`README.md\`

\- \`main.py\`

\- \`composiciones.py\`

\- \`antoine.py\`

\- \`ecs_uderwood.py\`

\- \`UI/acciones.py\`

\- \`UI/dropdowns.py\`

\- \`UI/distribucion_pagina.py\`

No reescribas el proyecto desde cero.

El proyecto actual ya implementa una parte del método FUG:

\`\`\`text

Entradas multicomponente

        ↓

Zf[], Xd[], Xw[]

        ↓

Temperaturas de burbuja

        ↓

Ki

        ↓

Volatilidades relativas

        ↓

Fenske

        ↓

NMET = Nmin

        ↓

Underwood

        ↓

theta

        ↓

Rmin

\`\`\`

Esta fase debe completar:

\`\`\`text

Rmin + Roperacion

        ↓

Gilliland

        ↓

N teórico a reflujo operacional

        ↓

NPT = N - 1

        ↓

Eficiencia global de platos

        ↓

NPR = número de platos reales

        ↓

Kirkbride

        ↓

distribución de platos reales entre zonas

        ↓

posición estimada del plato de alimentación

\`\`\`

**---**

**#** **1. No usar variables escalares de McCabe–Thiele**

\`FUG-Destilacion\` es multicomponente.

No sustituir la estructura actual por variables escalares como:

\`\`\`text

F

zF

xD

xW

\`\`\`

El proyecto trabaja con:

\`\`\`text

alimentado_total

destilado_total

waste_total

Zf[]

Xd[]

Xw[]

indice_cl

indice_cp

\`\`\`

y con flujos individuales por componente.

**---**

**#** **2. Cambios necesarios en los resultados actuales**

**##** **2.1 Guardar NMET como valor numérico**

Actualmente \`antoine.py\` calcula \`NMET\`, pero el flujo posterior necesita reutilizarlo.

Además de generar el texto del procedimiento, guardar:

\`\`\`python

almacen_variables["NMET"] = NMET

\`\`\`

\`NMET\` será:

\`\`\`text

Nmin

\`\`\`

en la correlación de Gilliland.

No volver a calcular Fenske dentro de Gilliland.

**---**

**##** **2.2 Guardar las composiciones y flujos totales**

Después de \`calcular_composiciones(...)\`, conservar como datos reutilizables:

\`\`\`python

almacen_variables["Zf"] = composiciones["Zf"]

almacen_variables["Xd"] = composiciones["Xd"]

almacen_variables["Xw"] = composiciones["Xw"]

almacen_variables["alimentado_total"] = composiciones["alimentado_total"]

almacen_variables["destilado_total"] = composiciones["destilado_total"]

almacen_variables["waste_total"] = composiciones["waste_total"]

almacen_variables["indice_cl"] = composiciones["indice_cl"]

almacen_variables["indice_cp"] = composiciones["indice_cp"]

\`\`\`

Kirkbride debe reutilizar estos valores.

**---**

**##** **2.3 Rmin debe devolver también un número**

Actualmente la función \`R_min(...)\` genera principalmente el texto del procedimiento.

Modificarla para devolver:

\`\`\`python

texto_rmin, valor_rmin

\`\`\`

o un resultado estructurado equivalente.

Después:

\`\`\`python

almacen_variables["Rmin"] = valor_rmin

\`\`\`

No extraer el valor numérico desde texto formateado.

**---**

**#** **3. Revisar la lógica actual de componentes clave**

Antes de integrar Kirkbride, revisar \`composiciones.py\`.

Hay que garantizar que:

\`\`\`text

indice_cl

indice_cp

\`\`\`

apunten exactamente al mismo componente en:

\`\`\`text

sustancias

Zf

Xd

Xw

flujos individuales

Ki

volatilidades relativas

\`\`\`

No permitir desalineamientos de índices.

En particular, revisar la lógica de \`enumerate(..., start=-1)\` y cualquier asignación donde una variable de destilado se esté tomando accidentalmente desde \`waste_individual\`.

No cambiar arbitrariamente el criterio químico de selección de CL/CP sin documentarlo, pero sí corregir errores de índices o de listas equivocadas.

**---**

**#** **4. Ordenamiento automático por volatilidad**

Ordenar los componentes:

\`\`\`text

más volátil -> menos volátil

\`\`\`

a partir de su temperatura de ebullición pura a la presión del sistema.

La ecuación de Antoine utilizada por el proyecto es:

\`\`\`text

ln(Psat [kPa]) = A - B/(T + C)

\`\`\`

Para cada sustancia:

\`\`\`text

Psat_i(Tboil_i) = P_sistema

\`\`\`

Por despeje:

\`\`\`text

Tboil_i = B_i/(A_i - ln(P_sistema)) - C_i

\`\`\`

Validar el denominador y el rango de validez de Antoine.

**##** **Importante**

Los campos:

\`\`\`text

t_min

t_max

\`\`\`

de \`antoine.py\` son límites del intervalo de validez de las constantes.

No tratarlos como puntos de ebullición.

**##** **Ordenamiento seguro**

Crear una representación unificada por componente:

\`\`\`python

{

    "sustancia": nombre,

    "alimentacion": Fi,

    "destilado": Di,

    "waste": Wi,

    "Tboil": Tboil_i,

}

\`\`\`

Ordenar esa colección por:

\`\`\`text

Tboil ascendente

\`\`\`

No ordenar solamente los nombres.

Después del ordenamiento deben permanecer sincronizados:

\`\`\`text

sustancia

Fi

Di

Wi

Zf[i]

Xd[i]

Xw[i]

A_i

B_i

C_i

Ki

alpha_i

\`\`\`

**---**

**##** **Corrección obligatoria — Validación de `q`**

La aplicación **no debe rechazar valores de `q` iguales o menores que cero** únicamente por su signo.

En el método FUG, `q` representa la condición térmica de la alimentación.

Casos relevantes:

```text
q > 1       → líquido subenfriado
q = 1       → líquido saturado
0 < q < 1   → mezcla líquido-vapor
q = 0       → vapor saturado
q < 0       → vapor sobrecalentado
```

Por lo tanto, eliminar cualquier validación actual del tipo:

```python
if q <= 0:
    mostrar_error(...)
    return
```

La validación correcta debe comprobar únicamente que `q`:

- haya sido proporcionado;
- pueda convertirse correctamente a `float`;
- sea un número real y finito.

Ejemplo conceptual:

```python
try:
    q = float(q)

    if not math.isfinite(q):
        raise ValueError

except (ValueError, TypeError):
    mostrar_error("El valor de q debe ser un número real válido.")
    return
```

### **Prueba obligatoria**

Añadir una prueba con:

```text
q = 0
```

La aplicación debe:

1. aceptar `q = 0` sin error;
2. continuar con las ecuaciones de Underwood;
3. calcular `theta`;
4. calcular `Rmin`;
5. continuar con Gilliland si los demás datos son válidos.

**---**

\# 5. Correlación de Gilliland

La correlación que debe implementarse es:

\`\`\`text

Y = (N - Nmin)/(N + 1)

\`\`\`

con:

\`\`\`text

X = (R - Rmin)/(R + 1)

\`\`\`

y la aproximación explícita:

\`\`\`text

Y =

1 - exp(

    ((1 + 54.4\*X)/(11 + 117.2\*X))

    \* ((X - 1)/(X\*\*0.5))

)

\`\`\`

donde:

\`\`\`text

N     = número de etapas teóricas a reflujo operacional

Nmin  = número mínimo de etapas teóricas calculado por Fenske

R     = relación de reflujo operacional

Rmin  = relación de reflujo mínimo calculada por Underwood

\`\`\`

En el proyecto:

\`\`\`text

Nmin = almacen_variables["NMET"]

Rmin = almacen_variables["Rmin"]

\`\`\`

**---**

**#** **6. Entrada nueva necesaria: relación de reflujo operacional**

El repositorio actual calcula \`Rmin\`, pero Gilliland también necesita:

\`\`\`text

R = relación de reflujo operacional

\`\`\`

Añadir a la interfaz una especificación de reflujo operacional.

Soportar al menos una de estas opciones:

\`\`\`text

1\. R directo

2\. múltiplo de Rmin

\`\`\`

Preferiblemente mediante:

\`\`\`text

Dropdown:

\- "R directo"

\- "Múltiplo de Rmin"

TextField:

\- valor correspondiente

\`\`\`

Si se usa múltiplo:

\`\`\`text

R = k_R \* Rmin

\`\`\`

con:

\`\`\`text

k_R > 1

\`\`\`

Para un valor directo:

\`\`\`text

R > Rmin

\`\`\`

No pedir al usuario que vuelva a introducir \`Rmin\`, porque Underwood ya lo calcula.

**---**

**#** **7. Validaciones de Gilliland**

Para una solución finita de Gilliland exigir:

\`\`\`text

R > Rmin

R >= 0

Rmin >= 0

Nmin > 0

\`\`\`

Calcular:

\`\`\`text

X = (R - Rmin)/(R + 1)

\`\`\`

y exigir numéricamente:

\`\`\`text

0 < X < 1

\`\`\`

No evaluar directamente la fórmula cuando:

\`\`\`text

X = 0

\`\`\`

porque aparece:

\`\`\`text

sqrt(X)

\`\`\`

en el denominador.

Interpretación física:

\`\`\`text

R -> Rmin+    => N -> infinito

R -> infinito => N -> Nmin

\`\`\`

Validar además:

\`\`\`text

0 <= Y < 1

\`\`\`

y que todos los resultados sean finitos.

**---**

**#** **8. Despeje de N en Gilliland**

No resolver \`N\` mediante un método iterativo.

Partir de:

\`\`\`text

Y = (N - Nmin)/(N + 1)

\`\`\`

Despejar:

\`\`\`text

Y\*(N + 1) = N - Nmin

Y\*N + Y = N - Nmin

N\*(1 - Y) = Nmin + Y

\`\`\`

por lo tanto:

\`\`\`text

N = (Nmin + Y)/(1 - Y)

\`\`\`

Implementar directamente:

\`\`\`python

N_continuo = (Nmin + Y) / (1 - Y)

\`\`\`

Conservar:

\`\`\`text

N_continuo

\`\`\`

para mostrar el resultado matemático.

Para diseño de número entero de etapas:

\`\`\`python

NET = ceil(N_continuo)

\`\`\`

Guardar:

\`\`\`python

almacen_variables["X_Gilliland"] = X

almacen_variables["Y_Gilliland"] = Y

almacen_variables["N_continuo"] = N_continuo

almacen_variables["NET"] = NET

almacen_variables["R_operacion"] = R

\`\`\`

**---**

**#** **9. Eficiencia global de platos y número de platos reales**

Gilliland devuelve un número de **\*\*etapas teóricas\*\*** a reflujo operacional.

Para mantener la misma convención utilizada en los problemas de referencia del curso, antes de aplicar la eficiencia se debe descontar una etapa correspondiente al condensador total:

\`\`\`text

NPT_continuo = N_continuo - 1

\`\`\`

Después se aplica la eficiencia global de platos.

Mantener:

\`\`\`text

NMET = etapas teóricas mínimas a reflujo total

N_continuo = resultado teórico continuo de Gilliland

NET = ceil(N_continuo)

NPT_continuo = N_continuo - 1

\`\`\`

\`NET\` puede mostrarse como referencia del resultado entero de Gilliland, pero **\*\*no debe utilizarse para calcular NPR\*\***. Para evitar introducir error por doble redondeo, la eficiencia debe aplicarse sobre \`NPT_continuo\`.

**##** **9.1 Entrada de eficiencia en Flet**

Añadir un \`TextField\` específico para la eficiencia global de platos.

Ejemplo conceptual:

\`\`\`python

ft.TextField(

    label="Eficiencia global de platos (%)",

    hint_text="Ejemplo: 65",

    keyboard_type=ft.KeyboardType.NUMBER,

)

\`\`\`

El usuario debe introducir la eficiencia **\*\*en porcentaje\*\***.

Ejemplos válidos:

\`\`\`text

65   -> 65 %

70   -> 70 %

85.5 -> 85.5 %

100  -> 100 %

\`\`\`

No interpretar \`0.65\` automáticamente como \`65 %\`; la unidad visible del campo debe ser \`%\` para evitar ambigüedad.

**##** **9.2 Validación de eficiencia**

Antes de continuar:

\`\`\`text

eficiencia_textfield no puede estar vacío

debe convertirse correctamente a float

0 < eficiencia_porcentaje <= 100

\`\`\`

Si no cumple:

\- no calcular platos reales;

\- no ejecutar Kirkbride;

\- mostrar un mensaje de error en Flet;

\- mantener abierta la aplicación.

Ejemplos de mensajes:

\`\`\`text

"Ingrese la eficiencia global de platos."

"La eficiencia debe ser un número válido."

"La eficiencia debe ser mayor que 0 % y menor o igual a 100 %."

\`\`\`

Convertir internamente:

\`\`\`text

eta = eficiencia_porcentaje / 100

\`\`\`

y validar:

\`\`\`text

0 < eta <= 1

\`\`\`

**##** **9.3 Cálculo de platos teóricos de torre y platos reales**

Según la convención de los problemas de referencia:

\`\`\`text

NPT_continuo = N_continuo - 1

\`\`\`

donde la resta de \`1\` corresponde al condensador total contado dentro de las etapas teóricas obtenidas con Gilliland, pero no como plato físico de la torre.

Después:

\`\`\`text

NPR_continuo = NPT_continuo / eta

\`\`\`

y finalmente:

\`\`\`text

NPR = ceil(NPR_continuo)

\`\`\`

Por lo tanto:

\`\`\`text

NPR = ceil((N_continuo - 1) / eta)

\`\`\`

No realizar:

```text
NPR = ceil(N_continuo / eta)
```

porque primero debe descontarse el condensador total:

```text
NPT_continuo = N_continuo - 1
NPR_continuo = NPT_continuo / eta
NPR = ceil(NPR_continuo)
```

Tampoco redondear `N_continuo` antes de aplicar la eficiencia.

Ejemplo conceptual:

\`\`\`python

eta = eficiencia_porcentaje / 100.0

NPT_continuo = N_continuo - 1.0

NPR_continuo = NPT_continuo / eta

NPR = math.ceil(NPR_continuo)

\`\`\`

Validar:

\`\`\`text

eta > 0

N_continuo > 1

NPT_continuo > 0

\`\`\`

**##** **9.4 Resultados almacenados**

Guardar como valores numéricos reutilizables:

\`\`\`python

almacen_variables["eficiencia_porcentaje"] = eficiencia_porcentaje

almacen_variables["eta"] = eta

almacen_variables["NPT_continuo"] = NPT_continuo

almacen_variables["NPR_continuo"] = NPR_continuo

almacen_variables["NPR"] = NPR

\`\`\`

**##** **9.5 Procedimiento mostrado en la app**

Mostrar un bloque adicional:

\`\`\`text

EFICIENCIA GLOBAL DE PLATOS

N teórico continuo de Gilliland = ...

Condensador total:

NPT = N - 1

NPT = ... - 1

NPT = ...

Eficiencia proporcionada por el usuario = ... %

eta = eficiencia / 100

eta = ...

NPR continuo = NPT / eta

NPR continuo = ...

NPR = ceil(NPR continuo)

NPR = ... platos reales

\`\`\`

No ocultar la eficiencia ni utilizar un valor por defecto.

**##** **9.6 Convención**

Para esta fase utilizar la convención de los problemas de referencia:

\`\`\`text

NPT_continuo = N_continuo - 1

\`\`\`

antes de aplicar la eficiencia.

La V1 debe asumir **\*\*una sola eficiencia global uniforme\*\*** para todos los platos de la torre.

No inventar eficiencias diferentes para enriquecimiento y agotamiento.

El cálculo queda:

\`\`\`text

Gilliland

→ N_continuo

→ NPT_continuo = N_continuo - 1

→ eta

→ NPR_continuo = NPT_continuo / eta

→ NPR = ceil(NPR_continuo)

\`\`\`

**---**

**#** **10. Procedimiento de Gilliland mostrado en Flet**

Mostrar un bloque usando el estilo actual de:

\`\`\`text

cuadro_texto(...)

\`\`\`

con un procedimiento similar a:

\`\`\`text

CORRELACIÓN DE GILLILAND

Nmin = NMET = ...

Rmin = ...

Roperacion = ...

X = (R - Rmin)/(R + 1)

X = ...

Y = 1 - exp[

    ((1 + 54.4X)/(11 + 117.2X))

    \* ((X - 1)/sqrt(X))

]

Y = ...

Y = (N - Nmin)/(N + 1)

Despeje:

N = (Nmin + Y)/(1 - Y)

N continuo = ...

NET = ceil(N) = ...

\`\`\`

La interfaz debe mostrar el procedimiento y el resultado.

**---**

**#** **11. Kirkbride**

Después de Gilliland, implementar la localización aproximada de la alimentación mediante:

\`\`\`text

NP_ZE / NP_ZA =

[

    (z_CPf / z_CLf)

    \* (x_CLW / x_CPD)^2

    \* (W / D)

]^0.206

\`\`\`

donde:

\`\`\`text

NP_ZE = número de etapas/platos asignados a la zona de enriquecimiento

NP_ZA = número de etapas/platos asignados a la zona de agotamiento

z_CPf = fracción mol del componente clave pesado en alimentación

z_CLf = fracción mol del componente clave ligero en alimentación

x_CLW = fracción mol del componente clave ligero en residuo

x_CPD = fracción mol del componente clave pesado en destilado

W = flujo molar total del residuo

D = flujo molar total del destilado

\`\`\`

**---**

**#** **12. Mapeo de Kirkbride a las variables reales de FUG-Destilacion**

Utilizar directamente:

\`\`\`text

z_CLf = Zf[indice_cl]

z_CPf = Zf[indice_cp]

x_CLW = Xw[indice_cl]

x_CPD = Xd[indice_cp]

W = waste_total

D = destilado_total

\`\`\`

No crear composiciones escalares adicionales de McCabe–Thiele.

**---**

**#** **13. Total de platos utilizado por Kirkbride**

Kirkbride debe ejecutarse después del cálculo de eficiencia.

Utilizar:

\`\`\`text

N_total = NPR

\`\`\`

donde:

\`\`\`text

NPR = número total de platos reales

\`\`\`

La secuencia queda:

\`\`\`text

Fenske     -> Nmin

Underwood  -> Rmin

Gilliland  -> N_continuo / NET

Eficiencia -> NPR

Kirkbride  -> reparto de NPR y posición de alimentación

\`\`\`

Esta decisión asume una **\*\*eficiencia global uniforme\*\*** en ambas zonas de la columna.

Si en el futuro se implementan eficiencias distintas para enriquecimiento y agotamiento, revisar esta distribución porque ya no sería correcto aplicar una única conversión global antes de Kirkbride.

**---**

**#** **14. Factor de Kirkbride**

Definir:

\`\`\`text

K_Kirkbride =

[

    (z_CPf/z_CLf)

    \* (x_CLW/x_CPD)^2

    \* (W/D)

]^0.206

\`\`\`

Validar:

\`\`\`text

z_CLf > 0

x_CPD > 0

D > 0

W >= 0

NPR > 0

\`\`\`

Comprobar también que el argumento de la potencia sea:

\`\`\`text

\>= 0

\`\`\`

y finito.

**---**

**#** **15. Sistema 2x2 de Kirkbride**

Usar:

\`\`\`text

NP_ZE / NP_ZA = K_Kirkbride

\`\`\`

equivalente a:

\`\`\`text

NP_ZE - K_Kirkbride\*NP_ZA = 0

\`\`\`

junto con:

\`\`\`text

NP_ZE + NP_ZA = NPR

\`\`\`

Forma matricial:

\`\`\`text

[ 1   -K ] [ NP_ZE ]   [ 0   ]

[ 1    1 ] [ NP_ZA ] = [ NPR ]

\`\`\`

No es necesario utilizar un solver numérico.

La solución algebraica es:

\`\`\`text

NP_ZA = NPR/(1 + K)

NP_ZE = K\*NPR/(1 + K)

\`\`\`

Conservar los valores continuos:

\`\`\`text

NP_ZE_continuo

NP_ZA_continuo

\`\`\`

**---**

**#** **16. Conversión a número entero de etapas**

No redondear \`NP_ZE\` y \`NP_ZA\` de forma independiente si eso rompe:

\`\`\`text

NP_ZE + NP_ZA = NPR

\`\`\`

Asignar primero una sección y calcular la otra por diferencia.

Ejemplo conceptual:

\`\`\`python

NP_ZE_entero = round_controlado(NP_ZE_continuo)

NP_ZA_entero = NPR - NP_ZE_entero

\`\`\`

Validar:

\`\`\`text

NP_ZE_entero >= 0

NP_ZA_entero >= 1

NP_ZE_entero + NP_ZA_entero == NPR

\`\`\`

Conservar siempre los resultados continuos originales.

**---**

**#** **17. Convención para el plato de alimentación**

Adoptar y mostrar explícitamente esta convención para evitar ambigüedad:

\`\`\`text

\- numerar las etapas/platos desde la parte superior comenzando en 1;

\- NP_ZE_entero representa las etapas estrictamente por encima de la alimentación;

\- NP_ZA_entero representa la alimentación y las etapas de la zona de agotamiento;

\- NP_ZE_entero + NP_ZA_entero = NPR.

\`\`\`

Entonces:

\`\`\`text

plato_alimentacion_desde_arriba = NP_ZE_entero + 1

\`\`\`

Mostrar también:

\`\`\`text

plato_alimentacion_desde_abajo = NP_ZA_entero

\`\`\`

Esta convención debe estar visible en el procedimiento.

No añadir o quitar etapas por condensador/reboiler sin definir antes cómo se cuentan en \`NET\`.

**---**

**#** **18. Procedimiento de Kirkbride mostrado en Flet**

Mostrar:

\`\`\`text

LOCALIZACIÓN DE ALIMENTACIÓN — KIRKBRIDE

Clave ligero: ...

Clave pesado: ...

z_CLf = Zf[indice_cl] = ...

z_CPf = Zf[indice_cp] = ...

x_CLW = Xw[indice_cl] = ...

x_CPD = Xd[indice_cp] = ...

W = waste_total = ...

D = destilado_total = ...

NET = ...

Eficiencia = ... %

NPR = ... platos reales

K =

[(z_CPf/z_CLf)\*(x_CLW/x_CPD)^2\*(W/D)]^0.206

K = ...

Sistema 2x2:

NP_ZE - K\*NP_ZA = 0

NP_ZE + NP_ZA = NPR

Resultado continuo:

NP_ZE = ...

NP_ZA = ...

Resultado entero:

NP_ZE = ...

NP_ZA = ...

Plato de alimentación desde arriba = NP_ZE + 1 = ...

Plato de alimentación desde abajo = NP_ZA = ...

\`\`\`

**---**

**#** **19. Arquitectura recomendada**

No implementar Gilliland ni Kirkbride directamente dentro de callbacks Flet.

Crear funciones matemáticas independientes.

Ejemplo conceptual:

\`\`\`python

def calcular_gilliland(nmin, rmin, r_operacion):

    ...

\`\`\`

y:

\`\`\`python

def calcular_kirkbride(

    Zf,

    Xd,

    Xw,

    indice_cl,

    indice_cp,

    destilado_total,

    waste_total,

    npr,

):

    ...

\`\`\`

Cada función debe devolver datos numéricos estructurados.

La UI únicamente debe:

\`\`\`text

leer valores

→ llamar función

→ guardar resultado

→ formatear procedimiento

→ mostrar resultado

\`\`\`

**---**

**#** **20. Almacenamiento de resultados**

Ampliar \`almacen_variables\` con valores numéricos reutilizables:

\`\`\`python

almacen_variables["Zf"]

almacen_variables["Xd"]

almacen_variables["Xw"]

almacen_variables["alimentado_total"]

almacen_variables["destilado_total"]

almacen_variables["waste_total"]

almacen_variables["indice_cl"]

almacen_variables["indice_cp"]

almacen_variables["volatilidad_relativa"]

almacen_variables["alfa_clcp"]

almacen_variables["NMET"]

almacen_variables["theta"]

almacen_variables["Rmin"]

almacen_variables["R_operacion"]

almacen_variables["X_Gilliland"]

almacen_variables["Y_Gilliland"]

almacen_variables["N_continuo"]

almacen_variables["NET"]

almacen_variables["eficiencia_porcentaje"]

almacen_variables["eta"]

almacen_variables["NPT_continuo"]

almacen_variables["NPR_continuo"]

almacen_variables["NPR"]

almacen_variables["kirkbride"]

\`\`\`

No es obligatorio mantener un diccionario global a largo plazo si una refactorización más limpia es posible.

**---**

**#** **21. Validaciones adicionales del proyecto**

Además de Gilliland y Kirkbride, implementar las mejoras ya señaladas por el \`README.md\`:

\- evitar divisiones entre cero;

\- manejo explícito de ausencia de convergencia;

\- pruebas unitarias;

\- exportación de resultados;

\- ordenamiento de sustancias por volatilidad.

Validar especialmente:

\`\`\`text

x / total

Ki_i / Ki_CP

D_CL / D_CP

W_CP / W_CL

log(argumento)

log(alpha_CLCP)

alpha_i - theta

1 - Y

sqrt(X)

NPT_continuo / eta

z_CPf / z_CLf

x_CLW / x_CPD

W / D

\`\`\`

**---**

**#** **22. Pruebas unitarias**

Crear pruebas para:

\`\`\`text

composiciones

balances

Antoine

Tboil puro

ordenamiento por volatilidad

temperaturas de burbuja

Ki

volatilidades relativas

Fenske / NMET

Underwood / theta

Rmin

Gilliland

eficiencia global

NPR

Kirkbride

posición de alimentación

\`\`\`

Para Gilliland verificar al menos:

\`\`\`text

R > Rmin

0 < X < 1

0 <= Y < 1

N >= Nmin

\`\`\`

y los comportamientos límite:

\`\`\`text

R cercano a Rmin -> N muy grande

R muy grande -> N se aproxima a Nmin

\`\`\`

Para eficiencia verificar:

```text
0 < eficiencia_porcentaje <= 100
0 < eta <= 1

NPT_continuo = N_continuo - 1
NPR_continuo = NPT_continuo / eta
NPR = ceil(NPR_continuo)

NPR >= ceil(NPT_continuo)
```

Para Kirkbride verificar:

\`\`\`text

NP_ZE + NP_ZA = NPR

\`\`\`

tanto en resultado continuo como en la asignación entera.

**---**

**#** **23. Exportación**

La exportación debe incluir, cuando estén disponibles:

\`\`\`text

componentes ordenados

presión

flujos por componente

Zf

Xd

Xw

CL

CP

temperaturas de burbuja

Ki

volatilidades relativas

NMET

theta

Rmin

R operacional

X de Gilliland

Y de Gilliland

N continuo

NET

NPT continuo

eficiencia global (%)

eta

NPR continuo

NPR

K de Kirkbride

NP_ZE

NP_ZA

plato de alimentación

\`\`\`

No volver a ejecutar cálculos para exportar.

**---**

**#** **24. Resultado esperado**

Al finalizar esta fase:

\`\`\`text

Fenske

  ↓

NMET

  ↓

Underwood

  ↓

Rmin

  ↓

R operacional

  ↓

Gilliland

  ↓

N continuo / NET

  ↓

NPT = N - 1

  ↓

Eficiencia global de platos

  ↓

NPR

  ↓

Kirkbride

  ↓

NP_ZE / NP_ZA

  ↓

plato de alimentación

\`\`\`

El proyecto debe conservar su naturaleza multicomponente y reutilizar los resultados ya calculados.

Gilliland debe completar realmente la parte \`G\` del método FUG.

Kirkbride debe ejecutarse después de Gilliland y del cálculo de eficiencia, utilizando \`NPR\` y las composiciones multicomponente reales del repositorio.
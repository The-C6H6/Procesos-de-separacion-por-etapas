# Agente modular — FUG completo: Fenske + Underwood + Gilliland + eficiencia + Kirkbride

## Objetivo

Implementar y consolidar el método FUG multicomponente dentro del proyecto:

`The-C6H6/Procesos-de-separacion-por-etapas`

Tomar como referencia funcional el proyecto previo:

`The-C6H6/FUG-Destilacion`

Antes de modificar código, revisar mediante GitHub MCP, cuando existan:

```text
README.md
main.py
composiciones.py
antoine.py
ecs_uderwood.py
UI/acciones.py
UI/dropdowns.py
UI/distribucion_pagina.py
```

No reescribir el proyecto desde cero.

La implementación debe conservar la lógica ya desarrollada para:

```text
entradas multicomponente
        ↓
balances por componente
        ↓
Zf[], Xd[], Xw[]
        ↓
temperaturas de burbuja
        ↓
Ki
        ↓
volatilidades relativas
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
```

y completar:

```text
Rmin + Roperacion
        ↓
Gilliland
        ↓
N teórico a reflujo operacional
        ↓
NPT = N - 1
        ↓
eficiencia global
        ↓
NPR = número de platos reales
        ↓
Kirkbride
        ↓
reparto de platos
        ↓
posición estimada de alimentación
```

---

# 1. Naturaleza multicomponente

FUG es un método multicomponente.

No sustituir la estructura actual por variables escalares de McCabe–Thiele como:

```text
F
zF
xD
xW
```

El proyecto debe trabajar con:

```text
alimentado_total
destilado_total
waste_total

Fi[]
Di[]
Wi[]

Zf[]
Xd[]
Xw[]

indice_cl
indice_cp
```

y con una representación consistente de cada componente.

---

# 2. Representación unificada por componente

Para evitar desalineamientos de índices, mantener cada componente unido a todos sus datos.

Ejemplo conceptual:

```python
componentes = [
    {
        "sustancia": nombre,
        "Fi": Fi,
        "Di": Di,
        "Wi": Wi,
        "Zf": Zf,
        "Xd": Xd,
        "Xw": Xw,
        "Tboil": Tboil,
        "Ki": Ki,
        "alpha": alpha,
    }
]
```

La regla obligatoria es:

```text
índice i = mismo componente en todas las estructuras
```

No permitir que:

```text
sustancias[i]
Fi[i]
Di[i]
Wi[i]
Zf[i]
Xd[i]
Xw[i]
Ki[i]
alpha[i]
```

representen sustancias diferentes.

---

# 3. Selección explícita de componentes clave

## 3.1 Regla principal

La aplicación **no debe inferir automáticamente** cuál es el componente clave ligero ni cuál es el componente clave pesado mediante umbrales de composición.

El usuario debe seleccionar explícitamente:

```text
CL = componente clave ligero
CP = componente clave pesado
```

Esta selección será la fuente de verdad para:

```text
Fenske
Underwood
Kirkbride
```

Gilliland utilizará los resultados derivados previamente y no volverá a seleccionar componentes clave.

---

## 3.2 Interfaz

Después de definir los componentes de la mezcla, mostrar:

```text
Dropdown: Componente clave ligero (CL)
Dropdown: Componente clave pesado (CP)
```

Las opciones deben incluir únicamente los componentes presentes en la mezcla actual.

Ejemplo conceptual:

```python
ft.Dropdown(
    label="Componente clave ligero (CL)",
    options=[
        ft.dropdown.Option(nombre)
        for nombre in componentes_seleccionados
    ],
)

ft.Dropdown(
    label="Componente clave pesado (CP)",
    options=[
        ft.dropdown.Option(nombre)
        for nombre in componentes_seleccionados
    ],
)
```

No utilizar `TextField` libre para escribir los nombres.

Esto evita:

```text
errores ortográficos
nombres inexistentes
diferencias de mayúsculas/minúsculas
selección de componentes fuera de la mezcla
```

---

## 3.3 Validaciones de CL y CP

Antes de ejecutar Fenske:

```text
CL seleccionado
CP seleccionado

CL != CP

CL pertenece a la mezcla
CP pertenece a la mezcla
```

Si no se seleccionaron ambos:

```text
Seleccione el componente clave ligero y el componente clave pesado.
```

Si:

```text
CL == CP
```

mostrar:

```text
El componente clave ligero y el componente clave pesado deben ser diferentes.
```

Después de calcular volatilidades, validar además:

```text
alpha_CL > alpha_CP
```

o, cuando la referencia sea CP:

```text
alpha_CL/CP > 1
```

Si no se cumple:

```text
El componente seleccionado como clave ligero no es más volátil que el componente clave pesado. Revise la selección.
```

No intercambiar CL y CP automáticamente.

---

## 3.4 Obtención de índices

Después de seleccionar:

```text
nombre_cl
nombre_cp
```

localizar:

```python
indice_cl = next(
    i for i, componente in enumerate(componentes)
    if componente["sustancia"] == nombre_cl
)

indice_cp = next(
    i for i, componente in enumerate(componentes)
    if componente["sustancia"] == nombre_cp
)
```

Validar:

```text
indice_cl != None
indice_cp != None

indice_cl != indice_cp

0 <= indice_cl < numero_componentes
0 <= indice_cp < numero_componentes
```

Guardar:

```python
almacen_variables["nombre_cl"] = nombre_cl
almacen_variables["nombre_cp"] = nombre_cp

almacen_variables["indice_cl"] = indice_cl
almacen_variables["indice_cp"] = indice_cp
```

No volver a inferir CL y CP más adelante.

---

## 3.5 Eliminar selección automática anterior

Eliminar o dejar de utilizar lógica equivalente a:

```python
for i, composicion in enumerate(destilado_individual):
    if composicion < 0.08:
        indice_cl = i
        ...
        break
```

o:

```python
for i, composicion in enumerate(waste_individual):
    if composicion > 0.08:
        indice_cp = i
        ...
        break
```

No utilizar:

```text
0.08
5 %
8 %
```

ni otros límites de recuperación como criterio para identificar CL o CP.

Las especificaciones de recuperación pertenecen al problema de separación; no determinan automáticamente la identidad de los componentes clave.

---

# 4. Corrección obligatoria de índices

Revisar especialmente cualquier lógica como:

```python
enumerate(..., start=-1)
```

si el índice resultante se utiliza después para acceder a otras listas.

Preferir índices naturales:

```python
for i, valor in enumerate(lista):
    ...
```

Los índices deben mantener siempre:

```text
sustancia[i]
Fi[i]
Di[i]
Wi[i]
Zf[i]
Xd[i]
Xw[i]
Ki[i]
alpha[i]
```

sin desplazamientos.

---

# 5. Corrección obligatoria de variables CL y CP

Una vez conocidos:

```text
indice_cl
indice_cp
```

obtener todas las variables directamente desde esos índices.

Ejemplo:

```python
z_clf = Zf[indice_cl]
z_cpf = Zf[indice_cp]

x_cld = Xd[indice_cl]
x_cpd = Xd[indice_cp]

x_clw = Xw[indice_cl]
x_cpw = Xw[indice_cp]

D_cl = destilado_individual[indice_cl]
D_cp = destilado_individual[indice_cp]

W_cl = waste_individual[indice_cl]
W_cp = waste_individual[indice_cp]
```

La correspondencia correcta es:

```text
D_cl -> destilado
D_cp -> destilado

W_cl -> residuo
W_cp -> residuo
```

Nunca utilizar:

```python
D_cp = waste_individual[indice_cp]
```

Si `D_cp` representa el clave pesado en el destilado, debe provenir de:

```python
D_cp = destilado_individual[indice_cp]
```

---

# 6. Componentes no clave

El método debe soportar más de un componente no clave.

Cuando sea necesario recorrerlos:

```python
for i in range(numero_componentes):
    if i in (indice_cl, indice_cp):
        continue

    # procesar componente no clave
```

No detener el procesamiento después del primer componente no clave cuando la ecuación requiera considerar todos.

---

# 7. Guardar resultados actuales como valores numéricos

## 7.1 NMET

Además del texto de procedimiento:

```python
almacen_variables["NMET"] = NMET
```

donde:

```text
NMET = Nmin
```

No volver a calcular Fenske dentro de Gilliland.

---

## 7.2 Composiciones y flujos

Después de calcular composiciones:

```python
almacen_variables["Zf"] = composiciones["Zf"]
almacen_variables["Xd"] = composiciones["Xd"]
almacen_variables["Xw"] = composiciones["Xw"]

almacen_variables["alimentado_total"] = composiciones["alimentado_total"]
almacen_variables["destilado_total"] = composiciones["destilado_total"]
almacen_variables["waste_total"] = composiciones["waste_total"]
```

Conservar también:

```python
almacen_variables["nombre_cl"] = nombre_cl
almacen_variables["nombre_cp"] = nombre_cp
almacen_variables["indice_cl"] = indice_cl
almacen_variables["indice_cp"] = indice_cp
```

---

## 7.3 Rmin

La función `R_min(...)` debe devolver el resultado numérico además del procedimiento.

Ejemplo:

```python
texto_rmin, valor_rmin = R_min(...)
```

Después:

```python
almacen_variables["Rmin"] = valor_rmin
```

No extraer números desde texto formateado.

---

# 8. Ordenamiento automático por volatilidad

Ordenar los componentes:

```text
más volátil -> menos volátil
```

a partir de la temperatura de ebullición pura a la presión del sistema.

La ecuación de Antoine utilizada por el proyecto es:

```text
ln(Psat [kPa]) = A - B/(T + C)
```

Para cada componente:

```text
Psat_i(Tboil_i) = P_sistema
```

por lo tanto:

```text
Tboil_i = B_i/(A_i - ln(P_sistema)) - C_i
```

Validar:

```text
A_i - ln(P_sistema) != 0
```

y el rango de validez de Antoine.

Los campos:

```text
t_min
t_max
```

son límites de validez de Antoine.

No tratarlos como puntos de ebullición.

---

## 8.1 Ordenamiento seguro

Ordenar la estructura completa:

```python
{
    "sustancia": nombre,
    "Fi": Fi,
    "Di": Di,
    "Wi": Wi,
    "Zf": Zf,
    "Xd": Xd,
    "Xw": Xw,
    "Tboil": Tboil,
}
```

por:

```text
Tboil ascendente
```

No ordenar solamente los nombres.

Después del ordenamiento deben permanecer sincronizados:

```text
sustancia
Fi
Di
Wi
Zf
Xd
Xw
A
B
C
Ki
alpha
```

---

## 8.2 Ordenamiento no significa seleccionar claves

Mantener explícitamente:

```text
ordenar por volatilidad != seleccionar automáticamente CL y CP
```

El ordenamiento puede utilizarse para cálculos y presentación.

La identidad de CL y CP siempre debe provenir de los `Dropdown` del usuario.

Después de reordenar, localizar nuevamente `indice_cl` e `indice_cp` mediante:

```text
nombre_cl
nombre_cp
```

No reutilizar índices antiguos si la posición cambió.

---

# 9. Cambio de componentes después de seleccionar claves

Si el usuario:

```text
agrega un componente
elimina un componente
cambia una sustancia
limpia el formulario
```

actualizar las opciones de CL y CP.

Si la selección previa ya no existe:

```text
invalidar CL
invalidar CP
```

No conservar índices o nombres obsoletos.

---

# 10. Validación de q

La aplicación **no debe rechazar q <= 0 únicamente por su signo**.

Interpretación:

```text
q > 1       -> líquido subenfriado
q = 1       -> líquido saturado
0 < q < 1   -> mezcla líquido-vapor
q = 0       -> vapor saturado
q < 0       -> vapor sobrecalentado
```

Validar únicamente que `q`:

```text
haya sido proporcionado
pueda convertirse a float
sea real y finito
```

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

Prueba obligatoria:

```text
q = 0
```

Debe permitir:

```text
Underwood
theta
Rmin
Gilliland
```

si el resto de datos es válido.

---

# 11. Fenske

Fenske debe utilizar exactamente los CL y CP seleccionados por el usuario.

No volver a buscarlos ni inferirlos.

Usar las variables correspondientes:

```text
x_CL,D
x_CP,D
x_CL,W
x_CP,W
alpha_CL/CP
```

Ejemplo de forma general:

```text
Nmin =
ln[
    (x_CL,D / x_CP,D)
    *
    (x_CP,W / x_CL,W)
]
/
ln(alpha_CL/CP)
```

Guardar:

```python
almacen_variables["NMET"] = NMET
```

Validar todos los denominadores y argumentos de logaritmos.

---

# 12. Underwood

Underwood debe conservar la misma selección:

```text
CL
CP
```

No recalcular ni sustituir los componentes clave.

La ecuación debe considerar todos los componentes de la mezcla según la formulación existente del proyecto.

Conservar:

```text
theta
Rmin
```

como valores numéricos.

Guardar:

```python
almacen_variables["theta"] = theta
almacen_variables["Rmin"] = Rmin
```

---

# 13. Correlación de Gilliland

Utilizar:

```text
Y = (N - Nmin)/(N + 1)
```

con:

```text
X = (R - Rmin)/(R + 1)
```

y la aproximación:

```text
Y =
1 - exp(
    ((1 + 54.4*X)/(11 + 117.2*X))
    * ((X - 1)/(X**0.5))
)
```

donde:

```text
N     = número de etapas teóricas a reflujo operacional
Nmin  = número mínimo de etapas calculado por Fenske
R     = relación de reflujo operacional
Rmin  = relación de reflujo mínimo calculada por Underwood
```

En el proyecto:

```text
Nmin = almacen_variables["NMET"]
Rmin = almacen_variables["Rmin"]
```

---

# 14. Relación de reflujo operacional

Añadir:

```text
Dropdown:
- R directo
- Múltiplo de Rmin

TextField:
- valor correspondiente
```

## R directo

```text
R = valor_usuario
R > Rmin
```

## Múltiplo

```text
R = k_R * Rmin
k_R > 1
```

No pedir `Rmin` nuevamente.

---

# 15. Validaciones de Gilliland

Exigir:

```text
R > Rmin
R >= 0
Rmin >= 0
Nmin > 0
```

Calcular:

```text
X = (R - Rmin)/(R + 1)
```

y validar:

```text
0 < X < 1
```

No evaluar la correlación cuando:

```text
X = 0
```

porque aparece:

```text
sqrt(X)
```

en el denominador.

Interpretación:

```text
R -> Rmin+    => N -> infinito
R -> infinito => N -> Nmin
```

Validar además:

```text
0 <= Y < 1
```

y que todos los resultados sean finitos.

---

# 16. Despeje de N en Gilliland

Partir de:

```text
Y = (N - Nmin)/(N + 1)
```

Despejar:

```text
Y*(N + 1) = N - Nmin

Y*N + Y = N - Nmin

N*(1-Y) = Nmin + Y

N = (Nmin + Y)/(1-Y)
```

Implementar:

```python
N_continuo = (Nmin + Y) / (1 - Y)
```

Conservar:

```text
N_continuo
```

Para mostrar el resultado entero de Gilliland:

```python
NET = math.ceil(N_continuo)
```

Guardar:

```python
almacen_variables["X_Gilliland"] = X
almacen_variables["Y_Gilliland"] = Y
almacen_variables["N_continuo"] = N_continuo
almacen_variables["NET"] = NET
almacen_variables["R_operacion"] = R
```

---

# 17. Eficiencia global de platos

Gilliland devuelve etapas teóricas.

Según la convención de los problemas de referencia:

```text
NPT_continuo = N_continuo - 1
```

Después aplicar la eficiencia global.

Mantener:

```text
NMET = etapas teóricas mínimas a reflujo total
N_continuo = resultado continuo de Gilliland
NET = ceil(N_continuo)
NPT_continuo = N_continuo - 1
```

`NET` puede mostrarse como referencia.

No utilizar `NET` para calcular `NPR`.

Aplicar la eficiencia sobre:

```text
NPT_continuo
```

para evitar doble redondeo.

---

## 17.1 Entrada de eficiencia

Añadir:

```python
ft.TextField(
    label="Eficiencia global de platos (%)",
    hint_text="Ejemplo: 65",
    keyboard_type=ft.KeyboardType.NUMBER,
)
```

El usuario introduce porcentaje:

```text
65   -> 65 %
70   -> 70 %
85.5 -> 85.5 %
100  -> 100 %
```

No interpretar:

```text
0.65
```

como `65 %`.

---

## 17.2 Validación

Exigir:

```text
TextField no vacío
valor convertible a float
0 < eficiencia_porcentaje <= 100
```

Convertir:

```text
eta = eficiencia_porcentaje / 100
```

Validar:

```text
0 < eta <= 1
```

Si falla:

```text
no calcular NPR
no ejecutar Kirkbride
mostrar error
mantener la aplicación abierta
```

---

## 17.3 Platos reales

Calcular:

```text
NPT_continuo = N_continuo - 1

NPR_continuo = NPT_continuo / eta

NPR = ceil(NPR_continuo)
```

Por lo tanto:

```text
NPR = ceil((N_continuo - 1)/eta)
```

Ejemplo:

```python
eta = eficiencia_porcentaje / 100.0

NPT_continuo = N_continuo - 1.0

NPR_continuo = NPT_continuo / eta

NPR = math.ceil(NPR_continuo)
```

Validar:

```text
eta > 0
N_continuo > 1
NPT_continuo > 0
```

Guardar:

```python
almacen_variables["eficiencia_porcentaje"] = eficiencia_porcentaje
almacen_variables["eta"] = eta
almacen_variables["NPT_continuo"] = NPT_continuo
almacen_variables["NPR_continuo"] = NPR_continuo
almacen_variables["NPR"] = NPR
```

---

# 18. Procedimiento de Gilliland y eficiencia

Mostrar:

```text
CORRELACIÓN DE GILLILAND

Nmin = NMET = ...
Rmin = ...
Roperacion = ...

X = (R - Rmin)/(R + 1)
X = ...

Y = 1 - exp[
    ((1 + 54.4X)/(11 + 117.2X))
    * ((X - 1)/sqrt(X))
]
Y = ...

Y = (N - Nmin)/(N + 1)

N = (Nmin + Y)/(1-Y)

N continuo = ...
NET = ceil(N) = ...

EFICIENCIA GLOBAL DE PLATOS

NPT continuo = N continuo - 1
NPT continuo = ...

Eficiencia = ... %

eta = eficiencia / 100
eta = ...

NPR continuo = NPT continuo / eta
NPR continuo = ...

NPR = ceil(NPR continuo)
NPR = ... platos reales
```

No ocultar la eficiencia.

No utilizar una eficiencia por defecto.

---

# 19. Kirkbride

Después de Gilliland y eficiencia, implementar:

```text
NP_ZE / NP_ZA =

[
    (z_CPf / z_CLf)
    * (x_CLW / x_CPD)^2
    * (W / D)
]^0.206
```

donde:

```text
NP_ZE = platos asignados a zona de enriquecimiento
NP_ZA = platos asignados a zona de agotamiento

z_CPf = fracción mol de CP en alimentación
z_CLf = fracción mol de CL en alimentación

x_CLW = fracción mol de CL en residuo
x_CPD = fracción mol de CP en destilado

W = flujo molar total de residuo
D = flujo molar total de destilado
```

---

# 20. Mapeo de Kirkbride

Utilizar exactamente los CL y CP seleccionados por el usuario:

```text
z_CLf = Zf[indice_cl]
z_CPf = Zf[indice_cp]

x_CLW = Xw[indice_cl]
x_CPD = Xd[indice_cp]

W = waste_total
D = destilado_total
```

No volver a identificar componentes clave dentro de Kirkbride.

---

# 21. Total de platos de Kirkbride

Ejecutar Kirkbride después de eficiencia:

```text
N_total = NPR
```

Secuencia:

```text
Fenske     -> Nmin
Underwood  -> Rmin
Gilliland  -> N_continuo / NET
Eficiencia -> NPR
Kirkbride  -> distribución y alimentación
```

Esta V1 utiliza una sola eficiencia global uniforme.

---

# 22. Factor de Kirkbride

Definir:

```text
K_Kirkbride =

[
    (z_CPf/z_CLf)
    * (x_CLW/x_CPD)^2
    * (W/D)
]^0.206
```

Validar:

```text
z_CLf > 0
x_CPD > 0
D > 0
W >= 0
NPR > 0
```

Comprobar que el argumento de la potencia sea:

```text
>= 0
```

y finito.

---

# 23. Sistema 2x2 de Kirkbride

Usar:

```text
NP_ZE / NP_ZA = K_Kirkbride
```

equivalente a:

```text
NP_ZE - K_Kirkbride*NP_ZA = 0
```

con:

```text
NP_ZE + NP_ZA = NPR
```

Forma matricial:

```text
[ 1   -K ] [ NP_ZE ]   [ 0   ]
[ 1    1 ] [ NP_ZA ] = [ NPR ]
```

La solución algebraica es:

```text
NP_ZA = NPR/(1+K)

NP_ZE = K*NPR/(1+K)
```

Guardar:

```text
NP_ZE_continuo
NP_ZA_continuo
```

---

# 24. Conversión entera de Kirkbride

No redondear ambas zonas independientemente si eso rompe:

```text
NP_ZE + NP_ZA = NPR
```

Ejemplo:

```python
NP_ZE_entero = round_controlado(NP_ZE_continuo)

NP_ZA_entero = NPR - NP_ZE_entero
```

Validar:

```text
NP_ZE_entero >= 0
NP_ZA_entero >= 1

NP_ZE_entero + NP_ZA_entero == NPR
```

Conservar también los valores continuos.

---

# 25. Plato de alimentación

Adoptar:

```text
los platos se numeran desde arriba comenzando en 1

NP_ZE_entero = platos estrictamente por encima de alimentación

NP_ZA_entero = alimentación + zona de agotamiento

NP_ZE_entero + NP_ZA_entero = NPR
```

Entonces:

```text
plato_alimentacion_desde_arriba =
    NP_ZE_entero + 1
```

y:

```text
plato_alimentacion_desde_abajo =
    NP_ZA_entero
```

Mostrar esta convención en el procedimiento.

---

# 26. Procedimiento de Kirkbride

Mostrar:

```text
LOCALIZACIÓN DE ALIMENTACIÓN — KIRKBRIDE

Clave ligero: ...
Clave pesado: ...

z_CLf = ...
z_CPf = ...

x_CLW = ...
x_CPD = ...

W = ...
D = ...

NET = ...
Eficiencia = ... %
NPR = ...

K =
[(z_CPf/z_CLf)*(x_CLW/x_CPD)^2*(W/D)]^0.206

K = ...

Sistema:

NP_ZE - K*NP_ZA = 0
NP_ZE + NP_ZA = NPR

Resultado continuo:

NP_ZE = ...
NP_ZA = ...

Resultado entero:

NP_ZE = ...
NP_ZA = ...

Plato de alimentación desde arriba = ...
Plato de alimentación desde abajo = ...
```

---

# 27. Arquitectura

No implementar Gilliland ni Kirkbride directamente dentro de callbacks Flet.

Crear funciones matemáticas independientes.

Ejemplo:

```python
def calcular_gilliland(nmin, rmin, r_operacion):
    ...
```

```python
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
```

La UI debe limitarse a:

```text
leer
↓
validar
↓
llamar solver
↓
guardar resultado
↓
formatear procedimiento
↓
mostrar
```

---

# 28. Almacenamiento de resultados

Mantener disponibles:

```python
almacen_variables["Zf"]
almacen_variables["Xd"]
almacen_variables["Xw"]

almacen_variables["alimentado_total"]
almacen_variables["destilado_total"]
almacen_variables["waste_total"]

almacen_variables["nombre_cl"]
almacen_variables["nombre_cp"]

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
```

No es obligatorio conservar un diccionario global si puede sustituirse posteriormente por una estructura más limpia.

---

# 29. Validaciones numéricas adicionales

Validar especialmente:

```text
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
```

Evitar divisiones por cero.

Manejar explícitamente ausencia de convergencia.

No mostrar traceback técnico al usuario.

---

# 30. Pruebas unitarias

Crear pruebas para:

```text
composiciones
balances

selección explícita CL
selección explícita CP

CL != CP

CL más volátil que CP

sincronización de índices

D_cl desde destilado
D_cp desde destilado
W_cl desde residuo
W_cp desde residuo

múltiples componentes no clave

ordenamiento sin desalinear datos

Antoine
Tboil puro

temperaturas de burbuja

Ki
volatilidades relativas

Fenske / NMET

Underwood / theta

Rmin

q = 0

Gilliland

eficiencia global

NPR

Kirkbride

posición de alimentación
```

Para Gilliland verificar:

```text
R > Rmin

0 < X < 1

0 <= Y < 1

N >= Nmin
```

y:

```text
R cercano a Rmin -> N muy grande

R muy grande -> N se aproxima a Nmin
```

Para eficiencia:

```text
0 < eficiencia_porcentaje <= 100

0 < eta <= 1

NPT_continuo = N_continuo - 1

NPR_continuo = NPT_continuo / eta

NPR = ceil(NPR_continuo)

NPR >= ceil(NPT_continuo)
```

Para Kirkbride:

```text
NP_ZE + NP_ZA = NPR
```

en los resultados continuo y entero.

---

# 31. Exportación

La exportación debe incluir, cuando existan:

```text
componentes ordenados

presión

flujos por componente

Zf
Xd
Xw

CL seleccionado
CP seleccionado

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
```

No volver a ejecutar los cálculos para exportar.

Reutilizar los resultados ya calculados.

---

# 32. Resultado esperado

El flujo final de FUG debe quedar:

```text
Usuario introduce componentes y flujos
        ↓
balances
        ↓
Zf / Xd / Xw
        ↓
ordenamiento por volatilidad
        ↓
usuario selecciona CL
        ↓
usuario selecciona CP
        ↓
validación CL != CP
        ↓
validación CL más volátil que CP
        ↓
guardar indice_cl / indice_cp
        ↓
temperaturas de burbuja
        ↓
Ki
        ↓
volatilidades relativas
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
        ↓
R operacional
        ↓
Gilliland
        ↓
N continuo / NET
        ↓
NPT = N - 1
        ↓
eficiencia global
        ↓
NPR
        ↓
Kirkbride
        ↓
NP_ZE / NP_ZA
        ↓
plato de alimentación
        ↓
procedimiento
        ↓
exportación
```

---

# Regla final

La selección de:

```text
CL
CP
```

debe realizarla explícitamente el usuario.

La aplicación debe:

```text
validar
localizar
guardar
reutilizar
```

esa selección.

No volver a inferir componentes clave mediante umbrales de composición.

Fenske, Underwood y Kirkbride deben utilizar exactamente la misma identidad de CL y CP durante todo el cálculo.

Gilliland debe reutilizar los resultados numéricos previos sin reidentificar componentes.

El proyecto debe conservar su naturaleza multicomponente y no duplicar cálculos ya realizados.

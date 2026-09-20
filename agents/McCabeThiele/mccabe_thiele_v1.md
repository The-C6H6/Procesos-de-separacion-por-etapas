# Agente modular — McCabe–Thiele V1

## Objetivo

Implementar el solver binario de McCabe–Thiele dentro del proyecto:

`The-C6H6/Procesos-de-separacion-por-etapas`

El solver debe poder trabajar con dos modos de equilibrio seleccionables por el usuario:

```text
Ideal
No ideal
```

La lógica de McCabe–Thiele debe ser común para ambos casos.

El módulo de McCabe–Thiele **no debe reimplementar** las ecuaciones completas de equilibrio.

Debe reutilizar los módulos existentes:

```text
@agents/IDEAL/equilibrio_ideal.md
@agents/NO_IDEAL/equilibrio_no_ideal.md
```

El módulo de equilibrio seleccionado debe proporcionar a McCabe–Thiele los datos necesarios para construir:

```text
curva x-y
curva T-x-y
función y_equilibrio(x)
temperatura de burbuja
temperatura de rocío
```

---

# 1. Alcance de V1

Resolver problemas binarios cuando el usuario proporciona:

```text
Sustancia A
Sustancia B
Modelo de equilibrio: Ideal / No ideal

P
F
zF
tF
xD
xW

Rop directo
o
múltiplo de Rmin
```

donde:

```text
P  = presión total del sistema
F  = flujo molar de alimentación
zF = fracción mol del componente más volátil en alimentación
tF = temperatura de alimentación
xD = fracción mol del componente más volátil en destilado
xW = fracción mol del componente más volátil en fondos
```

La aplicación debe calcular:

```text
D
W
equilibrio x-y
equilibrio T-x-y
t_burbuja
t_rocio
estado térmico de la alimentación
q
línea de alimentación
Rmin
Rop
LOZE
LOZA
número de etapas teóricas
número de platos teóricos físicos
plato de alimentación
gráfica McCabe–Thiele
procedimiento
```

---

# 2. Selector de modelo de equilibrio

Añadir a la interfaz un `Dropdown`:

```text
Modelo de equilibrio

- Ideal
- No ideal
```

La selección debe reutilizar:

```text
@agents/IDEAL/equilibrio_ideal.md
@agents/NO_IDEAL/equilibrio_no_ideal.md
```

McCabe–Thiele debe consumir una interfaz común de equilibrio.

Ejemplo conceptual:

```python
equilibrio = resolver_equilibrio(
    modelo=modelo_equilibrio,
    sustancia_a=sustancia_a,
    sustancia_b=sustancia_b,
    presion=P,
)
```

El resultado debe proporcionar, como mínimo:

```python
{
    "x": [...],
    "y": [...],
    "T": [...],
    "y_equilibrio": callable,
    "bubble_temperature": callable,
    "dew_temperature": callable,
}
```

No duplicar dentro de McCabe–Thiele las ecuaciones ya definidas en los módulos ideal y no ideal.

---

# 3. Modelo ideal

Cuando:

```text
modelo = Ideal
```

usar:

```text
K_i = Psat_i / P
```

y la curva `x-y` del módulo ideal.

---

# 4. Modelo no ideal

Cuando:

```text
modelo = No ideal
```

usar:

```text
K_i = gamma_i * Psat_i / P
```

donde los coeficientes de actividad deben obtenerse mediante el modelo especificado por:

```text
@agents/NO_IDEAL/equilibrio_no_ideal.md
```

La misma selección Ideal / No ideal debe utilizarse de forma consistente en:

```text
curva x-y
curva T-x-y
temperatura de burbuja
temperatura de rocío
flash de alimentación
Rmin
escalonamiento McCabe–Thiele
```

No mezclar una curva no ideal con un flash ideal.

---

# 5. Sustancia A y sustancia B

El solver trabaja internamente con:

```text
A = componente más volátil
B = componente menos volátil
```

El usuario puede seleccionar las sustancias en cualquier orden.

La aplicación debe determinar cuál es más volátil a la presión de operación.

No depender únicamente del orden visual del `Dropdown`.

Si:

```text
sustancia_A == sustancia_B
```

detener el cálculo y mostrar:

```text
Las sustancias A y B deben ser diferentes.
```

---

# 6. Presión del sistema

La presión debe ser una entrada explícita:

```text
P [kPa]
```

El `TextField` para ingresar la presión debe tener por defecto el valor inicial de:

```text
101.325 kPa
```

pero el usuario puede editarlo libremente.

No fijar internamente:

```text
P = 101.325 kPa
```

Utilizar siempre el valor actual introducido en el `TextField`.

Validar:

```text
P > 0
```

Todos los cálculos termodinámicos deben utilizar la misma presión.

---

# 7. Datos termodinámicos

Obtener propiedades desde SQLite.

No crear diccionarios paralelos como fuente principal.

Consultar, según estén disponibles en el esquema real:

```text
constantes Antoine
Cp líquido
Cp vapor
calor latente
parámetros de actividad
peso molecular
```

Antes de implementar consultas:

```text
revisar el esquema real de SQLite
reutilizar las tablas existentes
no asumir nombres de columnas inexistentes
```

SQLite debe permanecer en modo de solo lectura.

---

# 8. Validaciones físicas obligatorias

Antes de calcular:

```text
F > 0
P > 0
0 <= xW < zF < xD <= 1
xD != xW
sustancia_A != sustancia_B
```

También validar:

```text
Rop > Rmin
```

cuando `Rop` ya pueda evaluarse.

---

# 9. Balance de materia

Resolver:

```text
F = D + W
F*zF = D*xD + W*xW
```

Despeje:

```text
D = F*(zF-xW)/(xD-xW)
W = F-D
```

Validar:

```text
D >= 0
W >= 0
```

---

# 10. Equilibrio T-x-y

Reutilizar el modelo seleccionado para calcular:

```text
T vs x,y
```

a la presión:

```text
P
```

La gráfica representa resultados calculados.

No extraer valores manualmente de la gráfica.

---

# 11. Temperaturas de burbuja y rocío de alimentación

Para:

```text
zF
```

calcular:

```text
t_burbuja(zF)
t_rocio(zF)
```

con el mismo modelo de equilibrio seleccionado.

Guardar ambos valores como datos numéricos reutilizables.

---

# 12. Tolerancias numéricas

Definir tolerancias explícitas.

Ejemplo:

```python
TOL = 1e-6
TEMP_TOL = 1e-4
```

No comparar floats mediante igualdad exacta.

No usar directamente:

```python
tF == t_burbuja
tF == t_rocio
q == 1
Rop == Rmin
```

Usar tolerancias:

```python
abs(a - b) <= tol
```

---

# 13. Estado térmico de la alimentación

Clasificar usando `TEMP_TOL`.

```text
tF < t_burbuja - TEMP_TOL
→ líquido subenfriado

abs(tF-t_burbuja) <= TEMP_TOL
→ líquido saturado

t_burbuja + TEMP_TOL < tF < t_rocio - TEMP_TOL
→ líquido + vapor

abs(tF-t_rocio) <= TEMP_TOL
→ vapor saturado

tF > t_rocio + TEMP_TOL
→ vapor sobrecalentado
```

---

# 14. Entalpías de referencia

Definir claramente:

```text
hlf = entalpía de la alimentación como líquido saturado
Hvf = entalpía de la alimentación como vapor saturado
hf  = entalpía real de la alimentación
```

Estas variables no deben cambiar de significado durante el cálculo.

---

# 15. Cpf

```text
Cpf = CpL_A*zF + CpL_B*(1-zF)
```

Obtener `CpL_A` y `CpL_B` desde SQLite.

---

# 16. Calor latente de alimentación

```text
lambda_f = lambda_A*zF + lambda_B*(1-zF)
```

Obtener los valores desde SQLite.

---

# 17. hlf

```text
hlf = Cpf*t_burbuja
```

---

# 18. Hvf

Definir primero la capacidad calorífica de la alimentación en fase vapor:

```text
Cpvf = CpV_A*zF + CpV_B*(1-zF)
```

Obtener `CpV_A` y `CpV_B` desde SQLite.

Usar como referencia de vapor saturado:

```text
Hvf = Cpvf*t_rocio + lambda_f
```

`Hvf` debe conservar su significado durante todo el cálculo.

**No sobrescribir `Hvf` durante el flash.**

---

# 19. hf — Líquido subenfriado

```text
hf = Cpf*tF
```

---

# 20. hf — Líquido saturado

```text
hf = hlf
```

---

# 21. hf — Mezcla líquido-vapor

Realizar flash a `tF`.

## Ideal

```text
K_i = Psat_i(tF)/P
```

## No ideal

```text
K_i = gamma_i * Psat_i(tF)/P
```

En modo no ideal, resolver de forma consistente:

```text
beta
x_i
y_i
gamma_i
```

No usar un flash ideal cuando el usuario seleccionó `No ideal`.

Resolver Rachford–Rice:

```text
zF*(K_A-1)/(1 + beta*(K_A-1))
+
(1-zF)*(K_B-1)/(1 + beta*(K_B-1))
= 0
```

con:

```text
0 < beta < 1
```

Después:

```text
xA = zF/(1 + beta*(K_A-1))
xB = (1-zF)/(1 + beta*(K_B-1))

yA = K_A*xA
yB = K_B*xB
```

Comprobar numéricamente:

```text
xA + xB ≈ 1
yA + yB ≈ 1
```

Si existe únicamente un pequeño error de punto flotante, normalizar:

```python
suma_x = xA + xB
xA = xA / suma_x
xB = xB / suma_x

suma_y = yA + yB
yA = yA / suma_y
yB = yB / suma_y
```

Si la desviación es grande, tratarla como error de convergencia y no ocultarla mediante normalización.

Para entalpías:

```text
CpL = CpL_A*xA + CpL_B*xB
CpV = CpV_A*yA + CpV_B*yB

lambda_V = lambda_A*yA + lambda_B*yB

hL = CpL*tF
hV = CpV*tF + lambda_V

hf = (1-beta)*hL + beta*hV
```

**Usar `hV`, no `Hvf`, para la fase vapor del flash.**

---

# 22. hf — Vapor saturado

```text
hf = Hvf
```

---

# 23. hf — Vapor sobrecalentado

Para la alimentación vapor, reutilizar:

```text
Cpvf = CpV_A*zF + CpV_B*(1-zF)
```

Después:

```text
hf = Hvf + Cpvf*(tF-t_rocio)
```

`Cpvf` no debe quedar sin definición.

---

# 24. Calidad térmica q

Calcular:

```text
q = (Hvf-hf)/(Hvf-hlf)
```

Validar:

```text
abs(Hvf-hlf) > TOL
```

Interpretación:

```text
q > 1       líquido subenfriado
q = 1       líquido saturado
0 < q < 1   líquido-vapor
q = 0       vapor saturado
q < 0       vapor sobrecalentado
```

---

# 25. Curva de equilibrio x-y

Usar la misma función:

```text
y_equilibrio(x)
```

para:

```text
gráfica x-y
Rmin
escalonamiento
```

No usar ecuaciones inconsistentes entre estas etapas.

---

# 26. Línea de alimentación

Si:

```text
abs(q-1) > TOL
```

usar:

```text
y_LA = (q/(q-1))*x - zF/(q-1)
```

Si:

```text
abs(q-1) <= TOL
```

la línea es vertical:

```text
x = zF
```

No evaluar `q/(q-1)` en este caso.

---

# 27. Cálculo de Rmin

Encontrar la intersección física entre:

```text
línea de alimentación
curva de equilibrio
```

## q distinto de 1

Resolver:

```text
y_equilibrio(x) - y_LA(x) = 0
```

## q aproximadamente igual a 1

Usar:

```text
x_pinch = zF
y_pinch = y_equilibrio(zF)
```

Aceptar únicamente raíces físicas:

```text
0 <= x_pinch <= 1
0 <= y_pinch <= 1
```

Si aparecen varias raíces, seleccionar la correspondiente al pinch relevante dentro del intervalo de separación entre `xW` y `xD`.

Si no existe una raíz física válida, detener el cálculo con un error controlado.

---

# 28. Recta de Rmin

Construir la recta desde:

```text
(xD,xD)
```

hasta:

```text
(x_pinch,y_pinch)
```

Calcular:

```text
m_Rmin = (y_pinch-xD)/(x_pinch-xD)

b_Rmin = xD - m_Rmin*xD

Rmin = xD/b_Rmin - 1
```

Validar denominadores y:

```text
b_Rmin > 0
Rmin >= 0
```

---

# 29. Relación de reflujo operacional

Permitir:

```text
R directo
Múltiplo de Rmin
```

## R directo

```text
Rop = valor introducido
```

## Múltiplo

```text
Rop = k*Rmin
k > 1
```

Usar:

```python
REFLUX_TOL = 1e-6
```

Si:

```text
Rop < Rmin - REFLUX_TOL
```

mostrar:

```text
Rop debe ser mayor que Rmin para que la columna pueda operar.
```

Si:

```text
abs(Rop-Rmin) <= REFLUX_TOL
```

mostrar:

```text
Rop debe ser mayor que Rmin para obtener un número finito de etapas.
```

No continuar con el escalonamiento.

---

# 30. LOZE

```text
m_LOZE = Rop/(Rop+1)

b_LOZE = xD/(Rop+1)

y_LOZE = m_LOZE*x + b_LOZE
```

---

# 31. Intersección LA–LOZE

Si:

```text
abs(q-1) > TOL
```

usar:

```text
x_interseccion =
    (zF*(Rop+1) + xD*(q-1))/(Rop+q)

y_interseccion =
    (Rop*zF + q*xD)/(Rop+q)
```

Si:

```text
abs(q-1) <= TOL
```

usar:

```text
x_interseccion = zF

y_interseccion =
    (Rop*zF + xD)/(Rop+1)
```

Validar denominadores.

---

# 32. LOZA

Debe pasar por:

```text
P1 = (xW,xW)
P2 = (x_interseccion,y_interseccion)
```

Calcular:

```text
m_LOZA =
    (y_interseccion-xW)/
    (x_interseccion-xW)

b_LOZA =
    xW - m_LOZA*xW

y_LOZA =
    m_LOZA*x + b_LOZA
```

Validar:

```text
abs(x_interseccion-xW) > TOL
```

---

# 33. Escalonamiento McCabe–Thiele

Inicializar:

```text
NET = 0

x_actual = xD
y_actual = xD
```

La gráfica solo representa resultados; el conteo debe hacerse matemáticamente.

---

# 34. Paso horizontal

Mantener:

```text
y = y_actual
```

Resolver:

```text
y_equilibrio(x_eq) - y_actual = 0
```

con:

```python
scipy.optimize.brentq
```

en un intervalo físico:

```text
0 <= x_eq <= 1
```

Guardar el segmento horizontal.

---

# 35. Conteo de etapa

Después del paso horizontal:

```text
NET += 1
```

---

# 36. Convención de etapas

Para V1 usar esta convención:

```text
- El condensador total no se considera una etapa de equilibrio ni un plato físico.

- Cada paso horizontal hacia la curva de equilibrio representa una etapa teórica.

- El rehervidor se considera una etapa teórica de equilibrio, pero no un plato físico de la torre.

- NET representa el número total de etapas teóricas según esta convención.

- Para obtener el número de platos teóricos físicos de la torre:

  NPT = NET - 1

  La resta de 1 corresponde al rehervidor, porque cuenta como etapa
  teórica pero no como plato físico.
```

Guardar:

```text
NPT = NET - 1
```

Validar:

```text
NET >= 1
NPT >= 0
```

Mostrar esta convención en el procedimiento.

No sumar ni restar etapas adicionales de manera implícita.

---

# 37. Plato de alimentación

Guardar la etapa en la que el escalonamiento cambia de:

```text
LOZE
```

a:

```text
LOZA
```

Definir:

```text
feed_stage
```

como la primera etapa que utiliza la línea de agotamiento después de cruzar la intersección de alimentación.

Mostrar la convención usada.

---

# 38. Selección de línea operacional

Si:

```text
x_eq > x_interseccion + TOL
```

usar `LOZE`.

Si:

```text
x_eq < x_interseccion - TOL
```

usar `LOZA`.

Si:

```text
abs(x_eq-x_interseccion) <= TOL
```

tratar el punto como transición de alimentación y aplicar la convención definida para `feed_stage`.

---

# 39. Paso vertical

Calcular:

```text
P_operacion = (x_eq,y_nuevo)
```

Guardar el segmento vertical.

Actualizar:

```text
x_actual = x_eq
y_actual = y_nuevo
```

---

# 40. Condición de salida

Después del paso horizontal:

```text
if x_eq <= xW + TOL:
```

considerar completada la última etapa y terminar.

---

# 41. Protecciones numéricas

Definir:

```python
MAX_STAGES = 500
```

Detener si:

```text
NET >= MAX_STAGES
```

También detener si:

```text
no existe raíz física;
aparece NaN o infinito;
el algoritmo deja de avanzar;
dos iteraciones consecutivas producen prácticamente el mismo estado.
```

---

# 42. Resultados

Mostrar como mínimo:

```text
Modelo de equilibrio
Sustancia más volátil
Sustancia menos volátil

P

D
W

t_burbuja
t_rocio

estado térmico
q

Rmin
Rop

NET
NPT
plato de alimentación
```

---

# 43. Gráfica McCabe–Thiele

Mostrar:

```text
curva de equilibrio
diagonal y=x
línea de alimentación
recta de Rmin
LOZE
LOZA
escalones
punto de alimentación
```

No recalcular únicamente para dibujar.

---

# 44. Procedimiento

Añadir una sección retráctil:

```text
Ver procedimiento
```

Mostrar:

```text
1. Balance de materia
2. Modelo de equilibrio seleccionado
3. T burbuja / rocío
4. Estado térmico
5. Entalpías
6. q
7. Línea de alimentación
8. Rmin
9. Rop
10. LOZE
11. LOZA
12. Escalonamiento
13. NET
14. NPT = NET - 1
15. Plato de alimentación
```

---

# 45. Exportación

Al finalizar permitir:

```text
Exportar PDF
Exportar Excel
Compartir
```

Incluir, cuando corresponda:

```text
datos de entrada
modelo de equilibrio
tabla de resultados
procedimiento
gráfica x-y
gráfica T-x-y
NET
NPT
plato de alimentación
```

No recalcular durante la exportación.

---

# 46. Pruebas mínimas

Crear pruebas para:

```text
balance de materia

modelo ideal
modelo no ideal

t_burbuja
t_rocio

clasificación térmica

q > 1
q = 1
0 < q < 1
q = 0
q < 0

flash ideal
flash no ideal

Rmin

Rop > Rmin
Rop = Rmin
Rop < Rmin

LOZE
LOZA

q = 1 con línea vertical

escalonamiento
NET
NPT = NET - 1
feed_stage
MAX_STAGES

sustancias repetidas
presión inválida
composiciones inválidas
```

---

# 47. Resultado esperado

```text
Usuario selecciona sustancias
        ↓
Usuario selecciona:
Ideal / No ideal
        ↓
Presión
        ↓
F, zF, tF, xD, xW
        ↓
Balance F → D + W
        ↓
Modelo de equilibrio seleccionado
        ↓
T-x-y + x-y
        ↓
t_burbuja / t_rocio
        ↓
estado térmico
        ↓
hf, hlf, Hvf
        ↓
q
        ↓
LA
        ↓
Rmin
        ↓
Rop
        ↓
LOZE
        ↓
LOZA
        ↓
escalonamiento
        ↓
NET
        ↓
NPT = NET - 1
        ↓
plato de alimentación
        ↓
procedimiento
        ↓
PDF / Excel / compartir
```

La selección Ideal / No ideal únicamente debe cambiar el backend termodinámico.

La lógica geométrica y algorítmica de McCabe–Thiele debe permanecer común para ambos modelos.

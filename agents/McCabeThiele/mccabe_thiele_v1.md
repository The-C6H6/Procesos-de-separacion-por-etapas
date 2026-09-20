# Agente modular --- McCabe--Thiele V1

## Alcance
cuando el usuario proporciona:

``` text
F
zF
tF
Rop
xD
xW
```

`Rop` puede proporcionarse directamente o como múltiplo de `Rmin`.

## Variables

-   `F`: flujo molar de alimentación.
-   `D`: flujo molar de destilado.
-   `W`: flujo molar de residuo.
-   `zF`: fracción molar del componente más volátil en la alimentación.
-   `xD`: fracción molar del componente más volátil en el domo.
-   `xW`: fracción molar del componente más volátil en el fondo.
-   `tD`: temperatura de salida del destilado, temperatura de burbuja.
-   `tW`: temperatura de salida del residuo, temperatura de burbuja.
-   `tF`: temperatura de alimentación.
-   `L`: flujo molar de líquido en enriquecimiento/reflujo.
-   `L'`: flujo molar de líquido en agotamiento.
-   `V`: flujo molar de vapor en enriquecimiento.
-   `V'`: flujo molar de vapor en agotamiento.
-   `R`: relación de reflujo.
-   `PM`: peso molecular.

## Líneas fundamentales

### LOZE

``` text
y = (R/(R+1))*x + (1/(R+1))*xD

m_LOZE = R/(R+1)
b_LOZE = xD/(R+1)
```

### LOZA

``` text
y = (L'/V')*x - (W*xW)/V'

m_LOZA = L'/V'
b_LOZA = -(W*xW)/V'
```

### Línea de alimentación --- LA

``` text
y = (q/(q-1))*x - zF/(q-1)

m_LA = q/(q-1)

q = (Hvf-hf)/(Hvf-hlf)
```

Donde:

-   `Hvf`: entalpía de la alimentación si fuera vapor saturado.
-   `hf`: entalpía real de la alimentación.
-   `hlf`: entalpía de la alimentación si fuera líquido saturado.

Caso especial:

``` text
si q == 1:
    LA es vertical
    x = zF
```

No evaluar la expresión `q/(q-1)` cuando `q == 1`.

## Condición térmica

  Estado                 Condición de entalpía               q
  ---------------------- ----------------------- -------------
  Líquido subenfriado    `hf < hlf`                    `q > 1`
  Líquido saturado       `hf = hlf`                    `q = 1`
  Líquido + vapor        `hlf < hf < Hvf`          `0 < q < 1`
  Vapor saturado         `hf = Hvf`                    `q = 0`
  Vapor sobrecalentado   `hf > Hvf`                    `q < 0`

## 1. Entradas

La interfaz solicita:

-   sustancia A y sustancia B mediante `Dropdown` conectado a SQLite;
-   `F`;
-   unidad de `F`: `kg/h`, `kg/s`, `kmol/h` o `kmol/s`;
-   `zF`;
-   `tF`;
-   especificación de `Rop`;
-   `xD`;
-   `xW`.

Si `F` está expresado en masa:

``` text
PM_promedio = zF*PM_A + (1-zF)*PM_B

F_kmol = F/PM_promedio
```

Normalizar previamente la unidad temporal cuando sea necesario.

## 2. Balance de materia

Resolver:

``` text
F = D + W

F*zF = D*xD + W*xW
```

Solución:

``` text
D = F*(zF-xW)/(xD-xW)

W = F-D
```

## 3. Equilibrio T-x-y

Reutilizar el método de equilibrio correspondiente del proyecto para
generar la gráfica `T vs x,y`.

La gráfica representa resultados calculados; no debe utilizarse como
fuente visual de datos.

### Temperatura de burbuja en zF

``` text
x_A = zF
x_B = 1-x_A
```

Resolver mediante `scipy.optimize.brentq` la ecuación especificada por
el modelo de equilibrio.

### Temperatura de rocío en zF

``` text
y_A = zF
y_B = 1-y_A
```

Resolver mediante `scipy.optimize.brentq` la ecuación especificada por
el modelo de equilibrio.

La especificación fuente de V1 usa:

``` text
P_T = 101.325 kPa
```

### Anotaciones en T-x-y

Mostrar `t_rocio` y `t_burbuja`.

Añadir:

``` text
(zF, 0) -> (zF, t_rocio)
(0, t_rocio) -> (zF, t_rocio)
(0, t_burbuja) -> (zF, t_burbuja)
```

## 4. Entalpías y q

### 4.1 Cpf

``` text
Cpf = Cp_A*zF + Cp_B*(1-zF)
```

Obtener `Cp_A` y `Cp_B` desde SQLite.

### 4.2 Lambda de alimentación

``` text
lambda_f = lambda_A*zF + lambda_B*(1-zF)
```

Obtener `lambda_A` y `lambda_B` desde SQLite.

### 4.3 Hvf

``` text
Hvf = Cpf*t_rocio + lambda_f
```

### 4.4 hlf

``` text
hlf = Cpf*t_burbuja
```

### 4.5 hf

#### Líquido subenfriado

``` text
si tF < t_burbuja:

    estado = líquido subenfriado
    hf = Cpf*tF
```

#### Líquido saturado

``` text
si tF == t_burbuja:

    estado = líquido saturado
    hf = hlf
```

#### Líquido + vapor

``` text
si t_burbuja < tF < t_rocio:

    estado = líquido + vapor
```

Realizar flash líquido-vapor:

``` text
K_A = Psat_A(tF)/P
K_B = Psat_B(tF)/P
```

Resolver `beta` mediante Rachford--Rice:

``` text
zF*(K_A-1)/(1 + beta*(K_A-1))
+
(1-zF)*(K_B-1)/(1 + beta*(K_B-1))
= 0
```

con:

``` text
0 < beta < 1
```

Después:

``` text
xA = zF/(1 + beta*(K_A-1))
xB = 1-xA

yA = K_A*xA
yB = 1-yA

CpL = Cp_A*xA + Cp_B*xB
CpV = Cp_A*yA + Cp_B*yB

lambda_V = lambda_A*yA + lambda_B*yB

hL = CpL*tF
Hvf = CpV*tF + lambda_V

hf = (1-beta)*hL + beta*HVf
```

#### Vapor saturado

``` text
si tF == t_rocio:

    estado = vapor saturado
    hf = Hvf
```

#### Vapor sobrecalentado

``` text
si tF > t_rocio:

    estado = vapor sobrecalentado
    hf = Hvf + Cpvf*(tF-t_rocio)
```

### 4.6 q

``` text
q = (Hvf-hf)/(Hvf-hlf)
```

## 5. Gráfica x-y

Reutilizar el método de equilibrio correspondiente para crear la gráfica
`x vs y`.

La gráfica solo representa resultados calculados.

## 6. Línea de alimentación

Si:

``` text
q != 1
```

usar:

``` text
y_LA = (q/(q-1))*x - zF/(q-1)
```

Si:

``` text
q == 1
```

usar:

``` text
x = zF
```

## 7. Reflujo mínimo

Construir matemáticamente una recta desde:

``` text
(xD, xD)
```

hasta la intersección entre LA y la curva de equilibrio.

La recta tiene forma:

``` text
y = m*x + b_Rmin
```

Calcular:

``` text
Rmin = xD/b_Rmin - 1
```

Después representar la recta en la gráfica.

## 8. Relación de reflujo operacional

El usuario puede especificarla de dos formas.

### Múltiplo de Rmin

``` text
Rop = k*Rmin
k > 1
```

### Rop directo

```text
Rop = valor introducido por el usuario
```

Validación obligatoria:

```text
Rop > Rmin
```

Definir una tolerancia numérica para evitar errores por comparación directa de números de punto flotante:

```text
tol = 1e-6
```

Si:

```text
Rop < Rmin
```

realizar:

```text
if Rop < Rmin - tol:
    raise RefluxError(
        "Rop debe ser mayor que Rmin para que la columna pueda operar."
    )
```

No continuar con el cálculo de etapas.

La columna no puede operar con una relación de reflujo inferior al reflujo mínimo.

Si:

```text
Rop ≈ Rmin
```

evaluar mediante tolerancia:

```text
if abs(Rop - Rmin) <= tol:
    raise RefluxError(
        "Rop debe ser mayor que Rmin para obtener un número finito de etapas."
    )
```

En esta condición:

```text
Rop = Rmin
```

la columna se encuentra en reflujo mínimo.

El número de etapas teóricas tiende a infinito debido a la aparición de una condición de pinch.

Por lo tanto, no continuar con el escalonamiento de McCabe-Thiele.

Únicamente continuar con el cálculo de etapas cuando:

```text
Rop > Rmin
```

considerando la tolerancia numérica definida.

## 9. LOZE operacional

``` text
m_LOZE = Rop/(Rop+1)

b_LOZE = xD/(Rop+1)

y_LOZE = m_LOZE*x + b_LOZE
```

## 10. Graficar LOZE

Representar la LOZE en la gráfica `x-y`.

## 11. LOZA

LOZA debe pasar por:

``` text
P1 = (xW, xW)

P2 = (x_interseccion, y_interseccion)
```

donde `P2` es la intersección LA--LOZE.

### Intersección LA--LOZE

Si:

``` text
q != 1
```

calcular:

``` text
x_interseccion =
    (zF*(Rop+1) + xD*(q-1))/(Rop+q)

y_interseccion =
    (Rop*zF + q*xD)/(Rop+q)
```

Si:

``` text
q == 1
```

calcular:

``` text
x_interseccion = zF

y_interseccion =
    (Rop*zF + xD)/(Rop+1)
```

### Pendiente e intercepto

``` text
m_LOZA =
    (y_interseccion-xW)/(x_interseccion-xW)

b_LOZA =
    xW - m_LOZA*xW

y_LOZA =
    m_LOZA*x + b_LOZA
```

Dibujar LOZA desde `(xW,xW)` hasta la intersección LA--LOZE.

## 12. Número de etapas teóricas --- NET

El cálculo debe realizarse matemáticamente.

La gráfica solamente representa los resultados.

Inicializar:

``` text
NET = 0

P0 = (xD, xD)

x_actual = xD
y_actual = xD
```

### Iteración

#### Paso horizontal

Mantener:

``` text
y = y_actual
```

Buscar:

``` text
x_eq
```

tal que:

``` text
y_equilibrio(x_eq) = y_actual
```

Resolver numéricamente con:

``` python
scipy.optimize.brentq
```

Guardar:

``` text
P_eq = (x_eq, y_actual)

segmento_horizontal:
(x_actual, y_actual) -> (x_eq, y_actual)
```

#### Contar etapa

``` text
NET = NET + 1
```

#### Condición de salida

Si:

``` text
x_eq <= xW
```

la última etapa se considera completada y el cálculo termina.

#### Selección de línea operacional

Si:

``` text
x_eq > x_interseccion
```

usar LOZE:

``` text
y_nuevo = m_LOZE*x_eq + b_LOZE
zona = "enriquecimiento"
```

Si:

``` text
x_eq <= x_interseccion
```

usar LOZA:

``` text
y_nuevo = m_LOZA*x_eq + b_LOZA
zona = "agotamiento"
```

#### Paso vertical

``` text
P_operacion = (x_eq, y_nuevo)

segmento_vertical:
(x_eq, y_actual) -> (x_eq, y_nuevo)
```

Actualizar:

``` text
x_actual = x_eq
y_actual = y_nuevo
```

Repetir.

## Protecciones numéricas

``` text
MAX_STAGES = 500
```

Si:

``` text
NET >= MAX_STAGES
```

detener y mostrar un error indicando que el cálculo no converge.

Si no existe una raíz válida de:

``` text
y_equilibrio(x) - y_actual = 0
```

dentro de:

``` text
0 <= x <= 1
```

detener el cálculo y mostrar error.


## Al finalizar calculos 
El usuario podra exportar la grafica X vs Y a Excel o a PDF dependiendo de que seleccione y posteriormente podrá compartirlo.
El usuario tambien podrá ver el paso a paso de como se calculó 


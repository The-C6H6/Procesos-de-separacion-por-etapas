# Agente modular — Temperaturas de burbuja y rocío

## Contexto obligatorio

Este submódulo debe integrarse al proyecto principal conservando la misma funcionalidad del repositorio de referencia:

`The-C6H6/temperaturas-de-burbuja-y-rocio`

Antes de implementar o modificar este submódulo, utilizar el servidor MCP de GitHub y revisar como mínimo:

- `README.md`
- `main.py`
- `antoine.py`
- `UI/acciones.py`
- `UI/dropdowns.py`
- `UI/cuadro_texto.py`
- `UI/distribucion_pagina.py`

El objetivo es **reproducir la funcionalidad actual del proyecto de referencia**, realizando únicamente las modificaciones indicadas en este documento.

No reescribir la lógica de cálculo con un enfoque diferente salvo que sea necesario para integrarla correctamente al proyecto principal.

---

# 1. Funcionalidad que debe conservarse

El submódulo debe permitir al usuario:

1. seleccionar la cantidad de sustancias de la mezcla;
2. seleccionar cada sustancia mediante un `Dropdown`;
3. ingresar la composición de cada componente;
4. ingresar la presión total del sistema en kPa;
5. calcular la temperatura de burbuja;
6. calcular la temperatura de rocío;
7. mostrar las constantes de Antoine utilizadas;
8. mostrar el procedimiento y las ecuaciones de burbuja y rocío;
9. mostrar las temperaturas finales calculadas;
10. limpiar entradas y resultados mediante el botón correspondiente.

La interfaz y el flujo de uso deben conservar el comportamiento general del repositorio de referencia.

---

# 2. Entradas de usuario

Mantener una selección dinámica de componentes.

Cada componente debe contener:

```text
Sustancia
Composición
```

La presión del sistema debe capturarse mediante:

```text
Presión del sistema [kPa]
```

La cantidad de sustancias puede mantenerse con el mismo enfoque del proyecto de referencia.

---

# 3. Primera modificación obligatoria — No permitir componentes repetidos

El usuario **no debe poder seleccionar más de una vez la misma sustancia dentro de la misma mezcla**.

Ejemplo inválido:

```text
Sustancia 1 = Benceno
Sustancia 2 = Tolueno
Sustancia 3 = Benceno
```

La aplicación debe detectar el componente repetido antes de realizar cualquier cálculo.

## Validación mínima

Obtener los nombres seleccionados:

```python
sustancias = [
    captura["dropdown"].value
    for captura in controles_dinamicos
    if captura["dropdown"].value
]
```

Validar:

```python
if len(sustancias) != len(set(sustancias)):
    # existe al menos una sustancia repetida
```

Cuando exista una repetición:

- detener el cálculo;
- no ejecutar las ecuaciones de burbuja ni rocío;
- mostrar un mensaje claro al usuario;
- conservar la aplicación abierta.

Ejemplo:

```text
No se puede seleccionar la misma sustancia más de una vez.
```

Preferentemente indicar también qué sustancia está repetida.

## Comportamiento opcional de UI

Si es sencillo con la arquitectura actual de Flet, los `Dropdown` pueden actualizar sus opciones para ocultar o deshabilitar sustancias ya elegidas en otros campos.

Sin embargo, la **validación antes del cálculo es obligatoria**, incluso si se implementa el filtrado visual.

---

# 4. Segunda modificación obligatoria — Sustancias desde SQLite

Eliminar la dependencia del diccionario:

```python
SUSTANCIAS = {...}
```

que actualmente se encuentra en `antoine.py`.

Los datos de las sustancias deben obtenerse desde la base de datos SQLite utilizada por el proyecto principal.

No mantener una segunda copia de las propiedades químicas dentro del código Python.

SQLite debe ser la única fuente de verdad para este submódulo.

---

# 5. Datos requeridos desde SQLite

Para cada sustancia seleccionada, el submódulo necesita obtener como mínimo:

```text
nombre
fórmula
A
B
C
t_min
t_max
```

donde:

```text
A, B, C = constantes de Antoine
t_min    = límite inferior de validez de Antoine
t_max    = límite superior de validez de Antoine
```

No asumir nombres de tablas o columnas si ya existe un esquema SQLite en el proyecto principal.

Antes de implementar consultas:

1. revisar el esquema real de la base SQLite;
2. reutilizar las tablas existentes;
3. adaptar las consultas al esquema real;
4. no crear una base paralela innecesaria.

---

# 6. Dropdown de sustancias desde SQLite

Las opciones del `Dropdown` ya no deben construirse desde:

```python
SUSTANCIAS.items()
```

Deben consultarse desde SQLite.

El texto mostrado al usuario debe conservar un formato equivalente al proyecto de referencia:

```text
Nombre de sustancia (fórmula)
```

Ejemplo conceptual:

```text
Benceno (C6H6)
Tolueno (C7H8)
n-Hexano (C6H14)
```

El valor interno del `Dropdown` debe permitir identificar inequívocamente el registro correspondiente de SQLite.

Preferir el identificador primario de la sustancia si el esquema existente dispone de uno.

---

# 7. Obtención de constantes de Antoine

Cuando el usuario presione `Calcular`, consultar SQLite para recuperar las propiedades de todas las sustancias seleccionadas.

La lógica matemática no debe depender de objetos de base de datos.

Transformar primero los registros obtenidos a una estructura de datos normalizada.

Ejemplo conceptual:

```python
componentes = [
    {
        "id": ...,
        "nombre": ...,
        "formula": ...,
        "A": ...,
        "B": ...,
        "C": ...,
        "t_min": ...,
        "t_max": ...,
        "composicion": ...,
    }
]
```

Después pasar estos valores a las funciones matemáticas.

No realizar consultas SQLite dentro de cada operación de Antoine de una iteración numérica.

---

# 8. Ecuación de Antoine

Conservar la ecuación utilizada por el proyecto de referencia:

```text
Psat_i(T) = exp(A_i - B_i/(T + C_i))
```

con presión de saturación en las unidades compatibles con las constantes almacenadas.

La implementación matemática debe utilizar las constantes recuperadas desde SQLite.

---

# 9. Temperatura de burbuja

Para una mezcla con composiciones líquidas:

```text
x_i
```

resolver:

```text
Σ[x_i * Psat_i(T)] / P_total = 1
```

equivalentemente:

```text
Σ[x_i * Psat_i(T)] = P_total
```

La estructura debe ser equivalente a la lógica actual del repositorio.

Resolver numéricamente la temperatura.

Puede conservarse el uso de:

```python
sympy.nsolve(..., solver="bisect")
```

si continúa siendo compatible con la arquitectura del proyecto principal.

---

# 10. Temperatura de rocío

Para una mezcla con composiciones de vapor:

```text
y_i
```

resolver:

```text
P_total * Σ[y_i / Psat_i(T)] = 1
```

equivalentemente:

```text
Σ[y_i * P_total / Psat_i(T)] = 1
```

La composición introducida por el usuario debe utilizarse de la misma forma que en el proyecto de referencia.

No modificar la interpretación de la composición en esta fase.

---

# 11. Procedimiento mostrado al usuario

Conservar los bloques de resultados equivalentes a los del proyecto original.

Mostrar como mínimo:

```text
Constantes
Ecuación de Burbuja
Ecuación de Rocío
Resultados
```

## Bloque de constantes

Para cada componente mostrar:

```text
Sustancia i: ...
x_i = ...
A_i = ...
B_i = ...
C_i = ...
```

Los valores deben provenir de SQLite.

## Ecuación de burbuja

Mostrar la sustitución de cada componente en la suma.

Ejemplo conceptual:

```text
x1*exp[A1 - B1/(T + C1)] / P
+
x2*exp[A2 - B2/(T + C2)] / P
= 1
```

## Ecuación de rocío

Mostrar:

```text
P*x1 / exp[A1 - B1/(T + C1)]
+
P*x2 / exp[A2 - B2/(T + C2)]
= 1
```

## Resultados

Mostrar:

```text
Temperatura de burbuja: ... °C
Temperatura de rocío: ... °C
```

---

# 12. Validaciones existentes que deben conservarse

Mantener las validaciones funcionales del proyecto de referencia.

Validar:

```text
- que exista al menos una captura;
- que cada captura tenga una sustancia;
- que cada captura tenga una composición;
- que cada composición sea numérica;
- que cada composición esté entre 0 y 1;
- que exista una presión del sistema;
- que la presión sea numérica;
- que la presión sea mayor que cero.
```

Agregar además la nueva validación obligatoria:

```text
- ninguna sustancia puede aparecer más de una vez.
```

No añadir en esta fase nuevas restricciones que cambien el comportamiento matemático del repositorio de referencia salvo que sean necesarias para evitar una excepción.

---

# 13. Manejo de errores de SQLite

Si una sustancia seleccionada no tiene constantes de Antoine válidas en SQLite:

- detener el cálculo;
- no sustituir valores inventados;
- no recurrir al antiguo diccionario;
- informar al usuario qué sustancia no dispone de datos suficientes.

Ejemplo:

```text
No se encontraron constantes de Antoine válidas para: Sustancia X.
```

Si la base no puede abrirse o consultarse:

- capturar el error;
- mostrar un mensaje controlado;
- no cerrar la aplicación.

---

# 14. Manejo de errores numéricos

Si no se obtiene una solución para la temperatura de burbuja o rocío:

- capturar el error numérico;
- evitar que Flet termine por una excepción;
- informar cuál de los dos cálculos no convergió.

No devolver una cadena y posteriormente intentar convertirla a `float`.

Preferir un resultado estructurado, por ejemplo:

```python
{
    "ok": True,
    "value": temperatura,
    "error": None,
}
```

o una solución equivalente compatible con la arquitectura general del proyecto.

---

# 15. Separación de responsabilidades

Mantener separadas:

```text
SQLite
↓
repositorio/acceso a datos
↓
modelo normalizado de componentes
↓
solver termodinámico
↓
formateo del procedimiento
↓
UI Flet
```

Las funciones matemáticas de Antoine, burbuja y rocío no deben conocer detalles de Flet ni ejecutar consultas SQLite directamente.

Los controles Flet no deben pasarse como dependencia directa al solver si se puede evitar durante la integración.

---

# 16. Compatibilidad con el proyecto principal

Este submódulo debe integrarse con la base SQLite ya existente en el proyecto principal.

No crear:

```text
SUSTANCIAS = {...}
```

ni otro diccionario estático equivalente como fuente principal de propiedades.

No duplicar las constantes de Antoine.

Si ya existe un repositorio, servicio o helper para consultar sustancias en SQLite, reutilizarlo.

---

# 17. Funcionalidad que NO debe cambiar

Fuera de las dos modificaciones solicitadas:

```text
1. impedir sustancias repetidas;
2. leer propiedades desde SQLite;
```

el comportamiento del submódulo debe mantenerse equivalente al repositorio:

`The-C6H6/temperaturas-de-burbuja-y-rocio`

No agregar en esta fase:

- nuevos modelos termodinámicos;
- coeficientes de actividad;
- balances de energía;
- cálculos FUG;
- McCabe–Thiele;
- exportaciones adicionales;
- nuevos tipos de composición;
- cambios en las ecuaciones de burbuja o rocío.

---

# 18. Pruebas mínimas

Añadir pruebas para comprobar al menos:

```text
1. cálculo de Psat mediante Antoine;
2. temperatura de burbuja con datos conocidos;
3. temperatura de rocío con datos conocidos;
4. presión inválida;
5. composición fuera de [0, 1];
6. componente inexistente en SQLite;
7. constantes de Antoine faltantes;
8. selección duplicada de una sustancia;
9. mezcla válida con sustancias distintas;
10. error controlado cuando no exista convergencia.
```

Para la prueba de duplicados:

```text
Benceno
Tolueno
Benceno
```

debe producir un error de validación y el solver no debe ejecutarse.

---

# 19. Resultado esperado

Al finalizar, el flujo debe ser:

```text
Usuario selecciona cantidad de componentes
        ↓
Dropdowns cargados desde SQLite
        ↓
Usuario selecciona sustancias distintas
        ↓
Usuario introduce composiciones
        ↓
Usuario introduce presión
        ↓
Validar datos
        ↓
Validar que no haya sustancias repetidas
        ↓
Consultar A, B, C y propiedades desde SQLite
        ↓
Calcular temperatura de burbuja
        ↓
Calcular temperatura de rocío
        ↓
Mostrar constantes y procedimiento
        ↓
Mostrar T_burbuja y T_rocio
```

La experiencia funcional debe mantenerse equivalente al repositorio original, reemplazando únicamente el diccionario estático por SQLite y evitando componentes duplicados.

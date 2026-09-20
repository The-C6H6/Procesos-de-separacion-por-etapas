# Temperaturas de burbuja y rocío

## Contexto obligatorio

Este submódulo debe integrarse al proyecto principal conservando la misma funcionalidad del repositorio de referencia:

`temperaturas-de-burbuja-y-rocio`

Antes de implementar o modificar este submódulo, utilizar el servidor MCP de GitHub y revisar como mínimo:

- `README.md`
- `main.py`
- `antoine.py`
- `UI/acciones.py`
- `UI/dropdowns.py`
- `UI/cuadro_texto.py`
- `UI/distribucion_pagina.py`

El objetivo es **reproducir la funcionalidad actual del proyecto de referencia**, realizando modificaciones en la arquitectura como la forma en la cual se piden los datos.

---

# 1. Fuente de comportamiento existente

La funcionalidad original se encuentra en el repositorio de referencia:

```text
The-C6H6/temperaturas-de-burbuja-y-rocio
```

Este repositorio debe utilizarse como referencia para conservar:

- comportamiento;
- ecuaciones;
- interpretación de las composiciones;
- secuencia de cálculo;
- procedimiento mostrado;
- resultados;
- validaciones existentes.

No es necesario conservar su arquitectura de archivos.

El nuevo proyecto puede organizar el código de una forma diferente siempre que el resultado matemático y funcional sea equivalente.

---

# 2. Regla principal — No modificar la lógica de cálculo

Durante la integración está prohibido cambiar:

```text
- ecuación de Antoine;
- ecuación de temperatura de burbuja;
- ecuación de temperatura de rocío;
- interpretación actual de las composiciones;
- procedimiento numérico existente salvo que sea estrictamente necesario
  para ejecutar la misma lógica dentro de la nueva arquitectura;
- significado de las entradas;
- significado de las salidas;
- secuencia matemática del cálculo.
```

No sustituir las ecuaciones actuales por formulaciones alternativas aunque sean matemáticamente equivalentes.

No introducir en esta fase:

```text
- coeficientes de actividad;
- NRTL;
- Wilson;
- UNIQUAC;
- ecuaciones de estado;
- balances de energía;
- flash líquido-vapor;
- aproximaciones nuevas;
- normalizaciones nuevas de composición;
- correcciones termodinámicas no presentes actualmente.
```

Si durante la integración se detecta una posible mejora matemática, documentarla por separado.

**No aplicarla automáticamente.**

---

# 3. Funcionalidad que debe conservarse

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

La experiencia funcional debe mantenerse equivalente al proyecto original.

---

# 4. Integración dentro del proyecto principal

El módulo debe integrarse al repositorio actual sin convertirse en una dependencia de otros métodos.

Debe poder funcionar de forma independiente.

Conceptualmente:

```text
Punto de burbuja / rocío
        │
        ├── entradas
        ├── acceso a SQLite
        ├── cálculo
        ├── procedimiento
        └── interfaz
```

McCabe-Thiele, FUG, equilibrio ideal, equilibrio no ideal y Hunter-Nash pueden tener sus propias implementaciones y flujos.

No forzar reutilización entre módulos si no existe una necesidad real en la implementación actual.

---

# 5. Arquitectura recomendada

La estructura puede adaptarse a la arquitectura general del proyecto.

Ejemplo conceptual:

```text
src/
└── destilacion_playstore/
    │
    ├── bubble_dew/
    │   ├── solver.py
    │   ├── models.py
    │   ├── service.py
    │   └── validation.py
    │
    ├── database/
    │   └── substances.py
    │
    └── ui/
        └── bubble_dew/
```

Esta estructura es orientativa.

Antes de crear archivos nuevos:

1. revisar la arquitectura existente;
2. reutilizar carpetas o helpers ya disponibles cuando sea conveniente;
3. evitar duplicación puramente estructural;
4. no modificar la lógica matemática para ajustarla a una arquitectura determinada.

La arquitectura debe adaptarse al cálculo.

El cálculo no debe alterarse para adaptarse a la arquitectura.

---

# 6. Separación de responsabilidades

Mantener conceptualmente:

```text
SQLite
   ↓
acceso a datos
   ↓
datos de componentes
   ↓
solver actual
   ↓
resultado
   ↓
procedimiento / UI
```

Las consultas SQLite no deben ejecutarse dentro de cada evaluación de Antoine durante la resolución numérica.

Primero recuperar los datos necesarios.

Después ejecutar la misma lógica matemática existente.

La interfaz Flet no debe contener directamente toda la lógica de cálculo si puede separarse sin cambiar su comportamiento.

---

# 7. Entradas de usuario

Mantener una selección dinámica de componentes.

Cada componente debe contener:

```text
Sustancia
Composición
```

La presión debe capturarse como:

```text
Presión del sistema [kPa]
```

La cantidad de sustancias debe conservar el comportamiento funcional del proyecto de referencia.

No cambiar la interpretación de la composición introducida por el usuario.

---

# 8. Validación de sustancias repetidas

El usuario no debe poder seleccionar más de una vez la misma sustancia dentro de la misma mezcla.

Ejemplo inválido:

```text
Sustancia 1 = Benceno
Sustancia 2 = Tolueno
Sustancia 3 = Benceno
```

La validación debe realizarse antes del cálculo.

Ejemplo conceptual compatible con la implementación original:

```python
sustancias = [
    captura["dropdown"].value
    for captura in controles_dinamicos
    if captura["dropdown"].value
]

if len(sustancias) != len(set(sustancias)):
    # existe al menos una sustancia repetida
```

Cuando exista una repetición:

- detener el cálculo;
- no ejecutar temperatura de burbuja;
- no ejecutar temperatura de rocío;
- mostrar un mensaje controlado;
- mantener la aplicación abierta.

Mensaje ejemplo:

```text
No se puede seleccionar la misma sustancia más de una vez.
```

Puede indicarse además cuál sustancia se encuentra repetida.

El filtrado visual de opciones repetidas en los `Dropdown` es opcional.

La validación antes del cálculo es obligatoria.

---

# 9. Sustancias desde SQLite

Eliminar como fuente principal el diccionario estático:

```python
SUSTANCIAS = {...}
```

Las propiedades deben obtenerse desde la base SQLite del proyecto principal.

SQLite será la fuente de datos para este módulo.

Este cambio afecta únicamente al origen de las propiedades.

**No debe modificar la lógica matemática que utiliza dichas propiedades.**

---

# 10. Datos requeridos desde SQLite

Para cada sustancia recuperar como mínimo los datos que utiliza actualmente el módulo:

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
t_min    = límite inferior utilizado
t_max    = límite superior utilizado
```

No asumir nombres de tablas ni columnas.

Antes de implementar consultas:

1. revisar el esquema SQLite real;
2. localizar la tabla de sustancias;
3. localizar las columnas equivalentes;
4. adaptar únicamente la capa de acceso a datos.

No crear una base paralela si el proyecto ya dispone de estos datos.

---

# 11. Dropdown de sustancias

Las opciones del `Dropdown` deben obtenerse desde SQLite.

No construirlas desde:

```python
SUSTANCIAS.items()
```

Mostrar un formato equivalente al proyecto de referencia:

```text
Nombre de sustancia (fórmula)
```

Ejemplos:

```text
Benceno (C6H6)
Tolueno (C7H8)
n-Hexano (C6H14)
```

El valor interno debe permitir identificar correctamente el registro de SQLite.

Puede utilizarse el identificador primario existente si resulta conveniente.

---

# 12. Obtención de constantes

Cuando el usuario pulse:

```text
Calcular
```

recuperar desde SQLite las propiedades necesarias para todas las sustancias seleccionadas.

Transformar posteriormente los datos a una estructura que el solver pueda consumir.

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

La forma exacta de esta estructura puede cambiar según la arquitectura.

Lo que no puede cambiar es el significado de los datos suministrados al cálculo.

---

# 13. Ecuación de Antoine — INVARIABLE

Conservar exactamente la ecuación utilizada por el proyecto de referencia:

```text
Psat_i(T) = exp(A_i - B_i/(T + C_i))
```

Las constantes deben provenir de SQLite.

No sustituir esta ecuación.

No cambiar:

```text
exp(...)
```

por otra base logarítmica.

No introducir conversiones nuevas salvo las que ya sean necesarias según los datos actuales del proyecto.

---

# 14. Temperatura de burbuja — INVARIABLE

Para una mezcla con composiciones líquidas:

```text
x_i
```

resolver exactamente:

```text
Σ[x_i * Psat_i(T)] / P_total = 1
```

equivalentemente:

```text
Σ[x_i * Psat_i(T)] = P_total
```

La estructura matemática debe permanecer equivalente a la implementación actual.

Resolver numéricamente la temperatura utilizando el mismo enfoque del proyecto de referencia.

Puede conservarse:

```python
sympy.nsolve(..., solver="bisect")
```

cuando corresponda a la implementación actual.

No sustituir automáticamente este procedimiento por:

```text
brentq
newton
fsolve
secant
```

u otro algoritmo simplemente por preferencia arquitectónica.

Si se requiere cambiar exclusivamente la forma de invocar el solver para compatibilidad técnica, debe conservarse el mismo problema matemático y documentarse el motivo.

---

# 15. Temperatura de rocío — INVARIABLE

Para una mezcla con composiciones de vapor:

```text
y_i
```

resolver exactamente:

```text
P_total * Σ[y_i / Psat_i(T)] = 1
```

equivalentemente:

```text
Σ[y_i * P_total / Psat_i(T)] = 1
```

Conservar la interpretación actual de la composición.

No modificarla.

No reinterpretar automáticamente una entrada como:

```text
z_i
x_i
y_i
```

de una forma diferente a la del proyecto de referencia.

---

# 16. Procedimiento mostrado al usuario

Conservar los bloques equivalentes al proyecto original:

```text
Constantes
Ecuación de Burbuja
Ecuación de Rocío
Resultados
```

## Constantes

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

Mostrar la sustitución de cada componente:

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

No cambiar el contenido matemático del procedimiento.

La presentación visual sí puede adaptarse a la nueva interfaz.

---

# 17. Validaciones existentes

Conservar las validaciones funcionales actuales.

Validar:

```text
- que exista al menos una captura;
- que cada captura tenga una sustancia;
- que cada captura tenga una composición;
- que cada composición sea numérica;
- que cada composición esté entre 0 y 1;
- que exista una presión del sistema;
- que la presión sea numérica;
- que la presión sea mayor que cero;
- que ninguna sustancia aparezca más de una vez.
```

No añadir nuevas restricciones matemáticas que modifiquen la aceptación de datos respecto al comportamiento actual.

Si se considera necesaria una validación adicional, documentarla primero antes de cambiar el comportamiento.

---

# 18. Manejo de errores numéricos

Si no se obtiene una solución:

- capturar el error;
- evitar que la aplicación cierre;
- indicar si falló burbuja o rocío.

No convertir mensajes de error a `float`.

Puede utilizarse una estructura equivalente a:

```python
{
    "ok": True,
    "value": temperatura,
    "error": None,
}
```

o una solución estructurada compatible con la arquitectura general.

Modificar la forma de transportar el resultado es válido.

Modificar cómo se calcula la temperatura no lo es.

---

# 19. Compatibilidad con Flet

La interfaz puede rediseñarse para adaptarse al proyecto principal.

Puede modificarse:

- distribución;
- componentes visuales;
- navegación;
- `Dropdown`;
- botones;
- paneles;
- presentación del procedimiento;
- mensajes de error.

No modificar debido a la UI:

- ecuaciones;
- interpretación de entradas;
- algoritmo matemático;
- resultados esperados.

---

# 20. Pruebas mínimas

Añadir pruebas para comprobar como mínimo:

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

Los casos de prueba numéricos deben utilizar los mismos resultados esperados de la implementación actual.

Una refactorización arquitectónica se considera válida solamente si los casos numéricos existentes continúan produciendo resultados equivalentes dentro de la precisión utilizada actualmente.

---

# 21. Prueba de regresión obligatoria

Antes y después de integrar este módulo:

1. seleccionar uno o más casos conocidos del repositorio original;
2. guardar las mismas entradas;
3. guardar `T_burbuja`;
4. guardar `T_rocio`;
5. ejecutar los mismos casos después de la integración;
6. comparar resultados.

Debe cumplirse conceptualmente:

```text
resultado_original ≈ resultado_integrado
```

La integración no debe introducir cambios intencionales en los resultados.

Si aparece una diferencia significativa:

```text
DETENER
```

y revisar la integración antes de continuar.

No ajustar las ecuaciones para hacer coincidir resultados.

Primero identificar la causa estructural o de transferencia de datos.

---

# 22. Prioridad de instrucciones

Cuando exista conflicto entre una mejora arquitectónica y la lógica matemática existente:

```text
1. conservar la lógica matemática;
2. adaptar la arquitectura;
```

Nunca al revés.

Cuando exista conflicto entre una recomendación de refactorización y los resultados actuales:

```text
conservar los resultados actuales.
```

No realizar mejoras matemáticas no solicitadas.

---

# 23. Resultado esperado

El flujo final debe permanecer:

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
Ejecutar lógica ACTUAL de temperatura de burbuja
        ↓
Ejecutar lógica ACTUAL de temperatura de rocío
        ↓
Mostrar constantes y procedimiento
        ↓
Mostrar T_burbuja y T_rocio
```

La arquitectura puede cambiar.

La interfaz puede cambiar.

El acceso a datos puede cambiar.

La organización interna puede cambiar.

**La lógica de cálculo no debe cambiar.**

# Procesos de separación por etapas

Aplicación educativa para estudiantes universitarios de Ingeniería Química Industrial.

La aplicación está diseñada principalmente para teléfonos Android utilizando Flet.

El sistema permite desarrollar y resolver:

- Gráficas de equilibrio ideal.
- Gráficas de equilibrio no ideal.
- Método de McCabe–Thiele.
- Método de Fenske–Underwood–Gilliland (FUG).
- Método de Hunter–Nash.
- Cálculos de temperaturas de burbuja y rocío.
- Visualización del procedimiento seguido.
- Visualización de cálculos intermedios.
- Generación de archivos PDF.
- Generación de archivos Excel.
- Compartir archivos y resultados utilizando las capacidades nativas disponibles en Flet.

Este archivo funciona como punto de entrada para las instrucciones generales y modulares del proyecto.


## Instrucciones

Los procedimientos específicos de cada módulo se encuentran en:

- `@agents/IDEAL/equilibrio_ideal.md`
  - Cálculo de equilibrio ideal, tablas, gráficas y exportaciones.

- `@agents/NO_IDEAL/equilibrio_no_ideal.md`
  - Cálculo de equilibrio no ideal utilizando coeficientes de actividad.

- `@agents/McCabeThiele/mccabe_thiele_v1.md`
  - Solver del método de McCabe–Thiele.

- `@agents/FUG/FUG.md`
  - Solver del método de Fenske–Underwood–Gilliland.

- `@agents/Punto_de_burbuja_Rocio/temperaturas_burbuja_rocio.md`
  - Solver para temperaturas de burbuja y rocío.

- `@agents/Hunter_Nash/Hunter_Nash.md`
  - Solver del método de Hunter–Nash.

## Jerarquía de instrucciones

Este `AGENTS.md` define las reglas generales del proyecto.

Para implementar, modificar, probar o revisar un método específico, consultar y seguir el archivo correspondiente dentro de `agents/`.

Las instrucciones específicas de cada módulo complementan las reglas generales establecidas en este archivo.

No aplicar ecuaciones, convenciones, aproximaciones o procedimientos de un módulo a otro salvo que esté indicado explícitamente.

No modificar una convención matemática definida en el agente específico de un método sin una instrucción explícita.

Cuando exista alguna duda sobre la implementación de un método, revisar primero su archivo correspondiente antes de asumir el comportamiento esperado.

## Stack

- **Interfaz gráfica:** Flet.
- **Gestión de dependencias y entorno virtual:** uv.
- **Generación de PDFs:** PyPDF2.
- **Generación de Excel:** openpyxl.
- **Solución numérica de ecuaciones:** `scipy.optimize.brentq`.
- **Manejo de rutas del sistema:** os.
- **Gráficas:** flet-charts.
- **Base de datos local:** SQLite mediante `sqlite3` de la biblioteca estándar de Python.
- **Escritura de Formulas:** Markdown incorporado dentro de flet

## Setup

### Ejecución web para desarrollo y pruebas

```bash
uv run flet run --web --port 8501
```

La aplicación final está destinada principalmente a Android.

La ejecución web se utiliza para facilitar el desarrollo, las pruebas y la visualización durante la implementación.

## Estilo

Utilizar `async/await` únicamente cuando exista una operación que realmente se beneficie de asincronía.

No convertir funciones matemáticas puras en funciones asíncronas innecesariamente.

Los cálculos locales de:

- Antoine.
- Fenske.
- Underwood.
- Gilliland.
- Kirkbride.
- McCabe–Thiele.
- Hunter–Nash.
- Equilibrio ideal.
- Equilibrio no ideal.
- Temperaturas de burbuja y rocío.

deben permanecer síncronos salvo que exista una razón técnica concreta para cambiarlo.

Mantener separadas, siempre que sea posible:

1. Interfaz de usuario.
2. Lógica matemática.
3. Acceso a datos.
4. Generación de gráficas.
5. Exportación de archivos.

Evitar colocar cálculos termodinámicos directamente dentro de controles o callbacks de la interfaz Flet cuando puedan implementarse como funciones independientes y reutilizables.

## Tests

Utilizar:

- `pytest`.

Probar de manera independiente, cuando corresponda:

- funciones matemáticas;
- validaciones;
- consultas a SQLite;
- selección de componentes;
- propiedades recuperadas desde la base;
- cálculos termodinámicos;
- casos límite;
- errores esperados.

Los tests pueden utilizar los datos disponibles dentro de la base SQLite.

La base debe tratarse como una fuente de datos de solo lectura durante las pruebas.

## Límites de SQLite

Operaciones permitidas:

```sql
SELECT
```

Operaciones de modificación prohibidas:

```sql
INSERT
UPDATE
DELETE
DROP
ALTER
REPLACE
CREATE
```

No modificar datos ni estructura de la base de datos salvo instrucción explícita.

# Base de datos SQLite

El proyecto utiliza una base de datos SQLite local con las propiedades necesarias para los cálculos de separación por etapas.

La base de datos se encuentra en:

```text
src/data/propiedades.db
```

Esta base constituye la fuente principal de propiedades físicas y termodinámicas disponibles para la aplicación.

## Datos disponibles

La base contiene, entre otros datos:

- Catálogo de componentes.
- Fórmulas químicas.
- Constantes de Antoine.
- Intervalos disponibles para las constantes de Antoine.
- Temperaturas normales de ebullición cuando estén disponibles.
- Propiedades termofísicas.
- Capacidades caloríficas disponibles.
- Entalpías de vaporización disponibles.
- Masas molares o pesos moleculares.
- Parámetros de interacción binaria de Van Laar.
- Views auxiliares para consultar capacidades y disponibilidad de datos.

No asumir que todos los componentes tienen disponibles todas las propiedades.

Antes de utilizar una propiedad, comprobar su disponibilidad cuando sea necesario.

## Uso de la base de datos

La base de datos debe considerarse una fuente de datos de **solo lectura** durante la ejecución normal de la aplicación.

No duplicar innecesariamente sus datos en:

- diccionarios de Python;
- archivos JSON;
- constantes hardcodeadas;
- listas paralelas;
- otras fuentes de datos.

Cuando un cálculo necesite una propiedad disponible en SQLite, utilizar:

```text
src/data/propiedades.db
```

como fuente de verdad.

No hardcodear propiedades termodinámicas que ya existan en la base de datos.

## Arquitectura de acceso a datos

Mantener las consultas SQLite separadas de la interfaz Flet.

No ejecutar SQL directamente desde controles de UI.

Centralizar el acceso a SQLite en una capa de datos o repositorio correspondiente.

La arquitectura esperada conceptualmente es:

```text
Flet UI
   ↓
Lógica del módulo
   ↓
Capa de acceso a datos
   ↓
SQLite
   ↓
src/data/propiedades.db
```

Utilizar consultas parametrizadas.

No construir consultas SQL concatenando directamente entradas proporcionadas por el usuario.

Preferir `sqlite3` de la biblioteca estándar de Python.

No añadir una dependencia adicional para SQLite salvo que exista una necesidad técnica concreta.

# Servidor MCP SQLite

Durante el desarrollo está disponible el servidor MCP:

```text
sqlite_propiedades
```

Este servidor permite a Codex inspeccionar y consultar la base de datos durante el desarrollo.

El MCP es una **herramienta de desarrollo**.

No forma parte de la arquitectura de producción de la aplicación Android.

## Uso del MCP

Codex puede utilizar `sqlite_propiedades` cuando sea necesario:

- Consultar las tablas disponibles.
- Consultar las views disponibles.
- Revisar la estructura de la base de datos.
- Buscar componentes.
- Consultar constantes de Antoine.
- Consultar propiedades termofísicas.
- Consultar masas molares.
- Consultar parámetros de Van Laar.
- Comprobar disponibilidad de propiedades.
- Comprobar capacidades de un componente.
- Comprobar capacidades de un par de componentes.
- Verificar consultas SQL antes de implementarlas.
- Entender relaciones entre tablas antes de escribir código.

Cuando la estructura o contenido de SQLite pueda comprobarse mediante `sqlite_propiedades`, consultar el MCP en lugar de asumir nombres de tablas, columnas, relaciones o disponibilidad de propiedades.

## Restricciones del MCP

El MCP `sqlite_propiedades` es exclusivamente de **solo lectura**.

No utilizarlo para realizar:

```sql
INSERT
UPDATE
DELETE
DROP
ALTER
REPLACE
CREATE
```

No utilizar el MCP para modificar:

- valores;
- componentes;
- propiedades;
- parámetros de Van Laar;
- tablas;
- views;
- relaciones;
- estructura de la base de datos.

No modificar:

```text
src/data/propiedades.db
```

sin una instrucción explícita.

# Van Laar

Los parámetros de Van Laar almacenados en SQLite tienen un orden definido para:

```text
component_1
component_2
A12
A21
```

El orden de los componentes es significativo.

Si la aplicación solicita el mismo par en el orden almacenado:

```text
component_1 → component_2
```

utilizar:

```text
A12 → A12
A21 → A21
```

Si la aplicación solicita el mismo par en orden inverso:

```text
component_2 → component_1
```

orientar los parámetros en memoria:

```text
A12 solicitado = A21 almacenado
A21 solicitado = A12 almacenado
```

No modificar la fila original de SQLite para realizar esta operación.

El servidor MCP `sqlite_propiedades` ya implementa esta orientación al consultar pares de Van Laar.

La aplicación debe implementar la misma regla dentro de su propia capa de lógica o acceso a datos.

El MCP no debe convertirse en una dependencia del código de producción.


# Android y producción

La aplicación final está destinada principalmente a Android.

El servidor MCP:

```text
sqlite_propiedades
```

solo existe para ayudar durante el desarrollo.

La aplicación Android no debe requerir:

- Codex;
- MCP;
- FastMCP;
- un servidor HTTP local;
- conexión a un servidor MCP.

En producción, el flujo debe ser local:

```text
Aplicación Flet
      ↓
Lógica Python
      ↓
sqlite3
      ↓
propiedades.db
```

Los cálculos termodinámicos deben poder ejecutarse independientemente de la disponibilidad del servidor MCP.

# Reglas generales de implementación

- No modificar `src/data/propiedades.db` sin instrucción explícita.
- No duplicar propiedades existentes en SQLite.
- No hardcodear datos disponibles en SQLite.
- Mantener separada la lógica matemática de la interfaz.
- Mantener separado el acceso a datos de la interfaz.
- Utilizar consultas SQL parametrizadas.
- Validar las entradas antes de ejecutar cálculos.
- Manejar explícitamente datos faltantes.
- No asumir que todos los componentes son compatibles con todos los métodos.
- No asumir que disponer de Antoine implica disponer de Van Laar.
- No asumir que disponer de Van Laar implica disponer de todas las propiedades termofísicas.
- Consultar el agente específico antes de implementar un método.
- Mantener las funciones matemáticas puras y reutilizables cuando sea posible.
- No introducir nuevas dependencias sin una necesidad técnica concreta.
- No modificar convenciones matemáticas establecidas en los agentes específicos sin instrucción explícita.
